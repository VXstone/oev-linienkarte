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
import collections
import json
import pathlib
import math
import re
import sys

import numpy as np
from shapely import STRtree
from shapely.geometry import LineString, MultiLineString, Point, box
from shapely.ops import substring, unary_union

try:
    from transitforge import TransitRouteNetwork
except ImportError:   # nur Farben neu verteilen (farben_neu.py) geht auch ohne
    TransitRouteNetwork = None

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from bahnwege import entwirren, logisch  # noqa: E402
from einrichtung import als_text, einrichtung  # noqa: E402

MODES = {
    "train": "train",
    "light_rail": "metro", "subway": "metro", "monorail": "metro",
    "tram": "tram",
    "bus": "bus", "trolleybus": "bus",
    "ferry": "ferry",
}
GREY = "8f8f8a"
NAMENLOS_NAH = 0.0005   # ca. 45 m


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


NAHE = 0.03   # Grad, ca. 3 km: Relationen gleicher Nummer und gleichen Betreibers gehören zur selben Linie


def line_clusters(net, modes, aliases):
    """Gleiche Nummer, gleicher Betreiber, aber weit auseinander (z. B. Postauto 631 Köniz–Riggisberg
    und 631 St. Moritz–Lugano) = verschiedene Linien. Relationen je (Verkehrsmittel, Betreiber, Nummer)
    nach Nähe gruppieren; ab der zweiten Gruppe bekommt die Linien-ID einen Zusatz «~<Ort>»."""
    groups = {}
    for rid, r in net.routes.items():
        mode = MODES.get(r.route_type)
        if mode not in modes or r.geometry is None:
            continue
        who = canonical(r.operator or r.network or "ohne Betreiber", aliases)
        ref = (r.ref or r.name or str(rid)).strip()
        groups.setdefault((mode, who, ref), []).append(rid)
    out = {}
    for key, rids in groups.items():
        if len(rids) < 2:
            continue
        parent = list(range(len(rids)))
        def root(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]; i = parent[i]
            return i
        geoms = [net.routes[rid].geometry for rid in rids]
        for i in range(len(rids)):
            for j in range(i + 1, len(rids)):
                if root(i) != root(j) and geoms[i].distance(geoms[j]) < NAHE:
                    parent[root(i)] = root(j)
        roots = {}
        for i in range(len(rids)):
            roots.setdefault(root(i), []).append(i)
        if len(roots) < 2:
            continue
        # Gruppe mit den meisten Relationen (bei Gleichstand: längere) behält die ID ohne Zusatz;
        # die anderen bekommen ihre Lage (Breite/Länge gerundet) angehängt
        parts = sorted(roots.values(), key=lambda m: (-len(m), -sum(geoms[i].length for i in m)))
        for m in parts[1:]:
            c = geoms[m[0]].centroid
            tag = f"~{c.y:.2f}_{c.x:.2f}"
            for i in m:
                out[rids[i]] = tag
    return out


def gegenzuege(net):
    """Fernzüge, bei denen OSM je Richtung eine eigene Zugnummer führt («EC 98: Zürich => München», «EC 99: München => Zürich»),
    zu einer Linie «EC 98/99» machen. Nur eindeutige Paare: jede Nummer kommt genau einmal vor."""
    je, zahl, paare = {}, {}, []
    for rid, r in net.routes.items():
        ref = (r.ref or "").strip()
        zahl[ref] = zahl.get(ref, 0) + 1
        a = re.fullmatch(r"(EC|EN|IC|ICE|NJ|RJ|RJX|TGV) ?(\d+)", ref)
        b = re.fullmatch(r"[^:]+: *(.+?) *(?:=>|→) *([^=→]+?) *", r.name or "")
        if a and b and MODES.get(r.route_type) == "train":
            je.setdefault((a[1], r.operator, b[1], b[2]), []).append((int(a[2]), ref, r))
    for (art, wer, von, nach), hin in je.items():
        her = je.get((art, wer, nach, von), [])
        if von < nach and len(hin) == len(her) == 1 and hin[0][1] != her[0][1] and zahl[hin[0][1]] == zahl[her[0][1]] == 1:
            x, y = sorted((hin[0][0], her[0][0]))
            hin[0][2].ref = her[0][2].ref = f"{art} {x}/{y}"
            paare.append(hin[0][2].ref)
    return paare


def cached_colours(pbf):
    """read_colours mit Zwischenspeicher neben der PBF (jede Teilregion braucht dieselben Farben)."""
    cache = pathlib.Path(str(pbf) + ".farben.json")
    if cache.exists() and cache.stat().st_mtime >= pathlib.Path(pbf).stat().st_mtime:
        return {int(k): v for k, v in json.load(open(cache)).items()}
    c = read_colours(pbf)
    json.dump(c, open(cache, "w"))
    return c


def restanzen(net, path="config/osm_restanzen.json"):
    """Veraltete OSM-Einträge, von Hand geprüft: weglassen oder mit der heutigen Nummer führen (Vorschläge: osm_restanzen.py)"""
    if not pathlib.Path(path).exists():
        return
    R = json.load(open(path, encoding="utf-8"))
    for x in R["weg"]:
        for rid in x["relationen"]:
            net.routes.pop(rid, None)
    for x in R["neue_nummer"]:
        for r in filter(None, (net.routes.get(rid) for rid in x["relationen"])):
            r.ref, r.name = x["neu"], x.get("name") or (r.name or "").replace(r.ref or "", x["neu"])


def zusatzlinien(path="config/zusatzlinien.json"):
    """Linien, die im Schweizer Fahrplan fehlen (gtfs_muster.py --zusatz) -> {(Betreiber, Nummer): Eintrag}"""
    p = pathlib.Path(path)
    return {(z["betreiber"], z["nummer"]): z for z in json.load(open(p, encoding="utf-8"))["linien"]} if p.exists() else {}


def load_rules(path):
    if not path:
        return []
    rules = json.load(open(path, encoding="utf-8"))["regeln"]
    auto = pathlib.Path(path).with_name("farben_auto.json")   # aus Plänen automatisch gelesen, nach den Regeln von Hand
    if auto.exists():
        rules += json.load(open(auto, encoding="utf-8"))["regeln"]
    rules = [{"name": f"{z['betreiber']}, {z['stand'].split(',')[0]}", "url": z["quelle"], "route": [z["art"]], "betreiber": f"^{re.escape(z['betreiber'])}\\b", "bbox": [45, 5, 49, 11],
              "farben": {z["nummer"]: z["farbe"]}} for z in zusatzlinien().values()] + rules
    for r in rules:
        r["_re"] = re.compile(r["betreiber"], re.I)
    return rules


def load_betreiberfarben(path):
    if not path:
        return []
    return [{**b, "_re": re.compile(b["betreiber"], re.I)} for b in json.load(open(path, encoding="utf-8")).get("betreiberfarben", [])]


def farbe_bestimmen(rules, hausfarben, route, mode, center, who, osm, lid=None):
    """Reihenfolge: offizieller Plan, OSM, Plan-Ersatz (nur_ohne_osm), Hausfarbe des Betreibers, grau. -> (Farbe, Quelle)"""
    col, src = rule_colour(rules, route, center, who, lid=lid)
    if col:
        return col, src
    if osm and not fast_weiss(osm) and not (mode == "bus" and ist_grau(osm)):
        return osm, "OSM"
    col, src = rule_colour(rules, route, center, who, ersatz=True, lid=lid)
    if col:
        return col, src
    marke = "Flixbus" if re.search("flixbus", route.name or "", re.I) else who
    for b in hausfarben:
        if b["_re"].search(marke) and (not b.get("art") or mode in b["art"]):
            return b["farbe"], "Hausfarbe"
    return GREY, "unbekannt"


def load_aliases(path):
    if not path:
        return {}
    hand = {k.strip().lower(): v for k, v in json.load(open(path, encoding="utf-8"))["namen"].items()}
    auto = pathlib.Path(path).with_name("betreiber_auto.json")   # aus dem Fahrplan abgeleitet, Einträge von Hand gehen vor
    if auto.exists():
        for k, v in json.load(open(auto, encoding="utf-8"))["namen"].items():
            hand.setdefault(k.strip().lower(), hand.get(v.lower(), v))
    return hand


def canonical(name, aliases):
    """Betreibername vereinheitlichen (z. B. SVB -> Bernmobil, RBS Auto -> RBS)."""
    n = (name or "").split(";")[0].strip()
    return aliases.get(n.lower(), n)


def fast_weiss(c):
    """Weiss als Linienfarbe in OSM heisst «keine eigene Farbe» (z. B. Busse in Zürich) und wäre unsichtbar."""
    return bool(c) and min(int(c[i:i + 2], 16) for i in (0, 2, 4)) >= 0xf0


def ist_grau(c):
    """Mittleres Grau bei Bussen (z. B. Basel) steht für «ohne eigene Farbe»; Schwarz bleibt (Nachtbusse)."""
    r, g, b = (int(c[i:i + 2], 16) for i in (0, 2, 4))
    return max(r, g, b) - min(r, g, b) < 0x10 and min(r, g, b) >= 0x60


def rule_colour(rules, route, center, who_canon="", ersatz=False, lid=None):
    """Farbe aus config/farben.json. ersatz=True: nur Regeln mit nur_ohne_osm (gelten, wenn OSM keine Farbe hat)."""
    lat, lon = center
    who = f"{who_canon} {route.operator or ''} {route.network or ''}"
    ref = (route.ref or "").strip()
    for r in rules:
        if bool(r.get("nur_ohne_osm")) != ersatz:
            continue
        if "linien" in r and lid not in r["linien"]:   # automatisch gelesene Pläne gelten je Linie
            continue
        s, w, n, e = r["bbox"]
        if route.route_type in r["route"] and r["_re"].search(who) and (ref in r["farben"] or ref.replace(" ", "") in r["farben"]) and s < lat < n and w < lon < e:
            return r["farben"].get(ref) or r["farben"][ref.replace(" ", "")], r["name"]
    return None, None


RAND_AB = .003          # Grad, ca. 300 m: so weit muss der letzte Halt vom Kartenrand weg sein
MAX_STOP_DIST = 0.0012  # Grad, ca. 100 m: weiter entfernte Haltestellen gehören nicht zu diesem Teilstück


def zuschneiden(line, S, W, N, E):
    """Linie auf das Rechteck zuschneiden, Reihenfolge und Zusammenhang bleiben erhalten -> [LineString].
    Nicht shapely.intersection: das zerlegt jede Linie, die sich selbst kreuzt (Schlaufen, Unterführungen,
    Stichfahrten), an der Kreuzung in Einzelteile; die Enden ohne Haltestelle gingen dann verloren
    (Lücke bei Bus 73 zwischen Les Moissons und Paléo Jura)."""
    cs = list(line.coords)
    if all(W <= c[0] <= E and S <= c[1] <= N for c in cs):
        return [line]
    out, akt = [], []
    for (x0, y0), (x1, y1) in zip([c[:2] for c in cs], [c[:2] for c in cs[1:]]):
        t0, t1, dx, dy = 0.0, 1.0, x1 - x0, y1 - y0     # Liang-Barsky je Teilstrecke
        for p, q in ((-dx, x0 - W), (dx, E - x0), (-dy, y0 - S), (dy, N - y0)):
            if p == 0:
                if q < 0:
                    t0, t1 = 1.0, 0.0
            elif p < 0:
                t0 = max(t0, q / p)
            else:
                t1 = min(t1, q / p)
        if t0 > t1:
            continue
        a, b = (x0 + t0 * dx, y0 + t0 * dy), (x0 + t1 * dx, y0 + t1 * dy)
        if t0 > 0 or not akt:
            if len(akt) >= 2:
                out.append(LineString(akt))
            akt = [a]
        if b != akt[-1]:
            akt.append(b)
        if t1 < 1:
            if len(akt) >= 2:
                out.append(LineString(akt))
            akt = []
    if len(akt) >= 2:
        out.append(LineString(akt))
    return out


def luecken_lesen(network):
    """Stellen, an denen build_network.py zwei Wege über eine Lücke hinweg aneinandergehängt hat."""
    p = pathlib.Path(str(network) + ".luecken.json")
    return {(tuple(a), tuple(b)) for a, b in json.load(open(p))} if p.exists() else set()


def an_luecken_trennen(line, luecken):
    """Fehlt in OSM ein Stück Weg, wird die Linie unterbrochen statt mit einer Geraden überbrückt."""
    cs = [c[:2] for c in line.coords]
    out, akt = [], [cs[0]]
    for a, b in zip(cs, cs[1:]):
        if (a, b) in luecken:
            out.append(akt)
            akt = []
        akt.append(b)
    out.append(akt)
    return [LineString(x) for x in out if len(x) >= 2]


def einfach(seg):
    """Abschnitt, der sich selbst kreuzt oder zweimal über dieselbe Strasse führt -> einfache Teilstücke,
    jedes nur einmal. An den Kreuzungen hängen sie zusammen."""
    if seg.is_simple:
        return [seg]
    out = []
    for g in getattr(unary_union(seg), "geoms", [seg]):
        if len(g.coords) < 2:
            continue
        if g.is_ring:   # Schlaufe: dritteln, Abschnitte mit gleichem Anfang und Ende verwerfen topo/clean_graph
            t = g.length / 3
            out += [substring(g, k * t, (k + 1) * t) for k in range(3)]
        else:
            out.append(g)
    return out


def durchfahrten(line, xy, kum, pt):
    """Alle Stellen, an denen die Linie an der Haltestelle vorbeifährt: [(distanz entlang, abstand)]"""
    a, d = xy[:-1], xy[1:] - xy[:-1]
    n2 = (d * d).sum(1)
    t = np.clip(((pt - a) * d).sum(1) / np.where(n2 > 0, n2, 1), 0, 1)
    ab = np.hypot(*(a + t[:, None] * d - pt).T)
    nah = np.flatnonzero(ab <= MAX_STOP_DIST)
    out = []
    for lauf in np.split(nah, np.flatnonzero(np.diff(nah) > 1) + 1) if len(nah) else []:
        # innerhalb eines Laufs jedes örtliche Minimum (Wende: hin und zurück liegen im selben Lauf)
        for j, i in enumerate(lauf):
            if (j == 0 or ab[i] <= ab[lauf[j - 1]]) and (j == len(lauf) - 1 or ab[i] < ab[lauf[j + 1]]):
                out.append((float(kum[i] + t[i] * np.sqrt(n2[i])), float(ab[i])))
    best = min((x[1] for x in out), default=0)
    return [x for x in out if x[1] <= best + 0.0003]   # Umwege nebenan (> ca. 30 m weiter weg) zählen nicht


def stop_cuts(line, stops):
    """Haltestellen auf die Linie legen -> [(distanz, station_id, name)] in Fahrtrichtung. station_id = Name,
    damit beide Richtungen und alle Kanten derselben Haltestelle zusammenfallen.

    Fährt die Linie mehrmals an einer Haltestelle vorbei (Rundfahrt, Stichfahrt, Wende), ist die nächstgelegene
    Stelle nicht unbedingt die richtige. Darum die Zuordnung, die in der Reihenfolge der Relation am meisten
    Haltestellen trifft, bei Gleichstand mit dem kleinsten Abstand (Postauto 321 Riggisberg–Rüeggisberg)."""
    xy = np.asarray(line.coords, dtype=float)[:, :2]
    kum = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(xy, axis=0).T))])
    kand = []       # (distanz, abstand, stop)
    pos, wert, vor = np.empty(0), np.empty(0), []
    for s in stops or []:
        neu = []
        for d, ab in durchfahrten(line, xy, kum, np.array([s.lon, s.lat])):
            w, v = 1 - ab * 10, -1        # 1 Punkt je Halt, höchstens 0,012 Abzug für den Abstand
            erlaubt = np.flatnonzero(pos < d - 1e-6)
            if len(erlaubt):
                k = int(erlaubt[np.argmax(wert[erlaubt])])
                if wert[k] > 0:
                    w, v = w + wert[k], k
            neu.append((d, w, v, s))
        for d, w, v, s in neu:
            kand.append((d, s))
            vor.append(v)
        if neu:
            pos, wert = np.concatenate([pos, [x[0] for x in neu]]), np.concatenate([wert, [x[1] for x in neu]])
    out, k = [], int(np.argmax(wert)) if len(wert) else -1
    while k >= 0:
        d, s = kand[k]
        name = (s.name or "").strip()
        out.append((min(d, line.length), slug(name) if name else f"stop{s.osm_id}", name))
        k = vor[k]
    return out[::-1]


def station(nid, coord, sid, label):
    return {"type": "Feature", "geometry": {"type": "Point", "coordinates": coord},
            "properties": {"id": nid, "station_id": sid, "station_label": label}}


def namen_uebernehmen(feats, radius_m=30):
    """Namenloser Endpunkt auf einer Haltestelle: Name übernehmen, sonst verdrängt er ihn (Genève-Cornavin)."""
    st = [f for f in feats if f["geometry"]["type"] == "Point" and "station_id" in f["properties"]]
    mit = [f for f in st if f["properties"].get("station_label")]
    if not mit:
        return
    baum = STRtree([Point(f["geometry"]["coordinates"]) for f in mit])
    for f in st:
        if not f["properties"].get("station_label"):
            x, y = f["geometry"]["coordinates"]
            h = mit[baum.nearest(Point(x, y))]
            a, b = h["geometry"]["coordinates"]
            if math.hypot((a - x) * 111320 * math.cos(math.radians(y)), (b - y) * 110540) < radius_m:
                f["properties"].update(station_id=h["properties"]["station_id"], station_label=h["properties"]["station_label"])


def merge_nodes(feats, radius_m=10):
    """Gleiche Haltestelle (gleiche station_id, näher als radius_m) -> ein Knoten.

    Der Radius ist bewusst klein (Standard 10 m): Jede Linie fährt an ihren eigenen
    Haltepunkt; zusammen fallen nur praktisch gleiche Positionen (dieselbe Halteposition
    in mehreren Relationen). Bahnhöfe laufen über den logischen Fahrweg (alle Linien
    durch denselben Mittelpunkt) und fallen dadurch ohnehin zusammen.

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


def doppelkanten_teilen(feats, ab_m=40):
    """LOOM kennt je Knotenpaar nur eine Kante: Verbinden zwei verschiedene Strassen dieselben zwei Haltestellen (Ortsbus Zuoz, Schlaufe
    Allegra – Punt Maillart), ginge eine davon verloren. Weicht eine Kante um mehr als ab_m von den andern ab, bekommt sie einen
    namenlosen Knoten an der entferntesten Stelle."""
    paare, neu, n = collections.defaultdict(list), [], 0
    for f in feats:
        if f["geometry"]["type"] == "LineString" and f["properties"]["from"] != f["properties"]["to"]:
            paare[frozenset((f["properties"]["from"], f["properties"]["to"]))].append(f)
    for fs in paare.values():
        wege = []
        for f in fs:
            cs = f["geometry"]["coordinates"]
            kx = math.cos(math.radians(cs[0][1]))
            xy = [(x * 111320 * kx, y * 110540) for x, y in cs]
            weit = None
            for w in wege:
                ab = [w.distance(Point(q)) for q in xy]
                i = max(range(len(ab)), key=ab.__getitem__)
                if weit is None or ab[i] < weit[0]:
                    weit = (ab[i], i)
            if weit is None or weit[0] > ab_m:
                wege.append(LineString(xy))
            if weit is None or weit[0] <= ab_m:
                continue
            p, i = f["properties"], weit[1]
            k = f"t{p['id']}"
            neu.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": list(cs[i])}, "properties": {"id": k}})
            neu.append({"type": "Feature", "geometry": {"type": "LineString", "coordinates": cs[i:]}, "properties": {**p, "id": p["id"] + "t", "from": k}})
            f["geometry"]["coordinates"], p["to"] = cs[:i + 1], k
            n += 1
    if n:
        print(f"{n} Doppelkanten geteilt")
    return feats + neu


# ---------- Logischer Fahrweg durch Bahnhöfe (nur Bahn) ----------
# In grossen Bahnhöfen fährt jede Relation über ihr eigenes Perrongleis und ihre eigene
# Weichenstrasse; topo kann diese 30–150 m auseinanderliegenden Gleise nicht zusammenlegen,
# es entstehen Schleifen (Bern). Darum: je Bahnhof Mittelpunkt C und Radius R aus den
# Haltepositionen selbst (R = grösster Abstand einer Halteposition von C + Zuschlag), und
# innerhalb des Kreises führt jede Linie gerade durch C. Ausserhalb bleibt die Gleisgeometrie.
STATION_MARGIN_M = 80
STATION_R_MIN, STATION_R_MAX = 60, 450
SAME_STATION_M = 700   # gleichnamige Haltepositionen bis zu diesem Abstand = derselbe Bahnhof


def _to_m(lon, lat, lat0):
    return (lon * 111320 * math.cos(math.radians(lat0)), lat * 110540)


def _from_m(x, y, lat0):
    return (x / (111320 * math.cos(math.radians(lat0))), y / 110540)


def rail_stations(routes):
    """Bahnhöfe aus allen Bahn-Haltepositionen: [(name, lon, lat, radius_m)]."""
    by = {}
    for r in routes:
        for st in r.stops or []:
            if st.name:
                by.setdefault(st.name.strip(), []).append((st.lon, st.lat))
    out = []
    for name, pts in by.items():
        clusters = []
        for lon, lat in pts:
            for c in clusters:
                cl = c["sum"]
                if math.hypot(*(a - b for a, b in zip(_to_m(lon, lat, lat), _to_m(cl[0] / c["n"], cl[1] / c["n"], lat)))) < SAME_STATION_M:
                    c["pts"].append((lon, lat)); c["sum"] = (cl[0] + lon, cl[1] + lat); c["n"] += 1
                    break
            else:
                clusters.append({"pts": [(lon, lat)], "sum": (lon, lat), "n": 1})
        for c in clusters:
            clon, clat = c["sum"][0] / c["n"], c["sum"][1] / c["n"]
            cx, cy = _to_m(clon, clat, clat)
            ext = max(math.hypot(*(a - b for a, b in zip(_to_m(lon, lat, clat), (cx, cy)))) for lon, lat in c["pts"])
            out.append((name, clon, clat, min(STATION_R_MAX, max(STATION_R_MIN, ext + STATION_MARGIN_M))))
    return out


WENDE_M = 1500   # so weit darf ein Zug aus dem Bahnhof hinausfahren und zurückkommen (Wendegleis), ohne dass es als zweite Durchfahrt gilt


def durchfahrt(cs, c, rad):
    """(Anfang, Ende) in Metern entlang der Linie, zwischen denen sie im Bahnhofskreis liegt. Wendet ein Zug im Bahnhof (Bern: IC 6,
    IC 8, IC 61 …), gehört das Wendegleis samt Rückfahrt dazu, sonst zeichnen wir es als eigenen Fahrweg."""
    iv, s0, best = [], 0.0, None
    for (x0, y0), (x1, y1) in zip(cs, cs[1:]):
        dx, dy = x1 - x0, y1 - y0
        L = math.hypot(dx, dy)
        if L == 0:
            continue
        t = -((x0 - c[0]) * dx + (y0 - c[1]) * dy) / L                 # Fusspunkt des Lots von C, in Metern ab x0
        h2 = rad ** 2 - ((x0 - c[0]) ** 2 + (y0 - c[1]) ** 2 - t * t)
        if h2 > 0:
            u, v = max(0.0, t - math.sqrt(h2)), min(L, t + math.sqrt(h2))
            if u < v:
                nah = math.hypot(x0 + dx * min(max(t, 0), L) / L - c[0], y0 + dy * min(max(t, 0), L) / L - c[1])
                if iv and s0 + u - iv[-1][1] <= WENDE_M:
                    iv[-1] = [iv[-1][0], s0 + v, min(iv[-1][2], nah)]
                else:
                    iv.append([s0 + u, s0 + v, nah])
        s0 += L
    best = min(iv, key=lambda i: i[2], default=None)
    return best and (best[0], best[1])


class _Stop:
    __slots__ = ("name", "lon", "lat", "osm_id")

    def __init__(self, s, lonlat=None):
        self.name, self.osm_id = s.name, s.osm_id
        self.lon, self.lat = lonlat if lonlat else (s.lon, s.lat)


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
    ap.add_argument("--bahnhof-logisch", action="store_true",
                    help="Bahnlinien innerhalb von Bahnhöfen gerade durch den Bahnhofsmittelpunkt führen")
    ap.add_argument("--halt-radius", type=float, default=10,
                    help="gleichnamige Haltestellen bis zu diesem Abstand (m) auf einen Knoten legen")
    ap.add_argument("--lines", help="Ausgabe lines.json")
    ap.add_argument("--nur-linien", help="JSON-Liste mit Linien-IDs: nur diese Linien (Teilregionen)")
    a = ap.parse_args()

    net = TransitRouteNetwork.load(a.network)
    restanzen(net)
    colours = cached_colours(a.pbf) if a.pbf else {}
    rules = load_rules(a.farben)
    hausfarben = load_betreiberfarben(a.farben)
    aliases = load_aliases(a.betreiber)
    luecken = luecken_lesen(a.network)
    modes = set(a.modes.split(","))
    nur = set(json.load(open(a.nur_linien, encoding="utf-8"))) if a.nur_linien else None
    clip = None
    if a.bbox:
        s, w, n, e = map(float, a.bbox.split(","))
        clip = box(w, s, e, n)

    zusatz = zusatzlinien()
    feats, lines = [], {}
    skipped = 0
    stations = []
    if a.bahnhof_logisch:
        gleise = [r for r in net.routes.values() if MODES.get(r.route_type) == "train" and "train" in modes and r.geometry is not None]
        print("Ungeordnete Relationen neu gelegt:", ", ".join(f"{r.ref or r.name} ({r.osm_id})" if hasattr(r, "osm_id") else str(r.ref or r.name) for r in entwirren(gleise, luecken)), file=sys.stderr)
        stations = rail_stations([r for r in net.routes.values()
                                  if MODES.get(r.route_type) in ("train", "metro") and MODES.get(r.route_type) in modes])
        print(f"{len(stations)} Bahnhöfe für den logischen Fahrweg", file=sys.stderr)
    def stuecke_von(r):
        """Linie an Datenlücken getrennt und auf den Ausschnitt zugeschnitten"""
        g = r.geometry
        teile = [t for q in ([g] if isinstance(g, LineString) else g.geoms) for t in an_luecken_trennen(q, luecken)]
        if len(teile) > 1:   # kurze Reste ohne Haltestelle zwischen zwei Lücken weglassen
            teile = [t for t in teile if len(stop_cuts(t, r.stops)) >= 2 or t.length > .02] or [max(teile, key=lambda t: t.length)]
        if not teile:
            return None
        g = teile[0] if len(teile) == 1 else MultiLineString(teile)
        if clip is not None:
            if not g.intersects(clip):
                return None
            g = MultiLineString([p for q in ([g] if isinstance(g, LineString) else g.geoms) for p in zuschneiden(q, s, w, n, e)])
        parts = [g] if isinstance(g, LineString) else list(getattr(g, "geoms", []))
        parts = [p for p in parts if isinstance(p, LineString) and len(p.coords) >= 2]
        return parts

    wege = {}
    if stations:       # Bahn: ein logischer Fahrweg je Strecke, siehe bahnwege.py
        roh = {(rid, i): (p, {(st.name or "").strip() for st in r.stops or []})
               for rid, r in net.routes.items() if MODES.get(r.route_type) in modes & {"train", "metro"} and r.geometry is not None
               for i, p in enumerate(stuecke_von(r) or [])}
        wege = logisch(roh, stations, durchfahrt)
    if paare := gegenzuege(net):
        print("Gegenzüge zusammengelegt:", ", ".join(paare), file=sys.stderr)
    cluster = line_clusters(net, modes, aliases)
    fahrwege = collections.defaultdict(list)      # Linien aus dem Fahrplan: Fahrwege in Fahrtrichtung
    for rid, r in net.routes.items():
        mode = MODES.get(r.route_type)
        if mode not in modes or r.geometry is None:
            continue
        who = canonical(r.operator or r.network or "ohne Betreiber", aliases)
        ref = (r.ref or r.name or str(rid)).strip()
        lid = slug(f"{mode}_{who}_{ref}") + cluster.get(rid, "")
        if nur is not None and lid not in nur:
            continue
        parts = stuecke_von(r)
        if parts is None:
            continue
        if not parts:
            skipped += 1
            continue

        mid = r.geometry.interpolate(0.5, normalized=True)
        osm = norm_colour(colours.get(rid))
        col, src = farbe_bestimmen(rules, hausfarben, r, mode, (mid.y, mid.x), who, osm, lid)

        L = lines.setdefault(lid, {"id": lid, "label": ref, "color": col, "farbquelle": src, "mode": mode,
                                   "route": r.route_type, "betreiber": who, "network": r.network,
                                   "osm_farbe": osm, "mitte": [round(mid.y, 4), round(mid.x, 4)],
                                   "betreiber_osm": [], "namen": [], "relationen": [], "enden": []})
        raw = (r.operator or r.network or "ohne Betreiber").split(";")[0].strip()
        if raw not in L["betreiber_osm"]:
            L["betreiber_osm"].append(raw)   # Originalname(n) aus OSM, für die Anzeige der Zusammenlegung
        L["osm_farbe"] = L["osm_farbe"] or osm
        if L["farbquelle"] in ("unbekannt", "Hausfarbe") and src not in ("unbekannt", "Hausfarbe"):
            L["color"], L["farbquelle"] = col, src
        if r.name and r.name not in L["namen"]:
            L["namen"].append(r.name)
        L["relationen"].append(rid)
        if (who, ref) in zusatz:
            L["link"] = zusatz[who, ref]["quelle"]
        if rid < -1_000_000 and isinstance(r.geometry, LineString):
            fahrwege[lid].append([(round(x, 6), round(y, 6)) for x, y in r.geometry.coords])
        L["verlauf"] = "Fahrplan" if all(x < -1_000_000 for x in L["relationen"]) else "OSM"   # siehe fahrplan_linien.py
        # erster und letzter Halt: bei Wendeschlaufen ist die Endstation im Graph nicht als Ende erkennbar
        for st in {id(h): h for h in (r.stops or [])[:1] + (r.stops or [])[-1:]}.values():
            endhalt = [round(st.lat, 4), round(st.lon, 4), (st.name or "").strip()]
            if endhalt[2] and endhalt not in L["enden"]:
                L["enden"].append(endhalt)

        # topo verlangt, dass jede Linie an Haltestellen endet (sonst «orphan
        # line» und gelöscht). Darum: Linie an ihren Haltestellen zerlegen,
        # Knoten mit station_id/station_label (wie gtfs2graph).
        for i, p in enumerate(parts):
            stops = r.stops
            if stations and mode in ("train", "metro"):
                p, moved = wege.get((rid, i), (p, {}))
                stops = [_Stop(st, moved.get((st.name or "").strip())) for st in (r.stops or [])]
            cuts = stop_cuts(p, stops)
            # Namenlose Halte nur am Linienende: unterwegs verdrängen sie den Namen des Bahnhofs auf demselben Knoten
            cuts = [c for k, c in enumerate(cuts) if c[2] or k in (0, len(cuts) - 1)]
            while len(cuts) > 2 and not cuts[0][2] and cuts[1][2] and cuts[1][0] - cuts[0][0] < NAMENLOS_NAH:
                cuts.pop(0)
            while len(cuts) > 2 and not cuts[-1][2] and cuts[-2][2] and cuts[-1][0] - cuts[-2][0] < NAMENLOS_NAH:
                cuts.pop()
            # Die Linie fährt über den Kartenrand hinaus (EC Domodossola – Milano): bis dorthin zeichnen, nicht nur bis zum letzten Halt
            am_rand = lambda q: clip is not None and min(abs(q[0] - w), abs(q[0] - e), abs(q[1] - s), abs(q[1] - n)) < 1e-4
            if len(cuts) >= 2:
                if am_rand(p.coords[0]) and cuts[0][0] > RAND_AB:
                    cuts.insert(0, (0.0, f"end_{rid}_{i}_a", ""))
                if am_rand(p.coords[-1]) and p.length - cuts[-1][0] > RAND_AB:
                    cuts.append((p.length, f"end_{rid}_{i}_b", ""))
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
                rund = lambda x, y: (round(x, 7), round(y, 7))
                a_id, b_id = f"n{rid}_{i}_{k}a", f"n{rid}_{i}_{k}b"
                ka, kb = rund(*seg.coords[0]), rund(*seg.coords[-1])
                feats.append(station(a_id, list(ka), s0, n0))
                knoten = {ka: a_id}
                if kb not in knoten:
                    feats.append(station(b_id, list(kb), s1, n1))
                    knoten[kb] = b_id
                for j, st in enumerate(einfach(seg)):
                    cs = [rund(x, y) for x, y in st.coords]
                    for c in (cs[0], cs[-1]):
                        if c not in knoten:   # Kreuzung der Linie mit sich selbst: Knoten ohne Haltestelle
                            knoten[c] = f"x{rid}_{i}_{k}_{len(knoten)}"
                            feats.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": list(c)},
                                          "properties": {"id": knoten[c]}})
                    feats.append({"type": "Feature", "geometry": {"type": "LineString", "coordinates": [list(c) for c in cs]},
                                  "properties": {"id": f"e{rid}_{i}_{k}_{j}", "from": knoten[cs[0]], "to": knoten[cs[-1]],
                                                 "lines": [{"id": lid, "label": ref, "color": L["color"]}]}})

    for lid, folgen in fahrwege.items():      # für die Pfeile, siehe schlaufen.py
        nur, daneben = einrichtung(folgen)
        if nur:
            lines[lid]["richtung"] = als_text(nur | daneben)

    # Farbe einer Linie überall gleich (erste bekannte gewinnt)
    for f in feats:
        for ln in f["properties"].get("lines", []):
            ln["color"] = lines[ln["id"]]["color"]

    namen_uebernehmen(feats)
    feats = merge_nodes(feats, a.halt_radius)
    if not modes & {"train", "metro"}:      # Bahn: verschmelzen.py zerlegt die Gleise ohnehin
        feats = doppelkanten_teilen(feats)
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
