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
import heapq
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


ARM_M, LUECKE_M, AST_M, WIRR = 120, 45, 1000, 2.5      # siehe aeste() und entwirren()


def anker(line, namen, bahnhoefe, baum, durchfahrt):
    """[(d0, d1, k)]: auf diesem Stück der Linie gilt die Mitte von Bahnhof k"""
    cs, iv = list(line.coords), []
    for k in baum.query(line, predicate="dwithin", distance=460):
        name, x, y, rad = bahnhoefe[k]
        haelt = name in namen
        r = rad if haelt else DURCHFAHRT_M
        if line.distance(Point(x, y)) < r and (d := durchfahrt(cs, (x, y), r)):
            iv.append((not haelt, d[0], d[1], int(k)))
    # liegen zwei Äste desselben Bahnhofs in Reichweite, gilt der nähere
    ab = {k: line.distance(Point(*bahnhoefe[k][1:3])) for *_, k in iv}
    iv = [t for t in iv if not any(ab[k] < ab[t[3]] and bahnhoefe[k][0] == bahnhoefe[t[3]][0] and d0 < t[2] and d1 > t[1] for _, d0, d1, k in iv)]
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
        if q < TRENN_M or d + SCHRITT_M > N.length and q < DURCHFAHRT_M:      # Endhalt auf eigenem Ast (Wankdorf): vorher abzweigen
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


def aeste(B, linien, namen):
    """Perrons auf zwei Ästen (Bern Wankdorf: Thun und Olten/Biel; Herisau, Auvernier): Liegen die Perrons in Gruppen mit einer Lücke von
    LUECKE_M und laufen die Gruppen auseinander, bekommt jeder Ast eine eigene Mitte. Sonst müsste ein Teil der Züge für die gemeinsame
    Mitte einen Spitz fahren. Voraussetzung: Die Äste sind beidseits getrennt, oder auf dem Ast fahren auch Züge ohne Halt, die an der
    gemeinsamen Mitte vorbeigingen. Sonst (Sargans, Arth-Goldau) genügt eine Mitte. Ein breites Gleisfeld (Bern, Zürich) hat keine Lücke und bleibt ein Bahnhof. Hängt die neuen Mitten an B an."""
    baum, neu = STRtree([Point(b[1], b[2]) for b in B]), {}
    durch = collections.defaultdict(list)
    je = collections.defaultdict(list)
    for key, g in linien.items():
        for k in baum.query(g, predicate="dwithin", distance=460):
            if B[k][0] in namen[key] and g.distance(c := Point(*B[k][1:3])) < B[k][3]:
                d = g.project(c)
                if ARM_M < d < g.length - ARM_M:        # nur durchfahrende Linien, nicht im Bahnhof endende
                    je[int(k)].append((g.interpolate(d).coords[0], g, d))
            elif B[k][0] not in namen[key]:
                durch[int(k)].append(g)
    for k, xs in je.items():
        gruppen = []
        for x in xs:
            nah = [q for q in gruppen if any(math.dist(x[0], y[0]) < LUECKE_M for y in q)]
            for q in nah:
                gruppen.remove(q)
            gruppen.append([x] + [y for q in nah for y in q])
        gruppen.sort(key=len, reverse=True)
        for q in gruppen[1:]:
            weit = []
            haupt = unary_union([g for _, g, _ in gruppen[0]])
            for r in (-AST_M, AST_M):
                ab = sorted(haupt.distance(g.interpolate(min(max(d + r, 0), g.length))) for _, g, d in q)
                weit.append(ab[len(ab) // 2])
            mitte = lambda z: (sum(p[0] for p, *_ in z) / len(z), sum(p[1] for p, *_ in z) / len(z))
            ast, c = Point(*mitte(q)), Point(*B[k][1:3])
            vorbei = any(g.distance(ast) < TRENN_M and g.distance(c) > DURCHFAHRT_M - 15 for g in durch[k])
            if len(q) > 1 and max(weit) > ABSTAND_M and (vorbei or min(weit) > 2 * TRENN_M):
                neu[len(B)] = k
                B.append((B[k][0], *mitte(q), 60))
                B[k] = (B[k][0], *mitte(gruppen[0]), B[k][3])
    return neu


def entwirren(routen, luecken=frozenset()):
    """Alte OSM-Relationen zählen die Gleise beider Richtungen ungeordnet auf (151 Genf–Bellegarde: 213 statt 30 km), der Zug hüpft dann
    hin und her. Ist eine Linie WIRR-mal so lang wie ihre Ausdehnung, gilt der kürzeste Weg über ihre eigenen Gleise zwischen den
    beiden entferntesten Halten; Lücken füllen die Gleise der andern Linien. -> Liste der geänderten Relationen"""
    seg = lambda r: [(p[:2], q[:2]) for g in getattr(r.geometry, "geoms", [r.geometry]) for p, q in zip(g.coords, g.coords[1:])
                     if (p[:2], q[:2]) not in luecken and (q[:2], p[:2]) not in luecken]
    lang = lambda p, q: math.dist(m(*p), m(*q))
    wirr = []
    for r in routen:
        x0, y0, x1, y1 = r.geometry.bounds
        if len(r.stops or []) > 1 and sum(lang(p, q) for p, q in seg(r)) > WIRR * lang((x0, y0), (x1, y1)):
            wirr.append(r)
    netz = collections.defaultdict(dict)
    for r in routen if wirr else ():
        if r not in wirr:
            for p, q in seg(r):
                netz[p][q] = netz[q][p] = 1.3 * lang(p, q)
    orte = collections.Counter((s.name, round(s.lon, 4), round(s.lat, 4)) for r in routen if wirr and r not in wirr for s in r.stops or [] if s.name)
    aus = []
    for r in wirr:
        eigen = collections.defaultdict(dict)
        for p, q in seg(r):
            if lang(p, q) < 1000:                       # längere Stücke sind Sprünge zwischen ungeordneten Wegen oder Tunnel im Netz
                eigen[p][q] = eigen[q][p] = lang(p, q)
        a, b = max(((s, t) for s in r.stops for t in r.stops), key=lambda z: lang((z[0].lon, z[0].lat), (z[1].lon, z[1].lat)))
        a, b = (min(eigen, key=lambda p: lang(p, (s.lon, s.lat))) for s in (a, b))
        dist, vor, q = {a: 0}, {}, [(0, a)]
        while q:
            d, x = heapq.heappop(q)
            if x == b:
                break
            if d > dist[x]:
                continue
            for y, l in [*eigen.get(x, {}).items(), *netz.get(x, {}).items()]:
                if d + l < dist.get(y, math.inf):
                    dist[y], vor[y] = d + l, x
                    heapq.heappush(q, (d + l, y))
        if b not in vor:
            continue
        w = [b]
        while w[-1] != a:
            w.append(vor[w[-1]])
        r.geometry = LineString(w[::-1])
        halte = {}
        for s in r.stops:           # alte Relationen, alte Namen («Genève» statt «Genève-Cornavin»): so heissen lassen wie bei den andern Linien
            nah = [(z, n) for (n, x, y), z in orte.items() if s.name != n and lang((x, y), (s.lon, s.lat)) < 200 and s.name and n.startswith(s.name)]
            s.name = max(nah)[1] if nah and not any(n == s.name for n, _, _ in orte) else s.name
            if s.name and r.geometry.distance(Point(s.lon, s.lat)) < .004:
                halte.setdefault(s.name, s)
        r.stops[:] = sorted(halte.values(), key=lambda s: r.geometry.project(Point(s.lon, s.lat)))
        aus.append(r)
    return aus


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
    plan, zahl = {}, collections.Counter()
    linien = {key: LineString([m(*c[:2]) for c in g.coords]) for key, (g, _) in teile.items()}
    neu = aeste(B, linien, {key: n for key, (_, n) in teile.items()})
    print("Bahnhöfe mit Perrons auf zwei Ästen:", ", ".join(sorted(B[k][0] for k in neu)), file=sys.stderr)
    baum = STRtree([Point(b[1], b[2]) for b in B])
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
            aus[key] = (LineString(cs), {B[k][0]: grad(*B[k][1:3]) for *_, k in an})
    return aus
