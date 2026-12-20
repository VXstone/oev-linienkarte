"""Rechnet alle Regionen aus config/regionen.json und legt die Ergebnisse
unter web/data/<region>/ ab (loom.json, lines.json) plus web/data/index.json.

Aufruf (nach build_network.py):
    python pipeline/run_regions.py --network data/work/network.pkl \
        --pbf data/raw/switzerland.osm.pbf --loom-bin tools/loom/build [--only bern]

Kette je Region:  tf2loom.py  ->  topo  ->  loom
"""
import argparse
import datetime as dt
import json
import pathlib
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]


def run(cmd, stdin_path, stdout_path):
    t = time.time()
    with open(stdin_path, "rb") as i, open(stdout_path, "wb") as o:
        p = subprocess.run(cmd, stdin=i, stdout=o, stderr=subprocess.PIPE)
    if p.returncode != 0:
        sys.stderr.write(p.stderr.decode(errors="replace")[-2000:])
        raise SystemExit(f"{cmd[0]} fehlgeschlagen ({p.returncode})")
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

    for r in regs:
        rid = r["id"]
        print(f"== {r['name']} ({rid})", flush=True)
        d = out / rid
        d.mkdir(parents=True, exist_ok=True)
        g, t, lj = work / f"{rid}_graph.json", work / f"{rid}_topo.json", work / f"{rid}_loom.json"
        subprocess.run([sys.executable, str(ROOT / "pipeline/tf2loom.py"), a.network, str(g), "--pbf", a.pbf,
                        "--bbox", ",".join(map(str, r["bbox"])), "--modes", r.get("modes", "train,metro,tram,bus,ferry"),
                        "--farben", a.farben, "--betreiber", a.betreiber, "--lines", str(d / "lines.json")], check=True)
        topo_cmd = [str(binp / "topo"), "-d", str(r.get("topo_d", 30))]
        if r.get("topo_smooth", 0):
            topo_cmd += ["--smooth", str(r["topo_smooth"])]
        s_topo = run(topo_cmd, g, t)
        s_loom = run([str(binp / "loom"), "-m", r.get("loom_methode", "comb-no-ilp")], t, lj)
        (d / "loom.json").write_bytes(lj.read_bytes())
        n_lines = len(json.load(open(d / "lines.json", encoding="utf-8")))
        print(f"   topo {s_topo:.1f}s, loom {s_loom:.1f}s, {count(lj)} Abschnitte, {n_lines} Linien", flush=True)
        s, w, n, e = r["bbox"]
        by_id[rid] = {"id": rid, "name": r["name"], "bbox": r["bbox"], "center": [(s + n) / 2, (w + e) / 2],
                      "stand": dt.date.today().isoformat(), "linien": n_lines, "abschnitte": count(lj)}

    index["regionen"] = sorted(by_id.values(), key=lambda x: x["name"])
    json.dump(index, open(idx_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("index.json aktualisiert")


if __name__ == "__main__":
    main()
