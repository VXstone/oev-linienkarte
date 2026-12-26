"""Rechnet alle Regionen aus config/regionen.json und legt die Ergebnisse
unter web/data/<region>/ ab (loom.json, lines.json) plus web/data/index.json.

Aufruf (nach build_network.py):
    python pipeline/run_regions.py --network data/work/network.pkl \
        --pbf data/raw/switzerland.osm.pbf --loom-bin tools/loom/build [--only bern]

Dazu die Teilregionen der ganzen Schweiz (config/teilregionen.json, Zuteilung der Linien durch
zuteilung.py): Bahn landesweit in einem Stück, Bus/Tram/Schiff je Teilregion, Ergebnis unter
web/data/teile/<teil>/ plus teile/index.json und teile/suche.json (alle Linien mit Lage).
--only teile rechnet alle Teile, --only bahn oder --only wallis nur einen.

Kette je Region und Gruppe (Bahn | Strasse):  tf2loom.py  ->  topo  ->  clean_graph.py  ->  loom
"""
import argparse
import collections
import datetime as dt
import json
import math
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


def runden(c):
    """Koordinaten auf 6 Stellen (ca. 0,1 m): halbiert die Dateigrösse."""
    return [runden(x) for x in c] if isinstance(c[0], list) else [round(c[0], 6), round(c[1], 6)]


def rechne(r, d, a, work, binp, nur_linien=None):
    """Eine Region rechnen und loom.json/lines.json nach d schreiben -> (Linien, Abschnitte, features, lines)"""
    RAM.clear()
    t_reg = time.time()
    # Bahn und Strasse getrennt: sonst legt topo z. B. S-Bahn-Gleise und eine Tramstrecke
    # zusammen, wo sie weniger als topo_d auseinanderliegen (Bern Fischermätteli).
    want = set(r.get("modes", "train,metro,tram,bus,ferry").split(","))
    groups = [[m for m in grp if m in want] for grp in r.get("gruppen", GRUPPEN)]
    groups = [grp for grp in groups if grp]
    feats, lines, n_ab, t_topo, t_loom = [], {}, 0, 0.0, 0.0
    for gi, grp in enumerate(groups):
        tag = f"{r['id']}_{'-'.join(grp)}"
        g, t, lj, lf = (work / f"{tag}_graph.json", work / f"{tag}_topo.json",
                        work / f"{tag}_loom.json", work / f"{tag}_lines.json")
        subprocess.run([sys.executable, str(ROOT / "pipeline/tf2loom.py"), a.network, str(g), "--pbf", a.pbf,
                        "--bbox", ",".join(map(str, r["bbox"])), "--modes", ",".join(grp),
                        "--farben", a.farben, "--betreiber", a.betreiber, "--lines", str(lf),
                        "--halt-radius", str(r.get("halt_radius_m", 10))]
                       + (["--nur-linien", str(nur_linien)] if nur_linien else [])
                       + (["--bahnhof-logisch"] if r.get("bahnhof_logisch", True) and set(grp) & {"train", "metro"} else []),
                       check=True)
        if count(g) == 0:
            continue
        # Linien, die Punkt für Punkt gleich liegen: Bahn (bahnwege.py) und Fernbusse (flix.py)
        if r.get("verschmelzen", bool(set(grp) & {"train", "metro"})):
            subprocess.run([sys.executable, str(ROOT / "pipeline/verschmelzen.py"), str(g)], check=True)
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
        neu = json.load(open(lj))["features"]
        for f in neu:
            p = f["properties"]
            for k in ("id", "from", "to"):
                if k in p:
                    p[k] = f"g{gi}_{p[k]}"
            # Kennzeichen «#Knoten-ID» aus tf2loom wieder entfernen (nur für topo nötig)
            if "station_label" in p:
                p["station_label"] = str(p["station_label"]).split("#")[0]
                if not p["station_label"]:
                    del p["station_label"]   # Hilfspunkt ohne Namen
            f["geometry"]["coordinates"] = runden(f["geometry"]["coordinates"])
            feats.append(f)
        if set(grp) & {"train", "metro"}:
            print(f"   {namen_versetzen(neu, json.load(open(g))['features'])} Bahnhofsnamen auf den Hauptknoten versetzt")
        lines.update(json.load(open(lf, encoding="utf-8")))
        n_ab += count(lj)
    json.dump({"type": "FeatureCollection", "features": feats}, open(d / "loom.json", "w"), separators=(",", ":"))
    json.dump(lines, open(d / "lines.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    n_lines = len(lines)
    print(f"   topo {t_topo:.1f}s, loom {t_loom:.1f}s, {n_ab} Abschnitte, {n_lines} Linien "
          f"({' | '.join(','.join(g) for g in groups)})", flush=True)
    print(f"   gesamt {time.time() - t_reg:.0f}s, Speicher " + ", ".join(f"{k} {v:.0f} MB" for k, v in RAM.items())
          + f", loom.json {(d / 'loom.json').stat().st_size / 1e6:.1f} MB", flush=True)
    return n_lines, n_ab, feats, lines


KACHEL = 0.05   # Grad: Raster, nach dem die Karte entscheidet, welche Teile sie für einen Ausschnitt lädt


def teil_eintrag(t, n_l, n_ab, feats, lines):
    """Eintrag für teile/index.json und Zeilen für teile/suche.json"""
    kacheln, bb = set(), {}
    for f in feats:
        if f["geometry"]["type"] != "LineString":
            continue
        cs = f["geometry"]["coordinates"]
        for x, y in cs:
            kacheln.add((int(y // KACHEL), int(x // KACHEL)))
        x0, x1 = min(c[0] for c in cs), max(c[0] for c in cs)
        y0, y1 = min(c[1] for c in cs), max(c[1] for c in cs)
        for ln in f["properties"].get("lines", []):
            b = bb.setdefault(ln["id"], [y0, x0, y1, x1])
            b[0], b[1], b[2], b[3] = min(b[0], y0), min(b[1], x0), max(b[2], y1), max(b[3], x1)
    suche = [{"id": i, "t": t["id"], "l": L["label"], "b": L["betreiber"], "m": L["mode"], "c": L["color"],
              "n": (L["namen"] or [""])[0], "bb": [round(v, 4) for v in bb[i]]} for i, L in lines.items() if i in bb]
    return {**t, "linien": n_l, "abschnitte": n_ab, "stand": dt.date.today().isoformat(), "kacheln": sorted(map(list, kacheln))}, suche


def teile_rechnen(a, out, work, binp, nur):
    """Bahn landesweit und jede Teilregion für Bus/Tram/Schiff; nur = Menge von Teil-IDs oder None für alle"""
    conf = json.load(open(a.teile_config, encoding="utf-8"))
    base = out / "teile"
    base.mkdir(parents=True, exist_ok=True)
    alt = json.load(open(base / "index.json", encoding="utf-8")) if (base / "index.json").exists() else {"teile": []}
    suche = json.load(open(base / "suche.json", encoding="utf-8")) if (base / "suche.json").exists() else []
    eintraege = {t["id"]: t for t in alt["teile"]}
    alle = [{"id": "bahn", "name": "Bahn (ganze Schweiz)", "art": "bahn"}] + \
           [{"id": r["id"], "name": r["name"], "art": "strasse"} for r in conf["regionen"]]
    methode = {r["id"]: r["loom_methode"] for r in conf["regionen"] if "loom_methode" in r}
    std = {"bbox": conf["bbox"], "topo_d": 30, "topo_smooth": 5}
    for t in alle:
        if nur is not None and t["id"] not in nur:
            continue
        print(f"== Teil {t['name']} ({t['id']})", flush=True)
        d = base / t["id"]
        d.mkdir(parents=True, exist_ok=True)
        strasse = t["art"] == "strasse"
        r = {**std, "id": "teil_" + t["id"], "modes": "tram,bus,ferry" if strasse else "train,metro"}
        if t["id"] in methode:
            r["loom_methode"] = methode[t["id"]]
        liste = work / "teile" / f"{t['id']}.json" if strasse else None
        n_l, n_ab, feats, lines = rechne(r, d, a, work, binp, liste)
        eintraege[t["id"]], neu = teil_eintrag(t, n_l, n_ab, feats, lines)
        suche = [x for x in suche if x["t"] != t["id"]] + neu
    # Seilbahnen und Grenzgürtel: eigene Abläufe, siehe seilbahnen.py und guertel.py
    ids = [t["id"] for t in alle] + ["seil"] + [t["id"] for t in alt["teile"] if t.get("guertel")]
    json.dump({"stand": dt.date.today().isoformat(), "kachel": KACHEL,
               "teile": [eintraege[i] for i in ids if i in eintraege]},
              open(base / "index.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    json.dump([x for x in suche if x["t"] in ids], open(base / "suche.json", "w", encoding="utf-8"),
              ensure_ascii=False, separators=(",", ":"))


def namen_versetzen(feats, graph, weit_m=80):
    """Bahn: topo setzt einen Bahnhof manchmal auf ein Nebengleis (Basel SBB: 2 statt 25 Linien). Liegt ein
    namenloser Knoten daneben, durch den mehr der dort haltenden Linien laufen, bekommt er den Namen."""
    gn = {f["properties"]["id"]: f for f in graph if f["geometry"]["type"] == "Point"}
    halten = collections.defaultdict(list)      # Name -> [(lon, lat, Linien)] laut Eingabe von topo
    an = collections.defaultdict(set)
    for f in graph:
        if f["geometry"]["type"] == "LineString":
            for k in ("from", "to"):
                an[f["properties"][k]] |= {q["id"] for q in f["properties"]["lines"]}
    for i, f in gn.items():
        name = str(f["properties"].get("station_label") or "").split("#")[0]
        if name:
            halten[name].append((*f["geometry"]["coordinates"], an[i]))
    m = lambda a, b: math.hypot((a[0] - b[0]) * 111320 * math.cos(math.radians(a[1])), (a[1] - b[1]) * 110540)
    pt = [f for f in feats if f["geometry"]["type"] == "Point"]
    durch = collections.defaultdict(set)
    for f in feats:
        if f["geometry"]["type"] == "LineString":
            for k in ("from", "to"):
                durch[f["properties"][k]] |= {q["id"] for q in f["properties"]["lines"]}
    n = 0
    for f in pt:
        p, c = f["properties"], f["geometry"]["coordinates"]
        name = p.get("station_label")
        if not name:
            continue
        soll = set().union(*(x[2] for x in halten.get(name, []) if m(c, x) < 400))
        hier = len(soll & durch[p["id"]])
        best = max((o for o in pt if not o["properties"].get("station_label") and abs(o["geometry"]["coordinates"][1] - c[1]) < .001
                    and m(c, o["geometry"]["coordinates"]) < weit_m), key=lambda o: len(soll & durch[o["properties"]["id"]]), default=None)
        if best is None or len(soll & durch[best["properties"]["id"]]) <= hier:
            continue
        q = best["properties"]
        for k in ("station_label", "station_id", "not_serving"):
            if k in p:
                q[k] = p.pop(k)
        q["not_serving"] = sorted(durch[q["id"]] - soll)
        n += 1
    return n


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
    ap.add_argument("--teile-config", default=str(ROOT / "config/teilregionen.json"))
    ap.add_argument("--only", help="nur diese Region-ID(s), kommagetrennt; «teile» = alle Teilregionen und Bahn")
    a = ap.parse_args()

    regs = json.load(open(a.config, encoding="utf-8"))["regionen"]
    tc = pathlib.Path(a.teile_config)
    teil_ids = {"bahn"} | {r["id"] for r in json.load(open(tc, encoding="utf-8"))["regionen"]} if tc.exists() else set()
    teile = None if teil_ids and not a.only else set()   # None = alle Teile, leere Menge = keine
    if a.only:
        keep = {x.strip().lower() for x in a.only.split(",") if x.strip()}
        teile = None if "teile" in keep and teil_ids else keep & teil_ids
        known = {r["id"].lower() for r in regs} | teil_ids | ({"teile"} if teil_ids else set())
        unknown = sorted(keep - known)
        if unknown:
            raise SystemExit(f"Unbekannte Region(en): {', '.join(unknown)}. Vorhanden: {', '.join(sorted(known))}")
        regs = [r for r in regs if r["id"].lower() in keep]
    regs = [r for r in regs if not r.get("nur_pruefliste")]   # z. B. ganze Schweiz: Karte kommt aus den Teilregionen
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
        print(f"== {r['name']} ({rid})", flush=True)
        d = out / rid
        d.mkdir(parents=True, exist_ok=True)
        n_lines, n_ab, _, _ = rechne(r, d, a, work, binp)
        s, w, n, e = r["bbox"]
        by_id[rid] = {"id": rid, "name": r["name"], "bbox": r["bbox"], "center": [(s + n) / 2, (w + e) / 2],
                      "stand": dt.date.today().isoformat(), "linien": n_lines, "abschnitte": n_ab}

    if teile is None or teile:
        teile_rechnen(a, out, work, binp, teile)
        # Liste der Linien ohne Planfarbe (web/farben.html); im eigenen Prozess, weil farben_neu shapely braucht
        subprocess.run([sys.executable, str(ROOT / "pipeline/farben_neu.py"), "--farben", a.farben, "--data", str(out)], check=True)

    # Regionen, deren Kartendaten nicht mehr da sind, aus der Auswahl nehmen
    by_id = {k: v for k, v in by_id.items() if (out / k / "loom.json").exists()}
    index["regionen"] = sorted(by_id.values(), key=lambda x: x["name"])
    json.dump(index, open(idx_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("index.json aktualisiert")


if __name__ == "__main__":
    main()
