"""Nachtzüge und Nacht-S-Bahnen (SN1, N7 …), die es in OSM nicht als Linie gibt, aus dem Fahrplan auf das Bahnnetz legen.

Aufruf: python pipeline/nachtzuege.py data/work/muster.json.gz [--teile web/data/teile]

Der Weg ist der kürzeste über die vorhandenen Bahnabschnitte von Halt zu Halt. Die Linien kommen im Bündel zuäusserst
dazu; an der Reihenfolge von LOOM ändert sich nichts. Vor jedem Lauf fliegen die alten Einträge («nacht_…») heraus.
"""
import argparse
import collections
import gzip
import json
import pathlib
import re

from takt import FANG, Linie, m, nummer

FARBE = "33406b"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("muster")
    ap.add_argument("--teile", default="web/data/teile")
    a = ap.parse_args()
    base = pathlib.Path(a.teile)
    d = base / "bahn"
    G = json.load(open(d / "loom.json", encoding="utf-8"))
    LN = {k: v for k, v in json.load(open(d / "lines.json", encoding="utf-8")).items() if not k.startswith("nacht_")}
    namen, netz, kante, knoten = {}, Linie({}), {}, {}
    for f in G["features"]:
        p, g = f["properties"], f["geometry"]
        if g["type"] == "Point":
            namen[p["id"]], knoten[p["id"]] = p.get("station_label"), p
            if p.get("not_serving"):
                p["not_serving"] = [x for x in p["not_serving"] if not x.startswith("nacht_")]
        elif p.get("lines"):
            p["lines"] = [x for x in p["lines"] if not x["id"].startswith("nacht_")]
            c = g["coordinates"]
            kante[len(kante)] = f
            netz.dazu(len(kante) - 1, p["from"], p["to"], sum(m(x, y) for x, y in zip(c, c[1:])), c[0], c[-1])
    M = json.load(gzip.open(a.muster, "rt", encoding="utf-8"))
    H = M["halte"]
    alias = {}
    for f in ("config/betreiber_auto.json", "config/betreiber.json"):
        if pathlib.Path(f).exists():
            alias.update({k.lower(): v for k, v in json.load(open(f, encoding="utf-8"))["namen"].items()})
    da = {nummer(L["label"]) for L in LN.values()}
    gruppen = collections.defaultdict(list)
    for nr, art, wer, _, _, folge, w in M["muster"]:
        n = nummer(nr)
        if art == "train" and re.fullmatch(r"S?N\d*", n) and max(w[6], w[7], w[14], w[15]) and n not in da and "S" + n not in da:
            gruppen[nr, alias.get(wer.lower(), wer)].append((folge, w))
    suche, neu, weg_ohne = [], 0, 0
    for (nr, wer), ms in sorted(gruppen.items()):
        teile = []      # Muster mit gemeinsamen Halten gehören zusammen (SN1 Zürich und SN1 Luzern sind zwei Linien)
        for x in ms:
            hs = {H[h][0] for h in x[0]}
            treffer = [t for t in teile if len(t[0] & hs) >= 2]
            for t in treffer:
                hs |= t[0]
                teile.remove(t)
            teile.append((hs, [x] + [y for t in treffer for y in t[1]]))
        for i, (_, xs) in enumerate(teile):
            xs = [x for x in xs if max(x[1])]
            lid = f"nacht_{re.sub(r'[^A-Za-z0-9]+', '_', wer)}_{nr}" + (f"_{i + 1}" if i else "")
            ks, halt, enden = set(), set(), collections.Counter()
            for folge, w in xs:
                orte = [(netz.halt((H[h][2], H[h][1]), H[h][0], namen, FANG["train"]), h) for h in folge]
                orte = [o for o in orte if o[0]]
                halt.update(o[0] for o in orte)
                for (p, _), (q, _) in zip(orte, orte[1:]):
                    if p != q:
                        s = netz.weg(p, q)
                        weg_ohne += s is None
                        ks.update(k for k, _ in s or ())
                if len(orte) > 1:
                    enden[orte[0][1], orte[-1][1]] += sum(w[6:8]) + sum(w[14:16])
            if not ks:
                continue
            bb = [90, 180, -90, -180]
            for k in ks:
                p = kante[k]["properties"]
                p["lines"].append({"id": lid, "label": nr, "color": FARBE})
                for x, y in kante[k]["geometry"]["coordinates"]:
                    bb = [min(bb[0], y), min(bb[1], x), max(bb[2], y), max(bb[3], x)]
                for n in (p["from"], p["to"]):
                    if n not in halt and namen.get(n) and lid not in knoten[n].setdefault("not_serving", []):
                        knoten[n]["not_serving"].append(lid)
            titel = [f"{nr}: {H[x][0]} – {H[y][0]}" for (x, y), _ in enden.most_common(6)]
            LN[lid] = {"id": lid, "label": nr, "color": FARBE, "farbquelle": "Hausfarbe", "mode": "train", "route": "train", "betreiber": wer, "network": None,
                       "mitte": [round((bb[0] + bb[2]) / 2, 4), round((bb[1] + bb[3]) / 2, 4)], "betreiber_osm": [], "namen": titel, "relationen": [], "verlauf": "Fahrplan",
                       "enden": [[round(H[h][1], 4), round(H[h][2], 4), H[h][0]] for h in {h for e, _ in enden.most_common(4) for h in e}]}
            suche.append({"id": lid, "t": "bahn", "l": nr, "b": wer, "m": "train", "c": FARBE, "n": titel[0], "bb": [round(v, 4) for v in bb]})
            neu += 1
    json.dump(G, open(d / "loom.json", "w"), separators=(",", ":"))
    json.dump(LN, open(d / "lines.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    s = json.load(open(base / "suche.json", encoding="utf-8"))
    json.dump([x for x in s if not x["id"].startswith("nacht_")] + suche, open(base / "suche.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    ix = json.load(open(base / "index.json", encoding="utf-8"))
    for t in ix["teile"]:
        if t["id"] == "bahn":
            t["linien"] = len(LN)
    json.dump(ix, open(base / "index.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"Nachtzüge: {neu} Linien ergänzt ({', '.join(x['l'] for x in suche)}); {weg_ohne} Teilstücke ohne Weg")


if __name__ == "__main__":
    main()
