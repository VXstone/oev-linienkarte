"""Stücke, die eine Linie nur in einer Richtung fährt: Hin- und Rückweg trennen sich (602 Celerina: Rampe unter der Hauptstrasse durch,
zurück die direkte Ausfahrt) oder führen durch zwei Einbahnstrassen.

Gebraucht von schlaufen.py (OSM-Linien) und tf2loom.py (Linien aus dem Fahrplan, Feld «richtung» in lines.json).
"""
import collections
import heapq
import math

NEBEN_M, BLOCK_M = 15, 30      # so nah in Gegenrichtung: dieselbe Strasse; so nah liegende Stücke legt topo auf denselben Abschnitt
MIN_M, MAX_M = 80, 4000        # kürzer: Kreisel und Haltebucht; länger: zwei verschiedene Linienwege
WENDE_M = 150                  # Ankunft und Abfahrt an der Endstation


def m(a, b):
    return math.hypot((a[0] - b[0]) * 76000, (a[1] - b[1]) * 111000)


class Gitter:
    """Strassenstücke (Anfang, Ende) nach Lage"""
    def __init__(self, stuecke, weite=60):
        self.w, self.z = weite, collections.defaultdict(list)
        for a, b in stuecke:
            n = int(m(a, b) / weite) + 1
            for c in {self.zelle((a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n)) for i in range(n + 1)}:
                self.z[c].append((a, b))

    def zelle(self, p):
        return int(p[0] * 76000 / self.w), int(p[1] * 111000 / self.w)

    def nahe(self, p, r):
        """Stücke höchstens r Meter neben p (r kleiner als die Zellenweite)"""
        i, j = self.zelle(p)
        out = set()
        for x in (i - 1, i, i + 1):
            for y in (j - 1, j, j + 1):
                for a, b in self.z.get((x, y), ()):
                    ux, uy, vx, vy = (b[0] - a[0]) * 76000, (b[1] - a[1]) * 111000, (p[0] - a[0]) * 76000, (p[1] - a[1]) * 111000
                    q = ux * ux + uy * uy
                    w = min(1, max(0, (ux * vx + uy * vy) / q)) if q else 0
                    if math.hypot(vx - ux * w, vy - uy * w) < r:
                        out.add((a, b))
        return out


def gegen(s, t):
    """Fährt t ungefähr entgegen s?"""
    (a, b), (c, d) = s, t
    return ((b[0] - a[0]) * (d[0] - c[0]) * 76000 ** 2 + (b[1] - a[1]) * (d[1] - c[1]) * 111000 ** 2) < -.7 * (m(a, b) * m(c, d) or 1)


def einrichtung(folgen):
    """folgen: Fahrwege aller Varianten einer Linie, je eine Liste von Punkten (lon, lat) in Fahrtrichtung.
    -> ({Stück nur in einer Richtung}, {Stücke daneben, die in beiden Richtungen befahren werden}), je (Anfang, Ende) in Fahrtrichtung"""
    folgen = [f for f in folgen if len(f) > 1]
    alle = {s for f in folgen for s in zip(f, f[1:]) if s[0] != s[1]}
    offen = {s for s in alle if s[::-1] not in alle}
    if not offen:
        return set(), set()
    G = Gitter(alle)
    mitte = lambda s: ((s[0][0] + s[1][0]) / 2, (s[0][1] + s[1][1]) / 2)
    offen = {s for s in offen if not any(gegen(s, t) for t in G.nahe(mitte(s), NEBEN_M))}
    nach = collections.defaultdict(list)
    for a, b in alle:
        nach[a].append((b, m(a, b)))
    for f in folgen:      # an der Endstation wendet der Bus
        for g in folgen:
            if f[-1] != g[0] and m(f[-1], g[0]) < WENDE_M:
                nach[f[-1]].append((g[0], m(f[-1], g[0])))

    def zurueck(a, b, grenze):
        """Kommt die Linie von a wieder nach b? Sonst ist in OSM nur eine Richtung erfasst"""
        d, q = {a: 0}, [(0, a)]
        while q:
            x, u = heapq.heappop(q)
            if u == b:
                return True
            if x > d[u]:
                continue
            for v, l in nach.get(u, ()):
                if x + l < d.get(v, grenze):
                    d[v] = x + l
                    heapq.heappush(q, (x + l, v))
        return False

    gut = set()
    for f in folgen:
        kette = []
        for s in [*zip(f, f[1:]), None]:
            if s in offen:
                kette.append(s)
                continue
            if s and s[0] == s[1]:
                continue
            if kette:
                l = sum(m(*x) for x in kette)
                if MIN_M <= l <= MAX_M and not gut.issuperset(kette) and zurueck(kette[-1][1], kette[0][0], l + MAX_M):
                    gut.update(kette)
            kette = []
    beide = {t for s in gut for p in (s[0], mitte(s), s[1]) for t in G.nahe(p, BLOCK_M)} - gut
    return gut, {t for t in beide if t not in offen}


def als_text(stuecke):
    """Stücke als kurze Texte «lon,lat lon,lat …» (je zusammenhängender Zug), für lines.json"""
    nach, ziele = {}, collections.Counter(b for _, b in stuecke)
    doppelt = []
    for a, b in sorted(stuecke):
        if a in nach:
            doppelt.append([a, b])
        else:
            nach[a] = b
    zuege = []
    for a in sorted(nach, key=lambda p: (ziele[p] > 0, p)):      # zuerst Anfänge, zu denen nichts hinführt
        zug = [a]
        while zug[-1] in nach:
            zug.append(nach.pop(zug[-1]))
        if len(zug) > 1:
            zuege.append(zug)
    return [" ".join(f"{x:.6f},{y:.6f}" for x, y in z) for z in zuege + doppelt]


def aus_text(texte):
    for t in texte or ():
        p = [tuple(map(float, x.split(","))) for x in t.split()]
        yield from zip(p, p[1:])
