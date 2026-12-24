import csv, io, json, subprocess, sys, collections, pathlib, zipfile, requests, osmium, urllib.request
from shapely.geometry import LineString, Point
from shapely.ops import polygonize, unary_union
from shapely import STRtree
H = {"User-Agent": "Mozilla/5.0"}
try:
    t = requests.get("https://storage.googleapis.com/storage/v1/b/mdb-csv/o/sources.csv?alt=media", timeout=60).text
    for r in csv.DictReader(io.StringIO(t)):
        try: a = [float(r[k]) for k in ("location.bounding_box.minimum_latitude", "location.bounding_box.maximum_latitude", "location.bounding_box.minimum_longitude", "location.bounding_box.maximum_longitude")]
        except ValueError: a = None
        if r["location.country_code"] in ("IT", "AT", "LI") and (a is None or a[1] > 45.6 and a[3] > 7 and a[2] < 11.3): print("MDB", r["mdb_source_id"], r["provider"], r["name"], r["location.subdivision_name"], a, r["urls.direct_download"], r["urls.authentication_type"], r["urls.license"], r["status"])
except Exception as x: print("MDB", repr(x))
for u in ["https://gtfs.api.opendatahub.com/v1/dataset", "https://gtfs.api.opendatahub.com/v1/dataset/sta-time-tables", "https://www.dati.lombardia.it/resource/ahrf-rjc4.json", "https://www.dati.lombardia.it/api/catalog/v1?q=gtfs&domains=www.dati.lombardia.it", "https://www.dati.lombardia.it/api/catalog/v1?q=trasporto%20pubblico%20orari&domains=www.dati.lombardia.it", "https://www.cciss.it/nap/mmtis/public/en/catalog/Dataset/5486", "https://www.cciss.it/nap/mmtis/public/en/catalog/Asset/131947"]:
    try:
        r = requests.get(u, timeout=30, headers=H); x = r.text
        if "catalog/v1" in u: x = json.dumps([(q["resource"]["name"], q["permalink"], q["resource"]["type"]) for q in r.json()["results"]], ensure_ascii=False)
        print("URL", u, r.status_code, x[:2500].replace("\n", " "))
    except Exception as x: print("URL", u, repr(x)[:100])
for k, u in {"sta": "https://gtfs.api.opendatahub.com/v1/dataset/sta-time-tables/raw"}.items():
    c = subprocess.run(["curl", "-fsSL", "-m", "200", "-o", f"diag/{k}.zip", u]).returncode; p = pathlib.Path(f"diag/{k}.zip"); print(k, c, p.exists() and p.stat().st_size)
    if p.exists() and p.stat().st_size > 48e6: p.unlink()
G = json.load(urllib.request.urlopen("https://raw.githubusercontent.com/VXstone/oev-linienkarte/main/config/grenze.json"))["linien"]
seg = [LineString([(x * .685, y) for x, y in l]) for l in G]; baum = STRtree(seg); CH = unary_union(list(polygonize(unary_union(seg))))
def km(x, y):
    p = Point(x * .685, y); return -1 if CH.contains(p) else seg[baum.nearest(p)].distance(p) * 111.2
orte = []
for f in sys.argv[1:]:
    pos, L, c = {}, [], collections.defaultdict(set)
    for o in osmium.FileProcessor(f, osmium.osm.NODE).with_filter(osmium.filter.KeyFilter("place")):
        if o.tags.get("place") in ("city", "town"):
            d = km(o.lon, o.lat)
            if 0 <= d < 40: orte.append((round(d), o.tags.get("name"), o.tags.get("population"), round(o.lon, 3), round(o.lat, 3)))
    for r in osmium.FileProcessor(f, osmium.osm.RELATION):
        if r.tags.get("type") == "route" and r.tags.get("route") in ("bus", "tram", "train", "light_rail"): L.append((dict(r.tags), r.id, [(m.type, m.ref) for m in r.members]))
    kn = {x for _, _, ns in L for t, x in ns if t == "n"}
    for n in osmium.FileProcessor(f, osmium.osm.NODE).with_filter(osmium.filter.IdFilter(kn)): pos[n.id] = (n.lon, n.lat, km(n.lon, n.lat))
    for t, i, ns in L:
        ps = [pos[x] for k, x in ns if k == "n" and x in pos]; g = [p for p in ps if 0 <= p[2] < 25]
        if len(g) >= 2: print("OSM", pathlib.Path(f).stem, t["route"], t.get("network"), t.get("operator"), t.get("ref"), t.get("name"), t.get("colour"), len(ps), len(g), sum(k == "w" for k, _ in ns), round(g[0][0], 2), round(g[0][1], 2), sep="\t")
json.dump(sorted(orte), open("diag/orte.json", "w"), ensure_ascii=False)
