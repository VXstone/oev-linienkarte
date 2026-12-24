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
from shapely import STRtree
from shapely.geometry import LineString, Point, Polygon
from transitforge import TransitRouteNetwork
from transitforge.dataclasses import TransitRoute, TransitStop

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import fahrplan_linien  # noqa: E402
import run_regions  # noqa: E402
from fahrplan_linien import RASTER, Strassen, m, nummer  # noqa: E402
from gtfs_muster import art  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCHRITT_M, MIN_ANTEIL = 350, .05


class Guertel:
    """Liegt ein Punkt im Gürtel? Bis km von der Grenze, oder bei einer Stadt, die nicht viel weiter weg ist."""
    def __init__(self, g, pbf):
        self.g, self.gebiet = g, Polygon(g["gebiet"])
        self.seg = [LineString([(x * .685, y) for x, y in l]) for l in json.load(open(ROOT / "config/grenze.json"))["linien"]]
        self.baum = STRtree(self.seg)
        self.stadt = []
        for o in osmium.FileProcessor(pbf, osmium.osm.NODE).with_filter(osmium.filter.KeyFilter("place")):
            if o.tags.get("place") in ("city", "town") and self.gebiet.contains(Point(o.lon, o.lat)):
                d = self.km(o.lon, o.lat)
                if g["km"] - 3 < d <= g["stadt_km"]:
                    self.stadt.append((o.lon, o.lat, o.tags.get("name"), round(d)))
        print("Städte am Rand, die ganz mitkommen:", ", ".join(f"{s[2]} ({s[3]} km)" for s in self.stadt))
        self.cache = {}

    def km(self, x, y):
        p = Point(x * .685, y)
        return self.seg[self.baum.nearest(p)].distance(p) * 111.2

    def __call__(self, p):
        if p not in self.cache:
            self.cache[p] = self.gebiet.contains(Point(p)) and (
                self.km(*p) <= self.g["km"] or any(m(p, s[:2]) < self.g["stadt_umkreis_km"] * 1000 for s in self.stadt))
        return self.cache[p]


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
    s = re.sub(r"^([A-ZÀ-Ý' -]+?) \((LE|LA|LES)\)", r"\2 \1", s)                     # «ROUSSES (LES) Le Noirmont»
    s = re.sub(r"^(?:(?:LES?|LA) )?[A-ZÀ-Ý]{5,}\b", lambda x: x[0].title(), s)          # «MOREZ Gare»
    g = [c for c in s if c.isalpha()]
    if len(g) < 4 or sum(c.isupper() for c in g) < .7 * len(g):
        return s
    s = re.sub(r"[^\W\d_]+", lambda x: x[0] if x[0] in ("SNCF", "TGV", "PEM", "ZI", "CHU", "RN", "RD") else x[0].capitalize(), s)
    return s[:1] + re.sub(r"\b(De|Du|Des|La|Le|Les|En|Et|Sur|Sous|Aux?|D|L)\b", lambda x: x[0].lower(), s[1:])


def fahrplan_lesen(q, pfad, drin, schule):
    """-> [(Nummer, Art, Name, Farbe, [(Halte [(lon, lat, Name)], Fahrweg [(lon, lat)], Kurse)])]"""
    z = zipfile.ZipFile(pfad)
    rd = lambda n: csv.DictReader(io.TextIOWrapper(z.open(n), "utf-8-sig"))
    halt = {s["stop_id"]: (round(float(s["stop_lon"]), 6), round(float(s["stop_lat"]), 6), schoen(s["stop_name"])) for s in rd("stops.txt") if (s.get("stop_lat") or "").strip()}
    heute, gilt = dt.date.today().strftime("%Y%m%d"), set()      # nur was noch fährt: vergangene Sommerlinien stehen oft noch in der Datei
    if "calendar.txt" in z.namelist():
        gilt = {c["service_id"] for c in rd("calendar.txt") if c["end_date"] >= heute and "1" in (c[t] for t in ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"))}
    if "calendar_dates.txt" in z.namelist():
        gilt |= {c["service_id"] for c in rd("calendar_dates.txt") if c["exception_type"] == "1" and c["date"] >= heute}
    trips = {t["trip_id"]: (t["route_id"], t.get("shape_id") or "") for t in rd("trips.txt") if t["service_id"] in gilt}
    folge = collections.defaultdict(list)
    for s in rd("stop_times.txt"):
        if s["stop_id"] in halt and s["trip_id"] in trips:
            folge[s["trip_id"]].append((int(s["stop_sequence"]), s["stop_id"]))
    var = collections.defaultdict(collections.Counter)
    for t, f in folge.items():
        rid, sh = trips[t]
        var[rid][sh, tuple(x[1] for x in sorted(f))] += 1
    shapes = collections.defaultdict(list)
    if "shapes.txt" in z.namelist():
        for s in rd("shapes.txt"):
            shapes[s["shape_id"]].append((int(s["shape_pt_sequence"]), float(s["shape_pt_lon"]), float(s["shape_pt_lat"])))
    out, weg = [], []
    for r in rd("routes.txt"):
        vs, a = var.get(r["route_id"]), art(r["route_type"])
        if not vs or a not in ("bus", "tram"):
            continue
        orte = {halt[h][:2] for (_, f) in vs for h in f}
        if sum(map(drin, orte)) < 2:
            continue
        nr, lang = (r.get("route_short_name") or "").strip(), schoen(r.get("route_long_name"))
        if re.search(schule, lang, re.I):
            weg.append(f"{nr} {lang}")
            continue
        farbe = (r.get("route_color") or "").strip().lstrip("#")
        out.append((nr or lang, a, lang, farbe if re.fullmatch(r"[0-9A-Fa-f]{6}", farbe) else None,
                    [([halt[h] for h in f], [p[1:] for p in sorted(shapes.get(sh, []))], n) for (sh, f), n in vs.items()]))
    print(f"  {q['name']}: {len(out)} Linien im Gürtel" + (f"; Schulkurse weggelassen: {len(weg)} ({'; '.join(weg)[:160]})" if weg else ""))
    return out


def auswahl(varianten):
    """Häufigste Varianten zuerst; weitere nur, wenn sie eine neue Strecke bringen"""
    wahl, da = [], set()
    for v in sorted(varianten, key=lambda v: -v[2]):
        paare = set(zip([h[2] for h in v[0]], [h[2] for h in v[0]][1:]))
        if wahl and (v[2] < MIN_ANTEIL * wahl[0][2] or not paare - da):
            continue
        da |= paare
        wahl.append(v)
    return wahl[:12]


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
    a = ap.parse_args()
    g = next(x for x in json.load(open(ROOT / "config/guertel.json", encoding="utf-8"))["guertel"] if x["id"] == a.id)
    work, base = pathlib.Path(a.work), pathlib.Path(a.teile)
    work.mkdir(parents=True, exist_ok=True)
    drin = Guertel(g, a.pbf)

    # ---------- Fahrpläne ----------
    info, linien = {}, []            # (Betreiber, Nummer) -> Farbe, Link …
    for q in g["fahrplaene"]:
        pfad = pathlib.Path(a.gtfs) / f"{q['id']}.zip"
        if not pfad.exists():
            print(f"::warning::Fahrplan {q['name']} fehlt")
            continue
        subprocess.run([sys.executable, str(ROOT / "pipeline/gtfs_muster.py"), str(pfad), str(work / f"{q['id']}.json.gz")], check=True, stdout=subprocess.DEVNULL)
        if q.get("nur_kurse"):
            continue
        for l in fahrplan_lesen(q, pfad, drin, g["schule"]):
            linien.append((q, *l))
            info[q["name"], l[0]] = {"farbe": l[3], "link": q["link"], "gtfs": True}

    S = Netz(a.pbf, set().union(*(umgebung(stuetzpunkte(v[0], v[1])) for *_, vs in linien for v in auswahl(vs))), False)
    print(f"Strassennetz: {len(S.pos)} Punkte", flush=True)
    net, nr, z = {}, -2_000_000, collections.Counter()
    for q, ref, typ, lang, farbe, vs in linien:
        for halte, weg, _ in auswahl(vs):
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
            net[nr] = TransitRoute(relation_id=nr, route_type=typ, ref=ref, operator=q["name"], stops=st, geometry=LineString(cs),
                                   name=f"{'Tram' if typ == 'tram' else 'Bus'} {ref}: " + (lang if len(lang) > 4 else f"{halte[0][2]} → {halte[-1][2]}"), from_name=halte[0][2], to_name=halte[-1][2])
    print("Varianten:", dict(z), flush=True)

    # ---------- OSM: Netze ohne Fahrplan, Regionalzüge, Farben für Linien, zu denen der Fahrplan keine nennt ----------
    osm_pkl = work / "osm.pkl"
    subprocess.run([sys.executable, str(ROOT / "pipeline/build_network.py"), a.pbf, str(osm_pkl)], check=True)
    netze, osm_farbe = {}, {}
    for r in osmium.FileProcessor(a.pbf, osmium.osm.RELATION):
        if r.tags.get("type") == "route":
            netze[r.id] = r.tags.get("network") or ""
            if re.fullmatch(r"#[0-9A-Fa-f]{6}", r.tags.get("colour") or ""):
                osm_farbe[netze[r.id], nummer(re.sub(r"^LR\s*", "", r.tags.get("ref") or ""))] = r.tags["colour"].lstrip("#").lower()
    ch = json.load(open(base / "bahn/lines.json", encoding="utf-8"))
    schon = {x for L in ch.values() for x in L["relationen"]}
    schon_nr = {nummer(L["label"]) for L in ch.values() if "SNCF" in L["betreiber"]}
    for rid, r in TransitRouteNetwork.load(str(osm_pkl)).routes.items():
        if sum(map(drin, {(s.lon, s.lat) for s in r.stops or []})) < 2:
            continue
        nn = netze.get(rid, "")
        if r.route_type == "train":
            if r.geometry is not None and re.search(g["bahn"]["netz"], nn) and rid not in schon and re.fullmatch(r"[A-Z]+\d+\+?", r.ref or "") and nummer(r.ref) not in schon_nr:
                net[rid] = r
                info[r.operator or nn, r.ref] = {"link": g["bahn"]["link"]}
            continue
        for q in g["osm_netze"]:
            if re.search(q["netz"], nn):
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
        d.mkdir(parents=True, exist_ok=True)
        _, n_ab, feats, lines = run_regions.rechne({"id": "g_" + t["id"], "bbox": g["bbox"], "topo_d": 30, "topo_smooth": 5, "modes": modes}, d, b, work, pathlib.Path(a.loom_bin))
        for L in lines.values():
            x = info.get((L["betreiber"], L["label"])) or next((v for (w, n), v in info.items() if n == L["label"] and w == (L["betreiber_osm"] or [""])[0]), {})
            L["link"] = x.get("link")
            if x.get("gtfs"):
                L["verlauf"] = "Fahrplan des Betreibers"
                if x["farbe"] and x["farbe"].upper() not in ("FFFFFF", "000000"):
                    L.update(color=x["farbe"].lower(), farbquelle="Betreiber (GTFS)", farbe_fest=True)
                elif (L["betreiber"], nummer(L["label"])) in osm_farbe:
                    L.update(color=osm_farbe[L["betreiber"], nummer(L["label"])], farbquelle="OSM", farbe_fest=True)
        json.dump(lines, open(d / "lines.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        e, neu = run_regions.teil_eintrag(t, len(lines), n_ab, feats, lines)
        idx["teile"] = [x for x in idx["teile"] if x["id"] != t["id"]] + [e]
        suche = [x for x in suche if x["t"] != t["id"]] + neu
        muster_schreiben(g, work, d / "muster.json.gz", modes == "train", drin, {nummer(L["label"]) for L in lines.values()}, {(L["betreiber"], L["label"]) for L in lines.values()})
    json.dump(idx, open(base / "index.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    json.dump(suche, open(base / "suche.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


def muster_schreiben(g, work, ziel, bahn, drin, nummern, linien):
    """Fahrtmuster aller Fahrpläne eines Teils in einer Datei, Betreiber heissen wie auf der Karte"""
    halte, muster = [], []
    for q in g["fahrplaene"]:
        p = work / f"{q['id']}.json.gz"
        if bool(q.get("nur_kurse")) != bahn or not p.exists():
            continue
        M = json.load(gzip.open(p, "rt", encoding="utf-8"))
        neu = {}
        for nr, mo, wer, desc, lang, folge, w in M["muster"]:
            if bahn and (mo != "train" or nummer(nr) not in nummern or sum(drin((M["halte"][h][2], M["halte"][h][1])) for h in folge) < 1) or not bahn and (q["name"], nr or lang) not in linien:
                continue
            for h in folge:
                if h not in neu:
                    neu[h] = len(halte)
                    halte.append([schoen(M["halte"][h][0]), *M["halte"][h][1:]])
            muster.append([nr, mo, q["name"], desc, lang, [neu[h] for h in folge], w])
    with gzip.GzipFile(ziel, "wb", mtime=0) as fh:
        fh.write(json.dumps({"halte": halte, "muster": muster}, ensure_ascii=False, separators=(",", ":")).encode())
    print(f"   Kurse: {len(muster)} Muster, {len(halte)} Halte")


if __name__ == "__main__":
    main()
