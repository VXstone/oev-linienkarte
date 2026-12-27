"""Ganze Saison ohne Zug: mit Bahnersatz gilt der Regelfahrplan, eine Saisonbahn bleibt leer; fährt eine andere Linie, ist nicht gesperrt."""
import gzip
import json
import pathlib
import subprocess
import sys

d = pathlib.Path("test/out/sperren")
(d / "teile/bahn").mkdir(parents=True, exist_ok=True)
O = {"a": ("Adorf", [7.0, 47.0]), "b": ("Bedorf", [7.1, 47.0]), "c": ("Cedorf", [7.2, 47.0]), "d": ("Dedorf", [7.0, 47.2]), "e": ("Edorf", [7.1, 47.2]), "f": ("Efdorf", [7.0, 47.4]), "g": ("Gedorf", [7.1, 47.4])}
F = [{"geometry": {"type": "Point", "coordinates": c}, "properties": {"id": i, "station_label": n}} for i, (n, c) in O.items()]
for a, b, l in (("a", "b", ["R1"]), ("b", "c", ["R1"]), ("d", "e", ["R2"]), ("f", "g", ["R3", "R4"])):
    F.append({"geometry": {"type": "LineString", "coordinates": [O[a][1], O[b][1]]}, "properties": {"from": a, "to": b, "lines": [{"id": i} for i in l]}})
json.dump({"features": F}, open(d / "teile/bahn/loom.json", "w"))
json.dump({i: {"id": i, "label": i, "mode": "train", "betreiber": "SBB", "namen": []} for i in ("R1", "R2", "R3", "R4")}, open(d / "teile/bahn/lines.json", "w"))
H = [[n, c[1], c[0], 1] for n, c in O.values()]
W, S, G = [9] * 8 + [0] * 8, [0] * 8 + [7] * 8, [5] * 16
Z = lambda nr, f, w: [nr, "train", "SBB", "R", "", f, w]
B = lambda f, w: ["EV1", "bus", "SBB Infrastruktur AG Ersatzverkehr", "EV", "", f, w]
M = [Z("R1", [0, 1], G), Z("R1", [1, 2], S), B([1, 2], W), Z("R2", [3, 4], S), Z("R3", [5, 6], S), Z("R4", [5, 6], G), B([5, 6], W)]
json.dump({"halte": H, "muster": M}, gzip.open(d / "m.json.gz", "wt"))
subprocess.run([sys.executable, "pipeline/takt.py", str(d / "m.json.gz"), "--teile", str(d / "teile")], check=True, stdout=subprocess.DEVNULL)
T = json.load(open(d / "teile/bahn/takt.json"))
k = [[(T["profile"][p][1], T["profile"][p][9]) for p in z] for z in T["kanten"]]
assert k == [[(5, 5)], [(7, 7)], [(0, 7)], [(0, 7), (5, 5)]], k
assert T["gesperrt"] == {"1": {"R1": "w"}}, T["gesperrt"]
print("Sperren: ok")
