"""Versteckter Bahnersatz: vom GTFS bis lines.json. Abendbus ersetzt an Bauabenden den Zug, Saisonbus fährt neben der Bahn her."""
import csv
import gzip
import io
import json
import pathlib
import subprocess
import sys
import zipfile

sys.path.insert(0, "pipeline")
from bahnersatz import wochentage  # noqa: E402

assert [wochentage(x) for x in ({6, 0, 1, 2, 3}, {0, 1, 2, 3, 4}, {5, 6}, {2}, set(range(7)))] == ["So–Do", "Mo–Fr", "Sa, So", "Mi", "täglich"]
d = pathlib.Path("test/out/bahnersatz")
(d / "teile/x").mkdir(parents=True, exist_ok=True)
O = {"a": ("Adorf", 47.0), "b": ("Bedorf", 47.05), "c": ("Cedorf", 47.1)}
T = {"agency": [["agency_id", "agency_name"], ["1", "X"]],
     "routes": [["route_id", "agency_id", "route_short_name", "route_long_name", "route_desc", "route_type"],
                ["z", "1", "R1", "", "R", "106"], ["b", "1", "13", "", "B", "700"], ["s", "1", "61", "", "B", "700"]],
     "stops": [["stop_id", "stop_name", "stop_lat", "stop_lon", "parent_station"]] + [[k, n, y, 7.0, ""] for k, (n, y) in O.items()]
     + [["b" + k, n + ", Bahnhof", y + .0005, 7.0, ""] for k, (n, y) in O.items()],
     "calendar": [["service_id", "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday", "start_date", "end_date"],
                  ["immer", *"1111111", "20261213", "20271211"], ["zug", *"1111111", "20261213", "20271211"], ["bau", *"1111001", "20270601", "20271031"],
                  ["wo", *"0000011", "20261213", "20271211"], ["mofr", *"1111100", "20261213", "20271211"], ["sommer", *"1111111", "20270601", "20271031"]],
     "calendar_dates": [["service_id", "date", "exception_type"]],
     "trips": [["route_id", "service_id", "trip_id", "trip_short_name"]], "stop_times": [["trip_id", "arrival_time", "departure_time", "stop_id", "stop_sequence"]]}
import datetime as dt  # noqa: E402
t = dt.date(2027, 6, 1)
while t <= dt.date(2027, 10, 31):      # an den Bauabenden fällt der Zug aus
    if t.weekday() in (0, 1, 2, 3, 6):
        T["calendar_dates"].append(["zug", t.strftime("%Y%m%d"), "2"])
    t += dt.timedelta(1)


def fahrt(linie, dienst, h, m, halte):
    n = f"t{len(T['trips'])}"
    T["trips"].append([linie, dienst, n, ""])
    for i, s in enumerate(halte):
        z = f"{h:02d}:{m + 5 * i:02d}:00"
        T["stop_times"].append([n, z, z, s, i])


for h in range(6, 20):
    fahrt("z", "immer", h, 30, "abc")
fahrt("z", "wo", 22, 30, "abc")                           # fährt Mo–Fr nie, dafür das ganze Jahr der Bus: gewöhnliches Angebot
fahrt("s", "mofr", 22, 31, ("bb", "bc"))
fahrt("z", "zug", 21, 30, "abc")                          # fehlt an Bauabenden …
fahrt("b", "bau", 21, 33, ("bb", "bc"))                   # … dafür der Bus b – c
for h in (9, 15):
    fahrt("b", "immer", h, 10, ("ba", "bb"))              # derselbe Bus fährt a – b ganz gewöhnlich
    fahrt("s", "sommer", h, 31, ("bb", "bc"))             # Saisonbus: Der Zug fährt gleichzeitig weiter
with zipfile.ZipFile(d / "g.zip", "w") as z:
    for n, zeilen in T.items():
        b = io.StringIO()
        csv.writer(b).writerows(zeilen)
        z.writestr(n + ".txt", b.getvalue())
F = [{"geometry": {"type": "Point", "coordinates": [7.0, y]}, "properties": {"id": k, "station_label": n}} for k, (n, y) in O.items()]
for a, b, l in (("a", "b", ["B13"]), ("b", "c", ["B13", "B61"])):
    F.append({"geometry": {"type": "LineString", "coordinates": [[7.0, O[a][1]], [7.0, O[b][1]]]}, "properties": {"from": a, "to": b, "lines": [{"id": i} for i in l]}})
json.dump({"features": F}, open(d / "teile/x/loom.json", "w"))
json.dump({"B" + i: {"id": "B" + i, "label": i, "mode": "bus", "betreiber": "X", "namen": []} for i in ("13", "61")}, open(d / "teile/x/lines.json", "w"))
lauf = lambda *a: subprocess.run([sys.executable, *map(str, a)], check=True, stdout=subprocess.DEVNULL)
lauf("pipeline/gtfs_muster.py", d / "g.zip", d / "m.json.gz", "--zusatz")
M = json.load(gzip.open(d / "m.json.gz"))
assert [M["muster"][int(n)][0] for n in M["ersatz"]] == ["13"] and sum(z[3] == "ERS" for z in M["muster"]) == 1, M["ersatz"]
lauf("pipeline/takt.py", d / "m.json.gz", "--teile", d / "teile", "--schlaufen", d / "keine.json")
L = json.load(open(d / "teile/x/lines.json"))
assert "ersatz" not in L["B61"], L["B61"]
e = L["B13"]["ersatz"]
assert e == {"von": "2027-06-01", "bis": "2027-10-31", "zug": ["R1"], "fahrten": [["So–Do", "Bedorf", ["21.33"]]], "k": [1]}, e
K = json.load(open(d / "teile/x/takt.json"))
assert K["profile"][K["kanten"][1][0]][9] == 1, K      # die Kurse zählen wie bisher
print("Bahnersatz: ok")
