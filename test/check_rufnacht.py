"""Rufbus zählt nicht als Kurs, Nachtlinien nach Fahrplan, Kurse folgen der Fahrtrichtung in Schlaufen."""
import gzip
import json
import pathlib
import subprocess
import sys

sys.path.insert(0, "pipeline")
from gtfs_muster import auf_bestellung  # noqa: E402

assert auf_bestellung("RUB", "") and auf_bestellung("B", "GN PH RR TX VN") and not auf_bestellung("BP", "PH RR VN") and not auf_bestellung("B", "TX") and not auf_bestellung("B", None)
d = pathlib.Path("test/out/rufnacht")
(d / "teile/x").mkdir(parents=True, exist_ok=True)
# Schlaufe: a – b auf zwei Strassen, kurz (k1, nur b -> a) und länger über c (k2, nur a -> b); dazu a – e
O = {"a": ("Adorf", [7.0, 47.0]), "b": ("Bedorf", [7.0, 47.008]), "e": ("Edorf", [7.0, 46.99])}
K = [("a", "b", [[7.0, 47.0], [7.0, 47.008]], ["L1"]), ("a", "b", [[7.0, 47.0], [7.004, 47.004], [7.0, 47.008]], ["L1"]), ("a", "e", None, ["L1", "R", "N", "BN", "ABEND", "GEM"])]
F = [{"geometry": {"type": "Point", "coordinates": c}, "properties": {"id": i, "station_label": n}} for i, (n, c) in O.items()]
for a, b, c, l in K:
    F.append({"geometry": {"type": "LineString", "coordinates": c or [O[a][1], O[b][1]]}, "properties": {"from": a, "to": b, "lines": [{"id": i} for i in l]}})
json.dump({"features": F}, open(d / "teile/x/loom.json", "w"))
json.dump({i: {"id": i, "label": i, "mode": "bus", "betreiber": "X", "namen": []} for i in ("L1", "R", "N", "BN", "ABEND", "GEM")}, open(d / "teile/x/lines.json", "w"))
json.dump({"L1": [[7.0, 47.008, 7.0, 47.0], [7.0, 47.0, 7.004, 47.004], [7.004, 47.004, 7.0, 47.008]]}, open(d / "s.json", "w"))
H = [[n, c[1], c[0], 1] for n, c in O.values()]
tag, nacht, abend = [5] * 6 + [0, 0], [0, 0, 0, 1, 0, 0, 1, 1], [0, 4, 0, 4, 0, 4, 1, 1]
Z = lambda nr, f, w, g="B": [nr, "bus", "X", g, "", f, w * 2]
M = [Z("L1", [2, 0, 1], tag), Z("L1", [1, 0, 2], [3] * 6 + [0, 0]), Z("R", [0, 2], tag, "RUB"), Z("N", [0, 2], nacht), Z("BN", [0, 2], abend, "BN"), Z("ABEND", [0, 2], abend),
     Z("GEM", [0, 2], tag), Z("GEM", [0, 2], tag, "RUB")]
json.dump({"halte": H, "muster": M}, gzip.open(d / "m.json.gz", "wt"))
subprocess.run([sys.executable, "pipeline/takt.py", str(d / "m.json.gz"), "--teile", str(d / "teile"), "--schlaufen", str(d / "s.json")], check=True, stdout=subprocess.DEVNULL)
T, L = json.load(open(d / "teile/x/takt.json")), json.load(open(d / "teile/x/lines.json"))
k = [[p if p < 0 else T["profile"][p][1] for p in z] for z in T["kanten"]]
assert k == [[3], [5], [5, -1, 0, 4, 4, 5]], k
assert T["einweg"]["0"] == [2] and T["einweg"]["1"] == [1], T["einweg"]
assert T["ruf"] == {"2": ["GEM", "R"]}, T["ruf"]
assert {i for i, l in L.items() if l.get("nacht")} == {"N", "BN"} and {i for i, l in L.items() if l.get("ruf")} == {"R"}, L
print("Rufbus, Nachtlinien, Schlaufen: ok")
