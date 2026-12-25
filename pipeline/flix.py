"""Flix-Linien mit Halt in der Schweiz aus dem Flix-Fahrplan, eigener Teil «flix» der Karte.

Aufruf:
    python pipeline/flix.py --gtfs data/raw/flix.zip --pbf data/raw/flix.osm.pbf --loom-bin tools/loom-bin

OSM kennt die Flix-Linien nur zum Teil und oft veraltet, darum gilt hier der Fahrplan (GTFS Europa von Flix, ODbL). Sein Fahrweg
(shapes.txt) hat nur alle paar hundert Meter einen Punkt und stellenweise Lücken. Wir legen ihn deshalb auf die OSM-Strassen: So liegen
alle Linien auf der Autobahn genau übereinander, und LOOM legt sie nebeneinander. Gezeichnet wird bis zum Rand der Karte.
Für die Kurse (takt.py) bekommt jede Fahrt am Kartenrand einen gedachten Halt mit dem Namen ihres fernen Endes.
"""
import argparse
import collections
import csv
import gzip
import io
import json
import math
import pathlib
import re
import subprocess
import sys
import time
import zipfile

from shapely.geometry import LineString, Point
from transitforge import TransitRouteNetwork
from transitforge.dataclasses import TransitRoute, TransitStop

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import run_regions  # noqa: E402
import fahrplan_linien  # noqa: E402
from fahrplan_linien import RASTER, Strassen, m  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]
TEIL = {"id": "flix", "name": "Flix (Fernbusse)", "art": "strasse", "guertel": True}      # guertel: eigener Ablauf, siehe run_regions.py
LINK, LUECKE_M, MIN_ANTEIL = "https://www.flixbus.ch/", 5000, .05


class Netz(Strassen):
    """Fernbusse: Autobahn vor Landstrasse; der Fahrweg ist bekannt, also genügen wenige Strassen nahe am Punkt und kurze Umwege"""
    def __init__(self, pbf, zellen):
        # nennt Flix keinen Fahrweg, zählt die Fahrzeit: Zürich–Gotthard über den Seelisberg, nicht über die Axenstrasse
        fahrplan_linien.KLASSE.update(motorway=.5, motorway_link=.7, trunk=1.15, trunk_link=1.15, primary=1.25, primary_link=1.25, secondary=1.35,
                                      secondary_link=1.35, tertiary=1.5, tertiary_link=1.5)
        super().__init__(pbf, zellen, False)

    def kandidaten(self, p):
        fahrplan_linien.FANG_M = 130
        k = super().kandidaten(p)[:6]
        if k:
            return k
        i, j = int(p[0] / .002), int(p[1] / .002)          # Busbahnhof abseits der grossen Strassen: nächste Strasse bis gut 1 km
        for ring in range(1, 9):
            ort = [self.pos[z[0]] for x in range(i - ring, i + ring + 1) for y in range(j - ring, j + ring + 1)
                   if max(abs(x - i), abs(y - j)) == ring for z in self.gitter.get((x, y), ())]
            if ort:
                return super().kandidaten(min(ort, key=lambda q: m(p, q)))[:6]
        return []

    def stueck(self, i, j, pts, kand):
        key = pts[i], pts[j]
        if key not in self.cache:
            luft, w = m(*key), {}
            for grenze in (1.3 * luft + 300, 2 * luft + 2500):
                for n, k in enumerate(kand[i][:4 if luft > 8000 else 6]):
                    for o, x in self.suche(k, kand[j], grenze).items():
                        w.update({(n, q): x for q, z in enumerate(kand[j]) if (z[1], z[2]) == o})
                if w:
                    break
            self.cache[key] = w
        return self.cache[key]


def lesen(pfad):
    """GTFS auf die Buslinien mit Halt in der Schweiz kürzen -> (Halte, Linien, Fahrten {Haltefolge, shape}, shapes)"""
    z = zipfile.ZipFile(pfad)
    rd = lambda n: csv.DictReader(io.TextIOWrapper(z.open(n), "utf-8-sig"))
    halt = {s["stop_id"]: (float(s["stop_lon"]), float(s["stop_lat"]), re.sub(r"\s+", " ", s["stop_name"]).strip(), s.get("stop_timezone") == "Europe/Zurich")
            for s in rd("stops.txt") if (s["stop_lat"] or "").strip()}
    bus = {r["route_id"]: r for r in rd("routes.txt") if r["route_type"] in ("3", "200")}
    trips = {t["trip_id"]: t for t in rd("trips.txt") if t["route_id"] in bus}
    folge = collections.defaultdict(list)
    for s in rd("stop_times.txt"):
        if s["trip_id"] in trips and s["stop_id"] in halt:
            folge[s["trip_id"]].append((int(s["stop_sequence"]), s["stop_id"]))
    ch = {trips[t]["route_id"] for t, f in folge.items() if any(halt[h][3] for _, h in f)}
    trips = {i: t for i, t in trips.items() if t["route_id"] in ch}
    fahrt = {i: (t["route_id"], t.get("shape_id") or "", tuple(h for _, h in sorted(folge[i]))) for i, t in trips.items()}
    brauch, sh = {f[1] for f in fahrt.values()}, collections.defaultdict(list)
    for s in rd("shapes.txt"):
        if s["shape_id"] in brauch:
            sh[s["shape_id"]].append((int(s["shape_pt_sequence"]), float(s["shape_pt_lon"]), float(s["shape_pt_lat"])))
    return halt, {r: bus[r] for r in ch}, fahrt, {k: [p[1:] for p in sorted(v)] for k, v in sh.items()}


def kuerzen(quelle, ziel, trips, halte):
    """Kleines GTFS nur mit diesen Fahrten, für gtfs_muster.py"""
    a = zipfile.ZipFile(quelle)
    dienste = {t["service_id"] for t in csv.DictReader(io.TextIOWrapper(a.open("trips.txt"), "utf-8-sig")) if t["trip_id"] in trips}
    nur = {"agency.txt": None, "routes.txt": None, "stops.txt": ("stop_id", halte), "trips.txt": ("trip_id", trips), "stop_times.txt": ("trip_id", trips),
           "calendar.txt": ("service_id", dienste), "calendar_dates.txt": ("service_id", dienste)}
    with zipfile.ZipFile(ziel, "w", zipfile.ZIP_DEFLATED) as z:
        for n, f in nur.items():
            if n in a.namelist():
                q, b = csv.DictReader(io.TextIOWrapper(a.open(n), "utf-8-sig")), io.StringIO()
                w = csv.DictWriter(b, q.fieldnames)
                w.writeheader()
                w.writerows(x for x in q if not f or x[f[0]] in f[1])
                z.writestr(n, b.getvalue())


def im_rechteck(p, bb):
    return bb[0] <= p[1] <= bb[2] and bb[1] <= p[0] <= bb[3]


def fahrweg(orte, shape):
    """Punkte des Fahrwegs von Halt zu Halt. Berührt er einen Halt nicht oder macht er dazwischen wilde Sprünge (kommt in den Daten
    vor), gilt für dieses Stück die direkte Verbindung; den Weg suchen wir dann auf den Strassen."""
    out, i, wo = [], 0, []
    for h in orte:                                  # nächster Punkt des Fahrwegs, in Fahrtrichtung
        k = min(range(i, len(shape)), key=lambda j: m(shape[j], h), default=None)
        if k is not None and m(shape[k], h) > 3000:
            k = None
        wo.append(k)
        i = k if k is not None else i
    for j, h in enumerate(orte):
        if j and wo[j - 1] is not None and wo[j] is not None:
            ps = shape[wo[j - 1]:wo[j] + 1]
            if sum(m(p, q) for p, q in zip(ps, ps[1:])) < 1.8 * m(orte[j - 1], h) + 15000:
                out += ps
        if not out or m(out[-1], h) > 60:
            out.append(h[:2])
    return out


def zellen(ps):
    """Rasterzellen, deren Strassen gebraucht werden: entlang des Wegs, bei Lücken grosszügig rundherum (der Weg führt um Seen und Berge)"""
    from guertel import umgebung
    z = umgebung(ps)
    for p, q in zip(ps, ps[1:]):
        if (l := m(p, q)) > 3000:
            r = min(25000, .25 * l) / 1000
            for i in range(int((min(p[0], q[0]) - r / 76) / RASTER), int((max(p[0], q[0]) + r / 76) / RASTER) + 1):
                for j in range(int((min(p[1], q[1]) - r / 111) / RASTER), int((max(p[1], q[1]) + r / 111) / RASTER) + 1):
                    if LineString([(p[0] * 76, p[1] * 111), (q[0] * 76, q[1] * 111)]).distance(Point(i * RASTER * 76, j * RASTER * 111)) < r:
                        z.add((i, j))
    return z


def duenner(ps):
    """Jeden zweiten Punkt weglassen, aber bei allen Linien dieselben: gemeinsame Stücke werden so nur einmal gesucht"""
    return [p for i, p in enumerate(ps) if i in (0, len(ps) - 1) or round((p[0] + p[1]) * 1e5) % 2 or m(ps[i - 1], ps[i + 1]) > 1500]


def rand(cs, bb):
    """Erster Punkt eines Wegs innerhalb der Karte"""
    return next((p[0], p[1]) for p in cs if im_rechteck(p, bb))


def am_rand(a, b, bb):
    """Punkt auf der Strecke von a (drinnen) nach b (draussen), kurz hinter dem Rand der Karte"""
    lo, hi = 0.0, 1.0
    for _ in range(30):
        t = (lo + hi) / 2
        if im_rechteck((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])), bb):
            lo = t
        else:
            hi = t
    t = min(1, hi + 500 / max(500, m(a, b)))
    return (round(a[0] + t * (b[0] - a[0]), 6), round(a[1] + t * (b[1] - a[1]), 6))


AUSGANG = []      # wo Flix-Linien mit bekanntem Fahrweg über den Kartenrand fahren


def ausgaenge(shapes, bb):
    for ps in shapes.values():
        for p, q in zip(ps, ps[1:]):
            if im_rechteck(p, bb) != im_rechteck(q, bb) and m(p, q) < 3000:
                a, b = (p, q) if im_rechteck(p, bb) else (q, p)
                if all(m(b, x) > 1000 for x in AUSGANG):
                    AUSGANG.append(b)


def hinaus(a, b, bb):
    """[Punkte] von a (drinnen) Richtung b (draussen) bis hinter den Rand. Bei einer Lücke über den Rand hinweg: dort hinaus, wo der
    Umweg über eine bekannte Ausfahrt am kleinsten ist"""
    if m(a, b) > 3000 and AUSGANG:
        return [min(AUSGANG, key=lambda x: m(a, x) + m(x, b))]
    return [am_rand(a, b, bb)]


def zuschneiden(ps, bb):
    """Teilfolgen innerhalb des Rechtecks, mit etwas Überstand, den tf2loom.py abschneidet. Der nächste Punkt draussen kann bei einer
    Lücke im Fahrweg Hunderte Kilometer weit weg sein, darum nur bis kurz hinter den Rand."""
    teile, akt = [], []
    for i, p in enumerate(ps):
        if im_rechteck(p, bb):
            if not akt and i:
                akt += hinaus(p, ps[i - 1], bb)
            akt.append(p)
        elif akt:
            teile.append(akt + hinaus(akt[-1], p, bb))
            akt = []
    return teile + ([akt] if akt else [])


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--gtfs", required=True)
    ap.add_argument("--pbf", required=True, help="Strassen im ganzen Kartenrechteck")
    ap.add_argument("--loom-bin", required=True)
    ap.add_argument("--work", default="data/work/flix")
    ap.add_argument("--teile", default="web/data/teile")
    a = ap.parse_args()
    work, base = pathlib.Path(a.work), pathlib.Path(a.teile)
    work.mkdir(parents=True, exist_ok=True)
    bb = json.load(open(ROOT / "config/teilregionen.json", encoding="utf-8"))["bbox"]
    halt, linien, fahrt, shapes = lesen(a.gtfs)
    idx = json.load(open(base / "index.json", encoding="utf-8"))
    vorher = next((t["linien"] for t in idx["teile"] if t["id"] == TEIL["id"]), 0)
    if len(linien) < .6 * vorher:
        sys.exit(f"Nur {len(linien)} Flix-Linien statt {vorher}: der bisherige Stand bleibt.")

    # ---------- Varianten je Linie, häufigste zuerst; Fahrweg im Rechteck ----------
    var = collections.defaultdict(collections.Counter)
    for r, sh, f in fahrt.values():
        var[r][sh, f] += 1
    ausgaenge(shapes, bb)
    print(len(AUSGANG), "Ausfahrten am Kartenrand")
    wege, z = {}, collections.Counter()                      # (shape, Haltefolge) -> [Punktfolge]
    for r, vs in var.items():
        for (sh, f), n in vs.most_common():
            ps = fahrweg([halt[h] for h in f], shapes.get(sh, []))
            wege[sh, f] = zuschneiden(ps, bb)
            z["mit Lücke im Fahrweg"] += any(m(p, q) > LUECKE_M for t in wege[sh, f] for p, q in zip(t, t[1:]))
    print(f"{len(linien)} Linien, {len(fahrt)} Fahrten, {len(wege)} Varianten", dict(z), flush=True)
    S = Netz(a.pbf, set().union(*(zellen(t) for ts in wege.values() for t in ts)))
    print(f"Strassennetz: {len(S.pos)} Punkte", flush=True)

    # ---------- auf die Strassen legen ----------
    cache, fehlt = {}, []

    def pruefen(s):
        cs = S.linie(duenner(s))
        erlaubt = 2000 + sum((1.25 if l < 3000 else 2.2) * l for l in (m(p, q) for p, q in zip(s, s[1:])))      # über Lücken sind Pässe viel länger
        gut = cs and len(cs) > 1 and sum(m(p, q) for p, q in zip(cs, cs[1:])) < erlaubt and m(cs[0], s[0]) < 500 and m(cs[-1], s[-1]) < 500
        return cs if gut else None

    def auf_strasse(t):
        """In einem Stück; geht das nicht auf, in immer kürzeren Stücken. Wo kein passender Weg da ist, gilt der Fahrweg von Flix"""
        t = tuple(t)
        if t not in cache:
            cache[t] = pruefen(t)
            if not cache[t] and len(t) > 2:
                h = len(t) // 2
                if len(t) > 6 and max(m(p, q) for p, q in zip(t, t[1:])) > 3000:      # an der grössten Lücke teilen
                    h = max(range(1, len(t) - 1), key=lambda i: max(m(t[i - 1], t[i]), m(t[i], t[i + 1])))
                cache[t] = auf_strasse(t[:h + 1]) + auf_strasse(t[h:])[1:]
            elif not cache[t]:
                cache[t] = list(t)
                z["Stücke ohne Strasse"] += 1
                z["davon km"] += m(*t) / 1000
                if m(*t) > 3000:
                    fehlt.append(f"{m(*t) / 1000:.1f} km {t[0]} {t[1]} Strassen am Ende: {len(S.kandidaten(t[0]))}/{len(S.kandidaten(t[1]))}")
        return cache[t]

    def halte_auf(cs, folge):
        """Halte auf den gezeichneten Weg gesetzt (der Busbahnhof liegt oft abseits der grossen Strassen); am Kartenrand ein namenloser Halt"""
        kx = math.cos(math.radians(cs[0][1]))
        g, st = LineString([(x * kx, y) for x, y in cs]), []
        for h in folge:
            p = Point(halt[h][0] * kx, halt[h][1])
            if im_rechteck(halt[h], bb) and g.distance(p) * 111000 < 1500:
                q = g.interpolate(g.project(p))
                st.append((q.x / kx, q.y, halt[h][2]))
        if not im_rechteck(cs[0], bb):
            st.insert(0, (*rand(cs, bb), ""))
        if not im_rechteck(cs[-1], bb):
            st.append((*rand(cs[::-1], bb), ""))
        return st

    net, nr, enden = {}, -3_000_000, collections.defaultdict(set)
    t0 = time.time()
    for k, (r, vs) in enumerate(var.items()):
        if k % 10 == 0:
            print(f"  {k} Linien, {time.time() - t0:.0f} s, {len(S.cache)} Stücke", flush=True)
        ref = re.sub(r"^Flix\s*Bus\s*", "", linien[r]["route_short_name"], flags=re.I).strip()
        gez, meist, gegen, versuch = set(), max(vs.values()), {f for _, f in vs}, False
        reihe = [(*k, n) for k, n in vs.most_common()]
        for sh, f, n in reihe + reihe[:1]:                  # Notnagel: gar nichts gezeichnet, dann doch die häufigste
            letzte = gez == set() and (sh, f, n) == reihe[0] and versuch
            versuch = True
            drin = [h for h in f if im_rechteck(halt[h], bb)]
            paare = {frozenset(x) for x in zip(drin, drin[1:])} or {frozenset(drin)}      # Hin- und Rückfahrt: eine genügt
            # alle Linien in derselben Himmelsrichtung zeichnen, damit sie auf derselben Fahrbahn liegen
            um = wege[sh, f] and (lambda a, b: (a[0] + a[1]) > (b[0] + b[1]))(wege[sh, f][0][0], wege[sh, f][-1][-1]) and tuple(reversed(f)) in gegen
            if um and not letzte or gez and (n < MIN_ANTEIL * meist or not paare - gez):      # um: die Gegenrichtung kommt auch noch
                continue
            for t in wege[sh, f]:
                if len(t) < 2:
                    continue
                nr -= 1
                cs = auf_strasse(t)
                if not any(im_rechteck(p, bb) for p in cs):
                    continue
                gez |= paare
                st = [TransitStop(osm_id=nr * 1000 - i, lat=y, lon=x, name=n_, role="fahrplan") for i, (x, y, n_) in enumerate(halte_auf(cs, f))]
                enden[ref].update((round(halt[h][1], 4), round(halt[h][0], 4), halt[h][2]) for h in (f[0], f[-1]))
                net[nr] = TransitRoute(relation_id=nr, route_type="bus", ref=ref, operator="Flixbus", stops=st, geometry=LineString(cs),
                                       name=f"Flixbus {ref}: {halt[f[0]][2]} → {halt[f[-1]][2]}", from_name=halt[f[0]][2], to_name=halt[f[-1]][2])
        if ref not in {x.ref for x in net.values()}:
            print(f"   {ref}: nicht gezeichnet", [(len(sh), len(shapes.get(sh, [])), [halt[h][2][:12] for h in f], wege[sh, f]) for sh, f in list(vs)[:3]])
    print("Verlauf:", dict(z), flush=True)
    pkl = work / "network.pkl"
    TransitRouteNetwork(routes=net).save(str(pkl))

    # ---------- LOOM, Teil eintragen ----------
    d = base / TEIL["id"]
    d.mkdir(parents=True, exist_ok=True)
    b = argparse.Namespace(network=str(pkl), pbf=a.pbf, farben=str(ROOT / "config/farben.json"), betreiber=str(ROOT / "config/betreiber.json"))
    _, n_ab, feats, lines = run_regions.rechne({"id": "flix", "bbox": bb, "topo_d": 40, "topo_smooth": 5, "modes": "bus", "loom_methode": "greedy", "verschmelzen": True}, d, b, work, pathlib.Path(a.loom_bin))
    for L in lines.values():
        L.update(link=LINK, verlauf="Fahrplan von Flix", enden=sorted(map(list, enden[L["label"]])))
    (d / "luecken.txt").write_text(f"{dict(z)}\n" + "\n".join(sorted(fehlt)) + "\n", encoding="utf-8")
    json.dump(lines, open(d / "lines.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    e, neu = run_regions.teil_eintrag(TEIL, len(lines), n_ab, feats, lines)
    idx["teile"] = [x for x in idx["teile"] if x["id"] != TEIL["id"]] + [e]
    suche = [x for x in json.load(open(base / "suche.json", encoding="utf-8")) if x["t"] != TEIL["id"]] + neu
    json.dump(idx, open(base / "index.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    json.dump(suche, open(base / "suche.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    kurse(a.gtfs, work, d / "muster.json.gz", halt, fahrt, wege, bb, feats)


def kurse(gtfs, work, ziel, halt, fahrt, wege, bb, feats):
    """Fahrtmuster wie bei allen Fahrplänen, danach auf das Kartenrechteck gekürzt, mit gedachten Halten am Rand"""
    klein, voll = work / "flix_ch.zip", work / "muster.json.gz"
    kuerzen(gtfs, klein, fahrt, {h for _, _, f in fahrt.values() for h in f})
    subprocess.run([sys.executable, str(ROOT / "pipeline/gtfs_muster.py"), str(klein), str(voll)], check=True)
    M = json.load(gzip.open(voll, "rt", encoding="utf-8"))
    sauber = lambda n: re.sub(r"\s+", " ", n).strip()
    knoten = collections.defaultdict(set)      # Linie -> Knoten auf der Karte: dorthin kommen die Halte, sonst findet takt.py sie nicht
    kn = {f["properties"]["id"]: tuple(f["geometry"]["coordinates"]) for f in feats if f["geometry"]["type"] == "Point"}
    for f in feats:
        for x in f["properties"].get("lines") or ():
            knoten[x["label"]].update((kn[f["properties"]["from"]], kn[f["properties"]["to"]]))
    weg_zu = {}
    for (sh, f), ts in wege.items():
        weg_zu.setdefault(tuple(sauber(halt[h][2]) for h in f), ts)
    halte, nr, muster, ohne = [], {}, [], 0

    def dazu(name, lat, lon):
        k = (name, round(lat, 5), round(lon, 5))
        if k not in nr:
            nr[k] = len(halte)
            halte.append([name, round(lat, 5), round(lon, 5), 0])
        return nr[k]

    for ref, mo, wer, desc, lang, folge, w in M["muster"]:
        H = [M["halte"][h] for h in folge]
        namen = [sauber(h[0]) for h in H]
        ref = re.sub(r"^Flix\s*Bus\s*", "", ref, flags=re.I).strip()
        auf = lambda x, y, weit: min((q for q in knoten[ref] if m(q, (x, y)) < weit), key=lambda q: m(q, (x, y)), default=(x, y))
        ts = weg_zu.get(tuple(namen))
        innen = [k for k, h in enumerate(H) if im_rechteck((h[2], h[1]), bb)]
        if not ts or not innen:
            ohne += 1
            continue
        neu = [dazu(namen[k], *auf(H[k][2], H[k][1], 2000)[::-1]) for k in innen]
        if innen[0] > 0:
            p = auf(*ts[0][0][:2], 9000)
            neu.insert(0, dazu(namen[0], p[1], p[0]))
        if innen[-1] < len(H) - 1:
            p = auf(*ts[-1][-1][:2], 9000)
            neu.append(dazu(namen[-1], p[1], p[0]))
        muster.append([ref, mo, "Flixbus", desc, lang, neu, w])
    with gzip.GzipFile(ziel, "wb", mtime=0) as fh:
        fh.write(json.dumps({"halte": halte, "muster": muster}, ensure_ascii=False, separators=(",", ":")).encode())
    print(f"   Kurse: {len(muster)} Muster, {len(halte)} Halte, {ohne} ohne Weg")


if __name__ == "__main__":
    main()
