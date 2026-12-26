"""Baut aus einem OSM-Auszug (.osm.pbf) das Liniennetz mit TransitForge.

Aufruf:
    python pipeline/build_network.py data/raw/switzerland.osm.pbf data/work/network.pkl

Die Geometrie einer Linie setzen wir selbst zusammen (linie_bauen), aus zwei Gründen:
- TransitForge 0.2.0 prüft die Ausrichtung des ersten Wegs nicht.
- TransitForge löscht «wiederholte Schlaufen» (_remove_repeated_loops). Fährt ein Bus am Ende auf
  derselben Strasse zurück oder macht unterwegs eine Stichfahrt, verschwindet das ganze Stück samt
  Haltestellen (STI 50 endete vor Blumenstein, STI 44 vor Oberdiessbach). Doppelt befahrene
  Strecken bleiben darum erhalten; tf2loom.einfach() zeichnet sie nur einmal.

Die Haltestellen ergänzen wir ebenfalls (haltestellen_ergaenzen):
- TransitForge liest nur Haltestellen, die in OSM als Punkt erfasst sind. Haltekanten, die als Linie oder
  Fläche gezeichnet sind (Oberdiessbach Bahnhof, Kastanienpark), fehlten.
- Führt der Weg über den ersten oder letzten Halt hinaus, bekommt er dort einen Endpunkt (role «ende»),
  sonst schneidet topo das Stück weg (STI 50: «Blumenstein, Dorf» fehlt in der Relation).
"""
import argparse
import collections
import json
import math
import pathlib
import sys

import osmium
from shapely import STRtree
from shapely.geometry import LineString, Point
from shapely.ops import nearest_points, substring
from transitforge import TransitRouteBuilder
from transitforge.dataclasses import TransitStop

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from tf2loom import slug, stop_cuts  # noqa: E402

ROUTE_TYPES = ["train", "light_rail", "subway", "monorail", "tram", "bus", "trolleybus", "ferry"]

PLATTFORMEN = {}      # Weg-ID -> (Name, LineString) aller Haltekanten, die als Weg gezeichnet sind
LUECKEN = set()       # (Punkt, Punkt): Sprung zwischen zwei Wegen, dazwischen fehlt etwas
LUECKE_AB_M = 300
HALTE = []            # (Name, Geometrie, ist_bahn, von einer Linie bedient) aller Haltestellen-Punkte und -Kanten
NAH_M = 200           # Haltekante und Haltepunkt gleichen Namens gelten bis hier als dieselbe Haltestelle
ENDE_AB_M, ENDE_NAME_M, ENDE_MAX_M = 50, 150, 1500


def _d2(a, b):
    return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2


def linie_bauen(ordered_way_ids, way_geometries, *args, **kwargs):
    """Wege in der Reihenfolge der Relation aneinanderhängen. Kreisel (geschlossene Wege): nur der befahrene Bogen."""
    wege = []
    for w in ordered_way_ids:
        if w in PLATTFORMEN:   # Haltekante ohne Rolle in der Relation: kein Fahrweg
            continue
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
        if out and _m(out[-1], cs[0]) > LUECKE_AB_M:   # Weg fehlt: tf2loom unterbricht die Linie hier
            LUECKEN.add((out[-1], cs[0]))
        for c in cs:
            if not out or _d2(out[-1], c) > 1e-18:
                out.append(c)
    return LineString(out) if len(out) >= 2 else None


def _m(a, b):
    return math.hypot((a[0] - b[0]) * 111320 * math.cos(math.radians(a[1])), (a[1] - b[1]) * 110540)


def halte_lesen(pbf):
    """Haltestellen aus OSM: Punkte und als Weg gezeichnete Haltekanten. Dazu die Mitglieder jeder Linie."""
    f = osmium.filter.TagFilter(("public_transport", "platform"), ("public_transport", "stop_position"), ("highway", "bus_stop"),
                                ("highway", "platform"), ("railway", "platform"), ("railway", "tram_stop"), ("railway", "halt"), ("railway", "station"))
    for o in osmium.FileProcessor(pbf, osmium.osm.NODE | osmium.osm.WAY).with_locations().with_filter(f):
        t = o.tags
        name = (t.get("name") or t.get("uic_name") or "").strip()
        bahn = t.get("railway") in ("platform", "halt", "station") or t.get("train") == "yes"
        if o.is_node():
            if name:
                HALTE.append((name, Point(o.location.lon, o.location.lat), bahn, ("n", o.id)))
        elif t.get("public_transport") == "platform" or "platform" in (t.get("highway"), t.get("railway")):
            cs = [(n.lon, n.lat) for n in o.nodes if n.location.valid()]
            if len(cs) >= 2:
                PLATTFORMEN[o.id] = (name, LineString(cs))
                if name:
                    HALTE.append((name, LineString(cs), bahn, ("w", o.id)))
    glieder = {}
    for r in osmium.FileProcessor(pbf, osmium.osm.RELATION):
        if r.tags.get("type") == "route" and r.tags.get("route") in ROUTE_TYPES:
            glieder[r.id] = [(m.type, m.ref) for m in r.members if m.type == "n" or m.ref in PLATTFORMEN and m.type == "w"]
    bedient = {g for gl in glieder.values() for g in gl}
    HALTE[:] = [(*h[:3], h[3] in bedient) for h in HALTE]
    return glieder


def kanten_einfuegen(route, glieder):
    """Haltekanten, für die kein Haltepunkt in der Relation steht, an ihrer Stelle in die Haltefolge einsetzen."""
    folge = list(route.stops)
    je_id = {s.osm_id: s for s in folge}
    anker, offen, neu = None, [], 0
    for typ, ref in glieder:
        if typ == "n":
            s = je_id.get(ref)
            if s is None:
                continue
        else:
            name, geo = PLATTFORMEN[ref]
            if not name:
                continue
            pt = nearest_points(geo, route.geometry)[0]
            nahe = [(_m((x.lon, x.lat), (pt.x, pt.y)), k) for k, x in enumerate(folge)
                    if not x.name or slug(x.name) == slug(name)]
            nahe = [x for x in nahe if x[0] < (NAH_M if folge[x[1]].name else 60)]
            if nahe:
                s = folge[min(nahe)[1]]
            else:
                s = TransitStop(osm_id=-ref, lat=pt.y, lon=pt.x, name=name, role="platform")
                neu += 1
                if anker is None:
                    offen.append(s)
                    continue
                folge.insert(next(k for k, x in enumerate(folge) if x is anker) + 1, s)
        if offen:   # Kanten vor dem ersten bekannten Halt
            k = next(k for k, x in enumerate(folge) if x is s)
            folge[k:k] = offen
            offen = []
        anker = s
    folge += offen
    route.stops[:] = folge
    return neu


SCHIENE = {"train", "light_rail", "subway"}


def enden_setzen(route, baum, rid, bahnhoefe=frozenset()):
    """Führt der Weg über den ersten/letzten Halt hinaus, dort einen Endpunkt setzen (Name: nächste Haltestelle)."""
    g = route.geometry
    cuts = stop_cuts(g, route.stops)
    if len(cuts) < 2:
        return 0
    bahn, n = route.route_type in SCHIENE, 0
    for vorne, stueck, nachbar in ((True, substring(g, 0, cuts[0][0]), cuts[0]), (False, substring(g, cuts[-1][0], g.length), cuts[-1])):
        cs = list(stueck.coords)
        laenge = sum(_m(a, b) for a, b in zip(cs, cs[1:]))
        if laenge < ENDE_AB_M:
            continue
        rest = substring(g, cuts[0][0], g.length) if vorne else substring(g, 0, cuts[-1][0])
        x, y = g.coords[0 if vorne else -1][:2]
        if rest.distance(Point(x, y)) < 30 / 90000:   # Bus wendet und fährt zurück: Stück ist schon gezeichnet
            continue
        name, best = "", 2 * ENDE_NAME_M
        for k in baum.query(Point(x, y).buffer(ENDE_NAME_M / 70000)):
            q = nearest_points(HALTE[k][1], Point(x, y))[0]
            d = _m((x, y), (q.x, q.y))
            d += 0 if HALTE[k][3] else ENDE_NAME_M      # bediente Haltestellen vor aufgehobenen
            if HALTE[k][2] == bahn and d < best:
                name, best = HALTE[k][0], d
        # Bahn: Wendegleise reichen oft bis neben eine Bus- oder Tramhaltestelle (IWB in Basel, Sihlquai in Zürich)
        if slug(name) == nachbar[1] or bahn and name not in bahnhoefe:
            name = ""
        if not name and (bahn or laenge > ENDE_MAX_M):   # Bahn: am Rand des Auszugs abgeschnitten
            continue
        s = TransitStop(osm_id=-(rid * 10 + vorne), lat=y, lon=x, name=name or None, role="ende")
        route.stops.insert(0, s) if vorne else route.stops.append(s)
        n += 1
    return n


def haltestellen_ergaenzen(net, glieder):
    baum = STRtree([h[1] for h in HALTE])
    z = collections.Counter()
    bahnhoefe = {s.name for r in net.routes.values() if r.route_type in SCHIENE for s in r.stops or [] if s.name}
    for rid, r in net.routes.items():
        if r.geometry is None or r.geometry.is_empty:
            continue
        k = kanten_einfuegen(r, glieder.get(rid, []))
        e = enden_setzen(r, baum, rid, bahnhoefe)
        z["kanten"] += k
        z["linien_kanten"] += k > 0
        z["enden"] += e
        z["linien_enden"] += e > 0
    print(f"Haltekanten ergänzt: {z['kanten']} in {z['linien_kanten']} Varianten; Endpunkte: {z['enden']} in {z['linien_enden']} von {len(net.routes)} Varianten")


TransitRouteBuilder._build_route_geometry = staticmethod(linie_bauen)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pbf")
    ap.add_argument("out_pickle")
    ap.add_argument("--route-types", default=",".join(ROUTE_TYPES))
    a = ap.parse_args()
    glieder = halte_lesen(a.pbf)
    net = TransitRouteBuilder(a.pbf, route_types=a.route_types.split(",")).build()
    haltestellen_ergaenzen(net, glieder)
    pathlib.Path(a.out_pickle + ".luecken.json").write_text(json.dumps(sorted(LUECKEN)))
    print(f"Lücken im Weg (ab {LUECKE_AB_M} m): {len(LUECKEN)}")
    net.save(a.out_pickle)


if __name__ == "__main__":
    main()
