"""Fahrtrichtung in Schlaufen: aus der Reihenfolge der Wege in den OSM-Linien (der Fahrplan nennt nur die Halte).

Aufruf: python pipeline/schlaufen.py routen.osm.pbf data/work/schlaufen.json [--teile web/data/teile]

Eine Schlaufe ist ein Stück, bei dem die Linie an denselben Punkt zurückkommt, ohne denselben Weg zurückzufahren: Stichfahrt mit
Schlaufe am Ende (354 in Schneisingen Oberdorf) oder Endschlaufe (Hinfahrt und Rückfahrt aneinandergehängt). Behalten wird nur, was
alle Varianten der Linie gleich herum fahren. Dazu alle Stücke, auf denen Hin- und Rückweg getrennt sind (einrichtung.py); bei Linien aus
dem Fahrplan stehen sie in lines.json («richtung»). Ergebnis: {Linie: [[lon1, lat1, lon2, lat2], …]}, gerichtet; Stücke, die gleich daneben in
beiden Richtungen befahren werden, stehen in beiden Richtungen darin und verhindern dort einen Pfeil.
"""
import argparse
import collections
import json
import math
import pathlib

import osmium

from einrichtung import aus_text, einrichtung

MIN_M, MAX_M = 120, 4000


def m(a, b):
    return math.hypot((a[0] - b[0]) * 76000, (a[1] - b[1]) * 111000)


def ketten(wege, W):
    """Wege in Listenreihenfolge zu durchgehenden Knotenfolgen verbinden; Lücke = neue Folge"""
    out, cur = [], []
    ws = [W[r][0] for r in wege if r in W and len(W[r][0]) > 1]
    for i, w in enumerate(ws):
        if w[0] == w[-1]:                                   # ganzer Kreisel: Lage unklar, Folge beginnt neu
            if cur:
                out.append(cur)
            cur = []
            continue
        if cur and cur[-1] == w[0]:
            cur += w[1:]
        elif cur and cur[-1] == w[-1]:
            cur += w[-2::-1]
        else:
            if cur:
                out.append(cur)
            nx = ws[i + 1] if i + 1 < len(ws) else ()
            cur = list(w[::-1] if nx and w[0] in (nx[0], nx[-1]) and w[-1] not in (nx[0], nx[-1]) else w)
    if cur:
        out.append(cur)
    return out


def schlaufen(folge, P):
    """gerichtete Stücke aller Schlaufen einer Knotenfolge; Hin und Her auf demselben Weg hebt sich auf"""
    st, wo, out = [], {}, []
    for n in folge:
        if st and st[-1] == n:
            continue
        if len(st) > 1 and st[-2] == n:
            del wo[st.pop()]
        elif n in wo:
            i = wo[n]
            ring = list(zip(st[i:], st[i + 1:] + [n]))
            if MIN_M < sum(m(P[a], P[b]) for a, b in ring) < MAX_M:
                out += ring
            for x in st[i + 1:]:
                del wo[x]
            del st[i + 1:]
        else:
            wo[n] = len(st)
            st.append(n)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pbf")
    ap.add_argument("ziel")
    ap.add_argument("--teile", default="web/data/teile")
    a = ap.parse_args()
    linien, plan = collections.defaultdict(set), collections.defaultdict(set)
    for f in sorted(pathlib.Path(a.teile).glob("*/lines.json")):
        for i, L in json.load(open(f, encoding="utf-8")).items():
            if L["mode"] not in ("train", "funi", "seil", "ferry"):
                linien[i] |= {int(r) for r in L.get("relationen") or ()}
                plan[i].update(aus_text(L.get("richtung")))
    soll = set().union(*linien.values())
    W, P, R = {}, {}, {}
    for o in osmium.FileProcessor(a.pbf).with_locations():
        if o.is_way():
            ns = [n for n in o.nodes if n.location.valid()]
            t = o.tags
            ein = t.get("oneway") in ("yes", "1", "true") or t.get("junction") == "roundabout"
            W[o.id] = ([n.ref for n in ns], ein and t.get("oneway:bus") != "no" and t.get("oneway:psv") != "no")
            for n in ns:
                P[n.ref] = (n.lon, n.lat)
        elif o.is_relation() and o.id in soll:
            R[o.id] = [x.ref for x in o.members if x.type == "w" and not x.role.startswith(("platform", "stop"))]
    einbahn = {p for ns, e in W.values() if e for p in zip(ns, ns[1:])}
    K, verkehrt = {}, 0
    for r, wege in R.items():
        ks = []
        for k in ketten(wege, W):
            p = list(zip(k, k[1:]))
            falsch = sum((y, x) in einbahn for x, y in p)
            if falsch > sum(q in einbahn for q in p):       # Liste läuft verkehrt herum
                verkehrt += 1
                k = k[::-1]
            ks.append(k)
        K[r] = ks
    erg, dazu = {}, 0
    for i, rs in linien.items():
        ks = [k for r in rs for k in K.get(r, ())]
        gefahren = {q for k in ks for q in zip(k, k[1:])}
        ring = set()
        for k in ks:
            ring.update(schlaufen(k, P))
        for r in rs:                                        # Endschlaufe: Ankunft der einen, Abfahrt der andern Richtung
            for s in rs:
                if r != s and K.get(r) and K.get(s) and K[r][-1][-1] == K[s][0][0]:
                    ring.update(schlaufen(K[r][-1] + K[s][0][1:], P))
        nur, daneben = einrichtung([[P[x] for x in k] for k in ks])
        dazu += bool(nur)
        gut = [[*a, *b] for a, b in sorted({(P[x], P[y]) for x, y in ring if (y, x) not in gefahren} | nur | daneben | plan[i])]
        if gut:
            erg[i] = [[round(v, 6) for v in g] for g in gut]
    pathlib.Path(a.ziel).parent.mkdir(parents=True, exist_ok=True)
    json.dump(erg, open(a.ziel, "w"), separators=(",", ":"))
    print(f"Schlaufen: {len(erg)} von {len(linien)} Linien mit eindeutiger Fahrtrichtung, davon {dazu} mit getrenntem Hin- und Rückweg in OSM und {sum(map(bool, plan.values()))} aus dem Fahrplan; {len(R)} von {len(soll)} OSM-Linien gelesen, {verkehrt} Folgen umgedreht")


if __name__ == "__main__":
    main()
