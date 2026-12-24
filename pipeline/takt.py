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
ERBE_M, WENDE_M = 400, 1000      # Wendeschlaufen und reine Haltekanten dürfen länger sein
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


def kanten_erben(x, namen, ohne_halt):
    """Kurze Stücke ohne Kurs, die nur eine andere Haltekante oder Fahrbahn derselben Haltestelle sind, bekommen die Kurse des
    Nachbarabschnitts: Der Fahrplan nennt die Haltestelle, wir legen alle Kurse auf dieselbe Kante. Ein Stück zu einer Haltestelle,
    die die Linie sonst nicht bedient, bleibt leer (Relikt in OSM, siehe osm_relikte.py)."""
    enden, laenge = {}, {}
    for a, ns in x.g.items():
        for b, l, k, r in ns:
            if r == 0:
                enden[k], laenge[k] = (a, b), l
    leer = [k for k in enden if k not in x.n]
    if not leer:
        return 0
    bedient = {v for k in enden if k in x.n for v in enden[k]}
    name = lambda v: None if x.id in ohne_halt.get(v, ()) or not namen.get(v) else frozenset(worte(namen[v]))
    da = {frozenset(worte(namen[v])) for v in bedient if namen.get(v)} | {None}
    nach = collections.defaultdict(list)
    for k in leer:
        for v in enden[k]:
            nach[v].append(k)
    weg, n = set(), 0
    for k in leer:
        if k in weg:
            continue
        weg.add(k)
        offen, stueck = [k], []
        while offen:
            q = offen.pop()
            stueck.append(q)
            for v in enden[q]:
                for w in () if v in bedient else nach[v]:
                    if w not in weg:
                        weg.add(w)
                        offen.append(w)
        kn = {v for q in stueck for v in enden[q]}
        an = kn & bedient
        wende = len(stueck) >= len(kn) or len(an) == 1 and any(namen.get(v) for v in kn - an)
        if not an or sum(laenge[q] for q in stueck) > (WENDE_M if wende else ERBE_M) or any(name(v) not in da for v in kn):
            continue
        nachbar = [z for v in an for _, _, q, _ in x.g[v] if q in x.n and q not in stueck for z in [x.n[q]]]
        if nachbar:
            best = max(nachbar, key=lambda z: sum(map(sum, z.values())))
            v = [max(z) for z in zip(*best.values())]
            for q in stueck:
                erbe[id(x), q] = {0: v, 1: v}      # beide Richtungen: hier soll kein Pfeil stehen
                n += 1
    return n


erbe = {}


def richtung(c, stuecke):
    """1 = Abschnitt liegt auf einer Schlaufe, die in Zeichenrichtung gefahren wird, 2 = umgekehrt, 0 = nicht oder unklar"""
    ja = nein = n = 0
    for a, b in zip(c, c[1:]):
        l = m(a, b)
        if not l:
            continue
        dx, dy = (b[0] - a[0]) * 76000 / l, (b[1] - a[1]) * 111000 / l
        for j in range(t := max(1, round(l / 15))):
            f = (j + .5) / t
            p = (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)
            n += 1
            hin = her = False
            for x1, y1, x2, y2 in stuecke:
                ux, uy, vx, vy = (x2 - x1) * 76000, (y2 - y1) * 111000, (p[0] - x1) * 76000, (p[1] - y1) * 111000
                q = ux * ux + uy * uy
                if not q:
                    continue
                w = min(1, max(0, (ux * vx + uy * vy) / q))
                if math.hypot(vx - ux * w, vy - uy * w) < 20:
                    z = (ux * dx + uy * dy) / math.sqrt(q)
                    hin, her = hin or z > .7, her or z < -.7
            ja, nein = ja + (hin and not her), nein + (her and not hin)
    return 1 if ja > .7 * n and not nein else 2 if nein > .7 * n and not ja else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("muster")
    ap.add_argument("--teile", default="web/data/teile")
    ap.add_argument("--schlaufen", default="data/work/schlaufen.json", help="Fahrtrichtung aus OSM (schlaufen.py)")
    ap.add_argument("--zeigen", action="store_true", help="Widersprüche zwischen Fahrplan und OSM ausgeben")
    a = ap.parse_args()
    M = json.load(gzip.open(a.muster, "rt", encoding="utf-8"))
    H = M["halte"]
    alias = {}
    for f in ("config/betreiber_auto.json", "config/betreiber.json"):
        if pathlib.Path(f).exists():
            alias.update({k.lower(): v for k, v in json.load(open(f, encoding="utf-8"))["namen"].items()})
    kanon = lambda n: alias.get((n or "").lower(), n or "")
    SL = json.load(open(a.schlaufen)) if pathlib.Path(a.schlaufen).exists() else {}
    base = pathlib.Path(a.teile)
    alle, teile = [], {}
    for d in sorted(p for p in base.iterdir() if (p / "loom.json").exists()):
        F = json.load(open(d / "loom.json", encoding="utf-8"))["features"]
        LN = json.load(open(d / "lines.json", encoding="utf-8"))
        namen = {f["properties"]["id"]: f["properties"].get("station_label") for f in F if f["geometry"]["type"] == "Point"}
        ohne_halt = {f["properties"]["id"]: set(f["properties"].get("not_serving") or ()) for f in F if f["geometry"]["type"] == "Point"}
        ka, li, geo = [], {}, []
        for f in F:
            p, g = f["properties"], f["geometry"]
            if g["type"] != "LineString" or not p.get("lines"):
                continue
            c = g["coordinates"]
            l = sum(m(x, y) for x, y in zip(c, c[1:]))
            k = len(ka)
            ka.append([x["id"] for x in p["lines"]])
            geo.append(c)
            for i in set(ka[-1]):
                if i in LN:
                    li.setdefault(i, Linie(LN[i])).dazu(k, p["from"], p["to"], l, c[0], c[-1])
        teile[d.name] = (ka, li, geo)
        for x in li.values():
            x.ohne_halt = ohne_halt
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
        gez = {}
        for p, q in zip(ks, ks[1:]):
            if p != q:
                gez.update(dict.fromkeys(x.weg(p, q) or ()))
        for k, r in gez:
            z = x.n.setdefault(k, {}).setdefault(r, [0] * 16)
            # Stichfahrt (hinein und wieder heraus): derselbe Kurs zählt sonst in beiden Richtungen, also doppelt
            f = .5 if (k, 1 - r) in gez else 1
            for i, v in enumerate(w):
                z[i] += v * f
        treffer += sum(w[1:8:2])
    print(f"Takt: {treffer / (treffer + ohne):.1%} der Kurse einer Linie der Karte zugeordnet; ohne Linie am meisten: "
          + ", ".join(f"{b} ({a}) {n}" for (a, b), n in fehl.most_common(12)))
    print("Nachtzüge ohne Linie auf der Karte: " + ", ".join(f"{b} ({a}) {n}" for (a, b), n in nachts.most_common(40)))
    geerbt = sum(kanten_erben(x, x.namen, x.ohne_halt) for x, _, _ in alle if x.n)
    for x, _, _ in alle:
        for k in x.kanten:
            if (id(x), k) in erbe:
                x.n[k] = erbe[id(x), k]
    print(f"Andere Haltekante oder Fahrbahn: {geerbt} Stücke mit den Kursen des Nachbarabschnitts")
    for t, (ka, li, geo) in teile.items():
        einweg, aus_osm, anders = {}, 0, 0
        prof, liste, kanten, nl = {}, [], [], sum(bool(x.n) for x in li.values())
        for k, ids in enumerate(ka):
            z = []
            for i in ids:
                x = li.get(i)
                if not x or not x.n:
                    z.append(-1)
                    continue
                r = x.n.get(k, {})
                v = tuple(math.ceil(max(r.get(0, NULL)[j], r.get(1, NULL)[j])) for j in range(16))
                if v not in prof:
                    prof[v] = len(liste)
                    liste.append(v)
                z.append(prof[v])
            kanten.append(z)
            # 1 = nur von «from» nach «to», 2 = nur umgekehrt, 0 = beide Richtungen (für die Pfeile bei Schlaufen)
            hin_her = [[sum(li[i].n.get(k, {}).get(r, NULL)) if i in li else 0 for r in (0, 1)] for i in ids]
            e = [1 if h > 10 * r else 2 if r > 10 * h else 0 for h, r in hin_her]
            for j, i in enumerate(ids):
                q = i in li and i in SL and any(li[i].n.get(k, {}).values()) and richtung(geo[k], SL[i])
                if q and q != e[j]:
                    aus_osm, anders = aus_osm + 1, anders + (e[j] > 0)
                    if a.zeigen and e[j]:
                        print("   anders:", i, geo[k][0], hin_her[j], "OSM", q)
                    e[j] = q
            if any(e):
                einweg[k] = e
        json.dump({"n": len(ka), "profile": liste, "kanten": kanten, "einweg": einweg}, open(base / t / "takt.json", "w"), separators=(",", ":"))
        leer = sum(1 for x in li.values() if x.n for k in x.kanten if k not in x.n)
        print(f"  {t}: {nl} von {len(li)} Linien mit Fahrplan, {leer} von {sum(len(x.kanten) for x in li.values() if x.n)} Abschnitten ohne Kurs, {len(liste)} Profile; Richtung in Schlaufen aus OSM: {aus_osm} (anders als Fahrplan: {anders})")


if __name__ == "__main__":
    main()
