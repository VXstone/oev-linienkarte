"""Baut aus einem OSM-Auszug (.osm.pbf) das Liniennetz mit TransitForge.

Aufruf:
    python pipeline/build_network.py data/raw/switzerland.osm.pbf data/work/network.pkl

Die Geometrie einer Linie setzen wir selbst zusammen (linie_bauen), aus zwei Gründen:
- TransitForge 0.2.0 prüft die Ausrichtung des ersten Wegs nicht.
- TransitForge löscht «wiederholte Schlaufen» (_remove_repeated_loops). Fährt ein Bus am Ende auf
  derselben Strasse zurück oder macht unterwegs eine Stichfahrt, verschwindet das ganze Stück samt
  Haltestellen (STI 50 endete vor Blumenstein, STI 44 vor Oberdiessbach). Doppelt befahrene
  Strecken bleiben darum erhalten; tf2loom.einfach() zeichnet sie nur einmal.
"""
import argparse

from shapely.geometry import LineString
from transitforge import TransitRouteBuilder

ROUTE_TYPES = ["train", "light_rail", "subway", "monorail", "tram", "bus", "trolleybus", "ferry"]

def _d2(a, b):
    return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2


def linie_bauen(ordered_way_ids, way_geometries, *args, **kwargs):
    """Wege in der Reihenfolge der Relation aneinanderhängen. Kreisel (geschlossene Wege): nur der befahrene Bogen."""
    wege = []
    for w in ordered_way_ids:
        g = way_geometries.get(w)
        if g is not None and len(g.coords) >= 2:
            wege.append([tuple(c[:2]) for c in g.coords])
    out = []
    for i, cs in enumerate(wege):
        vor = out[-1] if out else None
        nach = wege[i + 1] if i + 1 < len(wege) else None
        if len(cs) > 3 and cs[0] == cs[-1]:   # Kreisel oder Wendeschlaufe, in Zeichenrichtung befahren
            ring = cs[:-1]
            n = len(ring)
            ein = min(range(n), key=lambda k: _d2(ring[k], vor)) if vor else None
            aus = min(range(n), key=lambda k: min(_d2(ring[k], p) for p in (nach if nach[0] == nach[-1] else (nach[0], nach[-1])))) if nach else None
            if ein is None and aus is None:
                cs = cs[:]
            elif ein is None:
                cs = [ring[(aus + k) % n] for k in range(n + 1)]
            elif aus is None:
                cs = [ring[(ein + k) % n] for k in range(n + 1)]
            else:
                cs = [ring[(ein + k) % n] for k in range((aus - ein) % n + 1)]
        elif vor is not None:
            if _d2(vor, cs[-1]) < _d2(vor, cs[0]):
                cs = cs[::-1]
        elif nach is not None:   # erster Weg: Ende muss am zweiten liegen
            z = nach if nach[0] == nach[-1] else (nach[0], nach[-1])
            if min(_d2(cs[0], p) for p in z) < min(_d2(cs[-1], p) for p in z):
                cs = cs[::-1]
        for c in cs:
            if not out or _d2(out[-1], c) > 1e-18:
                out.append(c)
    return LineString(out) if len(out) >= 2 else None


TransitRouteBuilder._build_route_geometry = staticmethod(linie_bauen)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pbf")
    ap.add_argument("out_pickle")
    ap.add_argument("--route-types", default=",".join(ROUTE_TYPES))
    a = ap.parse_args()
    net = TransitRouteBuilder(a.pbf, route_types=a.route_types.split(",")).build()
    net.save(a.out_pickle)


if __name__ == "__main__":
    main()
