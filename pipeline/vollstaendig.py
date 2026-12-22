"""Prüft das fertige Ergebnis: Liegt jede Haltestelle einer Linie (und jeder Kilometer ihres Wegs) auf der gezeichneten Linie?

Aufruf: python pipeline/vollstaendig.py data/work/network.pkl web/data/teile/*/   (Ordner mit loom.json und lines.json)
Meldet Linien, bei denen Haltestellen weiter als 80 m neben der gezeichneten Linie liegen.
"""
import collections
import json
import pathlib
import sys

from shapely import STRtree
from shapely.geometry import LineString, Point, box
from shapely.ops import unary_union
from transitforge import TransitRouteNetwork

GRAD = 80 / 90000   # rund 80 m


def main():
    net = TransitRouteNetwork.load(sys.argv[1])
    alle, weg_soll, weg_fehlt, liste = 0, 0.0, 0.0, []
    for ordner in map(pathlib.Path, sys.argv[2:]):
        if not (ordner / "lines.json").exists():
            continue
        lines = json.load(open(ordner / "lines.json", encoding="utf-8"))
        geo = collections.defaultdict(list)
        for f in json.load(open(ordner / "loom.json"))["features"]:
            if f["geometry"]["type"] == "LineString":
                for q in f["properties"]["lines"]:
                    geo[q["id"]].append(LineString(f["geometry"]["coordinates"]))
        for i, L in lines.items():
            if L["mode"] in ("train", "metro") or not geo[i]:   # Bahn: Weg wird durch Bahnhöfe begradigt
                continue
            baum = STRtree(geo[i])
            fehlt = {}
            um = unary_union([g.buffer(GRAD) for g in geo[i]])
            rand = box(*um.bounds).buffer(.2)
            for rid in L["relationen"]:
                r = net.routes.get(rid)
                if r is None or r.geometry is None:
                    continue
                g = r.geometry.intersection(rand)
                weg_soll += g.length
                weg_fehlt += g.difference(um).length
                for s in r.stops:
                    p = Point(s.lon, s.lat)
                    if r.geometry.distance(p) > .0012:
                        continue
                    p = r.geometry.interpolate(r.geometry.project(p))
                    if geo[i][baum.nearest(p)].distance(p) > GRAD:
                        fehlt[s.name or "?"] = 1
            alle += 1
            if fehlt:
                liste.append((len(fehlt), i, list(fehlt)[:6]))
    liste.sort(reverse=True)
    print(f"Vollständigkeit: {alle} Linien geprüft, {len(liste)} mit fehlenden Haltestellen ({sum(x[0] for x in liste)} Halte); "
          f"{100 * weg_fehlt / max(weg_soll, 1e-9):.2f} % des Wegs nicht gezeichnet")
    for n, i, h in liste[:25]:
        print(f"   {i}: {n} – {', '.join(h)}")


if __name__ == "__main__":
    main()
