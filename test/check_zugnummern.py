"""ICE ohne Liniennummer im Fahrplan: Die Zugnummer entscheidet, welche Linie die Kurse bekommt."""
import gzip
import json
import pathlib
import re
import subprocess
import sys

Z = {l: re.compile(r) for l, r in json.load(open("config/zugnummern.json", encoding="utf-8"))["linien"].items()}
soll = {"ICE 379": "ICE 12", "ICE 276": "ICE 12", "ICE 9": "ICE 20", "EC 70": "ICE 20", "ICE 1178": "ICE 20", "ICE 202": "ICE 43", "ICE 104": "ICE 43",
        "ICE 1171": "ICE 43", "ICE 1064": "ICE 60", "TGV 9756": "Lyria", "TGV 9768": "622E", "TGV 9261": None, "EC 150": None, "EC 99": None, "ICE 2553": None}
for zug, l in soll.items():
    ist = [k for k, r in Z.items() if r.fullmatch(zug)]
    assert ist == ([l] if l else []), (zug, ist)

d = pathlib.Path("test/out/zug")
(d / "teile/bahn").mkdir(parents=True, exist_ok=True)
ids = ["ICE 12", "ICE 20", "ICE 43"]
F = [{"geometry": {"type": "Point", "coordinates": c}, "properties": {"id": i, "station_label": n}} for i, n, c in (("a", "Basel SBB", [7.59, 47.547]), ("b", "Basel Bad Bf", [7.607, 47.567]))]
F.append({"geometry": {"type": "LineString", "coordinates": [[7.59, 47.547], [7.607, 47.567]]}, "properties": {"from": "a", "to": "b", "lines": [{"id": i} for i in ids]}})
json.dump({"features": F}, open(d / "teile/bahn/loom.json", "w"))
json.dump({i: {"id": i, "label": i, "mode": "train", "betreiber": "DB Fernverkehr", "namen": []} for i in ids}, open(d / "teile/bahn/lines.json", "w"))
H = [["Basel Bad Bf", 47.567, 7.607, 1], ["Basel SBB", 47.547, 7.59, 1], ["Bern", 46.949, 7.439, 1], ["Thun", 46.755, 7.63, 1], ["Spiez", 46.686, 7.68, 1], ["Visp", 46.294, 7.881, 1], ["Brig", 46.319, 7.988, 1]]
M = [["ICE", "train", "SBB", "ICE", z, f, [n] * 16] for z, f, n in (("379", [1, 0], 1), ("276", [0, 1, 2, 3, 4, 5, 6], 2), ("9", [1, 0], 4), ("104", [0, 1], 8))]
json.dump({"halte": H, "muster": M}, gzip.open(d / "m.json.gz", "wt"))
subprocess.run([sys.executable, "pipeline/takt.py", str(d / "m.json.gz"), "--teile", str(d / "teile")], check=True, stdout=subprocess.DEVNULL)
T = json.load(open(d / "teile/bahn/takt.json"))
kurse = [T["profile"][p][1] for p in T["kanten"][0]]
assert kurse == [2, 4, 8], kurse
print("Zugnummern: ok")
