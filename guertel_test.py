import collections, csv, io, json, math, pathlib, subprocess, sys, zipfile
import osmium, requests
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union
from shapely import STRtree
OUT = pathlib.Path("diag")
GEB = Polygon([(5.45,46.02),(5.80,46.02),(5.83,46.10),(5.97,46.135),(6.10,46.15),(6.30,46.30),(6.62,46.55),(7.02,46.95),(7.13,47.42),(7.13,47.52),(7.03,47.60),(7.02,47.80),(6.3,47.80),(5.45,46.7)])
# Schweizer Grenze
rel = None
for r in osmium.FileProcessor("/tmp/ch.pbf", osmium.osm.RELATION):
    if r.tags.get("ISO3166-1") == "CH" or r.id == 51701:
        rel = {m.ref for m in r.members if m.type == "w"}
print("Grenzwege", len(rel or ()))
seg = []
for w in osmium.FileProcessor("/tmp/ch.pbf", osmium.osm.NODE | osmium.osm.WAY).with_locations().with_filter(osmium.filter.KeyFilter("boundary")):
    if w.is_way() and w.id in rel:
        c = [(n.lon * .685, n.lat) for n in w.nodes if n.location.valid()]
        if len(c) > 1: seg.append(LineString(c).simplify(.0005))
B = unary_union(seg)
json.dump([[list(p) for p in g.coords] for g in getattr(B, "geoms", [B])], open(OUT / "grenze.json", "w"))
baum = STRtree(seg)
def km(lon, lat):
    p = Point(lon * .685, lat); return seg[baum.nearest(p)].distance(p) * 111.2
orte = []
for f in sys.argv[1:]:
    for o in osmium.FileProcessor(f, osmium.osm.NODE).with_filter(osmium.filter.KeyFilter("place")):
        if o.tags.get("place") in ("city", "town"):
            d = km(o.lon, o.lat)
            if d < 45: orte.append((round(d), o.tags.get("name"), o.tags.get("place"), o.tags.get("population"), round(o.lon, 3), round(o.lat, 3)))
json.dump(sorted(orte), open(OUT / "orte.json", "w"), ensure_ascii=False)
# Fahrpläne
D = requests.get("https://transport.data.gouv.fr/api/datasets", timeout=120).json()
print("Datensätze", len(D))
erg = []
pathlib.Path("/tmp/gt").mkdir(exist_ok=True)
for d in D:
    t = json.dumps(d.get("covered_area") or d.get("aom") or "", ensure_ascii=False) + " " + d.get("title", "")
    for r in d.get("resources", []):
        if (r.get("format") or "").upper() != "GTFS": continue
        md = r.get("metadata") or {}
        erg.append(dict(titel=d.get("title"), slug=d.get("slug"), id=r.get("id"), url=r.get("original_url"), url2=r.get("url"), datei=r.get("title"), gebiet=t[:300], von=md.get("start_date"), bis=md.get("end_date"), liz=d.get("licence"), linien=md.get("lines_count"), size=r.get("filesize"), vf=r.get("is_available")))
json.dump(erg, open(OUT / "gtfs_liste.json", "w"), ensure_ascii=False, indent=0)
import re
wort = re.compile(r"franche-comt|belfort|montb.liard|\bjura\b|pontarlier|morteau|oyonnax|bellegarde|\bgex\b|gessien|\bain\b|saint-claude|sncf|\bter\b|besan.on|\bdoubs\b|annecy|annemasse|thonon|mulhouse|soléa|saint-louis agglo|haut-rhin|haute-savoie|cars région|fluo", re.I)
treffer = []
for e in erg:
    if not wort.search(e["gebiet"] + " " + e["titel"]): continue
    print(e["titel"], e["datei"], e["size"], flush=True)
    p = f"/tmp/gt/{e['id']}.zip"
    subprocess.run(["curl", "-fsSL", "--retry", "2", "-m", "90", "-o", p, e["url2"] or e["url"]])
    try:
        z = zipfile.ZipFile(p); rd = lambda n: csv.DictReader(io.TextIOWrapper(z.open(n), "utf-8-sig"))
        st = {s["stop_id"]: (float(s["stop_lon"]), float(s["stop_lat"])) for s in rd("stops.txt") if s.get("stop_lat", "").strip()}
        drin = {k for k, (x, y) in st.items() if 5.4 < x < 7.7 and 45.7 < y < 47.95 and km(x, y) < 30}
        geb = {k for k in drin if GEB.contains(Point(st[k]))}
        ro = {}
        if drin:
            tr = {t["trip_id"]: t["route_id"] for t in rd("trips.txt")}
            c = collections.defaultdict(set)
            for s in rd("stop_times.txt"):
                if s["stop_id"] in drin and s["trip_id"] in tr: c[tr[s["trip_id"]]].add(s["stop_id"] in geb and "g" or "x")
            for r in rd("routes.txt"):
                if r["route_id"] in c: ro[r["route_id"]] = [r.get("route_short_name"), r.get("route_long_name"), r.get("route_type"), r.get("route_color"), "".join(sorted(c[r["route_id"]])), r.get("route_url", "")]
        treffer.append({**e, "halte30": len(drin), "halte_gebiet": len(geb), "dateien": z.namelist(), "routen": list(ro.values())})
    except Exception as x:
        treffer.append({**e, "fehler": repr(x)[:200]})
json.dump(treffer, open(OUT / "gtfs_guertel.json", "w"), ensure_ascii=False, indent=0)
# OSM-Linien im Gebiet
pos = {}
for f in sys.argv[1:]:
    L = []
    for r in osmium.FileProcessor(f, osmium.osm.RELATION):
        if r.tags.get("type") == "route" and r.tags.get("route") in ("bus", "tram", "trolleybus", "train", "light_rail", "ferry"):
            L.append((dict(r.tags), r.id, [(m.type, m.ref) for m in r.members]))
    kn = {x for _, _, ms in L for t, x in ms if t == "n"}
    for n in osmium.FileProcessor(f, osmium.osm.NODE).with_filter(osmium.filter.IdFilter(kn)): pos[n.id] = (n.lon, n.lat)
    for t, i, ms in L:
        ps = [pos[x] for k, x in ms if k == "n" and x in pos]
        g = [p for p in ps if GEB.contains(Point(p)) and km(*p) < 30]
        if g: OUT.joinpath("osm_linien.tsv").open("a").write("\t".join(map(str, (i, t.get("route"), t.get("network"), t.get("operator"), t.get("ref"), t.get("name"), t.get("colour"), len(ps), len(g)))) + "\n")
