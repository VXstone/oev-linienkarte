"""Hinweise (hints) der Buskurse: Welche Kürzel stehen für «auf Bestellung»?"""
import collections, csv, io, sys, zipfile
z = zipfile.ZipFile(sys.argv[1])
rd = lambda n: csv.DictReader(io.TextIOWrapper(z.open(n), "utf-8-sig"))
ag = {r["agency_id"]: r["agency_name"] for r in rd("agency.txt")}
R = {r["route_id"]: r for r in rd("routes.txt") if r["route_type"] in ("700", "705", "715", "702", "710")}
je, L, n = collections.defaultdict(collections.Counter), collections.defaultdict(collections.Counter), collections.Counter()
for t in rd("trips.txt"):
    r = R.get(t["route_id"])
    if not r: continue
    d = r["route_desc"]; n[d] += 1
    h = {x for x in (t["hints"] or "").split()}
    for x in h: je[x[:5]][d] += 1
    k = ag.get(r["agency_id"]), r["route_short_name"], d
    L[k]["alle"] += 1
    for x in h & {"PH", "RR", "TX", "RUB", "GN", "VN", "TC", "RE", "RO"}: L[k][x] += 1
print(n)
for x, c in sorted(je.items(), key=lambda x: -sum(x[1].values()))[:60]: print(x, dict(c))
print("--- Linien mit PH, RR oder TX")
for k, c in sorted(L.items(), key=str):
    if c["PH"] or c["RR"] or c["TX"]: print("H", *k, dict(c), sep="|")
print("--- RUB ohne")
for k, c in sorted(L.items(), key=str):
    if k[2] == "RUB" and not (c["PH"] and c["RR"]): print("U", *k, dict(c), sep="|")
