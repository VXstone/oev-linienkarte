"""Logische Fahrwege der Bahn: von Bahnhof zu Bahnhof ein gemeinsamer Weg statt jedes einzelne Gleis.

OSM zeichnet jede Zugslinie auf ihrem Gleis. Auf vier- oder sechsspurigen Strecken, bei Überwerfungen und getrennten Tunnelröhren
liegen die Gleise 30–150 m auseinander, topo legt sie dann nur stellenweise zusammen, und es entstehen Zöpfe (Bern–Wankdorf,
Donnerbühl). Hier:
1. Jede Linie führt durch die Mitte aller Bahnhöfe, in denen sie hält oder die sie auf demselben Gleisfeld durchfährt.
2. Die Stücke dazwischen folgen, häufigste zuerst, dem Weg der schon gelegten Stücke am selben Bahnhof, solange sie höchstens ABSTAND_M
   daneben liegen. Verlassen wird der gemeinsame Weg dort, wo sich die Gleise zuletzt berühren (TRENN_M): an der wirklichen Verzweigung.
"""
import collections
import math

from shapely import STRtree
from shapely.geometry import LineString, Point
from shapely.ops import substring

KX, KY = 111320 * math.cos(math.radians(46.9)), 110540      # ein ebenes Netz für alle, damit gleiche Punkte gleich bleiben
ABSTAND_M, TRENN_M, SCHRITT_M, DURCHFAHRT_M = 150, 25, 20, 60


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


def logisch(teile, bahnhoefe, durchfahrt):
    """teile: {Schlüssel: (LineString in Grad, Haltenamen)}; bahnhoefe: [(Name, lon, lat, Radius m)]
    -> {Schlüssel: (LineString in Grad, {Haltename: (lon, lat)})}"""
    B = [(n, *m(x, y), r) for n, x, y, r in bahnhoefe]
    baum = STRtree([Point(b[1], b[2]) for b in B])
    plan, zahl = {}, collections.Counter()
    for key, (g, namen) in teile.items():
        line = LineString([m(*c[:2]) for c in g.coords])
        an, stuecke, d = anker(line, namen, B, baum, durchfahrt), [], 0.0
        ks = [None] + [k for *_, k in an] + [None]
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
                stuecke.append((form, um, cs))
                zahl[form] += 1
            if i < len(an):
                d = an[i][1]
        plan[key] = (stuecke, an)

    # ---------- Stücke legen, häufigste zuerst ----------
    ab, fertig = collections.defaultdict(list), {}
    muster = {}
    for stuecke, _ in plan.values():
        for form, _, cs in stuecke:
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
        for form, um, _ in stuecke:
            t = fertig[form][::-1] if um else fertig[form]
            cs += t[1:] if cs and math.dist(cs[-1], t[0]) < 1 else t
        cs = [grad(*c) for c in cs]
        cs = [cs[0]] + [q for p, q in zip(cs, cs[1:]) if p != q] if cs else cs
        if len(cs) > 1:
            aus[key] = (LineString(cs), {bahnhoefe[k][0]: grad(*B[k][1:3]) for *_, k in an})
    return aus
