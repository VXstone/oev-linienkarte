"""Bereinigt einen Liniengraphen nach topo, bevor loom die Reihenfolge rechnet.

Aufruf:
    python pipeline/clean_graph.py topo.json clean.json [--min-len 40]

topo erzeugt an Abzweigungen manchmal winzige Dreiecke oder Schlaufen aus
Abschnitten von 20–30 m (Bern, Abzweig S6 / S3-S4 bei Ausserholligen). In der
Karte werden daraus Spitzkehren. Hier werden Abschnitte kürzer als --min-len
Meter auf einen Knoten zusammengezogen – ausser sie verbinden zwei verschiedene
Haltestellen. Dabei entstehende Doppelabschnitte zwischen denselben zwei
Knoten werden zu einem vereinigt (Linien zusammen), Schlaufen entfernt.
"""
import argparse
import json
import math
import sys


def length_m(cs):
    tot = 0.0
    for (x0, y0), (x1, y1) in zip(cs, cs[1:]):
        k = math.cos(math.radians((y0 + y1) / 2))
        tot += math.hypot((x1 - x0) * 111320 * k, (y1 - y0) * 110540)
    return tot


def clean(fc, min_len=40.0):
    nodes = {f["properties"]["id"]: f for f in fc["features"] if f["geometry"]["type"] == "Point"}
    edges = [f for f in fc["features"] if f["geometry"]["type"] == "LineString"]
    is_st = lambda n: bool(nodes[n]["properties"].get("station_id"))
    merged = 0

    def degree():
        deg = {}
        for e in edges:
            for k in ("from", "to"):
                deg[e["properties"][k]] = deg.get(e["properties"][k], 0) + 1
        return deg

    changed = True
    while changed:
        changed = False
        deg = degree()
        edges.sort(key=lambda e: length_m(e["geometry"]["coordinates"]))
        for e in edges:
            p = e["properties"]
            u, v = p["from"], p["to"]
            if u == v:
                continue
            if length_m(e["geometry"]["coordinates"]) >= min_len:
                break
            if is_st(u) and is_st(v) and nodes[u]["properties"].get("station_id") != nodes[v]["properties"].get("station_id"):
                continue  # zwei echte Haltestellen: nicht verschmelzen
            # Haltestelle behalten, sonst den Knoten mit mehr Abschnitten
            keep, drop = (u, v)
            if is_st(v) and not is_st(u) or (is_st(u) == is_st(v) and deg.get(v, 0) > deg.get(u, 0)):
                keep, drop = v, u
            kc = nodes[keep]["geometry"]["coordinates"]
            edges.remove(e)
            for o in edges:
                q, cs = o["properties"], o["geometry"]["coordinates"]
                if q["from"] == drop:
                    q["from"] = keep
                    cs[0] = list(kc)
                if q["to"] == drop:
                    q["to"] = keep
                    cs[-1] = list(kc)
            nodes.pop(drop, None)
            merged += 1
            changed = True
            break

    # Schlaufen weg, Doppelabschnitte vereinigen
    out_edges, by_pair = [], {}
    for e in edges:
        p = e["properties"]
        if p["from"] == p["to"]:
            continue
        key = tuple(sorted((p["from"], p["to"])))
        if key not in by_pair:
            by_pair[key] = e
            out_edges.append(e)
            continue
        a = by_pair[key]
        # Linien von e anhängen, Geometrie des längeren Abschnitts behalten
        have = {l["id"] for l in a["properties"]["lines"]}
        extra = [l for l in p["lines"] if l["id"] not in have]
        if length_m(e["geometry"]["coordinates"]) > length_m(a["geometry"]["coordinates"]):
            a["geometry"] = e["geometry"]
            if p["from"] != a["properties"]["from"]:
                a["geometry"]["coordinates"] = a["geometry"]["coordinates"][::-1]
        a["properties"]["lines"] += extra
    used = {n for e in out_edges for n in (e["properties"]["from"], e["properties"]["to"])}
    feats = [f for k, f in nodes.items() if k in used] + out_edges
    return {"type": "FeatureCollection", "features": feats}, merged


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("inp")
    ap.add_argument("out")
    ap.add_argument("--min-len", type=float, default=40.0)
    a = ap.parse_args()
    fc = json.load(open(a.inp))
    before = sum(1 for f in fc["features"] if f["geometry"]["type"] == "LineString")
    res, merged = clean(fc, a.min_len)
    after = sum(1 for f in res["features"] if f["geometry"]["type"] == "LineString")
    json.dump(res, open(a.out, "w"), separators=(",", ":"))
    print(f"clean_graph: {merged} kurze Abschnitte zusammengezogen, {before} -> {after} Abschnitte", file=sys.stderr)


if __name__ == "__main__":
    main()
