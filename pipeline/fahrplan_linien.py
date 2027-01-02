"""Bus- und Tramlinien, die in OSM fehlen oder veraltet sind, aus dem Fahrplan ins Liniennetz aufnehmen.

Aufruf (nach build_network.py):
    python pipeline/fahrplan_linien.py data/work/network.pkl data/work/muster.json.gz data/raw/switzerland.osm.pbf \
        --betreiber config/betreiber.json --bericht web/data/teile/fahrplan_linien.md

Anlass: Am 13.12.2026 hat Luzern sein ganzes Busnetz umgestellt, OSM zeigte danach noch wochenlang das alte.
Allgemeine Regel, je Linie (Betreiber + Nummer) und nur für Linien, die überwiegend in der Schweiz halten (ohne Bahnersatz):
- Decken die OSM-Varianten weniger als DECKUNG der Kurse ab, gelten sie als veraltet und werden durch den Fahrplan ersetzt.
  Abgedeckt ist ein Kurs, wenn die Haltefolge stimmt oder der gezeichnete Weg an fast allen Halten vorbeiführt. Gibt es die Linie in OSM gar nicht, kommt sie neu dazu.
- Hat ein Betreiber mindestens UMBAU ersetzte oder neue Linien am selben Ort, ist sein Netz umgebaut: Dann fallen dort auch die
  Linien weg, deren Nummer der Fahrplan nicht mehr kennt. Sonst stehen solche Linien nur im Bericht.
- Rufbusse (Gattung RUB, siehe gtfs_muster.py) zählen nur, wenn die Linie sonst keine Kurse hat. Bedienen sie eine Fläche statt einer Strecke
  (kein Kurs fährt mindestens FLAECHE aller Halte an, N34 Davos, 700 Wil), werden sie nicht gezeichnet.
Der Fahrweg ist der günstigste Weg über die OSM-Strassen von Halt zu Halt; Strassen mit Busverkehr haben Vortritt.
Sobald OSM nachgeführt ist, gilt wieder OSM: Es bleibt nichts von Hand zurückzunehmen.
"""
import argparse
import collections
import gzip
import heapq
import json
import math
import pathlib
import re
import sys

import osmium
from shapely.geometry import LineString, Point
from shapely.ops import unary_union
from transitforge import TransitRouteNetwork
from transitforge.dataclasses import TransitRoute, TransitStop

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from tf2loom import MODES, canonical, load_aliases  # noqa: E402

DECKUNG, UMBAU, TREFFER = .5, 5, .8
FLAECHE = .7
MIN_KURSE = 3          # Varianten mit weniger Kursen (Summe über alle Tagesarten) nur, wenn sie die einzigen sind
HALT_M, FANG_M = 150, 70
WEG_NAH = .0012        # Grad, rund 110 m
KLASSE = {"motorway": 1, "motorway_link": 1, "trunk": 1, "trunk_link": 1, "primary": 1, "primary_link": 1, "secondary": 1, "secondary_link": 1,
          "tertiary": 1.05, "tertiary_link": 1.05, "unclassified": 1.2, "residential": 1.35, "living_street": 1.8, "service": 2.2, "busway": .8,
          "bus_guideway": .8, "road": 1.5, "pedestrian": 3, "track": 6}
RASTER = .01


def m(a, b):
    return math.hypot((a[0] - b[0]) * 111320 * math.cos(math.radians(a[1])), (a[1] - b[1]) * 110540)


def nummer(s):
    return re.sub(r"[^A-Z0-9]", "", str(s).upper()).lstrip("0")


def nummern_osm(r):
    """Nummern einer OSM-Linie: ref, dazu «Bus 141: …» im Namen (ref 31.141)"""
    n = {nummer(r.ref or "")}
    x = re.match(r"\w+ (\w{1,4}):", r.name or "")
    return (n | {nummer(x.group(1))} if x else n) - {""}


def worte(s):
    return {w for w in re.findall(r"\w{3,}", (s or "").lower())}


def deckt(stops, folge):
    """Anteil der Halte des Musters, die in dieser Reihenfolge an der OSM-Variante liegen"""
    pos = -1
    n = 0
    for h in folge:
        best = None
        for i in range(pos + 1, len(stops)):
            d = m(stops[i], h[1])
            if d < HALT_M or d < 350 and stops[i][2] & h[2] - {"bahnhof", "luzern", "bern", "zürich", "basel"}:
                best = i
                break
        if best is not None and best - pos < 8 + (pos < 0) * 999:
            pos, n = best, n + 1
    return n / len(folge)


def nur_bestellung(ms):
    """Muster [(Gattung, Haltefolge, Kurse)] einer Linie -> ([(Haltefolge, Kurse)], nur auf Bestellung?); feste Kurse gehen vor"""
    fest = [(f, k) for d, f, k in ms if d != "RUB"]
    return fest or [(f, k) for _, f, k in ms], not fest


def flaeche(ms, name):
    """Rufangebot in der Fläche: Selbst der längste Kurs bedient nur einen Teil der Haltestellen, es gibt also keine Linie zu zeichnen"""
    return max(len({name(h) for h in f}) for f, _ in ms) < FLAECHE * len({name(h) for f, _ in ms for h in f})


class Strassen:
    def __init__(self, pbf, zellen, tram):
        self.nach, self.pos, self.gitter = collections.defaultdict(list), {}, collections.defaultdict(list)
        self.cache = {}
        busweg = set()
        for r in osmium.FileProcessor(pbf, osmium.osm.RELATION):
            if r.tags.get("type") == "route" and r.tags.get("route") in ("bus", "trolleybus"):
                busweg |= {x.ref for x in r.members if x.type == "w"}
        for w in osmium.FileProcessor(pbf, osmium.osm.NODE | osmium.osm.WAY).with_locations().with_filter(osmium.filter.KeyFilter("railway" if tram else "highway")):
            if not w.is_way():
                continue
            t = w.tags
            if tram:
                if t.get("railway") not in ("tram", "light_rail"):
                    continue
                k = 1
            else:
                bus = t.get("bus") or t.get("psv") or t.get("trolley_wire") or ""
                k = KLASSE.get(t.get("highway"))
                if w.id in busweg:
                    k = min(k or 1, 1.35) * .75
                elif k is None and bus not in ("yes", "designated"):
                    continue
                elif t.get("highway") in ("pedestrian", "footway", "path", "cycleway") and bus not in ("yes", "designated"):
                    continue
                elif (t.get("motor_vehicle") or t.get("access") or "") in ("no", "private") and bus not in ("yes", "designated"):
                    continue
                k = k or 1.5
            ns = [(n.ref, (n.lon, n.lat)) for n in w.nodes if n.location.valid()]
            if not any((int(p[0] / RASTER), int(p[1] / RASTER)) in zellen for _, p in ns):
                continue
            ein = t.get("oneway") in ("yes", "1", "true") or t.get("junction") == "roundabout" or t.get("highway") == "motorway"
            if t.get("oneway:bus") == "no" or t.get("oneway:psv") == "no" or "opposite" in (t.get("busway") or "") or tram:
                ein = False
            rueck = t.get("oneway") == "-1"
            for (a, pa), (b, pb) in zip(ns, ns[1:]):
                self.pos[a], self.pos[b] = pa, pb
                l = m(pa, pb)
                if not rueck:
                    self.kante(a, b, l, l * k, w.id)
                if rueck or not ein:
                    self.kante(b, a, l, l * k, -w.id)

    def kante(self, a, b, l, c, weg):
        self.nach[a].append((b, c))
        p, q = self.pos[a], self.pos[b]
        for i in range(int(min(p[0], q[0]) / .002), int(max(p[0], q[0]) / .002) + 1):
            for j in range(int(min(p[1], q[1]) / .002), int(max(p[1], q[1]) / .002) + 1):
                self.gitter[i, j].append((a, b, weg, c))

    def kandidaten(self, p):
        """Strassen beim Halt, je OSM-Weg und Fahrtrichtung das nächste Stück: [(Abstand, a, b, Anteil, Kosten, Punkt)]"""
        i, j, out = int(p[0] / .002), int(p[1] / .002), {}
        kx = math.cos(math.radians(p[1]))
        for x in (i - 1, i, i + 1):
            for y in (j - 1, j, j + 1):
                for a, b, weg, c in self.gitter.get((x, y), ()):
                    pa, pb = self.pos[a], self.pos[b]
                    dx, dy = (pb[0] - pa[0]) * kx, pb[1] - pa[1]
                    n = dx * dx + dy * dy
                    t = min(1, max(0, (((p[0] - pa[0]) * kx) * dx + (p[1] - pa[1]) * dy) / n)) if n else 0
                    q = (pa[0] + t * (pb[0] - pa[0]), pa[1] + t * (pb[1] - pa[1]))
                    d = m(p, q)
                    if d < FANG_M and (weg not in out or d < out[weg][0]):
                        out[weg] = (d, a, b, t, c, q)
        return sorted(out.values())[:16]

    def suche(self, von, ziele, grenze):
        """Günstigste Wege vom Strassenstück «von» zu mehreren Zielstücken -> {ziel: (Kosten, [Knoten])}. Keine Wende auf offener Strecke."""
        _, a, b, t, c, _ = von
        offen = {(z[1], z[2]): z for z in ziele}
        out = {}
        z = offen.get((a, b))
        if z and z[3] >= t:
            out[a, b] = ((z[3] - t) * c, [])
        dist, vor, q = {b: (1 - t) * c}, {}, [((1 - t) * c, b)]
        rest = {k[0] for k in offen}
        while q and rest:
            d, u = heapq.heappop(q)
            if d > dist[u]:
                continue
            if d > grenze:
                break
            if u in rest:
                rest.discard(u)
                for (x, y), z in offen.items():
                    if x == u and (x, y) not in out and not (vor.get(u, a) == y):
                        weg = [u]
                        while weg[-1] in vor:
                            weg.append(vor[weg[-1]])
                        out[x, y] = (d + z[3] * z[4], weg[::-1])
            for v, k in self.nach.get(u, ()):
                if u == b and v == a and len(self.nach[u]) > 1:   # Wende auf offener Strecke nur in Sackgassen
                    continue
                if d + k < dist.get(v, 1e18):
                    dist[v], vor[v] = d + k, u
                    heapq.heappush(q, (d + k, v))
        return out

    def stueck(self, i, j, pts, kand):
        """Kosten und Wege zwischen allen Kandidaten zweier Halte; zuerst eng gesucht, dann weiter. Gleiche Haltepaare nur einmal."""
        key = pts[i], pts[j]
        if key not in self.cache:
            luft = m(*key)
            for grenze in (2.2 * luft + 500, 5 * luft + 4000):
                w = {}
                for n, k in enumerate(kand[i]):
                    x = self.suche(k, kand[j], grenze)
                    for o, z in enumerate(kand[j]):
                        if (z[1], z[2]) in x:
                            w[n, o] = x[z[1], z[2]]
                if w:
                    break
            self.cache[key] = w
        return self.cache[key]

    def linie(self, pts):
        """Fahrweg über alle Halte (Viterbi über die Kandidaten). Nicht erreichbare Halte werden übersprungen, höchstens 15 %."""
        kand = [self.kandidaten(p) for p in pts]
        folge = [i for i, k in enumerate(kand) if k]
        if len(folge) < 2:
            return None
        gut, stufe = [folge[0]], [{n: (2 * k[0], None, None) for n, k in enumerate(kand[folge[0]])}]
        for j in folge[1:]:
            neu = {}
            for (n, o), (c, weg) in self.stueck(gut[-1], j, pts, kand).items():
                if n in stufe[-1]:
                    x = stufe[-1][n][0] + c + 2 * kand[j][o][0]
                    if o not in neu or x < neu[o][0]:
                        neu[o] = (x, n, weg)
            if neu:
                gut.append(j)
                stufe.append(neu)
            elif len(gut) == 1:      # schon der erste Halt führt nirgends hin: mit dem nächsten neu anfangen
                gut, stufe = [j], [{n: (2 * k[0], None, None) for n, k in enumerate(kand[j])}]
        if len(gut) < 2 or len(gut) < .85 * len(pts) - 1:
            return None
        o = min(stufe[-1], key=lambda k: stufe[-1][k][0])
        teile = []
        for s in range(len(stufe) - 1, 0, -1):
            _, n, weg = stufe[s][o]
            teile.append([kand[gut[s - 1]][n][5]] + [self.pos[x] for x in weg] + [kand[gut[s]][o][5]])
            o = n
        cs = []
        for t in teile[::-1]:
            for c in t:
                if not cs or m(cs[-1], c) > .3:
                    cs.append(c)
        return cs


def zwischenpunkte(pfad="config/zusatzlinien.json"):
    """Vorgegebene Zwischenpunkte der Zusatzlinien -> {(Betreiber, Halt, nächster Halt): [(lon, lat)]}"""
    if not pathlib.Path(pfad).exists():
        return {}
    Z = json.load(open(pfad, encoding="utf-8"))
    return {(b, f"{Z['halte'][b]['ort']}, {w['von']}", f"{Z['halte'][b]['ort']}, {w['nach']}"): [(x, y) for y, x in w["ueber"]] for b, ws in Z.get("wege", {}).items() for w in ws}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("network")
    ap.add_argument("muster")
    ap.add_argument("pbf")
    ap.add_argument("--betreiber", default="config/betreiber.json")
    ap.add_argument("--bericht")
    ap.add_argument("--bbox", help="S,W,N,E: nur Linien, die ganz darin liegen (Test)")
    a = ap.parse_args()
    net = TransitRouteNetwork.load(a.network)
    alias = load_aliases(a.betreiber)
    M = json.load(gzip.open(a.muster, "rt", encoding="utf-8"))
    H = [((h[2], h[1]), worte(h[0]), h[0], h[3] if len(h) > 3 else 1) for h in M["halte"]]
    box = tuple(map(float, a.bbox.split(","))) if a.bbox else None

    osm = collections.defaultdict(list)      # (Art, Betreiber) -> [(rid, Nummern, Halte)]
    for rid, r in net.routes.items():
        art = MODES.get(r.route_type)
        if art in ("bus", "tram") and r.geometry is not None:
            osm[art, canonical(r.operator or r.network or "", alias)].append((rid, nummern_osm(r), [(s.lon, s.lat, worte(s.name)) for s in r.stops or [] if s.role != "ende"]))
    je_nr = collections.defaultdict(list)
    for (art, _), xs in osm.items():
        for x in xs:
            for n in x[1]:
                je_nr[art, n].append(x)
    fpl = collections.defaultdict(list)
    for nr, art, wer, desc, _, folge, w in M["muster"]:
        if art in ("bus", "tram") and nummer(nr) and desc != "EV" and "ersatzverkehr" not in wer.lower():
            fpl[art, canonical(wer, alias), nr].append((desc, folge, sum(w[1:12:2]) + sum(w[6:8]) + w[9] + w[11] + w[13] + sum(w[14:16])))
    ruf = {}
    for k, ms in fpl.items():
        fpl[k], ruf[k] = nur_bestellung(ms)
    ersetzt, neu, weg, nur_osm, bericht = {}, {}, {}, [], []
    ort = lambda r: r.geometry.centroid.coords[0]
    for (art, wer, nr), ms in fpl.items():
        folgen = [h for f, _ in ms for h in f]
        if sum(H[h][3] for h in folgen) < .6 * len(folgen) or not osm.get((art, wer)) and sum(k for _, k in ms) < MIN_KURSE:
            continue      # Ausland, oder Betreiber ohne Linie in OSM und fast ohne Kurse
        if box and not all(box[1] < H[h][0][0] < box[3] and box[0] < H[h][0][1] < box[2] for h in folgen):
            continue
        # Dieselbe Nummer gibt es bei einem Betreiber mehrmals (Postauto 631): nur Varianten in der Nähe
        rel = [x for x in osm[art, wer] if nummer(nr) in x[1] and any(m(s, H[h][0]) < 3000 for s in x[2][::3] for h in set(folgen[::5]))]
        # Dieselbe Linie unter einem anderen Betreibernamen (M19: OSM «Moonliner», Fahrplan Bernmobil): gleiche Nummer, gleiche Halte
        orte = [H[h][0] for h in set(folgen)]
        for x in je_nr.get((art, nummer(nr)), ()):
            if x not in rel and x[2] and sum(any(m(s, p) < 200 for p in orte) for s in x[2]) >= .6 * len(x[2]):
                rel.append(x)
        ges = sum(k for _, k in ms) or 1
        gut = 0
        weglinie = unary_union([net.routes[x[0]].geometry for x in rel]) if rel else None
        am_weg = {h: weglinie is not None and weglinie.distance(Point(H[h][0])) < WEG_NAH for h in set(folgen)}
        for f, k in ms:
            fo = [(None, *H[h][:2]) for h in f]
            if sum(am_weg[h] for h in f) >= .9 * len(f) or any(deckt(x[2], fo) >= TREFFER for x in rel):
                gut += k
        if gut / ges >= DECKUNG:
            continue
        if ruf[art, wer, nr] and (rel or flaeche(ms, lambda h: H[h][2])):      # in OSM gezeichnete Rufbusse bleiben, wie sie sind
            if not rel:
                bericht.append((wer, nr, "nicht gezeichnet (Rufbus in der Fläche)", 0, ms))
            continue
        (ersetzt if rel else neu)[art, wer, nr] = ([x[0] for x in rel], ms, gut / ges)
    # Netzumbau: Linien des Betreibers, die der Fahrplan nicht mehr kennt
    je = collections.defaultdict(list)
    for (art, wer, nr), (_, ms, _) in [*ersetzt.items(), *neu.items()]:
        if not nummer(nr).startswith("N"):
            je[art, wer].append(H[ms[0][0][len(ms[0][0]) // 2]][0])
    for (art, wer), rs in osm.items():
        kennt = collections.defaultdict(list)
        for (x, y, nr), ms in fpl.items():
            if (x, y) == (art, wer):
                kennt[nummer(nr)] += [H[h][0] for f, _ in ms for h in f[::4]]
        if not kennt:
            continue
        for rid, ns, _ in rs:
            o = ort(net.routes[rid])
            if not any(m(o, p) < 15000 for n in ns for p in kennt.get(n, ())):
                nah = sum(m(o, p) < 12000 for p in je[art, wer])
                (weg.setdefault((art, wer), []) if nah >= UMBAU and nah >= .3 * len({n for n in kennt}) else nur_osm).append(rid)
    print(f"Fahrplan ↔ OSM: {len(neu)} Linien fehlen in OSM, {len(ersetzt)} veraltet; Netzumbau bei {[k[1] for k in weg]}")

    # Strassen rund um die gebrauchten Haltefolgen
    nr_neu, namen = -1_000_000, collections.Counter()
    for t in ("bus", "tram"):
        auftrag = [(k, v) for k, v in [*ersetzt.items(), *neu.items()] if k[0] == t]
        if not auftrag:
            continue
        zellen = set()
        for _, (_, ms, _) in auftrag:
            for f, _ in ms:
                for x, y in zip(f, f[1:]):
                    p, q = H[x][0], H[y][0]
                    n = int(max(abs(p[0] - q[0]), abs(p[1] - q[1])) / RASTER * 2) + 1
                    for k in range(n + 1):
                        i, j = int((p[0] + (q[0] - p[0]) * k / n) / RASTER), int((p[1] + (q[1] - p[1]) * k / n) / RASTER)
                        zellen.update((i + dx, j + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1))
        S = Strassen(a.pbf, zellen, t == "tram")
        ueber = zwischenpunkte()
        print(f"  {t}: {len(auftrag)} Linien, Strassennetz {len(S.pos)} Punkte", flush=True)
        for (art, wer, nr), (rel, ms, q) in sorted(auftrag, key=lambda x: (x[0][1], nummer(x[0][2]))):
            wahl, da = [], set()
            for f, k in sorted(ms, key=lambda x: -x[1]):
                paare = set(zip(f, f[1:]))
                if wahl and (k < max(MIN_KURSE, .06 * wahl[0][1]) or len(paare - da) == 0):   # bringt keine neue Strecke
                    continue
                da |= paare
                wahl.append((f, k))
            gebaut = []
            for f, k in wahl[:12]:
                pts = [H[f[0]][0]]
                for x, y in zip(f, f[1:]):
                    pts += [*ueber.get((wer, H[x][2], H[y][2]), ()), H[y][0]]
                cs = S.linie(pts)
                if cs and len(cs) > 1:
                    gebaut.append((f, cs))
            if not gebaut or len(gebaut) < .5 * len(wahl[:12]):
                bericht.append((wer, nr, "kein Fahrweg gefunden", q, ms))
                continue
            for r in rel:
                net.routes.pop(r, None)
            for f, cs in gebaut:
                nr_neu -= 1
                st = [TransitStop(osm_id=nr_neu * 1000 - i, lat=H[h][0][1], lon=H[h][0][0], name=re.sub(r"^[^,]+, ", "", H[h][2]), role="fahrplan") for i, h in enumerate(f)]
                net.routes[nr_neu] = TransitRoute(relation_id=nr_neu, route_type=art, ref=nr, operator=wer, stops=st, geometry=LineString(cs),
                                                  name=f"{'Bus' if art == 'bus' else 'Tram'} {nr}: {H[f[0]][2]} → {H[f[-1]][2]}", from_name=H[f[0]][2], to_name=H[f[-1]][2])
            namen[wer] += 1
            bericht.append((wer, nr, "ersetzt (OSM veraltet)" if rel else "neu (fehlt in OSM)", q, ms))
    for (art, wer), rs in weg.items():
        for rid in rs:
            r = net.routes.pop(rid, None)
            if r:
                bericht.append((wer, r.ref, "entfernt (im Fahrplan nicht mehr vorhanden)", 0, None))
    net.save(a.network)
    print("Aus dem Fahrplan: " + ", ".join(f"{k} {v}" for k, v in namen.most_common()))
    if a.bericht:
        z = ["# Linien aus dem Fahrplan statt aus OSM", "", "Automatisch erzeugt von `pipeline/fahrplan_linien.py`. Hilft beim Nachführen in OSM: Sobald dort die neue Linienführung",
             "steht, gilt wieder OSM.", "", "| Betreiber | Linie | Was | Kurse, die OSM abdeckt | Häufigster Verlauf |", "|---|---|---|---|---|"]
        gesehen = set()
        for wer, nr, was, q, ms in sorted(bericht, key=lambda x: (x[0], nummer(x[1] or ""), x[2])):
            if (wer, nr, was) in gesehen:
                continue
            gesehen.add((wer, nr, was))
            f = max(ms, key=lambda x: x[1])[0] if ms else None
            z.append(f"| {wer} | {nr} | {was} | {f'{q:.0%}' if ms else '–'} | {f'{H[f[0]][2]} – {H[f[-1]][2]}' if f else ''} |")
        z += ["", "## Nur in OSM", "", "Diese Linien kennt der Fahrplan an diesem Ort nicht. Sie bleiben auf der Karte.", ""]
        z += sorted({f"- {canonical(net.routes[r].operator or net.routes[r].network or '', alias)} {net.routes[r].ref}: {net.routes[r].name or ''}" for r in nur_osm if r in net.routes})
        pathlib.Path(a.bericht).write_text("\n".join(z) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
