"""Neueste GTFS-Datei des Schweizer Fahrplans finden (CKAN-Schnittstelle von opendata.swiss).

Gibt die Download-Adresse aus; Protokoll auf stderr. Der Datensatz «fahrplan-2026-gtfs2020»
enthält auch den Fahrplan 2027 (Routen mit «-j27-»), darum zuerst 2027, dann 2026 versuchen."""
import json, sys, urllib.request
UA = {"User-Agent": "oev-linienkarte (github.com/VXstone/oev-linienkarte)"}
for base in ["https://ckan.opendata.swiss", "https://opendata.swiss", "https://data.opentransportdata.swiss", "https://opentransportdata.swiss"]:
    for ds in [f"fahrplan-{y}-gtfs2020" for y in (2027, 2026)] + [f"timetable-{y}-gtfs2020" for y in (2027, 2026)]:
        url = f"{base}/api/3/action/package_show?id={ds}"
        try:
            d = json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30))
            res = [r for r in d["result"]["resources"] if str(r.get("url", "")).lower().endswith(".zip")]
            res.sort(key=lambda r: r.get("created") or "", reverse=True)
            print(f"OK {url}: {len(res)} ZIP, neueste {res[0]['url']}", file=sys.stderr)
            print(res[0]["url"])
            sys.exit(0)
        except Exception as e:
            print(f"-- {url}: {e}", file=sys.stderr)
sys.exit(1)
