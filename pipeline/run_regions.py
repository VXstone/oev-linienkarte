"""Rechnet alle Regionen aus config/regionen.json und legt die Ergebnisse
unter web/data/<region>/ ab (loom.json, lines.json) plus web/data/index.json.

Aufruf (nach build_network.py):
    python pipeline/run_regions.py --network data/work/network.pkl \
        --pbf data/raw/switzerland.osm.pbf --loom-bin tools/loom/build [--only bern]

Kette je Region und Gruppe (Bahn | Strasse):  tf2loom.py  ->  topo  ->  clean_graph.py  ->  loom
"""
import argparse
import datetime as dt
import json
import os
import pathlib
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
# Verkehrsmittel, die gemeinsam zu einem Graphen zusammengelegt werden (Bahn | Strasse)
GRUPPEN = [["train", "metro"], ["tram", "bus", "ferry"]]


RAM = {}   # Programm -> grösster Speicherbedarf (MB) in diesem Lauf


def run(cmd, stdin_path, stdout_path):
    """Programm mit Datei als Eingabe/Ausgabe; misst Zeit und Speicher (max. RSS)."""
    t = time.time()
    with open(stdin_path, "rb") as i, open(stdout_path, "wb") as o, open(str(stdout_path) + ".log", "wb") as e:
        p = subprocess.Popen(cmd, stdin=i, stdout=o, stderr=e)
        _, status, ru = os.wait4(p.pid, 0)
    rc = os.waitstatus_to_exitcode(status)
    name = pathlib.Path(cmd[0]).name
    mb = ru.ru_maxrss / 1024
    RAM[name] = max(RAM.get(name, 0), mb)
    if rc != 0:
        sys.stderr.write(open(str(stdout_path) + ".log", errors="replace").read()[-2000:])
        raise SystemExit(f"{cmd[0]} fehlgeschlagen ({rc}, {mb:.0f} MB)")
    return time.time() - t


def count(path):
    fs = json.load(open(path))["features"]
    return sum(1 for f in fs if f["geometry"]["type"] == "LineString")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--network", required=True)
    ap.add_argument("--pbf", required=True)
    ap.add_argument("--loom-bin", required=True, help="Ordner mit topo und loom")
    ap.add_argument("--config", default=str(ROOT / "config/regionen.json"))
    ap.add_argument("--farben", default=str(ROOT / "config/farben.json"))
    ap.add_argument("--betreiber", default=str(ROOT / "config/betreiber.json"))
    ap.add_argument("--out", default=str(ROOT / "web/data"))
    ap.add_argument("--work", default=str(ROOT / "data/work"))
    ap.add_argument("--only", help="nur diese Region-ID(s), kommagetrennt")
    a = ap.parse_args()

    regs = json.load(open(a.config, encoding="utf-8"))["regionen"]
    if a.only:
        keep = {x.strip().lower() for x in a.only.split(",") if x.strip()}
        known = {r["id"].lower() for r in regs}
        unknown = sorted(keep - known)
        if unknown:
            raise SystemExit(f"Unbekannte Region(en): {', '.join(unknown)}. Vorhanden: {', '.join(sorted(known))}")
        regs = [r for r in regs if r["id"].lower() in keep]
    out, work, binp = pathlib.Path(a.out), pathlib.Path(a.work), pathlib.Path(a.loom_bin)
    work.mkdir(parents=True, exist_ok=True)

    idx_path = out / "index.json"
    index = json.load(open(idx_path)) if idx_path.exists() else {"regionen": []}
    by_id = {r["id"]: r for r in index["regionen"]}

    if not a.only:   # sehr grosse Regionen (z. B. ganze Schweiz) nur auf ausdrückliche Anfrage
        skip = [r["id"] for r in regs if r.get("nur_auf_anfrage")]
        if skip:
            print("nur auf Anfrage, übersprungen:", ", ".join(skip))
        regs = [r for r in regs if not r.get("nur_auf_anfrage")]
    for r in regs:
        rid = r["id"]
        RAM.clear()
        t_reg = time.time()
        print(f"== {r['name']} ({rid})", flush=True)
        d = out / rid
        d.mkdir(parents=True, exist_ok=True)
        # Bahn und Strasse getrennt: sonst legt topo z. B. S-Bahn-Gleise und eine Tramstrecke
        # zusammen, wo sie weniger als topo_d auseinanderliegen (Bern Fischermätteli).
        want = set(r.get("modes", "train,metro,tram,bus,ferry").split(","))
        groups = [[m for m in grp if m in want] for grp in r.get("gruppen", GRUPPEN)]
        groups = [grp for grp in groups if grp]
        feats, lines, n_ab, t_topo, t_loom = [], {}, 0, 0.0, 0.0
        for gi, grp in enumerate(groups):
            tag = f"{rid}_{'-'.join(grp)}"
            g, t, lj, lf = (work / f"{tag}_graph.json", work / f"{tag}_topo.json",
                            work / f"{tag}_loom.json", work / f"{tag}_lines.json")
            subprocess.run([sys.executable, str(ROOT / "pipeline/tf2loom.py"), a.network, str(g), "--pbf", a.pbf,
                            "--bbox", ",".join(map(str, r["bbox"])), "--modes", ",".join(grp),
                            "--farben", a.farben, "--betreiber", a.betreiber, "--lines", str(lf),
                            "--halt-radius", str(r.get("halt_radius_m", 10))]
                           + (["--bahnhof-logisch"] if r.get("bahnhof_logisch", True) and set(grp) & {"train", "metro"} else []),
                           check=True)
            if count(g) == 0:
                continue
            topo_cmd = [str(binp / "topo"), "-d", str(r.get("topo_d", 30))]
            if r.get("topo_smooth", 0):
                topo_cmd += ["--smooth", str(r["topo_smooth"])]
            t_topo += run(topo_cmd, g, t)
            # Mini-Abschnitte (Dreiecke/Schlaufen an Abzweigungen) vor loom zusammenziehen
            c = work / f"{tag}_clean.json"
            subprocess.run([sys.executable, str(ROOT / "pipeline/clean_graph.py"), str(t), str(c),
                            "--min-len", str(r.get("min_abschnitt_m", 40))], check=True)
            t_loom += run([str(binp / "loom"), "-m", r.get("loom_methode", "comb-no-ilp")], c, lj)
            # Knoten-IDs aus topo/loom sind nur je Lauf eindeutig -> Präfix je Gruppe
            for f in json.load(open(lj))["features"]:
                p = f["properties"]
                for k in ("id", "from", "to"):
                    if k in p:
                        p[k] = f"g{gi}_{p[k]}"
                # Kennzeichen «#Knoten-ID» aus tf2loom wieder entfernen (nur für topo nötig)
                if "station_label" in p:
                    p["station_label"] = str(p["station_label"]).split("#")[0]
                    if not p["station_label"]:
                        del p["station_label"]   # Hilfspunkt ohne Namen
                feats.append(f)
            lines.update(json.load(open(lf, encoding="utf-8")))
            n_ab += count(lj)
        json.dump({"type": "FeatureCollection", "features": feats}, open(d / "loom.json", "w"), separators=(",", ":"))
        json.dump(lines, open(d / "lines.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        n_lines = len(lines)
        print(f"   topo {t_topo:.1f}s, loom {t_loom:.1f}s, {n_ab} Abschnitte, {n_lines} Linien "
              f"({' | '.join(','.join(g) for g in groups)})", flush=True)
        print(f"   gesamt {time.time() - t_reg:.0f}s, Speicher " + ", ".join(f"{k} {v:.0f} MB" for k, v in RAM.items())
              + f", loom.json {(d / 'loom.json').stat().st_size / 1e6:.1f} MB", flush=True)
        s, w, n, e = r["bbox"]
        by_id[rid] = {"id": rid, "name": r["name"], "bbox": r["bbox"], "center": [(s + n) / 2, (w + e) / 2],
                      "stand": dt.date.today().isoformat(), "linien": n_lines, "abschnitte": n_ab}

    index["regionen"] = sorted(by_id.values(), key=lambda x: x["name"])
    json.dump(index, open(idx_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("index.json aktualisiert")


if __name__ == "__main__":
    main()
