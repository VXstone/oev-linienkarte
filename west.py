import csv, io, json, subprocess, sys, collections, pathlib, requests, osmium, urllib.request, zipfile
from shapely.geometry import LineString, Point
from shapely.ops import polygonize, unary_union
from shapely import STRtree
H = {"User-Agent": "Mozilla/5.0"}
G = json.load(urllib.request.urlopen("https://raw.githubusercontent.com/VXstone/oev-linienkarte/main/config/grenze.json"))["linien"]
seg = [LineString([(x * .685, y) for x, y in l]) for l in G]; baum = STRtree(seg); CH = unary_union(list(polygonize(unary_union(seg))))
def km(x, y):
    p = Point(x * .685, y); return -1 if CH.contains(p) else seg[baum.nearest(p)].distance(p) * 111.2
Q = {}
t = requests.get("https://storage.googleapis.com/storage/v1/b/mdb-csv/o/sources.csv?alt=media", timeout=60).text
for r in csv.DictReader(io.StringIO(t)):
    try: a = [float(r["location.bounding_box." + k]) for k in ("minimum_latitude", "maximum_latitude", "minimum_longitude", "maximum_longitude")]
    except ValueError: a = None
    if r["location.country_code"] == "IT" and r["status"] != "deprecated" and (a is None or a[1] > 45.55 and a[3] > 6.7 and a[2] < 9.6 and a[0] < 46.6):
        print("MDB", r["mdb_source_id"], r["provider"], "|", r["name"], a, r["urls.direct_download"], r["urls.authentication_type"], r["urls.license"], r["status"], sep="\t"); Q["m" + r["mdb_source_id"]] = r["urls.direct_download"]
NX = "https://www.cciss.it/nap/mmtis/public/api/v1/download/blob/Asset/%d/checkedResource"
for k, i in dict(fnma=131161, funbus=131346, cal=131679, lecco=131716, stecav=131984, stie=132021, sabba=132158, varesine=1251813, casargo=2000073, rainoldi=131198, arriva=131383, movibus=132195).items(): Q[k] = NX % i
for k, u in Q.items():
    p = pathlib.Path(f"/tmp/q_{k}")
    c = subprocess.run(["curl", "-fsSL", "--retry", "2", "-m", "200", "-A", "Mozilla/5.0", "-o", str(p), u]).returncode
    if c or not p.exists(): print("HOLEN", k, c); continue
    b = p.read_bytes()[:2]
    if b == b"\x1f\x8b":
        n = pathlib.Path(f"/tmp/q_{k}.xml.gz"); p.rename(n); x = subprocess.run([sys.executable, "netex_gtfs.py", str(n), str(p)], capture_output=True, text=True); print(x.stdout.strip(), x.stderr[-200:])
    try:
        z = zipfile.ZipFile(p); rd = lambda n: csv.DictReader(io.TextIOWrapper(z.open(n), "utf-8-sig"))
        st = [s for s in rd("stops.txt") if (s.get("stop_lat") or "").strip()]
        n = sum(0 <= km(float(s["stop_lon"]), float(s["stop_lat"])) <= 20 for s in st if 6.7 < float(s["stop_lon"]) < 9.7 and 45.4 < float(s["stop_lat"]) < 46.6)
        R = list(rd("routes.txt"))
        cal = [r["end_date"] for r in rd("calendar.txt")] if "calendar.txt" in z.namelist() else []
        cal += [r["date"] for r in rd("calendar_dates.txt")] if "calendar_dates.txt" in z.namelist() else []
        print("PLAN", k, p.stat().st_size, "Halte", len(st), "im Gürtel", n, "Linien", len(R), "bis", max(cal or ["?"]), "shapes" if "shapes.txt" in z.namelist() else "-", "Farben", len({r.get("route_color") for r in R}), collections.Counter(r["route_type"] for r in R).most_common(4), [a["agency_name"] for a in rd("agency.txt")][:6], [r.get("route_short_name") for r in R][:12], flush=True)
        if n and p.stat().st_size < 30e6: subprocess.run(["cp", str(p), f"diag/{k}.zip"])
    except Exception as e: print("PLAN", k, repr(e)[:150])
orte = []; netze = collections.defaultdict(list)
for f in sys.argv[1:]:
    pos, L = {}, []
    for o in osmium.FileProcessor(f, osmium.osm.NODE).with_filter(osmium.filter.KeyFilter("place")):
        if o.tags.get("place") in ("city", "town"):
            d = km(o.lon, o.lat)
            if 0 <= d < 33 and o.lon < 9.6: orte.append((round(d), o.tags.get("name"), o.tags.get("population"), round(o.lon, 3), round(o.lat, 3)))
    for r in osmium.FileProcessor(f, osmium.osm.RELATION):
        if r.tags.get("type") == "route" and r.tags.get("route") in ("bus", "tram", "train", "light_rail"): L.append((dict(r.tags), [m.ref for m in r.members if m.type == "n"]))
    kn = {x for _, ns in L for x in ns}
    for n in osmium.FileProcessor(f, osmium.osm.NODE).with_filter(osmium.filter.IdFilter(kn)): pos[n.id] = (n.lon, km(n.lon, n.lat))
    for t, ns in L:
        g = [pos[x] for x in ns if x in pos and 0 <= pos[x][1] < 22 and pos[x][0] < 9.6]
        if len(g) >= 2: netze["Aosta" if g[0][0] < 7.95 else "Ossola" if g[0][0] < 8.6 else "Como", t["route"], t.get("network"), t.get("operator")].append(t.get("ref"))
json.dump(sorted(orte), open("diag/orte.json", "w"), ensure_ascii=False)
for k, v in sorted(netze.items(), key=str): print("OSM", *k, len(v), sorted(set(map(str, v)))[:25], sep="\t")
