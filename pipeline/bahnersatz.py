"""Versteckter Bahnersatz: Busse, die an bestimmten Tagen anstelle eines Zuges fahren, im Fahrplan aber als gewöhnlicher Bus stehen
(RhB 613 Zuoz – Susch und 570 Thusis – Bergün an Bauabenden, Gattung «B» statt «EV»).

Ein Kurs gilt als Ersatz, wenn
- mindestens die Hälfte seiner Halte an Bahnhöfen liegt,
- zwischen seinem ersten und letzten Bahnhof an seinen Verkehrstagen kein Zug zur fast gleichen Zeit fährt (± TOLERANZ),
- er nicht über das ganze Fahrplanjahr verkehrt (AVA 628 fährt am Abend dauernd statt der S28: gewöhnliches Angebot),
- an den gleichen Wochentagen der Wochen davor und danach, an denen er nicht fährt, aber schon.
Saisonbusse neben einer Bahn (TPC 161 Villars – Solalex) fallen so heraus: Dort fährt der Zug gleichzeitig weiter.

Gebraucht von gtfs_muster.py; die Karte zeichnet solche Abschnitte gestrichelt (takt.py, Feld «ersatz» in lines.json).
"""
import collections
import datetime as dt
import math

FANG_M, TOLERANZ = 250, 10 / 60      # Halt beim Bahnhof; Abfahrt des Zuges höchstens so viele Stunden früher oder später
MIND_TAGE, WOCHEN = 10, 6            # seltener: einzelne Anlässe, kein Bauprogramm
DAUERND = .75                        # Anteil des Fahrplanjahres vom ersten bis zum letzten Tag, ab dem ein Bus zum gewöhnlichen Angebot gehört
WT = ("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So")


def bahnhoefe(halt, zughalte):
    """Funktion Halt -> Namen der Bahnhöfe im Umkreis"""
    gitter, mem = collections.defaultdict(set), {}
    for s in zughalte:
        n, la, lo = halt[s][:3]
        gitter[int(la * 250), int(lo * 250)].add((n, la, lo))

    def bei(s):
        if s not in mem:
            _, la, lo = halt[s][:3]
            i, j = int(la * 250), int(lo * 250)
            mem[s] = frozenset(n for x in (i - 1, i, i + 1) for y in (j - 1, j, j + 1) for n, a, o in gitter.get((x, y), ())
                               if math.hypot((a - la) * 111000, (o - lo) * 76000) <= FANG_M)
        return mem[s]
    return bei


def wochentage(nr):
    """{6, 0, 1, 2, 3} -> «So–Do»: zusammenhängende Tage auch über das Wochenende hinweg"""
    nr = sorted(nr)
    if len(nr) == 7:
        return "täglich"
    for a in nr:
        if len(nr) > 2 and all((a + k) % 7 in nr for k in range(len(nr))):
            return f"{WT[a]}–{WT[(a + len(nr) - 1) % 7]}"
    return ", ".join(WT[a] for a in nr)


def finden(busse, zuege, halt, von, n):
    """busse: [(Kurs, Linie, Verkehrstage, [(Halt, Stunde)])], zuege: [(Linie, Verkehrstage, [(Halt, Stunde)])]; Verkehrstage als Bitfolge ab
    dem Tag «von» (n Tage). -> {Kurs: {"von", "bis", "tage", "ab", "zeit", "zug"}}"""
    voll = (1 << n) - 1
    bei = bahnhoefe(halt, {s for _, _, f in zuege for s, _ in f})
    kurse = collections.defaultdict(lambda: [0, [], None])      # derselbe Kurs steht oft mehrfach da, mit verschiedenen Verkehrstagen
    for t, linie, tage, folge in busse:
        if not tage or len(folge) < 2:
            continue
        bf = [(bei(s), h) for s, h in folge]
        da = [x for x in bf if x[0]]
        if 2 * len(da) < len(bf) or len(da) < 2 or da[0][0] & da[-1][0] or da[0][1] is None:
            continue
        k = kurse[linie, tuple(halt[s][0] for s, _ in folge), da[0][1]]
        k[0] |= tage
        k[1].append(t)
        k[2] = da[0][0], da[-1][0]
    ab = collections.defaultdict(list)
    for i, (_, _, f) in enumerate(zuege):
        for p, (s, h) in enumerate(f):
            if h is not None:
                ab[halt[s][0]].append((h, i, p))
    out = {}
    for (_, namen, h), (E, trips, (p, q)) in kurse.items():
        if E.bit_count() < MIND_TAGE or E.bit_length() - (E & -E).bit_length() > DAUERND * n:
            continue
        C = 0
        for w in range(1, WOCHEN + 1):
            C |= E << 7 * w | E >> 7 * w
        C &= voll & ~E
        if C.bit_count() < MIND_TAGE / 2:
            continue
        je = collections.defaultdict(int)      # Zuglinie -> Verkehrstage
        for b in p:
            for hz, i, pos in ab[b]:
                if abs(hz - h) <= TOLERANZ and any(halt[s][0] in q for s, _ in zuege[i][2][pos + 1:]):
                    je[zuege[i][0]] |= zuege[i][1]
        T = 0
        for v in je.values():
            T |= v
        if (E & T).bit_count() > .1 * E.bit_count() or (C & T).bit_count() < .7 * C.bit_count():
            continue
        tage = [von + dt.timedelta(days=i) for i in range(n) if E >> i & 1]
        wt = collections.Counter(x.weekday() for x in tage)
        minuten = round(h * 60)
        x = {"von": str(tage[0]), "bis": str(tage[-1]), "tage": wochentage({w for w, z in wt.items() if z > .1 * max(wt.values())}), "ab": namen[0].split(",")[0],
             "zeit": f"{minuten // 60 % 24}.{minuten % 60:02d}", "zug": sorted(l for l, v in je.items() if (C & v).bit_count() > .3 * C.bit_count())}
        out.update(dict.fromkeys(trips, x))
    return out


def zusammen(kurse):
    """Kurse einer Linie -> {"von", "bis", "zug": [Linien], "fahrten": [[Tage, ab, [Zeiten]], …]}"""
    f = collections.defaultdict(set)
    for x in kurse:
        f[x["tage"], x["ab"]].add(x["zeit"])
    zeit = lambda t: tuple(map(int, t.split(".")))
    return {"von": min(x["von"] for x in kurse), "bis": max(x["bis"] for x in kurse), "zug": sorted({z for x in kurse for z in x["zug"]}),
            "fahrten": sorted(([t, a, sorted(z, key=zeit)] for (t, a), z in f.items()), key=lambda e: (zeit(e[2][0]), e[1]))}
