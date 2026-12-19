"""Baut aus einem OSM-Auszug (.osm.pbf) das Liniennetz mit TransitForge.

Aufruf:
    python pipeline/build_network.py data/raw/switzerland.osm.pbf data/work/network.pkl

Enthält eine Korrektur für TransitForge 0.2.0: Dort wird die Ausrichtung des
ersten Wegs einer Linie nie geprüft. Ist er in OSM gegen die Fahrtrichtung
gezeichnet, entsteht am Anfang ein Zacken, den die Schlaufen-Bereinigung samt
erstem Weg löscht. Die Korrektur dreht den ersten Weg vorab, wenn sein Anfang
näher am zweiten Weg liegt als sein Ende. (Meldung an die Autoren offen.)
"""
import argparse
from collections import ChainMap

from shapely.geometry import LineString, Point
from transitforge import TransitRouteBuilder

ROUTE_TYPES = ["train", "light_rail", "subway", "monorail", "tram", "bus", "trolleybus", "ferry"]

_orig = TransitRouteBuilder._build_route_geometry


def _usable(geoms, wid):
    g = geoms.get(wid)
    return g is not None and len(g.coords) >= 2


def _fixed_build_route_geometry(ordered_way_ids, way_geometries, *args, **kwargs):
    ids = [w for w in ordered_way_ids if _usable(way_geometries, w)]
    if len(ids) >= 2:
        g0, g1 = way_geometries[ids[0]], way_geometries[ids[1]]
        ends1 = (Point(g1.coords[0]), Point(g1.coords[-1]))
        d_start = min(Point(g0.coords[0]).distance(p) for p in ends1)
        d_end = min(Point(g0.coords[-1]).distance(p) for p in ends1)
        if d_start < d_end:
            way_geometries = ChainMap({ids[0]: LineString(list(g0.coords)[::-1])}, way_geometries)
    return _orig(ordered_way_ids, way_geometries, *args, **kwargs)


TransitRouteBuilder._build_route_geometry = staticmethod(_fixed_build_route_geometry)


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
