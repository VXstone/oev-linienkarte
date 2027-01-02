"""Fasst den Fahrplan (GTFS) zu Fahrtmustern zusammen: je Linie und Haltefolge die Anzahl Kurse je Tagesart und Saison.

Aufruf: python pipeline/gtfs_muster.py data/raw/gtfs.zip data/work/muster.json.gz [--zusatz: dazu config/zusatzlinien.json]

Tagesarten: Mo–Fr (Di–Do als Bezug), Sa, So jeweils Tag (Betriebstag bis 1 Uhr), dazu die Nächte Fr/Sa und Sa/So
(1.00–4.30 Uhr nach der Fahrtmitte, alle Linien, die dann fahren – auch Taglinien). Saisons: Winter (Januar–März), Sommer (Mitte August–Anfang Oktober,
nach den Schulferien, wenn die Bergbahnen noch fahren). Bezug ist je Linie und Fall der Tag mit dem drittgrössten Angebot
aus rund zehn Wochen: So zählt das normale Angebot, auch wenn die Strecke an vielen Wochenenden wegen Bauarbeiten gesperrt
ist, und einzelne Tage mit Zusatzkursen (Fasnacht, Fussball) schlagen nicht durch.

Kurse auf Bestellung (Rufbus, siehe auf_bestellung) stehen als eigene Muster mit der Gattung «RUB», versteckter Bahnersatz (bahnersatz.py,
nur mit --zusatz) mit der Gattung «ERS» und den Kursen dazu in "ersatz": {Nummer des Musters: [Kurs, …]}.

Zahlen je Muster, je Saison: [Mo–Fr 7–19 Uhr, Mo–Fr ganzer Tag, Sa 7–19, Sa ganz, So 7–19, So ganz, Nacht Fr/Sa, Nacht Sa/So]
"""
import collections
import csv
import datetime as dt
import gzip
import io
import json
import re
import sys
import zipfile

from bahnersatz import finden

ART = [((0, 0), "tram"), ((900, 999), "tram"), ((1, 1), "metro"), ((400, 499), "metro"), ((2, 2), "train"), ((100, 199), "train"),
       ((3, 3), "bus"), ((11, 11), "bus"), ((200, 299), "bus"), ((700, 799), "bus"), ((4, 4), "ferry"), ((1000, 1099), "ferry"), ((1200, 1200), "ferry"),
       ((5, 5), "funi"), ((7, 7), "funi"), ((1400, 1499), "funi"), ((6, 6), "seil"), ((1300, 1399), "seil")]
FAELLE = ("mf", "sa", "so", "nfr", "nsa")

GATTUNG = {"ICE", "EC", "TGV", "RJ", "RJX", "EN", "NJ"}      # Fernzüge, die im Schweizer Fahrplan keine Liniennummer haben


def art(rt):
    return next((m for (a, b), m in ART if a <= int(rt) <= b), None)


def auf_bestellung(gattung, hinweise):
    """Rufbus: Gattung RUB, oder der Kurs ist im Fahrplan als Taxi (TX) mit Reservationspflicht (RR) gekennzeichnet (N34 Davos läuft dort
    unter der Gattung «Bus»). RR allein genügt nicht: Das haben auch Reisebusse mit Platzreservation (Bernina-Express-Bus)."""
    return gattung == "RUB" or {"RR", "TX"} <= set((hinweise or "").split())


def bezugstage(von, bis):
    """Montage der Bezugswochen je Saison aus dem Fahrplanjahr der Datei."""
    j = bis.year
    out = {}
    for s, montage in (("w", (j, 1, 11)), ("s", (j, 8, 16))):
        w = []
        for n in range(10 if s == "w" else 8):
            mo = dt.date(*montage) + dt.timedelta(weeks=n)
            mo -= dt.timedelta(days=mo.weekday())
            if von <= mo and mo + dt.timedelta(days=7) <= bis:
                w.append(mo)
        out[s] = w
    return out


def zusatz(erg, pfad="config/zusatzlinien.json"):
    """Linien anhängen, die im Schweizer Fahrplan fehlen (Ortsbus Zuoz)"""
    Z, nr = json.load(open(pfad, encoding="utf-8")), {}
    for l in Z["linien"]:
        halte = Z["halte"][l["betreiber"]]
        for f in l["fahrten"]:
            folge = []
            for h in f["halte"]:
                if (l["betreiber"], h) not in nr:
                    nr[l["betreiber"], h] = len(erg["halte"])
                    erg["halte"].append([f"{halte['ort']}, {h}", *halte[h], 1])
                folge.append(nr[l["betreiber"], h])
            w, s = f["kurse"]
            erg["muster"].append([l["nummer"], l["art"], l["betreiber"], "B", "", folge, [w] * 6 + [0, 0] + [s] * 6 + [0, 0]])
    print("Zusatzlinien:", ", ".join(f"{l['betreiber']} {l['nummer']}" for l in Z["linien"]))


def main():
    gtfs, ziel = sys.argv[1:3]
    z = zipfile.ZipFile(gtfs)
    rd = lambda n: csv.DictReader(io.TextIOWrapper(z.open(n), "utf-8-sig"))
    d = lambda x: dt.date(int(x[:4]), int(x[4:6]), int(x[6:8]))
    kal = list(rd("calendar.txt")) if "calendar.txt" in z.namelist() else []
    daten = [r["date"] for r in rd("calendar_dates.txt")] if not kal else []      # manche Netze nennen nur einzelne Tage
    von, bis = d(min([r["start_date"] for r in kal] + daten)), d(max([r["end_date"] for r in kal] + daten))
    heute = dt.date.today()
    bis = min(bis, dt.date((heute + dt.timedelta(days=120)).year, 12, 31))      # manche Dateien nennen «gültig bis 2100»
    wochen = bezugstage(von, bis)
    if all(len(ws) < 4 for ws in wochen.values()):      # Fahrplan mit kurzem Horizont (Piemont: 30 Tage): nehmen, was da ist, möglichst ohne Festtage
        mo = max(von, heute - dt.timedelta(days=60))
        mo += dt.timedelta(days=-mo.weekday() % 7)
        alle = [mo + dt.timedelta(weeks=n) for n in range(60) if mo + dt.timedelta(weeks=n, days=7) <= bis]
        wochen = {"w": ([w for w in alle if not (w.month, w.day) >= (12, 19) and not (w.month, w.day) < (1, 7)] or alle)[:10], "s": []}
    # (saison, fall, woche) -> Betriebstage, von denen Kurse zählen: Nacht = Vortag ab 25.00 und Folgetag bis 4.30 Uhr
    tage = collections.defaultdict(list)      # datum -> [(index, art)]  art: tag | nacht_ab | nacht_frueh
    faelle = []
    for s, ws in wochen.items():
        for k, mo in enumerate(ws):
            for f, plus, wie in (("mf", 1 + k % 3, "tag"), ("sa", 5, "tag"), ("so", 6, "tag"), ("nfr", 4, "nacht"), ("nsa", 5, "nacht")):
                i = len(faelle)
                faelle.append((s, f, k))
                t = mo + dt.timedelta(days=plus)
                if wie == "tag":
                    tage[t].append((i, "tag"))
                else:
                    tage[t].append((i, "ab"))
                    tage[t + dt.timedelta(days=1)].append((i, "frueh"))
    ohne = {s for s, ws in wochen.items() if len(ws) < 4} if any(len(ws) >= 4 for ws in wochen.values()) else {"s"}      # Fahrplan reicht nicht so weit: andere Saison gilt auch hier
    print("Bezugstage:", {s: [str(m) for m in ws] for s, ws in wochen.items()})
    aktiv = collections.defaultdict(set)      # service_id -> {(fall, art)}
    ersatz_suchen = "--zusatz" in sys.argv      # nur im Schweizer Fahrplan
    voll, n_tage = collections.defaultdict(int), (bis - von).days + 1      # service_id -> alle Verkehrstage als Bitfolge ab «von»
    je_wt = [sum(1 << i for i in range((w - von.weekday()) % 7, n_tage, 7)) for w in range(7)]
    wt = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
    for r in kal:
        a, b = d(r["start_date"]), d(r["end_date"])
        if ersatz_suchen and min(b, bis) >= a:
            spanne = (1 << (min(b, bis) - von).days + 1) - (1 << (a - von).days)
            voll[r["service_id"]] = sum(je_wt[w] for w in range(7) if r[wt[w]] == "1") & spanne
        for t, l in tage.items():
            if a <= t <= b and r[wt[t.weekday()]] == "1":
                aktiv[r["service_id"]].update((t, *x) for x in l)
    if "calendar_dates.txt" in z.namelist():
        for r in rd("calendar_dates.txt"):
            t = d(r["date"])
            if ersatz_suchen and von <= t <= bis:
                bit = 1 << (t - von).days
                voll[r["service_id"]] = voll[r["service_id"]] | bit if r["exception_type"] == "1" else voll[r["service_id"]] & ~bit
            if t in tage:
                e = {(t, *x) for x in tage[t]}
                if r["exception_type"] == "1":
                    aktiv[r["service_id"]] |= e
                else:
                    aktiv[r["service_id"]] -= e
    agen = {r.get("agency_id", ""): r["agency_name"] for r in rd("agency.txt")}
    linie = {}
    for r in rd("routes.txt"):
        a = art(r["route_type"])
        if a:
            linie[r["route_id"]] = ((r.get("route_short_name") or r.get("route_long_name") or "").strip(), a, agen.get(r.get("agency_id", ""), ""),
                                    (r.get("route_desc") or "").strip(), (r.get("route_long_name") or "").strip())
    trips, zuege = {}, {}
    for r in rd("trips.txt"):
        rid = r["route_id"]
        if ersatz_suchen and rid in linie and linie[rid][1] == "train" and voll.get(r["service_id"]):
            zuege[r["trip_id"]] = (linie[rid][0] or linie[rid][3], voll[r["service_id"]])      # auch Züge, die an keinem Bezugstag fahren
        if rid not in linie or not aktiv.get(r["service_id"]):
            continue
        l, zug = linie[rid], (r.get("trip_short_name") or "").strip()
        if l[1] == "train" and l[0] in GATTUNG and zug.isdigit():      # Fernzug ohne Liniennummer: Zugnummer merken (takt.py, config/zugnummern.json)
            linie[rid, zug] = (*l[:4], zug)
            rid = (rid, zug)
        if l[1] == "bus" and l[3] != "RUB" and auf_bestellung(l[3], r.get("hints")):
            linie[rid, "RUB"] = (*l[:3], "RUB", l[4])
            rid = (rid, "RUB")
        trips[r["trip_id"]] = (rid, r["service_id"])
    print(len(linie), "Linien,", len(trips), "Kurse an den Bezugstagen")
    halt, eltern = {}, {}
    for r in rd("stops.txt"):
        if not (r.get("stop_lat") or "").strip():
            continue
        halt[r["stop_id"]] = (r["stop_name"], round(float(r["stop_lat"]), 5), round(float(r["stop_lon"]), 5), int(bool(re.match(r"(Parent)?85\d{5}|(Parent)?ch:1:sloid:\d{1,5}(:|$)", r["stop_id"]))))
        if r.get("parent_station"):
            eltern[r["stop_id"]] = r["parent_station"]
    muster = collections.defaultdict(lambda: [[0, 0] for _ in faelle])

    def fertig(trip, folge):
        folge = sorted((x for x in folge if x[1] in halt), key=lambda x: x[0])
        rid, sid = trips[trip]
        stops = tuple(x[1] for x in folge)
        folge = [x for x in folge if x[2] is not None]      # Zeiten stehen manchmal nur an wichtigen Halten
        if len(stops) < 2 or not folge:
            return
        h = (folge[0][2] + folge[-1][2]) / 2      # Mitte der Fahrt
        m = muster[linie[rid], stops]
        if trip in ersatz and ersatz[trip] not in ers_kurse[linie[rid], stops]:
            ers_kurse[linie[rid], stops].append(ersatz[trip])
        for _, i, wie in aktiv[sid]:
            if wie == "tag" and 4.5 <= h < 25:
                m[i][1] += 1
                m[i][0] += 7 <= h < 19
            elif wie == "ab" and 25 <= h < 28.5 or wie == "frueh" and 1 <= h < 4.5:
                m[i][1] += 1

    std = lambda t: int(t[:-6]) + int(t[-5:-3]) / 60 if t.strip() else None
    akt, folge = None, []
    with z.open("stop_times.txt") as fh:
        r = csv.reader(io.TextIOWrapper(fh, "utf-8-sig"))
        k = {n: i for i, n in enumerate(next(r))}
        it, ist, isq, idp, iar = k["trip_id"], k["stop_id"], k["stop_sequence"], k["departure_time"], k["arrival_time"]
        offen = {}
        for x in r:
            t = x[it]
            if t not in trips and t not in zuege:
                continue
            if t != akt:
                if akt is not None:
                    offen.setdefault(akt, []).extend(folge)
                akt, folge = t, []
            folge.append((int(x[isq]), x[ist], std(x[idp] or x[iar])))
        if akt is not None:
            offen.setdefault(akt, []).extend(folge)
    ersatz = {}
    if ersatz_suchen:
        folge_von = lambda f: [(s, h) for _, s, h in sorted((x for x in f if x[1] in halt), key=lambda x: x[0])]
        busse = [(t, linie[trips[t][0]][:3], voll[trips[t][1]], folge_von(f)) for t, f in offen.items()
                 if t in trips and linie[trips[t][0]][1] == "bus" and linie[trips[t][0]][3] not in ("EV", "RUB")]
        ersatz = finden(busse, [(*zuege[t], folge_von(f)) for t, f in offen.items() if t in zuege], halt, von, n_tage)
        del busse
        for t in ersatz:
            rid, sid = trips[t]
            linie[rid, "ERS"] = (*linie[rid][:3], "ERS", linie[rid][4])
            trips[t] = ((rid, "ERS"), sid)
    ers_kurse = collections.defaultdict(list)      # (Linie, Halte) -> Ersatzkurse
    for t, f in offen.items():
        if t in trips:
            fertig(t, f)
    # Bezugstag je Linie und Fall wählen, Muster mit gleichen Haltestellen-Namen zusammenfassen
    hid, hl, out = {}, [], collections.defaultdict(lambda: [0] * 16)
    summe, ers = {}, collections.defaultdict(list)
    for (l, stops), m in muster.items():
        folge = []
        for s in stops:
            h = halt[s]
            key = (h[0], round(h[1], 3), round(h[2], 3))
            if key not in hid:
                hid[key] = len(hl)
                hl.append(h)
            folge.append(hid[key])
        key = (l, tuple(folge))
        if key not in summe:
            summe[key] = [[0, 0] for _ in faelle]
        ers[key] += [x for x in ers_kurse.get((l, stops), ()) if x not in ers[key]]
        for i, (a, b) in enumerate(m):
            summe[key][i][0] += a
            summe[key][i][1] += b
    angebot = collections.defaultdict(lambda: [0] * len(faelle))      # Linie -> je Fall und Woche bediente Halte
    for (l, folge), m in summe.items():
        for i, (_, b) in enumerate(m):
            angebot[l[:3]][i] += b * len(folge)
    bezug = {}
    for l, v in angebot.items():
        bezug[l] = [sorted(ix, key=lambda i: -v[i])[min(2, len(ix) - 1)] if ix else None
                    for ix in ([i for i, (a, b, _) in enumerate(faelle) if (a, b) == (s, f)] for s in ("w", "s") for f in FAELLE)]
        if l[0] in ("IC1", "IR15") and l[1] == "train":
            print(l, {f"{s}-{f}": [v[i] for i, (a, b, _) in enumerate(faelle) if (a, b) == (s, f)] for s in ("w", "s") for f in FAELLE})
    for key, m in summe.items():
        w = []
        for n, i in enumerate(bezug[key[0][:3]]):
            a, b = m[i] if i is not None else (0, 0)
            w += [a, b] if n % 5 < 3 else [b]
        if len(ohne) == 1:
            w = w[:8] * 2 if "s" in ohne else w[8:] * 2
        if any(w):
            out[key] = w
    erg = {"wochen": {s: [str(m) for m in ws] for s, ws in wochen.items()}, "halte": hl,
           "muster": [[*l, list(f), w] for (l, f), w in out.items()],
           "ersatz": {n: ers[key] for n, key in enumerate(out) if ers[key]}}
    for n, x in erg["ersatz"].items():
        m = erg["muster"][n]
        print("Bahnersatz:", m[2], m[0], hl[m[5][0]][0], "–", hl[m[5][-1]][0], *(f"{k['tage']} {k['zeit']} {k['von']}–{k['bis']} statt {'/'.join(k['zug'])}" for k in x), sep=" | ")
    if "--zusatz" in sys.argv:
        zusatz(erg)
    with gzip.open(ziel, "wt", encoding="utf-8") as fh:
        json.dump(erg, fh, ensure_ascii=False, separators=(",", ":"))
    print(len(erg["muster"]), "Muster,", len(hl), "Halte;", dict(collections.Counter(x[1] for x in erg["muster"])))


if __name__ == "__main__":
    main()
