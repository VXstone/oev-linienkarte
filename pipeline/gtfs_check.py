"""Abgleich OSM-Linien mit dem Fahrplan (GTFS): Prüfliste je Region.

Aufruf:
    python pipeline/gtfs_check.py --gtfs data/raw/gtfs.zip --network data/work/network.pkl \
        --config config/regionen.json --betreiber config/betreiber.json --out web/data [--only bern]

Je Region:
  1. Fahrplan: alle Kurse an einem normalen Mittwoch und einem Samstag (Nachtlinien),
     mit ihren Haltestellen innerhalb der Region -> Haltefolgen je Linie und Richtung.
  2. OSM: jede Linienvariante (Relation) mit ihren Haltestellen innerhalb der Region.
     Jede OSM-Haltestelle wird einer Fahrplan-Haltestelle zugeordnet (Name + Lage).
  3. Jede OSM-Variante wird der Haltefolge im Fahrplan zugeordnet, die am besten passt
     (gleiche Liniennummer, Verkehrsmittel, Betreiber; längste gemeinsame Teilfolge).
  4. Prüfliste:
       fehlt_in_osm       laut Fahrplan bedient, in der OSM-Relation nicht eingetragen
       nicht_im_fahrplan  in OSM eingetragen, laut Fahrplan auf dieser Linie kein Halt
       ohne_zuordnung     OSM-Haltestelle, zu der es im Fahrplan nichts Passendes gibt
     Dazu OSM-Linien ohne Fahrplan-Gegenstück und Fahrplan-Linien ohne OSM-Relation.

Ausgabe je Region: web/data/<region>/pruefliste.json und pruefliste.md
"""
import argparse
import csv
import datetime as dt
import io
import json
import math
import pathlib
import re
import sys
import zipfile
from collections import Counter, defaultdict

from transitforge import TransitRouteNetwork

# GTFS route_type -> Verkehrsmittel wie in tf2loom.py (erweiterte Typen der Schweiz)
def mode_of_gtfs(rt):
    rt = int(rt)
    if rt in (0, 900) or 900 <= rt < 1000:
        return "tram"
    if rt in (1, 401, 402) or 400 <= rt < 500:
        return "metro"
    if rt in (2,) or 100 <= rt < 200:
        return "train"
    if rt in (3, 11) or 700 <= rt < 800 or 200 <= rt < 300:
        return "bus"
    if rt in (4,) or 1000 <= rt < 1100 or rt == 1200:
        return "ferry"
    return None


MODES_OSM = {"train": "train", "light_rail": "metro", "subway": "metro", "monorail": "metro",
             "tram": "tram", "bus": "bus", "trolleybus": "bus", "ferry": "ferry"}


def norm_name(s):
    """«Liebefeld, Sportweg» und «Sportweg» sollen gleich sein: Teil nach dem letzten Komma."""
    s = (s or "").split(",")[-1].strip().lower()
    s = s.replace("ä", "a").replace("ö", "o").replace("ü", "u").replace("é", "e").replace("è", "e")
    return re.sub(r"[^a-z0-9]", "", s)


def full_norm(s):
    s = (s or "").lower().replace("ä", "a").replace("ö", "o").replace("ü", "u").replace("é", "e").replace("è", "e")
    return re.sub(r"[^a-z0-9]", "", s)


def dist_m(lon1, lat1, lon2, lat2):
    k = math.cos(math.radians((lat1 + lat2) / 2))
    return math.hypot((lon1 - lon2) * 111320 * k, (lat1 - lat2) * 110540)


def canon(name, aliases):
    n = (name or "").split(";")[0].strip()
    if n.lower() in aliases:
        return aliases[n.lower()]
    base = re.sub(r"\s*\(.*?\)\s*$", "", n).strip()          # «BLS AG (bls)» -> «BLS AG»
    return aliases.get(base.lower(), base)


def lcs(a, b):
    """Längste gemeinsame Teilfolge; gibt Paare (i, j) zurück."""
    n, m = len(a), len(b)
    L = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            L[i][j] = L[i + 1][j + 1] + 1 if a[i] == b[j] else max(L[i + 1][j], L[i][j + 1])
    i = j = 0
    out = []
    while i < n and j < m:
        if a[i] == b[j]:
            out.append((i, j)); i += 1; j += 1
        elif L[i + 1][j] >= L[i][j + 1]:
            i += 1
        else:
            j += 1
    return out


def next_weekday(d, wd):
    return d + dt.timedelta(days=(wd - d.weekday()) % 7)


def feed_range(path):
    """Gültigkeit der Fahrplandatei (feed_info, sonst calendar)."""
    z = zipfile.ZipFile(path)
    rd = lambda n: csv.DictReader(io.TextIOWrapper(z.open(n), "utf-8-sig"))
    p = lambda x: dt.date(int(x[:4]), int(x[4:6]), int(x[6:8]))
    try:
        if "feed_info.txt" in z.namelist():
            fi = next(rd("feed_info.txt"))
            if fi.get("feed_start_date") and fi.get("feed_end_date"):
                return p(fi["feed_start_date"]), p(fi["feed_end_date"])
        cal = list(rd("calendar.txt"))
        return p(min(r["start_date"] for r in cal)), p(max(r["end_date"] for r in cal))
    except Exception as e:
        print(f"GTFS: Gültigkeit unbekannt ({e})", file=sys.stderr)
        return None, None


def read_gtfs(path, bboxes, aliases, ref_dates):
    z = zipfile.ZipFile(path)
    rd = lambda n: csv.DictReader(io.TextIOWrapper(z.open(n), "utf-8-sig"))

    def inside(lat, lon):
        return [rid for rid, (s, w, n, e) in bboxes.items() if s <= lat <= n and w <= lon <= e]

    stops, st_station = {}, {}
    for r in rd("stops.txt"):
        lat, lon = float(r["stop_lat"]), float(r["stop_lon"])
        if not inside(lat, lon):
            continue
        key = r.get("didok") or r.get("parent_station") or r["stop_id"]
        stops[r["stop_id"]] = {"key": key, "name": r["stop_name"], "lat": lat, "lon": lon}
        g = st_station.setdefault(key, {"key": key, "name": r["stop_name"], "lat": lat, "lon": lon, "pts": []})
        g["pts"].append((lat, lon))   # alle Kanten/Gleise: Abstand zur nächsten
    print(f"GTFS: {len(st_station)} Haltestellen in den Regionen", file=sys.stderr)

    agency = {r["agency_id"]: r["agency_name"] for r in rd("agency.txt")}
    routes = {}
    for r in rd("routes.txt"):
        mo = mode_of_gtfs(r["route_type"])
        if mo:
            routes[r["route_id"]] = {"short": r["route_short_name"].strip(), "mode": mo,
                                     "agency": canon(agency.get(r["agency_id"], ""), aliases),
                                     "agency_raw": agency.get(r["agency_id"], "")}
    # aktive Verkehrstage
    active = set()
    wd_cols = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
    ds = [d.strftime("%Y%m%d") for d in ref_dates]
    for r in rd("calendar.txt"):
        for d, dstr in zip(ref_dates, ds):
            if r["start_date"] <= dstr <= r["end_date"] and r[wd_cols[d.weekday()]] == "1":
                active.add((r["service_id"], dstr))
    for r in rd("calendar_dates.txt"):
        if r["date"] in ds:
            if r["exception_type"] == "1":
                active.add((r["service_id"], r["date"]))
            else:
                active.discard((r["service_id"], r["date"]))
    active_sids = {s for s, _ in active}
    trips = {}
    for r in rd("trips.txt"):
        if r["service_id"] in active_sids and r["route_id"] in routes:
            trips[r["trip_id"]] = r["route_id"]
    print(f"GTFS: {len(trips)} Kurse an {', '.join(ds)}", file=sys.stderr)

    seqs = defaultdict(list)
    n = 0
    for r in rd("stop_times.txt"):
        n += 1
        if r["stop_id"] in stops and r["trip_id"] in trips:
            seqs[r["trip_id"]].append((int(r["stop_sequence"]), r["stop_id"]))
    print(f"GTFS: {n} Halte gelesen, {len(seqs)} Kurse berühren die Regionen", file=sys.stderr)

    # Haltefolgen je Linie (Nummer, Verkehrsmittel, Betreiber)
    patterns = defaultdict(Counter)   # (short, mode, agency) -> Counter(tuple(keys))
    for tid, lst in seqs.items():
        lst.sort()
        keys = []
        for _, sid in lst:
            k = stops[sid]["key"]
            if not keys or keys[-1] != k:
                keys.append(k)
        if len(keys) >= 2:
            ro = routes[trips[tid]]
            patterns[(ro["short"], ro["mode"], ro["agency"])][tuple(keys)] += 1
    return st_station, patterns


def name_tokens(s):
    """Wörter ohne Klammerzusatz: «Bern Bahnhof (M)» = «Bern, Bahnhof» = {bern, bahnhof}."""
    s = re.sub(r"\(.*?\)", " ", (s or "").lower())
    s = s.replace("ä", "a").replace("ö", "o").replace("ü", "u").replace("é", "e").replace("è", "e")
    return frozenset(t for t in re.split(r"[^a-z0-9]+", s) if t)


def name_score(osm, gtfs):
    """0 = gleich, 1 = ein Name enthält den anderen (mit/ohne Ortsname), None = verschieden."""
    if norm_name(osm) and (norm_name(osm) == norm_name(gtfs) or full_norm(osm) == full_norm(gtfs)):
        return 0
    a, b = name_tokens(osm), name_tokens(gtfs)
    if not a or not b:
        return None
    if a == b:
        return 0
    if a <= b or b <= a:
        return 1
    return None


def nref(s):
    return re.sub(r"\s+", "", s or "").upper()


def ref_variants(ref, name):
    """Liniennummern, unter denen eine OSM-Relation im Fahrplan stehen kann:
    «RE24;RE4» -> RE24, RE4; «RE 6» -> RE6; «PE BEX» -> PEBEX, PE;
    dazu Nummern aus dem Namen vor dem Doppelpunkt («R1/R11: Davos …» bei ref 915)."""
    out = set()
    for part in re.split(r"[;,/]", ref or ""):
        part = part.strip()
        if part:
            out.add(nref(part))
            if not re.search(r"\d", part):      # «PE BEX» -> PE, BEX; «RE 6» bleibt RE6
                out.update(nref(t) for t in part.split())
    nm = (name or "").lower()
    for key, short in (("glacier express", "GEX"), ("bernina express", "BEX")):
        if key in nm:
            out.add(short)
    head = (name or "").split(":")[0]
    if ":" in (name or ""):
        for m in re.finditer(r"\b([A-Z]{1,3}\s?\d{1,3})\b", head):
            out.add(nref(m.group(1)))
    return out


def match_osm_stop(st, gstations, radius=150):
    """OSM-Haltestelle -> Schlüssel der Fahrplan-Haltestelle (Name + Lage).
    Abstand zur nächsten Kante der Fahrplan-Haltestelle; gleicher Name zählt am meisten,
    enthaltener Name («Europaplatz Bahnhof» / «Bern Europaplatz, Bahnhof») etwas weniger,
    ohne Namensbezug nur, wenn sehr nah (< 40 m)."""
    best, bd = None, 1e9
    for g in gstations:
        d = min(dist_m(st.lon, st.lat, lo, la) for la, lo in g.get("pts") or [(g["lat"], g["lon"])])
        if d > radius:
            continue
        ns = name_score(st.name, g["name"])
        score = d - (2000 if ns == 0 else 1000 if ns == 1 else 0)
        if (ns is not None or d < 40) and score < bd:
            best, bd = g["key"], score
    return best


def check_region(reg, net, st_station, patterns, aliases):
    s, w, n, e = reg["bbox"]
    modes = set(reg.get("modes", "train,metro,tram,bus,ferry").split(","))
    inb = lambda lat, lon: s <= lat <= n and w <= lon <= e
    gst = [g for g in st_station.values() if inb(g["lat"], g["lon"])]
    # Raster für schnelle Suche
    grid = defaultdict(list)
    for g in gst:
        grid[(round(g["lat"] / 0.002), round(g["lon"] / 0.003))].append(g)

    def near(st):
        cy, cx = round(st.lat / 0.002), round(st.lon / 0.003)
        return [g for dy in (-2, -1, 0, 1, 2) for dx in (-2, -1, 0, 1, 2) for g in grid.get((cy + dy, cx + dx), [])]

    by_key = {g["key"]: g for g in gst}
    rows, unmatched_osm, used_patterns = [], [], set()
    for rid, r in net.routes.items():
        mode = MODES_OSM.get(r.route_type)
        if mode not in modes:
            continue
        ost = [st for st in (r.stops or []) if inb(st.lat, st.lon)]
        if len(ost) < 2:
            continue
        ref = (r.ref or "").strip()
        who = canon(r.operator or r.network or "", aliases)
        keys = [match_osm_stop(st, near(st)) for st in ost]
        seq = [k for k in keys if k]
        rv = ref_variants(ref, r.name)
        cands = [(k, c) for k, c in patterns.items() if nref(k[0]) in rv and k[1] == mode]
        same_op = [(k, c) for k, c in cands if k[2] == who]
        cands = same_op or cands
        best = None
        for k, cnt in cands:
            for pat, ntrips in cnt.items():
                sc = len(lcs(seq, list(pat)))
                if best is None or (sc, ntrips) > (best[0], best[3]):
                    best = (sc, k, pat, ntrips)
        entry = {"_rv": sorted(rv), "relation": rid, "linie": ref, "mode": mode, "betreiber": who, "name": r.name,
                 "osm_haltestellen": len(ost)}
        if not best or best[0] < 2:
            entry["status"] = "ohne_fahrplan"
            entry["grund"] = ("Linie im Fahrplan vorhanden, aber keine passende Haltefolge (Richtung/Variante)"
                              if cands else "Liniennummer im Fahrplan nicht gefunden")
            unmatched_osm.append(entry)
            continue
        sc, k, pat, ntrips = best
        used_patterns.add((k, pat))
        pairs = lcs(seq, list(pat))
        pj = [j for _, j in pairs]
        j0, j1 = min(pj), max(pj)
        matched = set(pat[j] for j in pj)
        # Gesamtzahl Kurse dieser Linie über alle Haltefolgen -> Anteil je Haltestelle
        tot = sum(cnt for cnt in patterns[k].values())
        served = Counter()
        for p2, c2 in patterns[k].items():
            for kk in set(p2):
                served[kk] += c2
        fehlt = []
        for j in range(j0, j1 + 1):
            kk = pat[j]
            if kk in matched:
                continue
            g = by_key.get(kk, {"name": kk, "lat": None, "lon": None})
            fehlt.append({"name": g["name"], "nach": by_key.get(pat[j - 1], {}).get("name") if j > 0 else None,
                          "lat": g["lat"], "lon": g["lon"], "anteil_kurse": round(served[kk] / tot, 2) if tot else None})
        nicht, ohne = [], []
        pset = set(pat)
        for st, kk in zip(ost, keys):
            if kk is None:
                ohne.append(st.name or str(st.osm_id))
            elif kk not in pset:
                nicht.append(by_key.get(kk, {}).get("name", st.name))
        entry.update({"fahrplan_betreiber": k[2], "fahrplan_kurse": ntrips,
                      "fahrplan_von": by_key.get(pat[0], {}).get("name"), "fahrplan_nach": by_key.get(pat[-1], {}).get("name"),
                      "fehlt_in_osm": fehlt, "nicht_im_fahrplan": sorted(set(nicht)), "ohne_zuordnung": sorted(set(ohne)),
                      "status": "ok" if not (fehlt or nicht or ohne) else "abweichung"})
        rows.append(entry)

    # Fahrplan-Linien mit vielen Kursen in der Region, die in OSM fehlen
    osm_lines = {(v, e["mode"]) for e in rows + unmatched_osm for v in e.pop("_rv", [nref(e["linie"])])}
    gtfs_only = []
    for k, cnt in patterns.items():
        if not any(by_key.get(x) for pat in cnt for x in pat):
            continue
        if k[1] in modes and (nref(k[0]), k[1]) not in osm_lines:
            inside = max((sum(1 for x in pat if x in by_key) for pat in cnt), default=0)
            if inside >= 2:
                gtfs_only.append({"linie": k[0], "mode": k[1], "betreiber": k[2], "kurse": sum(cnt.values())})
    gtfs_only.sort(key=lambda x: (-x["kurse"]))
    return rows, unmatched_osm, gtfs_only


def write_md(path, reg, rows, unmatched, gtfs_only, stand):
    def osm(rid):
        return f"[{rid}](https://www.openstreetmap.org/relation/{rid})"
    num = lambda s: (int(re.sub(r"\D", "", s) or 1e9), s)
    ab = sorted([r for r in rows if r["status"] != "ok"], key=lambda r: (r["mode"], num(r["linie"])))
    ok = sum(1 for r in rows if r["status"] == "ok")
    L = [f"# Prüfliste {reg['name']}: OSM-Linien gegen Fahrplan", "",
         f"Stand: {stand}. Fahrplan: Kurse an einem Mittwoch und einem Samstag. "
         f"{len(rows)} OSM-Linienvarianten zugeordnet, davon {ok} ohne Abweichung, {len(ab)} mit Abweichung; "
         f"{len(unmatched)} ohne Fahrplan-Gegenstück; {len(gtfs_only)} Fahrplan-Linien ohne OSM-Relation.", "",
         "Hinweis: «fehlt in OSM» heisst, der Fahrplan bedient die Haltestelle zwischen den OSM-Haltestellen dieser "
         "Variante, die Relation führt sie aber nicht. Anteil = Anteil der Kurse dieser Linie, die dort halten.", ""]
    if ab:
        L += ["## Abweichungen", "", "| Linie | Betreiber | Richtung (OSM) | Fehlt in OSM | Nicht im Fahrplan | Ohne Zuordnung | Relation |",
              "|---|---|---|---|---|---|---|"]
        for r in ab:
            f = "; ".join(f"{x['name']}" + (f" (nach {x['nach']})" if x.get("nach") else "") +
                          (f", {int(x['anteil_kurse'] * 100)} %" if x.get("anteil_kurse") is not None and x["anteil_kurse"] < 0.95 else "")
                          for x in r["fehlt_in_osm"])
            L.append(f"| {r['linie']} | {r['betreiber']} | {(r['name'] or '').replace('|', '/')} | {f} | "
                     f"{'; '.join(r['nicht_im_fahrplan'])} | {'; '.join(r['ohne_zuordnung'])} | {osm(r['relation'])} |")
        L.append("")
    if unmatched:
        L += ["## OSM-Linien ohne Fahrplan-Gegenstück", "", "| Linie | Verkehrsmittel | Betreiber | Name | Grund | Relation |", "|---|---|---|---|---|---|"]
        for r in sorted(unmatched, key=lambda r: (r["mode"], num(r["linie"]))):
            L.append(f"| {r['linie']} | {r['mode']} | {r['betreiber']} | {(r['name'] or '').replace('|', '/')} | {r.get('grund', '')} | {osm(r['relation'])} |")
        L.append("")
    if gtfs_only:
        L += ["## Fahrplan-Linien ohne OSM-Relation in der Region", "", "| Linie | Verkehrsmittel | Betreiber | Kurse |", "|---|---|---|---|"]
        for r in gtfs_only[:80]:
            L.append(f"| {r['linie']} | {r['mode']} | {r['betreiber']} | {r['kurse']} |")
        L.append("")
    path.write_text("\n".join(L), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--gtfs", required=True)
    ap.add_argument("--network", required=True)
    ap.add_argument("--config", required=True)
    ap.add_argument("--betreiber", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--only")
    ap.add_argument("--datum", help="Bezugsdatum JJJJ-MM-TT (Standard: heute)")
    a = ap.parse_args()
    regs = json.load(open(a.config, encoding="utf-8"))["regionen"]
    if a.only:
        keep = {x.strip().lower() for x in a.only.split(",") if x.strip()}
        regs = [r for r in regs if r["id"].lower() in keep]
    aliases = {k.strip().lower(): v for k, v in json.load(open(a.betreiber, encoding="utf-8"))["namen"].items()}
    base = dt.date.fromisoformat(a.datum) if a.datum else dt.date.today()
    if not a.datum and ((base.month == 12 and base.day >= 18) or (base.month == 1 and base.day <= 6)):
        # Festtage meiden (Sonderfahrpläne): erste Januarwoche danach
        base = dt.date(base.year + (base.month == 12), 1, 7)
    lo, hi = feed_range(a.gtfs)
    if lo and hi:   # Bezugswoche muss in der Gültigkeit der Fahrplandatei liegen
        if base + dt.timedelta(days=7) > hi:
            base = hi - dt.timedelta(days=7)
        if base < lo:
            base = lo
        print(f"GTFS gültig {lo} bis {hi}, Bezugswoche ab {base}", file=sys.stderr)
    ref_dates = [next_weekday(base, 2), next_weekday(base, 5)]   # Mittwoch, Samstag
    bboxes = {r["id"]: r["bbox"] for r in regs}
    st_station, patterns = read_gtfs(a.gtfs, bboxes, aliases, ref_dates)
    net = TransitRouteNetwork.load(a.network)
    stand = dt.date.today().isoformat()
    for reg in regs:
        rows, unmatched, gtfs_only = check_region(reg, net, st_station, patterns, aliases)
        d = pathlib.Path(a.out) / reg["id"]
        d.mkdir(parents=True, exist_ok=True)
        json.dump({"stand": stand, "bezugstage": [x.isoformat() for x in ref_dates], "linien": rows,
                   "osm_ohne_fahrplan": unmatched, "fahrplan_ohne_osm": gtfs_only},
                  open(d / "pruefliste.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        write_md(d / "pruefliste.md", reg, rows, unmatched, gtfs_only, stand)
        nab = sum(1 for r in rows if r["status"] != "ok")
        print(f"Prüfliste {reg['name']}: {len(rows)} zugeordnet, {nab} mit Abweichung, "
              f"{len(unmatched)} ohne Fahrplan, {len(gtfs_only)} Fahrplan-Linien ohne OSM", file=sys.stderr)


if __name__ == "__main__":
    main()
