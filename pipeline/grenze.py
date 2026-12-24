"""Landesgrenze und Grenzgürtel: Liegt ein Punkt in der Schweiz, wie weit ist er weg, in welchem Gürtel liegt er?"""
import json
import pathlib

from shapely import STRtree
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import polygonize, unary_union
from shapely.prepared import prep

ROOT = pathlib.Path(__file__).resolve().parents[1]
KX = .685      # Längengrade auf der Breite der Schweiz auf gleiche Länge gestaucht
_seg = [LineString([(x * KX, y) for x, y in l]) for l in json.load(open(ROOT / "config/grenze.json"))["linien"]]
_baum = STRtree(_seg)
_ch = prep(unary_union(list(polygonize(unary_union(_seg)))))
GUERTEL = {g["id"]: g for g in json.load(open(ROOT / "config/guertel.json", encoding="utf-8"))["guertel"]}
_gebiet = {i: prep(Polygon(g["gebiet"])) for i, g in GUERTEL.items()}


def in_schweiz(x, y):
    return _ch.contains(Point(x * KX, y))


def km(x, y):
    p = Point(x * KX, y)
    return _seg[_baum.nearest(p)].distance(p) * 111.2


def guertel(x, y):
    """ID des Gürtels, in dessen Gebiet der Punkt liegt (ausserhalb der Schweiz), sonst None"""
    p = Point(x, y)
    g = next((i for i, a in _gebiet.items() if a.contains(p)), None)
    return g if g and not in_schweiz(x, y) else None
