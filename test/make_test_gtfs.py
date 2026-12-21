"""Kleiner Fahrplan (GTFS) passend zum synthetischen Testnetz.

Erwartung im Abgleich:
  Bus 10   hält zusätzlich am «Kornhaus» (zwischen Bärenplatz und Zytglogge) -> fehlt in OSM
  Bus 19   stimmt mit OSM überein; ein Sonntagskurs hält zusätzlich am «Kornhaus» (1 von 4 Kursen)
           -> nur «Teil der Kurse», «nur So», kein Fehler
  Bus 77   gibt es nur in OSM -> ohne Fahrplan
  Bus 99   gibt es nur im Fahrplan -> Fahrplan-Linie ohne OSM-Relation
"""
import csv
import io
import sys
import zipfile

out = sys.argv[1] if len(sys.argv) > 1 else "test.gtfs.zip"
S = {  # id: (Name, lon, lat)
    "monb": ("Bern, Monbijou", 7.4360, 46.9440),
    "lorr": ("Bern, Lorraine", 7.4360, 46.9560),
    "bhf": ("Bern, Bahnhof", 7.4360, 46.9500),
    "baer": ("Bern, Bärenplatz", 7.4400, 46.9500),
    "korn": ("Bern, Kornhaus", 7.4420, 46.9500),
    "zyt": ("Bern, Zytglogge", 7.4440, 46.9500),
    "wank": ("Bern, Wankdorf", 7.4500, 46.9540),
    "ost": ("Bern, Ostring", 7.4500, 46.9460),
    "x1": ("Bern, Testweg", 7.4300, 46.9480),
}
R = {"r10": ("10", 700), "r19": ("19", 700), "r99": ("99", 700)}
T = [  # trip, route, stops
    ("t10a", "r10", ["monb", "bhf", "baer", "korn", "zyt", "wank"]),
    ("t10b", "r10", ["wank", "zyt", "korn", "baer", "bhf", "monb"]),
    ("t19a", "r19", ["lorr", "bhf", "baer", "zyt", "ost"]),
    ("t19b", "r19", ["lorr", "bhf", "baer", "zyt", "ost"]),
    ("t19c", "r19", ["lorr", "bhf", "baer", "zyt", "ost"]),
    ("t19d", "r19", ["lorr", "bhf", "baer", "korn", "zyt", "ost"]),
    ("t99a", "r99", ["x1", "bhf", "baer"]),
]


def table(rows, cols):
    b = io.StringIO()
    w = csv.writer(b)
    w.writerow(cols)
    w.writerows(rows)
    return b.getvalue()


with zipfile.ZipFile(out, "w") as z:
    z.writestr("agency.txt", table([["827", "Städtische Verkehrsbetriebe Bern"]], ["agency_id", "agency_name"]))
    z.writestr("stops.txt", table([[k, v[0], v[2], v[1], "", "", "", k, k] for k, v in S.items()],
                                  ["stop_id", "stop_name", "stop_lat", "stop_lon", "location_type", "parent_station", "platform_code", "original_stop_id", "didok"]))
    z.writestr("routes.txt", table([[k, "827", v[0], "", "B", v[1]] for k, v in R.items()],
                                   ["route_id", "agency_id", "route_short_name", "route_long_name", "route_desc", "route_type"]))
    z.writestr("calendar.txt", table([["alle", 1, 1, 1, 1, 1, 1, 1, "20260101", "20281231"],
                                      ["so", 0, 0, 0, 0, 0, 0, 1, "20260101", "20281231"]],
                                     ["service_id", "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday", "start_date", "end_date"]))
    z.writestr("calendar_dates.txt", table([], ["service_id", "date", "exception_type"]))
    z.writestr("trips.txt", table([[r, "so" if t == "t19d" else "alle", t] for t, r, _ in T], ["route_id", "service_id", "trip_id"]))
    z.writestr("stop_times.txt", table([[t, "08:00:00", "08:00:00", s, i + 1] for t, _, ss in T for i, s in enumerate(ss)],
                                       ["trip_id", "arrival_time", "departure_time", "stop_id", "stop_sequence"]))
print("geschrieben:", out)
