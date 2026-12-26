"""Logische Fahrwege der Bahn: von Bahnhof zu Bahnhof ein gemeinsamer Weg statt jedes einzelne Gleis.

OSM zeichnet jede Zugslinie auf ihrem Gleis. Auf vier- oder sechsspurigen Strecken, bei Überwerfungen und getrennten Tunnelröhren
liegen die Gleise 30–150 m auseinander, topo legt sie dann nur stellenweise zusammen, und es entstehen Zöpfe (Bern–Wankdorf,
Donnerbühl). Hier:
1. Jede Linie führt durch die Mitte aller Bahnhöfe, in denen sie hält oder die sie auf demselben Gleisfeld durchfährt.
   Bahnhofteile mit eigenem Namen (Bern RBS, Zürich Löwenstrasse, Museumstrasse, SZU) sind eigene Bahnhöfe.
2. Die Stücke dazwischen folgen, häufigste zuerst, dem Weg der schon gelegten Stücke am selben Bahnhof, solange sie höchstens ABSTAND_M
   daneben liegen. Verlassen wird der gemeinsame Weg dort, wo sich die Gleise zuletzt berühren (TRENN_M): an der wirklichen Verzweigung.
"""
import collections
import math
import sys

from shapely import STRtree
from shapely.geometry import LineString, Point
from shapely.ops import substring, unary_union

KX, KY = 111320 * math.cos(math.radians(46.9)), 110540      # ein ebenes Netz für alle, damit gleiche Punkte gleich bleiben
ABSTAND_M, TRENN_M, SCHRITT_M, DURCHFAHRT_M = 150, 25, 20, 60
TEIL_M, FAECHER_M, GLEISFELD_M = 300, 250, 30       # Bahnhofteile (Zürich HB: Halle, Löwenstrasse, Museumstrasse) liegen so nah; erst so weit davor auffächern


def m(x, y):
    return x * KX, y * KY


def grad(x, y):
    return round(x / KX, 7), round(y / KY, 7)


def sauber(cs):
    return [cs[0]] + [q for p, q in zip(cs, cs[1:]) if math.hypot(q[0] - p[0], q[1] - p[1]) > .5]


def anker(line, namen, bahnhoefe, baum, durchfahrt):
    """[(d0, d1, k)]: auf diesem Stück der Linie gilt die Mitte von Bahnhof k"""
    cs, iv = list(line.coords), []
    for k in baum.query(line, predicate="dwithin", distance=460):
        name, x, y, rad = bahnhoefe[k]
        haelt = name in namen
        r = rad if haelt else DURCHFAHRT_M
        if line.distance(Point(x, y)) < r and (d := durchfahrt(cs, (x, y), r)):
            iv.append((not haelt, d[0], d[1], int(k)))
    aus = []
    for _, d0, d1, k in sorted(iv):                 # Halte vor Durchfahrten; überlappt sich etwas, gilt das erste
        if all(d1 <= a or d0 >= b for a, b, _ in aus):
            aus.append((d0, d1, k))
    return sorted(aus)


def folgen(neu, alt):
    """Wie weit folgt der Weg neu (ab gemeinsamem Bahnhof) dem Weg alt? -> (Meter auf neu, Meter auf alt)"""
    A, best, d = LineString(alt), (0, 0), 0
    N = LineString(neu)
    while d <= N.length:
        p = N.interpolate(d)
        q = A.distance(p)
        if q > ABSTAND_M:
            break
        if q < TRENN_M or d + SCHRITT_M > N.length:
            a = A.project(p)
            if .8 * d - 60 < a < 1.25 * d + 60 and a >= best[1]:
                best = (d, a)
        d += SCHRITT_M
    return best if best[0] > 150 else (0, 0)


def angleichen(neu, gelegt):
    """Anfang von neu auf den am weitesten gemeinsamen schon gelegten Weg setzen"""
    d, a, alt = max(((*folgen(neu, g), g) for g in gelegt), key=lambda t: t[0], default=(0, 0, None))
    if not d:
        return neu
    N = LineString(neu)
    rest = list(substring(N, d, N.length).coords) if d < N.length - SCHRITT_M else [neu[-1]]
    return sauber(list(substring(LineString(alt), 0, a).coords) + rest)


def bahnhofteile(B, linien, an, namen):
    """{Teilbahnhof: Hauptbahnhof}, wenn der Teil («Zürich Hauptbahnhof (Löwenstrasse)») gleich heisst, nahe liegt und seine Linien auf
    denselben Strecken ankommen. Nicht z. B. Bern RBS und Zürich SZU: eigene Strecke, eigener Bahnhof."""
    an_k = collections.defaultdict(list)
    for key, a in an.items():
        for d0, d1, k in a:
            if B[k][0] in namen[key]:              # nur Linien, die dort halten
                an_k[k].append((key, d0, d1))
    aus = {}
    for t, bt in enumerate(B):
        for h, bh in enumerate(B):
            if t == h or not bt[0].startswith(bh[0] + " ") or math.dist(bt[1:3], bh[1:3]) > TEIL_M or not an_k[t] or not an_k[h]:
                continue
            haupt = unary_union([linien[key] for key, *_ in an_k[h]])
            ps = [linien[key].interpolate(d) for key, d0, d1 in an_k[t] for d in (d0 - 1500, d1 + 1500) if 0 < d < linien[key].length]
            # dieselben Gleise, nicht nur dasselbe Tal; auf der anderen Seite darf es auseinandergehen (Stadelhofen, Oerlikon)
            if ps and sum(haupt.distance(p) < GLEISFELD_M for p in ps) > .25 * len(ps):
                aus[t] = h
    return aus


def faecher(t, p):
    """Anfang des Wegs t, der zum Hauptbahnhof führt, auf den Teilbahnhof p umlenken"""
    T = LineString(t)
    return sauber([p] + list(substring(T, min(FAECHER_M, T.length / 3), T.length).coords))


def logisch(teile, bahnhoefe, durchfahrt):
    """teile: {Schlüssel: (LineString in Grad, Haltenamen)}; bahnhoefe: [(Name, lon, lat, Radius m)]
    -> {Schlüssel: (LineString in Grad, {Haltename: (lon, lat)})}"""
    B = [(n, *m(x, y), r) for n, x, y, r in bahnhoefe]
    baum = STRtree([Point(b[1], b[2]) for b in B])
    plan, zahl = {}, collections.Counter()
    linien = {key: LineString([m(*c[:2]) for c in g.coords]) for key, (g, _) in teile.items()}
    alle_an = {key: anker(linien[key], namen, B, baum, durchfahrt) for key, (_, namen) in teile.items()}
    haupt = bahnhofteile(B, linien, alle_an, {key: n for key, (_, n) in teile.items()})
    print("Bahnhofteile mit gemeinsamer Zufahrt:", ", ".join(sorted(B[t][0] for t in haupt)), file=sys.stderr)
    for key, line in linien.items():
        an, stuecke, d = alle_an[key], [], 0.0
        ks = [None] + [haupt.get(k, k) for *_, k in an] + [None]
        echt = [None] + [k for *_, k in an] + [None]
        for i, (a, b) in enumerate(zip(ks, ks[1:])):
            bis = an[i][0] if i < len(an) else line.length
            t = substring(line, d, bis) if bis - d > 1 else None
            cs = ([B[a][1:3]] if a is not None else []) + (list(t.coords) if t is not None and t.geom_type == "LineString" else []) + \
                 ([B[b][1:3]] if b is not None else [])
            if b is not None and a is not None and b < a:       # immer in derselben Richtung ablegen
                cs, a, b, um = cs[::-1], b, a, True
            else:
                um = False
            cs = sauber(cs) if cs else cs
            if len(cs) > 1:
                form = (a, b, round(LineString(cs).length / 50), tuple(round(v / 50) for v in LineString(cs).interpolate(.5, normalized=True).coords[0]))
                stuecke.append((form, um, cs, *(B[k][1:3] if k in haupt else None for k in echt[i:i + 2])))
                zahl[form] += 1
            if i < len(an):
                d = an[i][1]
        plan[key] = (stuecke, an)

    # ---------- Stücke legen, häufigste zuerst ----------
    ab, fertig = collections.defaultdict(list), {}
    muster = {}
    for stuecke, _ in plan.values():
        for form, _, cs, *_ in stuecke:
            muster.setdefault(form, cs)
    for form in sorted(muster, key=lambda f: (-zahl[f], str(f))):
        (a, b), cs = form[:2], muster[form]
        if a is not None:
            cs = angleichen(cs, ab[a])
        if b is not None:
            cs = angleichen(cs[::-1], ab[b])[::-1]
        fertig[form] = cs
        if a is not None:
            ab[a].append(cs)
        if b is not None:
            ab[b].append(cs[::-1])

    aus = {}
    for key, (stuecke, an) in plan.items():
        cs = []
        for form, um, _, von, nach in stuecke:
            t = fertig[form][::-1] if um else fertig[form]
            t = faecher(t, von) if von else t
            t = faecher(t[::-1], nach)[::-1] if nach else t
            cs += t[1:] if cs and math.dist(cs[-1], t[0]) < 1 else t
        cs = [grad(*c) for c in cs]
        cs = [cs[0]] + [q for p, q in zip(cs, cs[1:]) if p != q] if cs else cs
        if len(cs) > 1:
            aus[key] = (LineString(cs), {bahnhoefe[k][0]: grad(*B[k][1:3]) for *_, k in an})
    return aus
