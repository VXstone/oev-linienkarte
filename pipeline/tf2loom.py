"""Wandelt ein TransitForge-Netz (.pkl) in einen LOOM-Liniengraphen (GeoJSON).

Aufruf:
    python pipeline/tf2loom.py data/work/network.pkl data/work/graph.json \
        --pbf data/raw/switzerland.osm.pbf --bbox 46.85,7.30,47.05,7.62 \
        --modes tram,bus --farben config/farben.json --lines data/work/lines.json

Jede Linienvariante wird zu einer Kante mit genau einer Linie. Überlappungen
löst danach `topo` auf (das ist seine Aufgabe), die Reihenfolge danach `loom`.

Zwei Ausgaben:
  graph.json  LOOM-Eingabe: Knoten (Point, id) und Kanten (LineString, from,
              to, lines=[{id,label,color}])
  lines.json  Zusatzinfos je Linie für die Karte (Verkehrsmittel, Betreiber,
              Namen, OSM-Relationen, Herkunft der Farbe), weil LOOM nur id,
              label und color durchreicht.
"""
import argparse
import json
import math
import re
import sys

from shapely.geometry import LineString, MultiLineString, Point, box
from shapely.ops import substring
from transitforge import TransitRouteNetwork

MODES = {
    "train": "train",
    "light_rail": "metro", "subway": "metro", "monorail": "metro",
    "tram": "tram",
    "bus": "bus", "trolleybus": "bus",
    "ferry": "ferry",
}
GREY = "8f8f8a"


def read_colours(pbf):
    """OSM-Tag colour je Relation (TransitForge übernimmt es nicht)."""
    import osmium

    out = {}

    class H(osmium.SimpleHandler):
        def relation(self, r):
            if r.tags.get("type") == "route" and "colour" in r.tags:
                out[r.id] = r.tags["colour"]

    H().apply_file(pbf, locations=False)
    return out


NAMED = {"red": "ff0000", "blue": "0000ff", "green": "008000", "yellow": "ffff00", "orange": "ffa500",
         "purple": "800080", "black": "000000", "white": "ffffff", "grey": "808080", "gray": "808080",
         "brown": "a52a2a", "pink": "ffc0cb", "darkgreen": "006400", "darkblue": "00008b", "lightblue": "add8e6"}


def norm_colour(c):
    if not c:
        return None
    c = c.split(";")[0].strip().lower()
    if re.fullmatch(r"#?[0-9a-f]{6}", c):
        return c.lstrip("#")
    if re.fullmatch(r"#?[0-9a-f]{3}", c):
        c = c.lstrip("#")
        return "".join(ch * 2 for ch in c)
    return NAMED.get(c)


def load_rules(path):
    if not path:
        return []
    rules = json.load(open(path, encoding="utf-8"))["regeln"]
    for r in rules:
        r["_re"] = re.compile(r["betreiber"], re.I)
    return rules


def load_aliases(path):
    if not path:
        return {}
    return {k.strip().lower(): v for k, v in json.load(open(path, encoding="utf-8"))["namen"].items()}


def canonical(name, aliases):
    """Betreibername vereinheitlichen (z. B. SVB -> Bernmobil, RBS Auto -> RBS)."""
    n = (name or "").split(";")[0].strip()
    return aliases.get(n.lower(), n)


def rule_colour(rules, route, center, who_canon=""):
    lat, lon = center
    who = f"{who_canon} {route.operator or ''} {route.network or ''}"
    ref = (route.ref or "").strip()
    for r in rules:
        s, w, n, e = r["bbox"]
        if route.route_type in r["route"] and r["_re"].search(who) and ref in r["farben"] and s < lat < n and w < lon < e:
            return r["farben"][ref], r["name"]
    return None, None


MAX_STOP_DIST = 0.0012  # Grad, ca. 100 m: weiter entfernte Haltestellen gehören nicht zu diesem Teilstück


def stop_cuts(line, stops):
    """Haltestellen auf die Linie projizieren -> [(distanz, station_id, name)],
    in Fahrtrichtung, ohne Rückwärtssprünge. station_id = Name, damit beide
    Richtungen und alle Kanten derselben Haltestelle zusammenfallen."""
    out, last = [], -1.0
    for s in stops or []:
        pt = Point(s.lon, s.lat)
        if line.distance(pt) > MAX_STOP_DIST:
            continue
        d = line.project(pt)
        if d <= last:
            continue
        name = (s.name or "").strip()
        out.append((d, slug(name) if name else f"stop{s.osm_id}", name or str(s.osm_id)))
        last = d
    return out


def station(nid, coord, sid, label):
    return {"type": "Feature", "geometry": {"type": "Point", "coordinates": coord},
            "properties": {"id": nid, "station_id": sid, "station_label": label}}


def merge_nodes(feats, radius_m=40):
    """Gleiche Haltestelle (gleiche station_id, näher als radius_m) -> ein Knoten.

    Der Radius ist bewusst klein (Standard 40 m): Haltepunkte derselben Haltestelle
    auf verschiedenen Strassen (Köniz Zentrum, Brühlplatz) bleiben getrennt, nur
    gegenüberliegende Kanten und mehrfach erfasste Haltepositionen fallen zusammen.

    Ohne das hat jeder Abschnitt eigene Endknoten, der Graph zerfällt in
    tausende Einzelteile, und topo (distConnectedComponents) vergleicht jeden
    Knoten mit allen anderen im Umkreis von 10 km – quadratischer Aufwand.
    Die Endpunkte der Abschnitte werden auf den gemeinsamen Knoten gesetzt.
    """
    pts = {f["properties"]["id"]: f for f in feats if f["geometry"]["type"] == "Point"}
    keep, remap = {}, {}          # station_id -> [(lon, lat, id)], alte id -> neue id
    cell = {}                     # Rasterzelle -> ids, für ungeteilte Knoten (ohne station_id)
    for nid, f in pts.items():
        p = f["properties"]
        lon, lat = f["geometry"]["coordinates"]
        sid = p.get("station_id")
        if sid is None:
            keep.setdefault(("_", nid), []).append((lon, lat, nid))
            remap[nid] = nid
            continue
        hit = None
        for (x, y, kid) in keep.get(sid, []):
            if math.hypot((x - lon) * 111320 * math.cos(math.radians(lat)), (y - lat) * 110540) < radius_m:
                hit = kid
                break
        if hit is None:
            keep.setdefault(sid, []).append((lon, lat, nid))
            hit = nid
        remap[nid] = hit
    out = [pts[k] for k in sorted(set(remap.values()))]
    for f in feats:
        if f["geometry"]["type"] != "LineString":
            continue
        p = f["properties"]
        p["from"], p["to"] = remap[p["from"]], remap[p["to"]]
        cs = f["geometry"]["coordinates"]
        cs[0] = list(pts[p["from"]]["geometry"]["coordinates"])
        cs[-1] = list(pts[p["to"]]["geometry"]["coordinates"])
        if p["from"] == p["to"] and len(cs) <= 2:
            continue  # zu Punkt geschrumpft
        out.append(f)
    return out


def slug(s):
    return re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_")[:60] or "x"


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("network")
    ap.add_argument("out")
    ap.add_argument("--pbf", help="für das OSM-Tag colour")
    ap.add_argument("--bbox", help="S,W,N,E – Linien auf diesen Ausschnitt zuschneiden")
    ap.add_argument("--modes", default="train,metro,tram,bus,ferry")
    ap.add_argument("--farben", help="config/farben.json")
    ap.add_argument("--betreiber", help="config/betreiber.json (Namen vereinheitlichen)")
    ap.add_argument("--halt-radius", type=float, default=40,
                    help="gleichnamige Haltestellen bis zu diesem Abstand (m) auf einen Knoten legen")
    ap.add_argument("--lines", help="Ausgabe lines.json")
    a = ap.parse_args()

    net = TransitRouteNetwork.load(a.network)
    colours = read_colours(a.pbf) if a.pbf else {}
    rules = load_rules(a.farben)
    aliases = load_aliases(a.betreiber)
    modes = set(a.modes.split(","))
    clip = None
    if a.bbox:
        s, w, n, e = map(float, a.bbox.split(","))
        clip = box(w, s, e, n)

    feats, lines = [], {}
    skipped = 0
    for rid, r in net.routes.items():
        mode = MODES.get(r.route_type)
        if mode not in modes or r.geometry is None:
            continue
        g = r.geometry
        if clip is not None:
            if not g.intersects(clip):
                continue
            g = g.intersection(clip)
        parts = [g] if isinstance(g, LineString) else list(getattr(g, "geoms", []))
        parts = [p for p in parts if isinstance(p, LineString) and len(p.coords) >= 2]
        if not parts:
            skipped += 1
            continue

        who = canonical(r.operator or r.network or "ohne Betreiber", aliases)
        ref = (r.ref or r.name or str(rid)).strip()
        lid = slug(f"{mode}_{who}_{ref}")
        mid = r.geometry.interpolate(0.5, normalized=True)
        col, src = rule_colour(rules, r, (mid.y, mid.x), who)
        if not col:
            col, src = norm_colour(colours.get(rid)), "OSM"
        if not col:
            col, src = GREY, "unbekannt"

        L = lines.setdefault(lid, {"id": lid, "label": ref, "color": col, "farbquelle": src, "mode": mode,
                                   "route": r.route_type, "betreiber": who, "network": r.network,
                                   "betreiber_osm": [], "namen": [], "relationen": []})
        raw = (r.operator or r.network or "ohne Betreiber").split(";")[0].strip()
        if raw not in L["betreiber_osm"]:
            L["betreiber_osm"].append(raw)   # Originalname(n) aus OSM, für die Anzeige der Zusammenlegung
        if L["farbquelle"] == "unbekannt" and src != "unbekannt":
            L["color"], L["farbquelle"] = col, src
        if r.name and r.name not in L["namen"]:
            L["namen"].append(r.name)
        L["relationen"].append(rid)

        # topo verlangt, dass jede Linie an Haltestellen endet (sonst «orphan
        # line» und gelöscht). Darum: Linie an ihren Haltestellen zerlegen,
        # Knoten mit station_id/station_label (wie gtfs2graph).
        for i, p in enumerate(parts):
            cuts = stop_cuts(p, r.stops)
            if len(cuts) < 2:
                # ohne brauchbare Haltestellen: Endpunkte als Haltestellen
                # Name leer lassen: der Start-/Zielname der Linie stimmt am zugeschnittenen Ende nicht
                cuts = [(0.0, f"end_{rid}_{i}_a", ""), (p.length, f"end_{rid}_{i}_b", "")]
            for k in range(len(cuts) - 1):
                d0, s0, n0 = cuts[k]
                d1, s1, n1 = cuts[k + 1]
                if d1 - d0 < 1e-7:
                    continue
                seg = substring(p, d0, d1)
                if not isinstance(seg, LineString) or len(seg.coords) < 2:
                    continue
                cs = [[round(x, 7), round(y, 7)] for x, y in seg.coords]
                a_id, b_id = f"n{rid}_{i}_{k}a", f"n{rid}_{i}_{k}b"
                feats.append(station(a_id, cs[0], s0, n0))
                feats.append(station(b_id, cs[-1], s1, n1))
                feats.append({"type": "Feature", "geometry": {"type": "LineString", "coordinates": cs},
                              "properties": {"id": f"e{rid}_{i}_{k}", "from": a_id, "to": b_id,
                                             "lines": [{"id": lid, "label": ref, "color": L["color"]}]}})

    # Farbe einer Linie überall gleich (erste bekannte gewinnt)
    for f in feats:
        for ln in f["properties"].get("lines", []):
            ln["color"] = lines[ln["id"]]["color"]

    feats = merge_nodes(feats, a.halt_radius)
    # topo fasst beim Wiedereinfügen alle Haltestellen mit gleichem Namen im ganzen Graphen
    # zu einer Gruppe zusammen und fügt je Gruppe höchstens 3 wieder ein (StatInserter,
    # MAX_INSERTS). Gleichnamige Haltestellen an verschiedenen Orten (zweimal «Weiermatt»)
    # und die namenlosen Hilfspunkte gehen dabei verloren, und topo schneidet Linien ohne
    # Haltestelle am Ende zurück. Darum für topo eindeutig machen: «Name#Knoten-ID».
    # run_regions.py entfernt das Kennzeichen nach loom wieder.
    for f in feats:
        p = f["properties"]
        if f["geometry"]["type"] == "Point" and "station_label" in p:
            p["station_label"] = f"{p['station_label']}#{p['id']}"
            p["station_id"] = p["id"]

    json.dump({"type": "FeatureCollection", "features": feats}, open(a.out, "w"), separators=(",", ":"))
    if a.lines:
        json.dump(lines, open(a.lines, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    n_edges = sum(1 for f in feats if f["geometry"]["type"] == "LineString")
    print(f"{len(lines)} Linien, {n_edges} Kanten -> {a.out} (übersprungen: {skipped})", file=sys.stderr)


if __name__ == "__main__":
    main()
