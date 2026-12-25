"""Vor topo: Abschnitte, die Punkt für Punkt auf derselben Strasse liegen, zu einem Abschnitt mit mehreren Linien zusammenfassen.

Aufruf: python pipeline/verschmelzen.py graph.json   (überschreibt die Datei)

topo vergleicht jede Linie mit jeder andern in der Nähe. Bei langen Linien auf denselben Autobahnen (Flix) braucht das zu viel Speicher.
Haltestellen bleiben Knoten; was nur nahe beieinander liegt (Gegenfahrbahn), legt weiterhin topo zusammen.
"""
import collections
import json
import sys

from shapely.geometry import LineString


def einfacher(w):
    """Punkte weglassen, die weniger als rund 5 m neben der Geraden liegen"""
    return [list(p) for p in (LineString(w).simplify(.00005).coords if len(w) > 2 else w)]


def verschmelzen(fc):
    punkte = [f for f in fc["features"] if f["geometry"]["type"] == "Point"]
    kanten = [f for f in fc["features"] if f["geometry"]["type"] == "LineString"]
    ort = lambda c: (round(c[0], 7), round(c[1], 7))
    halt = {}                                        # Ort -> Knoten; Haltestelle vor namenlosem Knoten
    for f in punkte:
        o = ort(f["geometry"]["coordinates"])
        if o not in halt or f["properties"].get("station_id") and not halt[o]["properties"].get("station_id"):
            halt[o] = f
    linie, an = {}, collections.defaultdict(dict)      # an[p][q] = Linien auf dem Stück p–q
    for e in kanten:
        cs = [ort(c) for c in e["geometry"]["coordinates"]]
        for l in e["properties"]["lines"]:
            linie[l["id"]] = l
        ids = {l["id"] for l in e["properties"]["lines"]}
        for p, q in zip(cs, cs[1:]):
            if p != q:
                an[p].setdefault(q, set()).update(ids)
                an[q].setdefault(p, set()).update(ids)
    knoten = {p for p, n in an.items() if p in halt or len(n) != 2 or len({frozenset(x) for x in n.values()}) > 1}
    fertig, aus, ringe = set(), [], []
    stueck = lambda p, q: (p, q) if p < q else (q, p)

    def lauf(p, q):
        weg = [p, q]
        fertig.add(stueck(p, q))
        while weg[-1] not in knoten and weg[-1] != weg[0]:
            r = next(x for x in an[weg[-1]] if x != weg[-2])
            fertig.add(stueck(weg[-1], r))
            weg.append(r)
        return weg

    for p in list(knoten):
        for q in an[p]:
            if stueck(p, q) not in fertig:
                aus.append(lauf(p, q))
    for p in an:                                     # geschlossene Ringe ohne Knoten
        for q in an[p]:
            if stueck(p, q) not in fertig:
                ringe.append(lauf(p, q))
    teile = []
    for w in aus + ringe:
        if w[0] == w[-1]:                            # Schlaufe dritteln, topo verwirft Abschnitte mit gleichem Anfang und Ende
            k = max(1, len(w) // 3)
            teile += [t for t in (w[:k + 1], w[k:2 * k + 1], w[2 * k:]) if len(t) > 1]
        else:
            teile.append(w)
    feats, name = [], {}

    def id_(p):
        if p not in name:
            f = halt.get(p) or {"type": "Feature", "geometry": {"type": "Point", "coordinates": list(p)}, "properties": {"id": f"v{len(name)}"}}
            name[p] = f["properties"]["id"]
            feats.append(f)
        return name[p]

    for i, w in enumerate(teile):
        ids = sorted(an[w[0]][w[1]])
        feats.append({"type": "Feature", "geometry": {"type": "LineString", "coordinates": einfacher(w)},
                      "properties": {"id": f"m{i}", "from": id_(w[0]), "to": id_(w[-1]), "lines": [linie[x] for x in ids]}})
    return {**fc, "features": feats}, len(kanten), len(teile)


if __name__ == "__main__":
    fc, vor, nach = verschmelzen(json.load(open(sys.argv[1])))
    json.dump(fc, open(sys.argv[1], "w"), separators=(",", ":"))
    print(f"verschmelzen: {vor} -> {nach} Abschnitte", file=sys.stderr)
