"""Rufbusse im GTFS: welche Merkmale gibt es, und was steht bei N34 Davos?"""
import collections, csv, io, sys, zipfile
z = zipfile.ZipFile(sys.argv[1])
rd = lambda n: csv.DictReader(io.TextIOWrapper(z.open(n), "utf-8-sig"))
for n in z.namelist():
    if n.endswith(".txt"):
        print(n, z.getinfo(n).file_size, z.open(n).readline().decode("utf-8-sig").strip())
ag = {r["agency_id"]: r["agency_name"] for r in rd("agency.txt")}
R = {r["route_id"]: r for r in rd("routes.txt")}
print("Arten:", collections.Counter((r["route_type"], r.get("route_desc", "")) for r in R.values()).most_common(60))
T, hint = {}, collections.Counter()
davos = []
for t in rd("trips.txt"):
    r = R[t["route_id"]]
    T[t["trip_id"]] = t["route_id"]
    if r["route_short_name"] == "N34" and "Davos" in ag.get(r["agency_id"], ""):
        davos.append(t)
print("N34:", [R[i] for i in {t["route_id"] for t in davos}])
for t in davos[:12]: print("  ", t)
D = {t["trip_id"] for t in davos}
halt = {r["stop_id"]: r["stop_name"] for r in rd("stops.txt")}
art, zeiten = collections.defaultdict(collections.Counter), collections.defaultdict(list)
for s in rd("stop_times.txt"):
    p, q = s.get("pickup_type") or "0", s.get("drop_off_type") or "0"
    i = T.get(s["trip_id"])
    if i: art[i][p + q] += 1
    if s["trip_id"] in D: zeiten[s["trip_id"]].append((int(s["stop_sequence"]), halt.get(s["stop_id"]), s["departure_time"], p, q))
ges = collections.Counter()
L = collections.defaultdict(collections.Counter)
for i, c in art.items():
    r = R[i]; ges.update(c)
    L[ag.get(r["agency_id"]), r["route_short_name"], r["route_type"], r.get("route_desc", "")].update(c)
print("Ein-/Ausstieg gesamt:", ges.most_common())
for k, c in sorted(L.items(), key=str):
    if any("2" in x or "3" in x for x in c) and sum(v for x, v in c.items() if "2" in x) > .1 * sum(c.values()): print("2:", k, dict(c))
S = {t["trip_id"]: t["service_id"] for t in davos}
for t, f in sorted(zeiten.items(), key=lambda x: sorted(x[1])[0][2])[:80]:
    f.sort(); print("N34", S[t], f[0][1:3], f[-1][1:3], len(f), {x[3] + x[4] for x in f})
