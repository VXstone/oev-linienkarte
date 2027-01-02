"""Angebot je Abschnitt und Linie: Fahrtmuster aus dem Fahrplan (gtfs_muster.py) auf den Liniengraphen legen.

Aufruf: python pipeline/takt.py data/work/muster.json.gz [--teile web/data/teile]

Ergebnis je Teil: takt.json = {"n": Anzahl Abschnitte, "profile": [[16 Zahlen], …], "kanten": [[Profil je Linie in
LOOM-Reihenfolge], …], "einweg": {Abschnitt: [Richtung je Linie]},
"einseitig": {Knoten: {Linie: [Fahrtrichtung in Grad, Ziel]}},
"ruf": {Abschnitt: [Linien]} = hier fahren (auch) Kurse auf Bestellung, sie zählen nicht als Kurse,
"gesperrt": {Abschnitt: {Linie: "w"|"s"}} = in dieser Saison Bahnersatz, die Kurse sind die der andern Saison}; -1 = Linie ohne passenden Fahrplan. Zahlen: Kurse je Richtung, wie in gtfs_muster.py
(Winter, dann Sommer: Mo–Fr 7–19, Mo–Fr ganz, Sa 7–19, Sa ganz, So 7–19, So ganz, Nacht Fr/Sa, Nacht Sa/So).

Dazu in lines.json je Linie: "nacht" = Nachtlinie nach Fahrplan (nachtlinie), "ruf" = fährt nur auf Bestellung,
"ersatz" = versteckter Bahnersatz (bahnersatz.py): {"k": [Abschnitte, auf denen die Linie nur als Ersatz fährt], "von", "bis", "zug", "fahrten"}.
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

from bahnersatz import zusammen
from einrichtung import Gitter
from seilbahnen import KURZ

FANG = {"train": 600, "metro": 250, "tram": 200, "bus": 250, "ferry": 500, "funi": 400, "seil": 600}
NULL = [0] * 16
GEGEN = 4                         # so viel länger zählt ein Abschnitt entgegen der Fahrtrichtung der Schlaufe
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


FERN_WEITER = {"EC", "ECE", "IC", "ICE", "RJ", "RJX", "NJ", "EN", "TGV"}


def nachtlinie(w, bn, alle):
    """Bus oder Tram ohne Kurs zwischen 7 und 19 Uhr, aber mit Kursen in den Wochenendnächten: Nachtlinie, wenn der Fahrplan sie als Nachtbus
    führt (Gattung BN, BuS 610) oder wenn sie Mo–Fr und So gar nicht fährt (RhB 33). Abend- und Frühlinien mit einem Kurs nach 1 Uhr
    (Bernmobil 30, Aérobus Genf) bleiben beim Tag."""
    return not any(w[i] for i in (0, 2, 4, 8, 10, 12)) and any(w[i] for i in (6, 7, 14, 15)) and (bn > .5 * alle or not any(w[i] for i in (1, 5, 9, 13)))


class Linie:
    """Teilgraph einer Linie: Knoten, Abschnitte, kürzeste Wege zwischen Halten"""
    def __init__(self, L):
        self.L, self.g, self.pos, self.kanten = L, collections.defaultdict(list), {}, []
        self.cache, self.n = {}, {}      # n[kante] = {richtung: [16]}
        self.gitter = None
        self.w, self.bn, self.ruf = [0] * 16, 0, set()      # Kurse der ganzen Linie, davon Nachtbus (BN); Abschnitte mit Kursen auf Bestellung
        self.ers, self.fest, self.ers_kurse = set(), set(), []      # Abschnitte mit Bahnersatz, mit gewöhnlichen Kursen; je Ersatzkurs (Abschnitte, Angaben)
        self.gegen = set()               # (Abschnitt, Richtung) entgegen der Fahrtrichtung einer Schlaufe
        self.fahrten, self.enden = [], {}      # je Fahrtmuster (Halte, Knoten je Halt, Kurse); Endknoten je Abschnitt

    def dazu(self, k, a, b, laenge, pa, pb):
        self.g[a].append((b, laenge, k, 0))
        self.g[b].append((a, laenge, k, 1))
        self.pos[a], self.pos[b] = pa, pb
        self.kanten.append(k)
        self.enden[k] = (a, b)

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

    def rand(self, ks, orte, inland):
        """Der nächste Halt liegt im Ausland ausserhalb der Karte (Genf – Bellegarde): Der Zug fährt bis zum abgeschnittenen Linienende am Kartenrand"""
        offen = [n for n, e in self.g.items() if len({x[0] for x in e}) == 1 and not self.namen.get(n)]
        da = [i for i, k in enumerate(ks) if k]
        if not offen or not da:
            return ks
        ks = list(ks)
        for i, j in ((da[0], da[0] - 1), (da[-1], da[-1] + 1)):
            if 0 <= j < len(ks) and not inland[j]:
                n = min(offen, key=lambda n: m(self.pos[n], orte[j]))
                if n not in ks and m(self.pos[n], orte[j]) < m(self.pos[ks[i]], orte[j]):
                    ks[j] = n
        return ks

    def weiter(self, ks, inland):
        """Der Schweizer Fahrplan führt Fernzüge nur bis zum Grenzbahnhof (EC bis Domodossola). Geht die Linie dort bis zum Kartenrand
        weiter, fahren sie auch dort. -> [(vorletzter Knoten des Kurses, Knoten am Kartenrand, vorne?)]"""
        offen = [n for n, e in self.g.items() if len({x[0] for x in e}) == 1 and not self.namen.get(n) and n not in ks]
        aus = []
        for i, j, vorne in ((0, 1, True), (-1, -2, False)):
            if offen and len(ks) > 1 and not inland[i] and ks[i] and ks[j] and ks[i] != ks[j]:
                vor = {k for k, _ in self.weg(ks[j], ks[i]) or ()}
                for n in sorted(offen, key=lambda n: m(self.pos[n], self.pos[ks[i]])):
                    nach = self.weg(ks[i], n)
                    if nach and not vor & {k for k, _ in nach}:
                        aus.append((n, vorne))
                        break
        return aus

    def weg(self, a, b):
        if (a, b) in self.cache:
            return self.cache[a, b]
        ziel = b
        grenze = (3 * m(self.pos[a], self.pos[b]) + 2500) * (GEGEN if self.gegen else 1)
        dist, vor, q, i = {a: 0}, {}, [(0, 0, a)], 0
        while q:
            d, _, x = heapq.heappop(q)
            if x == b:
                break
            if d > dist[x]:
                continue
            for y, l, k, r in self.g[x]:
                if (k, r) in self.gegen:
                    l *= GEGEN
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


def einseitig(x, H, geo, fest):
    """Haltestellen, die nur in einer Fahrtrichtung bedient werden: In der Gegenrichtung fahren Kurse derselben Linie auf derselben
    Strasse vorbei, ohne zu halten (Kinziggraben). Kein Fall sind Stichfahrten (der Kurs hält beim andern Mal), Haltestellen mit
    einer zweiten Haltekante und Strassen, auf denen die Linie ohnehin nur in einer Richtung fährt.
    Ergebnis: {Knoten: [Fahrtrichtung in Grad gegen Osten, Ziel]}"""
    halt, vorbei, ziel, wer = (collections.defaultdict(collections.Counter) for _ in range(4))
    for folge, ks, n in x.fahrten:
        paare = [(h, k) for h, k in zip(folge, ks) if k]
        kette, da = [], set()                               # Abschnitte in Fahrfolge; Stellen, an denen gehalten wird
        for i, (h, k) in enumerate(paare):
            if i and paare[i - 1][1] != k:
                kette += (x.weg(paare[i - 1][1], k) or [])[::-1]
            da.add(len(kette))
            wer[k][h] += n
        for i in range(1, len(kette)):
            (k1, r1), (k2, r2) = kette[i - 1], kette[i]
            v = x.enden[k1][1 - r1]
            if k1 == k2 or v != x.enden[k2][r2]:
                continue
            if i in da:
                halt[v][k1, k2] += n
                ziel[v, k1, k2][H[folge[-1]][0]] += n
            else:
                vorbei[v][k1, k2] += n
                ziel[v, k1, k2, "namen"].update({h: 1 for h in folge})
        for i, k in ((0, 0), (len(kette), -1)):             # Endhalt: zählt als bedient in Fahrtrichtung
            if kette:
                k1, r1 = kette[k]
                v = x.enden[k1][r1 if k == 0 else 1 - r1]
                halt[v][(None, k1) if k == 0 else (k1, None)] += n
    out = {}
    for v, c in halt.items():
        if not x.namen.get(v) or x.id in x.ohne_halt.get(v, ()):
            continue
        for (a, b), n in c.items():
            if a is None or b is None:
                continue
            gegen = vorbei[v][b, a]
            if gegen < 5 or gegen < .2 * n or vorbei[v][a, b] > .5 * n:
                continue
            if sum(z for (p, q), z in c.items() if p == b or q == a) > .03 * gegen:
                continue
            if fest.get(a) or fest.get(b):
                continue
            # hält die Gegenrichtung gleich daneben oder unter gleichem Namen, ist es eine zweite Haltekante
            namen = {H[h][0] for h in wer[v]}
            if any(H[h][0] in namen or m((H[h][2], H[h][1]), x.pos[v]) < 120 for h in ziel[v, b, a, "namen"]):
                continue
            g1, g2 = geo[a], geo[b]
            p1 = g1[-2] if x.enden[a][1] == v else g1[1]
            p2 = g2[1] if x.enden[b][0] == v else g2[-2]
            grad = round(math.degrees(math.atan2((p2[1] - p1[1]) * 111, (p2[0] - p1[0]) * 76)))
            if v not in out or n > out[v][2]:
                out[v] = [grad, ziel[v, a, b].most_common(1)[0][0], n]
    return {v: z[:2] for v, z in out.items()}


def regelfahrplan(bahnen, quellen):
    """Lange Sperren: Fährt auf einem Bahnabschnitt eine ganze Saison lang kein Zug, dafür laut Fahrplan ein Bahnersatz, gelten die Kurse
    der andern Saison (Regelfahrplan). Echte Saisonbahnen haben keinen Bahnersatz und bleiben leer.
    bahnen: [(Linie, Teil)] -> {(Teil, Abschnitt): {Linie: "w" oder "s"}}"""
    ersatz = collections.defaultdict(list)
    for q, M in quellen.items():
        for nr, mo, wer, desc, zug, folge, w in M["muster"]:
            if mo == "bus" and (desc == "EV" or "ersatzverkehr" in wer.lower()):
                ersatz[q].append((M["halte"], folge, w))
    tag = lambda x, k, o: max((max(z[o:o + 6]) for z in x.n.get(k, {}).values()), default=0)
    faehrt = collections.Counter()
    for x, t in bahnen:
        for k in x.n:
            for o in (0, 8):
                faehrt[t, k, o] += tag(x, k, o)
    out = collections.defaultdict(dict)
    for x, t in bahnen:
        for o, saison in ((0, "w"), (8, "s")):
            leer = {k for k in x.n if not faehrt[t, k, o] and tag(x, k, 8 - o) >= 3}
            for H, folge, w in ersatz[x.quelle] if leer else ():
                if max(w[o:o + 6]) < 1:
                    continue
                ks = [n for n in (x.halt((H[h][2], H[h][1]), H[h][0], x.namen, 500) for h in folge) if n]
                for a, b in zip(ks, ks[1:]):
                    for k, _ in (x.weg(a, b) or ()) if a != b else ():
                        if k in leer:
                            out[t, k][x.id] = saison
    for x, t in bahnen:
        for k in x.n:
            s = out.get((t, k), {}).get(x.id)
            if s:
                o = 0 if s == "w" else 8
                # neue Listen: kanten_erben teilt sie zwischen Abschnitten
                x.n[k] = {r: [*z[8:], *z[8:]] if o == 0 else [*z[:8], *z[:8]] for r, z in x.n[k].items()}
    return out


def richtung(c, G):
    """1 = Abschnitt liegt auf einem Stück, das nur in Zeichenrichtung gefahren wird, 2 = umgekehrt, 0 = nicht oder unklar (G: Gitter der Stücke)"""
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
            for (x1, y1), (x2, y2) in G.nahe(p, 20):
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


def nur_ersatz(x):
    """Abschnitte, auf denen eine Linie nur als Bahnersatz fährt; Haltekanten ohne eigenen Kurs (kanten_erben) halten es wie ihre Nachbarn"""
    nur = x.ers - x.fest
    offen = [k for k in x.kanten if k not in x.ers and k not in x.fest]
    while nur:
        am = lambda m: {v for k in m for v in x.enden[k]}
        a, b = am(nur), am(x.fest)
        neu = [k for k in offen if set(x.enden[k]) & a and not set(x.enden[k]) & b]
        if not neu:
            break
        nur |= set(neu)
        offen = [k for k in offen if k not in nur]
    return sorted(nur)


def merken(pfad, li):
    """Nachtlinien, Rufbusse und Bahnersatz in lines.json vermerken"""
    L = json.load(open(pfad, encoding="utf-8"))
    vorher = json.dumps(L)
    for i, l in L.items():
        x = li.get(i)
        for feld, ja in (("nacht", x and l["mode"] in ("bus", "tram") and nachtlinie(x.w, x.bn, sum(x.w))), ("ruf", x and x.ruf and not any(x.w))):
            l.pop(feld, None)
            if ja:
                l[feld] = True
        l.pop("ersatz", None)
        k = nur_ersatz(x) if x else []
        if k:
            l["ersatz"] = {**zusammen([z for ks, z in x.ers_kurse if ks & set(k)]), "k": k}
    for feld in ("nacht", "ruf", "ersatz"):
        da = [f"{l['betreiber']} {l['label']}" for l in L.values() if l.get(feld)]
        if da:
            print(f"  {pfad.parent.name}, {feld}: {', '.join(da)}")
    if json.dumps(L) != vorher:
        json.dump(L, open(pfad, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("muster")
    ap.add_argument("--teile", default="web/data/teile")
    ap.add_argument("--schlaufen", default="data/work/schlaufen.json", help="Fahrtrichtung aus OSM (schlaufen.py)")
    ap.add_argument("--zeigen", action="store_true", help="Widersprüche zwischen Fahrplan und OSM ausgeben")
    a = ap.parse_args()
    # Teile im Ausland (guertel.py) bringen ihren eigenen Fahrplan mit; er gilt nur dort, der schweizerische nur in den andern
    quellen = {None: json.load(gzip.open(a.muster, "rt", encoding="utf-8"))}
    for f in sorted(pathlib.Path(a.teile).glob("*/muster.json.gz")):
        quellen[f.parent.name] = json.load(gzip.open(f, "rt", encoding="utf-8"))
    alias = {}
    for f in ("config/betreiber_auto.json", "config/betreiber.json"):
        if pathlib.Path(f).exists():
            alias.update({k.lower(): v for k, v in json.load(open(f, encoding="utf-8"))["namen"].items()})
    kanon = lambda n: alias.get((n or "").lower(), n or "")
    SL = json.load(open(a.schlaufen)) if pathlib.Path(a.schlaufen).exists() else {}
    base = pathlib.Path(a.teile)
    alle, teile, osm_ri = [], {}, {}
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
            x.ohne_halt, x.quelle = ohne_halt, d.name if d.name in quellen else None
        alle += [(x, namen, i) for i, x in li.items()]
        # Fahrtrichtung in Schlaufen und auf getrennten Hin- und Rückwegen aus OSM: Der Fahrplan nennt nur die Halte, der kürzeste Weg führt sonst auf der falschen Seite durch
        # die Schlaufe (STI 3 Heimberg Bahnhof – Dornhalde)
        for i in sorted(li.keys() & SL.keys()):
            G = Gitter([((x1, y1), (x2, y2)) for x1, y1, x2, y2 in SL[i]])
            for k in li[i].kanten:
                q = richtung(geo[k], G)
                if q:
                    osm_ri[d.name, k, i] = q
                    li[i].gegen.add((k, 2 - q))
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
    # Fernzüge ohne Liniennummer («ICE»): Die Zugnummer sagt, zu welcher Linie sie gehören
    zug_re = {nummer(l): re.compile(r) for l, r in json.load(open("config/zugnummern.json", encoding="utf-8"))["linien"].items()}
    treffer = ohne = 0
    fehl, nachts = collections.Counter(), collections.Counter()
    for quelle, H, ers, (nr, mo, wer, desc, zug, folge, w) in ((q, M["halte"], M.get("ersatz", {}).get(str(j)), z) for q, M in quellen.items() for j, z in enumerate(M["muster"])):
        n, g, wer = nummer(nr), nummer(KURZ.get(desc, desc)), kanon(wer)
        stufen = [nach.get((mo, n))]
        if mo in ("train", "funi", "seil"):
            stufen.append(nach.get((mo, g)))
        stufen.append(zweit.get((mo, n)))
        if mo == "train":
            stufen.append(nach.get((mo, "S" + n)) if re.fullmatch(r"N\d+", n) else None)      # Nacht-S-Bahn N1 – SN1
            stufen += [x.get((mo, re.sub(r"^R", "", n))) for x in (nach, zweit)]      # RL4 – L4 (Léman Express), R83 – CC83
            stufen.append(zweit.get((mo, g)) if g in FERN else None)
        fest = [x for l, r in zug_re.items() if mo == "train" and zug.isdigit() and r.fullmatch(f"{nr} {zug}") for x in nach.get((mo, l), ())]
        if fest:
            stufen = [fest]
        best = None
        for kand in stufen:
            for x in kand or ():
                if x.quelle != quelle:
                    continue
                ks = [x.halt((H[h][2], H[h][1]), H[h][0], x.namen, FANG[mo]) for h in folge]
                if mo == "train" and None in ks:
                    ks = x.rand(ks, [(H[h][2], H[h][1]) for h in folge], [len(H[h]) < 4 or H[h][3] for h in folge])
                t = len({k for k in ks if k})
                if t < 2 or not fest and t / len(folge) < (.3 if mo == "train" else .5):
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
        if mo == "train" and desc in FERN_WEITER:
            for n, vorne in x.weiter(best[3], [len(H[h]) < 4 or H[h][3] for h in folge]):
                ks = [n, *ks] if vorne else [*ks, n]
        if mo in ("bus", "tram") and max(w[:6] + w[8:14]):
            if desc != "RUB":
                x.fahrten.append((folge, best[3], max(w[:6] + w[8:14])))
        if desc == "RUB":
            x.ruf.update(k for p, q in zip(ks, ks[1:]) if p != q for k, _ in x.weg(p, q) or ())
            continue
        x.w = [a + b for a, b in zip(x.w, w)]
        x.bn += sum(w) * (desc == "BN")
        gez = {}
        for p, q in zip(ks, ks[1:]):
            if p != q:
                gez.update(dict.fromkeys(x.weg(p, q) or ()))
        (x.ers if ers else x.fest).update(k for k, _ in gez)
        x.ers_kurse += [(set(k for k, _ in gez), z) for z in ers or ()]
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
    gesperrt = regelfahrplan([(x, t) for t, (_, li, _) in teile.items() for x in li.values() if x.L["mode"] == "train" and x.n], quellen)
    print("Ganze Saison gesperrt, Regelfahrplan gezeigt: " + (", ".join(f"{i} ({'Winter' if s == 'w' else 'Sommer'}) {n} Abschnitte" for (i, s), n in
          collections.Counter(z for v in gesperrt.values() for z in v.items()).items()) or "nichts"))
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
                q = i in li and i in SL and any(li[i].n.get(k, {}).values()) and osm_ri.get((t, k, i))
                if q and q != e[j]:
                    aus_osm, anders = aus_osm + 1, anders + (e[j] > 0)
                    if a.zeigen and e[j]:
                        print("   anders:", i, geo[k][0], hin_her[j], "OSM", q)
                    e[j] = q
            if any(e):
                einweg[k] = e
        seite = collections.defaultdict(dict)
        for i, x in li.items():
            fest = {k: einweg[k][ka[k].index(i)] for k in x.kanten if k in einweg}
            for v, z in einseitig(x, quellen[x.quelle]["halte"], geo, fest).items():
                seite[v][i] = z
        ruf = collections.defaultdict(list)
        for i, x in li.items():
            for k in sorted(x.ruf):
                ruf[k].append(i)
        merken(base / t / "lines.json", li)
        json.dump({"n": len(ka), "profile": liste, "kanten": kanten, "einweg": einweg, "einseitig": seite,
                   "ruf": {k: sorted(v) for k, v in sorted(ruf.items())}, "gesperrt": {k: v for (q, k), v in gesperrt.items() if q == t}}, open(base / t / "takt.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        leer = sum(1 for x in li.values() if x.n for k in x.kanten if k not in x.n)
        print(f"  {t}: {nl} von {len(li)} Linien mit Fahrplan, {leer} von {sum(len(x.kanten) for x in li.values() if x.n)} Abschnitten ohne Kurs, {len(liste)} Profile; Richtung in Schlaufen aus OSM: {aus_osm} (anders als Fahrplan: {anders}); {len(seite)} Haltestellen nur in einer Richtung bedient")


if __name__ == "__main__":
    main()
