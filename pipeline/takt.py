"""Angebot je Abschnitt und Linie: Fahrtmuster aus dem Fahrplan (gtfs_muster.py) auf den Liniengraphen legen.

Aufruf: python pipeline/takt.py data/work/muster.json.gz [--teile web/data/teile]

Ergebnis je Teil: takt.json = {"n": Anzahl Abschnitte, "profile": [[16 Zahlen], …], "kanten": [[Profil je Linie in
LOOM-Reihenfolge], …], "einweg": {Abschnitt: [Richtung je Linie]}}; -1 = Linie ohne passenden Fahrplan. Zahlen: Kurse je Richtung, wie in gtfs_muster.py
(Winter, dann Sommer: Mo–Fr 7–19, Mo–Fr ganz, Sa 7–19, Sa ganz, So 7–19, So ganz, Nacht Fr/Sa, Nacht Sa/So).
"""
import argparse
import collections
import gzip
import heapq
import json
import math
import pathlib
import re
import unicodedata

from seilbahnen import KURZ

FANG = {"train": 600, "metro": 250, "tram": 200, "bus": 250, "ferry": 500, "funi": 400, "seil": 600}
NULL = [0] * 16
FERN = {"IC", "ICE", "EC", "TGV", "RJ", "RJX", "EN", "NJ"}


def m(a, b):
    return math.hypot((a[0] - b[0]) * 76000, (a[1] - b[1]) * 111000)


def nummer(s):
    s = unicodedata.normalize("NFKD", str(s)).upper()
    return re.sub(r"[^A-Z0-9]", "", s).lstrip("0")


def worte(s):
    s = unicodedata.normalize("NFKD", s.lower().replace("ß", "ss"))
    return {w for w in re.findall(r"[a-z0-9]+", "".join(c for c in s if not unicodedata.combining(c))) if len(w) > 2}


def art(mode):
    return {"night": "bus", "coach": "bus"}.get(mode, mode)


class Linie:
    """Teilgraph einer Linie: Knoten, Abschnitte, kürzeste Wege zwischen Halten"""
    def __init__(self, L):
        self.L, self.g, self.pos, self.kanten = L, collections.defaultdict(list), {}, []
        self.cache, self.n = {}, {}      # n[kante] = {richtung: [16]}
        self.gitter = None

    def dazu(self, k, a, b, laenge, pa, pb):
        self.g[a].append((b, laenge, k, 0))
        self.g[b].append((a, laenge, k, 1))
        self.pos[a], self.pos[b] = pa, pb
        self.kanten.append(k)

    def halt(self, p, name, namen, r):
        """bester Knoten zu einem Halt des Fahrplans: nahe, bei ähnlichem Abstand mit passendem Namen"""
        if self.gitter is None:
            self.gitter = collections.defaultdict(list)
            for n, q in self.pos.items():
                self.gitter[int(q[0] * 100), int(q[1] * 125)].append(n)
        best, w = None, None
        i, j = int(p[0] * 100), int(p[1] * 125)
        for x in (i - 1, i, i + 1):
            for y in (j - 1, j, j + 1):
                for n in self.gitter.get((x, y), ()):
                    d = m(p, self.pos[n])
                    if d > r:
                        continue
                    if namen.get(n):
                        w = w or worte(name)
                        d -= 150 if worte(namen[n]) & w else 0
                    else:
                        d += 60
                    if best is None or d < best[0]:
                        best = (d, n)
        return best and best[1]

    def weg(self, a, b):
        if (a, b) in self.cache:
            return self.cache[a, b]
        ziel = b
        grenze = 3 * m(self.pos[a], self.pos[b]) + 2500
        dist, vor, q, i = {a: 0}, {}, [(0, 0, a)], 0
        while q:
            d, _, x = heapq.heappop(q)
            if x == b:
                break
            if d > dist[x]:
                continue
            for y, l, k, r in self.g[x]:
                if d + l < dist.get(y, grenze):
                    dist[y], vor[y] = d + l, (x, k, r)
                    i += 1
                    heapq.heappush(q, (d + l, i, y))
        out = None
        if b in vor or a == b:
            out = []
            while b != a:
                b, k, r = vor[b]
                out.append((k, r))
        self.cache[a, ziel] = out
        return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("muster")
    ap.add_argument("--teile", default="web/data/teile")
    a = ap.parse_args()
    M = json.load(gzip.open(a.muster, "rt", encoding="utf-8"))
    H = M["halte"]
    alias = {}
    for f in ("config/betreiber_auto.json", "config/betreiber.json"):
        if pathlib.Path(f).exists():
            alias.update({k.lower(): v for k, v in json.load(open(f, encoding="utf-8"))["namen"].items()})
    kanon = lambda n: alias.get((n or "").lower(), n or "")
    base = pathlib.Path(a.teile)
    alle, teile = [], {}
    for d in sorted(p for p in base.iterdir() if (p / "loom.json").exists()):
        F = json.load(open(d / "loom.json", encoding="utf-8"))["features"]
        LN = json.load(open(d / "lines.json", encoding="utf-8"))
        namen = {f["properties"]["id"]: f["properties"].get("station_label") for f in F if f["geometry"]["type"] == "Point"}
        ka, li = [], {}
        for f in F:
            p, g = f["properties"], f["geometry"]
            if g["type"] != "LineString" or not p.get("lines"):
                continue
            c = g["coordinates"]
            l = sum(m(x, y) for x, y in zip(c, c[1:]))
            k = len(ka)
            ka.append([x["id"] for x in p["lines"]])
            for i in set(ka[-1]):
                if i in LN:
                    li.setdefault(i, Linie(LN[i])).dazu(k, p["from"], p["to"], l, c[0], c[-1])
        teile[d.name] = (ka, li)
        alle += [(x, namen, i) for i, x in li.items()]
    nach, zweit = collections.defaultdict(list), collections.defaultdict(list)
    for x, namen, i in alle:
        x.wer, x.namen, x.id = kanon(x.L["betreiber"]), namen, i
        nach[art(x.L["mode"]), nummer(x.L["label"])].append(x)
        if x.L["mode"] in ("funi", "seil"):
            nach["seil", x.L["label"]].append(x)
        # zweite Wahl: Nummer im Namen («Bus 141: …» bei Label 31.141), bei der Bahn CC64 – 64 oder nur die Gattung im Fernverkehr (ICE 43 – ICE)
        n = nummer(x.L["label"])
        alt = {nummer(t) for l in x.L.get("namen") or [] for t in re.findall(r"^\w+ (\w{1,4}):", l)}
        if x.L["mode"] == "train":
            alt |= {nummer(t) for t in x.L["label"].split(";")}                          # «RE13;RE1;R1»
            if n.startswith("CC"):
                alt.add(n[2:])
            if re.sub(r"\d.*", "", n) in FERN:
                alt.add(re.sub(r"\d.*", "", n))
        for t in alt - {n, ""}:
            zweit[art(x.L["mode"]), t].append(x)
    treffer = ohne = 0
    fehl, nachts = collections.Counter(), collections.Counter()
    for nr, mo, wer, desc, _, folge, w in M["muster"]:
        n, g, wer = nummer(nr), nummer(KURZ.get(desc, desc)), kanon(wer)
        stufen = [nach.get((mo, n))]
        if mo in ("train", "funi", "seil"):
            stufen.append(nach.get((mo, g)))
        stufen.append(zweit.get((mo, n)))
        if mo == "train":
            stufen.append(nach.get((mo, "S" + n)) if re.fullmatch(r"N\d+", n) else None)      # Nacht-S-Bahn N1 – SN1
            stufen += [x.get((mo, re.sub(r"^R", "", n))) for x in (nach, zweit)]      # RL4 – L4 (Léman Express), R83 – CC83
            stufen.append(zweit.get((mo, g)) if g in FERN else None)
        best = None
        for kand in stufen:
            for x in kand or ():
                ks = [x.halt((H[h][2], H[h][1]), H[h][0], x.namen, FANG[mo]) for h in folge]
                t = len({k for k in ks if k})
                if t < 2 or t / len(folge) < (.3 if mo == "train" else .5):
                    continue
                q = t / len(folge) + (.25 if x.wer == wer else 0)
                if best is None or q > best[0]:
                    best = (q, t, x, ks)
            if best:
                break
        if not best:
            ohne += sum(w[1:8:2])
            fehl[mo, wer] += w[1]
            if mo == "train" and (w[6] or w[7]):
                nachts[wer, nr] += max(w[6], w[7])
            continue
        x, ks = best[2], [k for k in best[3] if k]
        gez = set()
        for p, q in zip(ks, ks[1:]):
            if p == q:
                continue
            for s in x.weg(p, q) or ():
                if s in gez:
                    continue
                gez.add(s)
                z = x.n.setdefault(s[0], {}).setdefault(s[1], [0] * 16)
                for i, v in enumerate(w):
                    z[i] += v
        treffer += sum(w[1:8:2])
    print(f"Takt: {treffer / (treffer + ohne):.1%} der Kurse einer Linie der Karte zugeordnet; ohne Linie am meisten: "
          + ", ".join(f"{b} ({a}) {n}" for (a, b), n in fehl.most_common(12)))
    print("Nachtzüge ohne Linie auf der Karte: " + ", ".join(f"{b} ({a}) {n}" for (a, b), n in nachts.most_common(40)))
    for t, (ka, li) in teile.items():
        einweg = {}
        prof, liste, kanten, nl = {}, [], [], sum(bool(x.n) for x in li.values())
        for k, ids in enumerate(ka):
            z = []
            for i in ids:
                x = li.get(i)
                if not x or not x.n:
                    z.append(-1)
                    continue
                r = x.n.get(k, {})
                v = tuple(max(r.get(0, NULL)[j], r.get(1, NULL)[j]) for j in range(16))
                if v not in prof:
                    prof[v] = len(liste)
                    liste.append(v)
                z.append(prof[v])
            kanten.append(z)
            # 1 = nur von «from» nach «to», 2 = nur umgekehrt, 0 = beide Richtungen (für die Pfeile bei Schlaufen)
            hin_her = [[sum(li[i].n.get(k, {}).get(r, NULL)) if i in li else 0 for r in (0, 1)] for i in ids]
            e = [1 if h > 10 * r else 2 if r > 10 * h else 0 for h, r in hin_her]
            if any(e):
                einweg[k] = e
        json.dump({"n": len(ka), "profile": liste, "kanten": kanten, "einweg": einweg}, open(base / t / "takt.json", "w"), separators=(",", ":"))
        leer = sum(1 for x in li.values() if x.n for k in x.kanten if k not in x.n)
        print(f"  {t}: {nl} von {len(li)} Linien mit Fahrplan, {leer} von {sum(len(x.kanten) for x in li.values() if x.n)} Abschnitten ohne Kurs, {len(liste)} Profile")


if __name__ == "__main__":
    main()
