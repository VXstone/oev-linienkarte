import collections, json, subprocess, sys, pathlib, osmium
from shapely.geometry import LineString, Point
from shapely.ops import polygonize, unary_union
from shapely import STRtree
import urllib.request
N = "https://www.nvbw.de/fileadmin/user_upload/service/open_data/fahrplandaten_mit_liniennetz/%s.zip"
T = "https://transport.data.gouv.fr/resources/%d/download"
Q = {k: N % k for k in ("rvl", "wtv", "vhb", "bodo", "move", "rvf")} | {k: T % v for k, v in dict(hs74=80964, fluo68=80419, solea=80787, solea2=80492, sibra=80100, tac=76779, start=84108, distribus=80437, arvi=83578, chamonix=82663, jybus=80092).items()}
for k, u in Q.items():
    p = f"/tmp/g_{k}.zip"
    r = subprocess.run(["curl", "-fsSL", "--retry", "3", "-m", "300", "-o", p, u])
    s = pathlib.Path(p).stat().st_size if pathlib.Path(p).exists() else 0
    print(k, r.returncode, s, flush=True)
    if 0 < s < 48e6: subprocess.run(["cp", p, f"diag/{k}.zip"])
G = json.load(urllib.request.urlopen("https://raw.githubusercontent.com/VXstone/oev-linienkarte/main/config/grenze.json"))["linien"]
seg = [LineString([(x * .685, y) for x, y in l]) for l in G]; baum = STRtree(seg); CH = unary_union(list(polygonize(unary_union(seg))))
def km(x, y):
    p = Point(x * .685, y); return -1 if CH.contains(p) else seg[baum.nearest(p)].distance(p) * 111.2
orte, netze = [], collections.Counter()
for f in sys.argv[1:]:
    pos, L = {}, []
    for o in osmium.FileProcessor(f, osmium.osm.NODE).with_filter(osmium.filter.KeyFilter("place")):
        if o.tags.get("place") in ("city", "town"):
            d = km(o.lon, o.lat)
            if 0 <= d < 40: orte.append((round(d), o.tags.get("name"), o.tags.get("population"), round(o.lon, 3), round(o.lat, 3)))
    for r in osmium.FileProcessor(f, osmium.osm.RELATION):
        if r.tags.get("type") == "route" and r.tags.get("route") in ("bus", "tram", "train", "light_rail", "ferry"):
            L.append((dict(r.tags), [m.ref for m in r.members if m.type == "n"]))
    kn = {x for _, ns in L for x in ns}
    for n in osmium.FileProcessor(f, osmium.osm.NODE).with_filter(osmium.filter.IdFilter(kn)): pos[n.id] = km(n.lon, n.lat)
    for t, ns in L:
        if sum(0 <= pos.get(x, 99) < 25 for x in ns) >= 2: netze[(pathlib.Path(f).stem, t["route"], t.get("network"), t.get("operator"))] += 1; t["route"] == "train" and open("diag/zug.tsv", "a").write("\t".join(map(str, (t.get("network"), t.get("ref"), t.get("name"), t.get("colour")))) + "\n")
json.dump(sorted(orte), open("diag/orte.json", "w"), ensure_ascii=False)
json.dump([[*k, v] for k, v in netze.most_common()], open("diag/netze.json", "w"), ensure_ascii=False)
