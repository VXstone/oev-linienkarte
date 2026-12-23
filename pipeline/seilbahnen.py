"""Standseilbahnen, Luftseilbahnen, Gondeln und Sessellifte als eigener Teil «seil» der Karte.

Aufruf: python pipeline/seilbahnen.py data/work/muster.json.gz [--achsen seil.geojson] [--teile web/data/teile]

Linien und Haltestellen kommen aus dem amtlichen Fahrplan (gtfs_muster.py), der genaue Verlauf aus OSM
(railway=funicular, aerialway=*), sonst eine Gerade. LOOM braucht es nicht: Seilbahnen teilen keine Strecke.
"""
import argparse
import collections
import gzip
import heapq
import json
import math
import pathlib


ACHSEN = pathlib.Path("config/seilachsen.json")
KACHEL = 0.05
FARBE = {"funi": "9c3d2e", "seil": "4a6fa5"}
ART = {"FUN": "Standseilbahn", "PB": "Luftseilbahn", "GB": "Gondelbahn", "SL": "Sessellift", "ASC": "Lift"}
KURZ = {"FUN": "Funi", "PB": "Seilbahn", "GB": "Gondel", "SL": "Sessel", "ASC": "Lift"}   # Beschriftung ohne Liniennummer


def m(a, b):
    return math.hypot((a[0] - b[0]) * 111320 * math.cos(math.radians(a[1])), (a[1] - b[1]) * 110540)


def achsen_lesen(pfad):
    if pfad:
        gj = json.load(open(pfad, encoding="utf-8"))["features"]
        out = [["funi" if f["properties"].get("railway") == "funicular" else "seil",
                [[round(x, 5), round(y, 5)] for x, y in (c[:2] for c in f["geometry"]["coordinates"])]] for f in gj]
        out.sort()
        ACHSEN.write_text("[\n" + ",\n".join(json.dumps(x, separators=(",", ":")) for x in out) + "\n]\n")
    return json.load(open(ACHSEN))


class Netz:
    def __init__(self, wege):
        self.g = collections.defaultdict(dict)
        self.gitter = collections.defaultdict(set)
        for w in wege:
            for a, b in zip(w, w[1:]):
                a, b = tuple(a), tuple(b)
                self.g[a][b] = self.g[b][a] = m(a, b)
        for p in self.g:
            self.gitter[int(p[0] / .005), int(p[1] / .005)].add(p)

    def nahe(self, p, r):
        i, j = int(p[0] / .005), int(p[1] / .005)
        return [(m(p, q), q) for a in (-1, 0, 1) for b in (-1, 0, 1) for q in self.gitter.get((i + a, j + b), ()) if m(p, q) < r]

    def weg(self, a, b, r=250):
        """Kürzester Weg über OSM-Achsen von Halt a nach b (Enden dürfen r Meter daneben liegen), sonst None"""
        ziel = {q: d for d, q in self.nahe(b, r)}
        if not ziel:
            return None
        grenze = 1.6 * m(a, b) + 400
        dist, vor, q, best = {}, {}, [], None
        for d, p in self.nahe(a, r):
            dist[p] = 3 * d
            heapq.heappush(q, (3 * d, p))
        while q:
            d, p = heapq.heappop(q)
            if d > dist[p] or d > grenze + 3 * r or best and d >= best[0]:
                continue
            if p in ziel and (best is None or d + 3 * ziel[p] < best[0]):
                best = (d + 3 * ziel[p], p)
            for n, l in self.g[p].items():
                if d + l < dist.get(n, 1e18):
                    dist[n], vor[n] = d + l, p
                    heapq.heappush(q, (d + l, n))
        if not best:
            return None
        w = [best[1]]
        while w[-1] in vor:
            w.append(vor[w[-1]])
        w.reverse()
        laenge = sum(m(x, y) for x, y in zip(w, w[1:]))
        return w if .5 * m(a, b) < laenge < grenze and len(w) > 1 else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("muster")
    ap.add_argument("--achsen")
    ap.add_argument("--teile", default="web/data/teile")
    a = ap.parse_args()
    netz = {t: Netz([w for k, w in achsen_lesen(a.achsen) if k == t]) for t in ("funi", "seil")}
    M = json.load(gzip.open(a.muster, "rt", encoding="utf-8"))
    H = M["halte"]
    alias = {k.lower(): v for k, v in json.load(open("config/betreiber.json", encoding="utf-8"))["namen"].items()}
    gruppe = collections.defaultdict(list)
    for nr, art, wer, desc, _, folge, w in M["muster"]:
        if art in FARBE:
            schluessel = nr if nr.isdigit() else "-".join(sorted((H[folge[0]][0], H[folge[-1]][0])))
            gruppe[art, wer, schluessel, desc].append((folge, w, nr))
    feats, lines, suche, kacheln, echt = [], {}, [], set(), 0
    for n, ((art, wer, schl, desc), ms) in enumerate(sorted(gruppe.items())):
        nr = ms[0][2] if ms[0][2].isdigit() else ""
        folge = max(ms, key=lambda x: (len(x[0]), sum(x[1])))[0]
        lid = f"{art}_{nr or n}" + ("" if f"{art}_{nr or n}" not in lines else f"_{n}")
        name = f"{H[folge[0]][0]} – {H[folge[-1]][0]}"
        paare = {}
        for f, _, _ in sorted(ms, key=lambda x: -len(x[0])):      # längste Haltefolge zuerst; Direktfahrten ergeben keine eigene Strecke
            for x, y in zip(f, f[1:]):
                i, j = (folge.index(x) if x in folge else -1), (folge.index(y) if y in folge else -1)
                if i >= 0 and j >= 0 and abs(i - j) > 1:
                    continue
                paare.setdefault(frozenset((x, y)), (x, y))
        punkt, k = {}, 0
        bb = [90, 180, -90, -180]
        for x, y in paare.values():
            p, q = (H[x][2], H[x][1]), (H[y][2], H[y][1])
            if m(p, q) < 15:
                continue
            w = netz[art].weg(p, q)
            echt += w is not None
            cs = [list(c) for c in (w or [p, q])]
            for h, c, i in ((x, cs[0], 0), (y, cs[-1], -1)):
                if h in punkt:
                    cs[i] = punkt[h][1]
                else:
                    punkt[h] = (f"{lid}_{h}", list(c))
            for cx, cy in cs:
                kacheln.add((int(cy // KACHEL), int(cx // KACHEL)))
                bb = [min(bb[0], cy), min(bb[1], cx), max(bb[2], cy), max(bb[3], cx)]
            feats.append({"type": "Feature", "geometry": {"type": "LineString", "coordinates": [[round(cx, 6), round(cy, 6)] for cx, cy in cs]},
                          "properties": {"id": f"{lid}_e{k}", "from": punkt[x][0], "to": punkt[y][0], "lines": [{"id": lid, "label": nr or KURZ.get(desc, desc), "color": FARBE[art]}]}})
            k += 1
        if not k:
            continue
        for h, (i, c) in punkt.items():
            feats.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [round(c[0], 6), round(c[1], 6)]},
                          "properties": {"id": i, "station_label": H[h][0]}})
        wer = alias.get(wer.lower(), wer)
        lines[lid] = {"id": lid, "label": nr or KURZ.get(desc, desc), "color": FARBE[art], "farbquelle": "Hausfarbe", "mode": art, "route": ART.get(desc, "Seilbahn"),
                      "betreiber": wer, "network": None, "mitte": [round(sum(bb[::2]) / 2, 4), round(sum(bb[1::2]) / 2, 4)], "betreiber_osm": [],
                      "namen": [name], "relationen": [], "verlauf": "Fahrplan, Trasse OSM", "enden": [[round(H[h][1], 4), round(H[h][2], 4), H[h][0]] for h in (folge[0], folge[-1])]}
        suche.append({"id": lid, "t": "seil", "l": nr or KURZ.get(desc, desc), "b": wer, "m": art, "c": FARBE[art], "n": name, "bb": [round(v, 4) for v in bb]})
    base = pathlib.Path(a.teile)
    d = base / "seil"
    d.mkdir(parents=True, exist_ok=True)
    json.dump({"type": "FeatureCollection", "features": feats}, open(d / "loom.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    json.dump(lines, open(d / "lines.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    ix = json.load(open(base / "index.json", encoding="utf-8"))
    ix["teile"] = [t for t in ix["teile"] if t["id"] != "seil"] + [
        {"id": "seil", "name": "Seilbahnen", "art": "seil", "linien": len(lines), "abschnitte": sum(f["geometry"]["type"] == "LineString" for f in feats),
         "stand": ix["stand"], "kacheln": sorted(map(list, kacheln))}]
    json.dump(ix, open(base / "index.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    s = json.load(open(base / "suche.json", encoding="utf-8"))
    json.dump([x for x in s if x["t"] != "seil"] + suche, open(base / "suche.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    z = collections.Counter(L["mode"] for L in lines.values())
    print(f"Seilbahnen: {z['funi']} Standseilbahnen, {z['seil']} Luftseilbahnen/Gondeln/Sessellifte; {echt} von {ix['teile'][-1]['abschnitte']} Abschnitten mit Verlauf aus OSM")


if __name__ == "__main__":
    main()
