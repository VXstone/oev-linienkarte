"""Grenzgürtel: Linien im Ausland nahe der Schweizer Grenze (config/guertel.json).

Aufruf:
    python pipeline/guertel.py jurabogen --pbf data/raw/guertel.osm.pbf --gtfs data/raw/guertel --loom-bin tools/loom-bin

--gtfs: Ordner mit <id>.zip je Fahrplan aus der Konfiguration. Quellen, in dieser Reihenfolge:
1. Fahrplan des Betreibers (GTFS). Der Fahrweg steht dort in shapes.txt, aber je Betreiber etwas anders gezeichnet. Darum legen wir ihn
   auf die OSM-Strassen: Alle paar hundert Meter ein Punkt des Fahrwegs, dazwischen der günstigste Weg. So liegen Linien
   verschiedener Betreiber auf derselben Strasse genau übereinander, und LOOM legt sie nebeneinander.
2. OSM für Netze ohne offenen Fahrplan (Ortsnetz Pontarlier) und für die Regionalzüge.
Ergebnis: zwei Teile, <id> (Bus, Tram) und <id>-bahn, je mit eigenem muster.json.gz (Kurse, siehe takt.py).
"""
import argparse
import collections
import csv
import datetime as dt
import gzip
import io
import json
import math
import pathlib
import re
import subprocess
import sys
import zipfile

import osmium
from shapely.geometry import LineString, MultiLineString, Point
from transitforge import TransitRouteNetwork
from transitforge.dataclasses import TransitRoute, TransitStop

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import fahrplan_linien  # noqa: E402
import grenze  # noqa: E402
import run_regions  # noqa: E402
from fahrplan_linien import RASTER, Strassen, m, nummer  # noqa: E402
from gtfs_muster import art  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCHRITT_M, MIN_ANTEIL = 350, .05


class Guertel:
    """Liegt ein Punkt im Gürtel? Bis km von der Grenze, oder bei einer grösseren Stadt, die nicht viel weiter weg ist."""
    def __init__(self, g, pbf):
        self.g, self.stadt, self.cache = g, [], {}
        for o in osmium.FileProcessor(pbf, osmium.osm.NODE).with_filter(osmium.filter.KeyFilter("place")):
            if o.tags.get("place") in ("city", "town") and grenze.guertel(o.lon, o.lat) == g["id"]:
                d, n = grenze.km(o.lon, o.lat), int(re.sub(r"\D", "", o.tags.get("population") or "") or 0)
                if g["km"] - 3 < d <= g["stadt_km"] and n >= g.get("stadt_einwohner", 0):
                    self.stadt.append((o.lon, o.lat, o.tags.get("name"), round(d)))
        print("Städte am Rand, die ganz mitkommen:", ", ".join(f"{s[2]} ({s[3]} km)" for s in self.stadt))

    def __call__(self, p):
        if p not in self.cache:
            self.cache[p] = grenze.guertel(*p) == self.g["id"] and (
                grenze.km(*p) <= self.g["km"] or any(m(p, s[:2]) < self.g["stadt_umkreis_km"] * 1000 for s in self.stadt))
        return self.cache[p]

    def zustaendig(self, orte):
        """Mindestens zwei Halte im Gürtel, und kein anderer Gürtel hat mehr von dieser Linie"""
        if sum(map(self, orte)) < 2:
            return False
        z = collections.Counter(filter(None, (grenze.guertel(*p) for p in orte)))
        return z[self.g["id"]] == max(z.values())


class Schon:
    """Linien der Schweizer Teile: Was dort schon gezeichnet ist, kommt nicht nochmals. Linien, die fast ganz in einem Gürtel
    fahren, zählen nicht, sie wechseln beim nächsten Schweizer Lauf hierher (Regel in config/teilregionen.json)."""
    def __init__(self, base):
        self.je = collections.defaultdict(list)
        for f in sorted(base.glob("*/loom.json")):
            if f.parent.name in grenze.GUERTEL or f.parent.name.removesuffix("-bahn") in grenze.GUERTEL or f.parent.name in ("seil", "fernbus", "flix"):
                continue
            L, geo = json.load(open(f.parent / "lines.json", encoding="utf-8")), collections.defaultdict(list)
            for x in json.load(open(f, encoding="utf-8"))["features"]:
                if x["geometry"]["type"] == "LineString":
                    for y in x["properties"].get("lines") or ():
                        geo[y["id"]].append(x["geometry"]["coordinates"])
            for i, g in geo.items():
                mitten = [c[len(c) // 2] for c in g]
                bus = L[i]["mode"] in ("bus", "tram")
                if bus and not re.search(r"^tpg$", L[i]["betreiber"], re.I) and sum(grenze.guertel(*p) is not None for p in mitten) >= .95 * len(mitten):
                    continue
                self.je["bus" if bus else L[i]["mode"], nummer(L[i]["label"])].append(MultiLineString(g))

    def __call__(self, art_, nr, orte, anteil=.5):
        art_ = "bus" if art_ == "tram" else art_
        return any(sum(g.distance(Point(p)) < .002 for p in orte) >= anteil * len(orte) for g in self.je.get((art_, nummer(nr)), ()))


class Netz(Strassen):
    """eng: Der Fahrweg ist schon bekannt, wenige Strassen nahe am Punkt genügen. Sonst wie fahrplan_linien.py, aber weiter gefangen,
    weil manche Fahrpläne die Halte ungenau setzen."""
    def kandidaten(self, p):
        fahrplan_linien.FANG_M = 45 if self.eng else 160
        return super().kandidaten(p)[:5 if self.eng else 12]

    def weg(self, punkte, eng):
        self.eng = eng
        return self.linie(punkte)


def schoen(s):
    """«HAUTS DE BIENNE - BOIS AMONT» → «Hauts de Bienne - Bois Amont»"""
    s = re.sub(r"\s+", " ", s or "").strip()
    s = re.sub(r"\s*-?\s*\(EU\)$", "", s)
    s = re.sub(r"^([A-ZÀ-Ý' -]+?) \((LE|LA|LES)\)", r"\2 \1", s)                     # «ROUSSES (LES) Le Noirmont»
    g = [c for c in s if c.isalpha()]
    if len(g) < 4 or sum(c.isupper() for c in g) < .7 * len(g):
        return re.sub(r"^(?:(?:LES?|LA) )?[A-ZÀ-Ý]{5,}\b", lambda x: x[0].title(), s)      # «MOREZ Gare»
    s = re.sub(r"[^\W\d_]+", lambda x: x[0] if x[0] in ("SNCF", "TGV", "PEM", "ZI", "CHU", "RN", "RD") else x[0].capitalize(), s)
    return s[:1] + re.sub(r"\b(De|Du|Des|La|Le|Les|En|Et|Sur|Sous|Aux?|D|L)\b", lambda x: x[0].lower(), s[1:])


def fahrplan_lesen(q, pfad, drin, schule, schon, bisher):
    """-> [(Betreiber, Nummer, Art, Name, Farbe, [(Halte [(lon, lat, Name)], Fahrweg [(lon, lat)], Kurse)])]
    bisher: Linien aus früheren Fahrplänen (Verbünde überlappen sich), wird ergänzt"""
    z = zipfile.ZipFile(pfad)
    rd = lambda n: csv.DictReader(io.TextIOWrapper(z.open(n), "utf-8-sig"))
    halt = {s["stop_id"]: (round(float(s["stop_lon"]), 6), round(float(s["stop_lat"]), 6), schoen(s["stop_name"])) for s in rd("stops.txt") if (s.get("stop_lat") or "").strip()}
    heute, gilt = dt.date.today().strftime("%Y%m%d"), set()      # nur was noch fährt: vergangene Sommerlinien stehen oft noch in der Datei
    if "calendar.txt" in z.namelist():
        gilt = {c["service_id"] for c in rd("calendar.txt") if c["end_date"] >= heute and "1" in (c[t] for t in ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"))}
    if "calendar_dates.txt" in z.namelist():
        gilt |= {c["service_id"] for c in rd("calendar_dates.txt") if c["exception_type"] == "1" and c["date"] >= heute}
    wer = {x.get("agency_id", ""): x["agency_name"].strip() for x in rd("agency.txt")}
    routen = {}
    for r in rd("routes.txt"):
        b = wer.get(r.get("agency_id", ""), "")
        if art(r["route_type"]) in ("bus", "tram") and r["route_type"] not in ("714", "200" if q.get("agentur") else "") and r["route_type"] in q.get("arten", [r["route_type"]]) \
                and not re.search(q.get("ausser") or "(?!)", b, re.I) and re.search(q.get("nur_agentur") or "", b):
            routen[r["route_id"]] = (r, betreiber_name(q, b))
    trips = {t["trip_id"]: (t["route_id"], t.get("shape_id") or "") for t in rd("trips.txt") if t["service_id"] in gilt and t["route_id"] in routen}
    folge = collections.defaultdict(list)
    for s in rd("stop_times.txt"):
        if s["trip_id"] in trips and s["stop_id"] in halt:
            folge[s["trip_id"]].append((int(s["stop_sequence"]), s["stop_id"]))
    var = collections.defaultdict(collections.Counter)      # (Betreiber, Nummer, Name) -> Varianten; ein Verbund führt eine Linie oft mehrfach
    kopf = {}
    for t, f in folge.items():
        rid, sh = trips[t]
        r, b = routen[rid]
        nr, lang = (r.get("route_short_name") or "").strip(), schoen(r.get("route_long_name"))
        k = (b, nr or lang) if q.get("agentur") else (b, nr or lang, rid)
        kopf.setdefault(k, (r, lang))
        var[k][sh, tuple(x[1] for x in sorted(f))] += 1
    out, weg, z_schon = [], [], 0
    for k, vs in var.items():
        r, lang = kopf[k]
        orte = {halt[h][:2] for (_, f) in vs for h in f}
        if not drin.zustaendig(orte):
            continue
        a = art(r["route_type"])
        if re.search(schule, lang, re.I):
            weg.append(f"{k[1]} {lang}")
            continue
        if schon(a, k[1], orte) or gleiche_linie(k[1], orte, bisher):
            z_schon += 1
            continue
        farbe = (r.get("route_color") or "").strip().lstrip("#")
        out.append([k[0], k[1], a, lang, farbe if re.fullmatch(r"[0-9A-Fa-f]{6}", farbe) and farbe.upper() not in ("FFFFFF", "000000") else None,
                    auswahl([([halt[h] for h in f], sh, n) for (sh, f), n in vs.items()]), orte])
    bisher += [(x[1], x.pop()) for x in out]
    shapes, brauch = collections.defaultdict(list), {v[1] for x in out for v in x[5]}
    if "shapes.txt" in z.namelist():
        for s in rd("shapes.txt"):
            if s["shape_id"] in brauch:
                shapes[s["shape_id"]].append((int(s["shape_pt_sequence"]), float(s["shape_pt_lon"]), float(s["shape_pt_lat"])))
    for x in out:
        x[5] = [(h, [p[1:] for p in sorted(shapes.get(sh, []))], n) for h, sh, n in x[5]]
    print(f"  {q['name']}: {len(out)} Linien im Gürtel" + (f", {z_schon} schon auf der Karte" if z_schon else "")
          + (f"; Schulkurse weggelassen: {len(weg)} ({'; '.join(weg)[:160]})" if weg else ""), flush=True)
    return out


def gleiche_linie(nr, orte, bisher):
    """Gleiche Nummer und überwiegend dieselben Halte wie eine Linie, die wir schon haben?"""
    return any(nummer(n) == nummer(nr) and sum(any(m(p, o) < 150 for o in da) for p in orte) >= .6 * min(len(orte), len(da)) for n, da in bisher)


def betreiber_name(q, agentur):
    """Ein Netz heisst wie in der Konfiguration; bei einem Verbund (agentur) zählt der Betreiber der einzelnen Linie"""
    return q.get("betreiber", {}).get(agentur, agentur) if q.get("agentur") else q["name"]


def auswahl(varianten):
    """Häufigste Varianten zuerst; weitere nur, wenn sie eine neue Strecke bringen"""
    wahl, da = [], set()
    for v in sorted(varianten, key=lambda v: -v[2]):
        paare = set(zip([h[2] for h in v[0]], [h[2] for h in v[0]][1:]))
        if wahl and (v[2] < MIN_ANTEIL * wahl[0][2] or not paare - da):
            continue
        da |= paare
        wahl.append(v)
    return wahl[:8]


def stuetzpunkte(halte, weg):
    """Punkte des Fahrwegs alle SCHRITT_M; ohne Fahrweg die Halte selbst"""
    if len(weg) < 2:
        return [h[:2] for h in halte]
    kx = math.cos(math.radians(weg[0][1]))
    l = LineString([(x * kx, y) for x, y in weg])
    n = max(1, round(l.length * 111000 / SCHRITT_M))
    return [(p.x / kx, p.y) for p in (l.interpolate(i / n, normalized=True) for i in range(n + 1))]


def umgebung(punkte):
    """Rasterzellen, in denen Strassen gebraucht werden: entlang der Verbindung der Punkte, je eine Zelle Rand"""
    z = set()
    for p, q in zip(punkte, punkte[1:]):
        n = int(max(abs(p[0] - q[0]), abs(p[1] - q[1])) / RASTER * 2) + 1
        for k in range(n + 1):
            i, j = int((p[0] + (q[0] - p[0]) * k / n) / RASTER), int((p[1] + (q[1] - p[1]) * k / n) / RASTER)
            z.update((i + x, j + y) for x in (-1, 0, 1) for y in (-1, 0, 1))
    return z


def nahe_am_weg(cs, weg):
    """Grösster Abstand (m) des gefundenen Wegs vom Fahrweg des Betreibers"""
    kx = math.cos(math.radians(weg[0][1]))
    a, b = LineString([(x * kx, y) for x, y in cs]), LineString([(x * kx, y) for x, y in weg])
    return a.hausdorff_distance(b) * 111000


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("id")
    ap.add_argument("--pbf", required=True)
    ap.add_argument("--gtfs", required=True)
    ap.add_argument("--loom-bin", required=True)
    ap.add_argument("--work", default="data/work/guertel")
    ap.add_argument("--teile", default="web/data/teile")
    ap.add_argument("--trotzdem", action="store_true", help="auch übernehmen, wenn viel weniger Linien da sind als beim letzten Mal")
    a = ap.parse_args()
    g = grenze.GUERTEL[a.id]
    work, base = pathlib.Path(a.work), pathlib.Path(a.teile)
    work.mkdir(parents=True, exist_ok=True)
    drin = Guertel(g, a.pbf)

    # ---------- Fahrpläne ----------
    info, linien, bisher, schon = {}, [], [], Schon(base)            # info: (Betreiber, Nummer) -> Farbe, Link …
    for q in g["fahrplaene"]:
        pfad = pathlib.Path(a.gtfs) / f"{q['id']}.zip"
        if not pfad.exists():
            print(f"::warning::Fahrplan {q['name']} fehlt")
            continue
        subprocess.run([sys.executable, str(ROOT / "pipeline/gtfs_muster.py"), str(pfad), str(work / f"{q['id']}.json.gz")], check=True, stdout=subprocess.DEVNULL)
        if q.get("nur_kurse"):
            continue
        for l in fahrplan_lesen(q, pfad, drin, q.get("schule", g["schule"]), schon, bisher):
            linien.append(l)
            info[l[0], l[1]] = {"farbe": l[4], "link": q["link"], "gtfs": q["id"], "netz": q.get("osm_netz") or "^" + re.escape(q["name"]) + "$"}

    S = Netz(a.pbf, set().union(*(umgebung(stuetzpunkte(v[0], v[1])) for *_, vs in linien for v in vs)), False)
    print(f"Strassennetz: {len(S.pos)} Punkte", flush=True)
    net, nr, z = {}, -2_000_000, collections.Counter()
    for wer, ref, typ, lang, _, vs in linien:
        for halte, weg, _ in vs:
            cs = S.weg(stuetzpunkte(halte, weg), len(weg) > 1)
            if cs and len(cs) > 1 and (len(weg) < 2 or nahe_am_weg(cs, weg) < 250):
                z["auf OSM-Strassen"] += 1
            elif len(weg) > 1:
                cs = weg
                z["Fahrweg des Betreibers"] += 1
            else:
                z["ohne Fahrweg weggelassen"] += 1
                continue
            nr -= 1
            st = [TransitStop(osm_id=nr * 1000 - i, lat=h[1], lon=h[0], name=h[2], role="fahrplan") for i, h in enumerate(halte)]
            net[nr] = TransitRoute(relation_id=nr, route_type=typ, ref=ref, operator=wer, stops=st, geometry=LineString(cs),
                                   name=f"{'Tram' if typ == 'tram' else 'Bus'} {ref}: " + (lang if len(lang) > 4 else f"{halte[0][2]} → {halte[-1][2]}"), from_name=halte[0][2], to_name=halte[-1][2])
    print("Varianten:", dict(z), flush=True)

    # ---------- OSM: Netze ohne Fahrplan, Regionalzüge, Farben für Linien, zu denen der Fahrplan keine nennt ----------
    osm_pkl = work / "osm.pkl"
    subprocess.run([sys.executable, str(ROOT / "pipeline/build_network.py"), a.pbf, str(osm_pkl)], check=True)
    netze, farben = {}, {}
    for r in osmium.FileProcessor(a.pbf, osmium.osm.RELATION):
        if r.tags.get("type") == "route":
            netze[r.id] = r.tags.get("network") or ""
            if re.fullmatch(r"#[0-9A-Fa-f]{6}", r.tags.get("colour") or ""):
                farben[r.id] = r.tags["colour"].lstrip("#").lower()
    schon_rel = {x for L in json.load(open(base / "bahn/lines.json", encoding="utf-8")).values() for x in L["relationen"]}
    osm_farbe = collections.defaultdict(list)      # Nummer -> [(Netz, Farbe, Ort)]
    for rid, r in TransitRouteNetwork.load(str(osm_pkl)).routes.items():
        nn, orte = netze.get(rid, ""), {(s.lon, s.lat) for s in r.stops or []}
        if rid in farben and orte and r.route_type != "train":
            osm_farbe[nummer(re.sub(r"^LR\s*", "", r.ref or ""))].append((nn, farben[rid], orte))
        if r.route_type == "train":
            if (r.geometry is not None and drin.zustaendig(orte) and re.search(g["bahn"]["netz"], nn) and rid not in schon_rel
                    and re.fullmatch(g["bahn"].get("ref", r"[A-Z]+\s?\d+\+?(;.*)?"), r.ref or "") and not re.match(r"IC|TGV", r.ref) and not schon("train", r.ref, [p for p in orte if drin(p)])):
                net[rid] = r
                info[r.operator or nn, r.ref] = {"link": g["bahn"]["link"]}
            continue
        for q in g["osm_netze"]:
            if re.search(q["netz"], nn) and drin.zustaendig(orte) and not schon("bus", r.ref or "", orte) and not gleiche_linie(r.ref or "", orte, bisher):
                r.operator = q["name"]
                if r.geometry is None:      # nur Halte erfasst, keine Strassen: Weg selbst suchen
                    ps = [(s.lon, s.lat) for s in r.stops]
                    cs = Netz(a.pbf, umgebung(ps), False).weg(ps, False)
                    if not cs or len(cs) < 2:
                        print(f"   {q['name']} {r.ref}: kein Fahrweg gefunden")
                        continue
                    r.geometry = LineString(cs)
                net[rid] = r
                info[q["name"], r.ref] = {"link": q["link"]}
    neu = len({(r.operator, r.ref) for r in net.values() if r.route_type != "train"})
    vorher = next((t["linien"] for t in json.load(open(base / "index.json", encoding="utf-8"))["teile"] if t["id"] == a.id), 0)
    if neu < .6 * vorher and not a.trotzdem:
        sys.exit(f"Nur {neu} Linien statt {vorher}: fehlt oder verfällt ein Fahrplan? Der bisherige Stand bleibt (mit --trotzdem übernehmen).")
    N = TransitRouteNetwork.load(str(osm_pkl))
    N.routes.clear()
    N.routes.update(net)
    pkl = work / "network.pkl"
    N.save(str(pkl))
    pathlib.Path(str(pkl) + ".luecken.json").write_text(pathlib.Path(str(osm_pkl) + ".luecken.json").read_text())

    # ---------- LOOM, Teile eintragen ----------
    b = argparse.Namespace(network=str(pkl), pbf=a.pbf, farben=str(ROOT / "config/farben.json"), betreiber=str(ROOT / "config/betreiber.json"))
    idx, suche = json.load(open(base / "index.json", encoding="utf-8")), json.load(open(base / "suche.json", encoding="utf-8"))
    for t, modes in (({"id": a.id, "name": g["name"], "art": "strasse", "guertel": True}, "tram,bus"), ({"id": a.id + "-bahn", "name": g["name"] + ", Bahn", "art": "bahn", "guertel": True}, "train")):
        d = base / t["id"]
        if not any(r.route_type in modes.split(",") for r in net.values()):
            continue
        d.mkdir(parents=True, exist_ok=True)
        _, n_ab, feats, lines = run_regions.rechne({"id": "g_" + t["id"], "bbox": g["bbox"], "topo_d": 30, "topo_smooth": 5, "modes": modes}, d, b, work, pathlib.Path(a.loom_bin))
        for L in lines.values():
            x = info.get((L["betreiber"], L["label"])) or next((v for (w, n), v in info.items() if n == L["label"] and w == (L["betreiber_osm"] or [""])[0]), {})
            L["link"] = x.get("link")
            if x.get("gtfs"):
                L["verlauf"] = "Fahrplan des Betreibers"
                f = x["farbe"] or next((f for nn, f, orte in osm_farbe.get(nummer(L["label"]), ()) if re.search(x["netz"], nn)
                                        and any(m(p, e[1::-1]) < 1500 for p in orte for e in L["enden"])), None)
                if f:
                    L.update(color=f.lower(), farbquelle="Betreiber (GTFS)" if x["farbe"] else "OSM", farbe_fest=True)
        json.dump(lines, open(d / "lines.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        e, neu = run_regions.teil_eintrag(t, len(lines), n_ab, feats, lines)
        idx["teile"] = [x for x in idx["teile"] if x["id"] != t["id"]] + [e]
        suche = [x for x in suche if x["t"] != t["id"]] + neu
        muster_schreiben(g, work, d / "muster.json.gz", modes == "train", drin, {nummer(L["label"]) for L in lines.values()}, {k: x["gtfs"] for k, x in info.items() if x.get("gtfs")})
    json.dump(idx, open(base / "index.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    json.dump(suche, open(base / "suche.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


def muster_schreiben(g, work, ziel, bahn, drin, nummern, linien):
    """Fahrtmuster aller Fahrpläne eines Teils in einer Datei, Betreiber heissen wie auf der Karte. Jede Linie nur aus einem Fahrplan:
    Busse aus dem, der sie gezeichnet hat (linien), Züge aus dem mit den meisten Halten."""
    halte, muster, zug = [], [], collections.defaultdict(list)
    for q in g["fahrplaene"]:
        p = work / f"{q['id']}.json.gz"
        if not bahn and q.get("nur_kurse") or not p.exists():
            continue
        M = json.load(gzip.open(p, "rt", encoding="utf-8"))
        neu = {}

        def dazu(nr, mo, wer, desc, lang, folge, w):
            for h in folge:
                if h not in neu:
                    neu[h] = len(halte)
                    halte.append([schoen(M["halte"][h][0]), *M["halte"][h][1:]])
            return [nr, mo, wer, desc, lang, [neu[h] for h in folge], w]

        je = collections.defaultdict(list)
        for nr, mo, wer, desc, lang, folge, w in M["muster"]:
            if bahn:
                if mo == "train" and nummer(nr) in nummern and any(drin((M["halte"][h][2], M["halte"][h][1])) for h in folge):
                    je[nummer(nr)].append((nr, mo, wer, desc, lang, folge, w))
            elif re.search(q.get("nur_agentur") or "", wer) and linien.get((betreiber_name(q, wer), nr or schoen(lang))) == q["id"]:
                muster.append(dazu(nr, mo, betreiber_name(q, wer), desc, lang, folge, w))
        for n, ms in je.items():
            zug[n].append((sum(len(x[5]) * max(x[6]) for x in ms), [dazu(*x) for x in ms]))
    for n, ks in zug.items():
        muster += max(ks, key=lambda k: k[0])[1]
    with gzip.GzipFile(ziel, "wb", mtime=0) as fh:
        fh.write(json.dumps({"halte": halte, "muster": muster}, ensure_ascii=False, separators=(",", ":")).encode())
    print(f"   Kurse: {len(muster)} Muster, {len(halte)} Halte")


if __name__ == "__main__":
    main()
