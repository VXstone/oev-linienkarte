"""NeTEx (italienisches Profil, Stufe 1, wie im Katalog cciss.it) in ein kleines GTFS umwandeln.

Aufruf: python pipeline/netex_gtfs.py quelle.xml.gz ziel.zip
Übernommen: Betreiber, Halte, Linien, Fahrten mit Zeiten und Betriebstage. Fahrwege stehen dort nur als Luftlinien, darum ohne shapes.txt.
"""
import csv
import datetime as dt
import gzip
import io
import sys
import xml.etree.ElementTree as ET
import zipfile

N = "{http://www.netex.org.uk/netex}"


def main():
    quelle, ziel = sys.argv[1:3]
    wurzel = ET.parse(gzip.open(quelle)).getroot()
    t = lambda e, p: (e.findtext("/".join(N + x for x in p.split("/"))) or "").strip()
    ref = lambda e, p: (lambda x: x.get("ref") if x is not None else "")(e.find("/".join(N + x for x in p.split("/"))))
    alle = lambda name: wurzel.iter(N + name)
    tage, zeitraum = {}, {}
    for p in alle("UicOperatingPeriod"):
        von = dt.date.fromisoformat(t(p, "FromDate")[:10])
        zeitraum[p.get("id")] = [von + dt.timedelta(days=i) for i, b in enumerate(t(p, "ValidDayBits")) if b == "1"]
    for z in alle("DayTypeAssignment"):
        tage.setdefault(ref(z, "DayTypeRef"), set()).update(zeitraum.get(ref(z, "OperatingPeriodRef"), ()))
    halte = [(p.get("id"), t(p, "Name"), t(p, "Location/Latitude"), t(p, "Location/Longitude")) for p in alle("ScheduledStopPoint")]
    wer = {o.get("id"): t(o, "Name") for o in alle("Operator")}
    linien = [(l.get("id"), ref(l, "OperatorRef"), t(l, "PublicCode") or t(l, "ShortName"), t(l, "Name"), {"tram": 0, "metro": 1, "rail": 2, "water": 4, "funicular": 7}.get(t(l, "TransportMode"), 3))
              for l in alle("Line")]
    linie, punkt = {}, {}
    for m in alle("ServiceJourneyPattern"):
        linie[m.get("id")] = ref(m, "RouteView/LineRef")
        for s in m.iter(N + "StopPointInJourneyPattern"):
            punkt[s.get("id")] = (int(s.get("order")), ref(s, "ScheduledStopPointRef"))
    fahrten, zeiten, dienst = [], [], {}
    for f in alle("ServiceJourney"):
        dts = tuple(sorted(x.get("ref") for x in f.iter(N + "DayTypeRef")))
        dienst.setdefault(dts, f"s{len(dienst)}")
        fahrten.append((linie.get(ref(f, "ServiceJourneyPatternRef"), ""), dienst[dts], f.get("id")))
        plus, vor = 0, ""
        for z in sorted(f.iter(N + "TimetabledPassingTime"), key=lambda z: punkt[ref(z, "StopPointInJourneyPatternRef")][0]):
            o, h = punkt[ref(z, "StopPointInJourneyPatternRef")]
            ab = t(z, "DepartureTime") or t(z, "ArrivalTime")
            plus += 24 if ab < vor else 0       # über Mitternacht
            vor = ab
            ab = f"{int(ab[:2]) + plus:02d}{ab[2:]}"
            zeiten.append((f.get("id"), ab, ab, h, o))
    with zipfile.ZipFile(ziel, "w", zipfile.ZIP_DEFLATED) as z:
        def tabelle(name, kopf, zeilen):
            b = io.StringIO()
            w = csv.writer(b)
            w.writerow(kopf.split(","))
            w.writerows(zeilen)
            z.writestr(name, b.getvalue())
        ops = {l[1] for l in linien}
        tabelle("agency.txt", "agency_id,agency_name", [(o, wer.get(o) or o) for o in sorted(ops)])
        tabelle("stops.txt", "stop_id,stop_name,stop_lat,stop_lon", halte)
        tabelle("routes.txt", "route_id,agency_id,route_short_name,route_long_name,route_type", linien)
        tabelle("trips.txt", "route_id,service_id,trip_id", fahrten)
        tabelle("stop_times.txt", "trip_id,arrival_time,departure_time,stop_id,stop_sequence", zeiten)
        tabelle("calendar_dates.txt", "service_id,date,exception_type",
                [(s, d.strftime("%Y%m%d"), 1) for dts, s in dienst.items() for d in sorted(set().union(*(tage.get(x, set()) for x in dts)))])
    print(f"NeTEx: {len(linien)} Linien, {len(fahrten)} Fahrten, {len(halte)} Halte")


if __name__ == "__main__":
    main()
