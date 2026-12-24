import json, subprocess, requests, pathlib
ids = {}
for e in json.load(open("/tmp/gtfs_liste.json")):
    t = (e["titel"] + " " + str(e["datei"])).lower()
    for k, w in dict(mobigo70="haute-saône - 70", mobigo25="doubs - 25", mobigo="lignes régulières de la région", mobigo39="jura - 39", sncf="réseau sncf tgv", express="cars région express", ain="ain (01)", evolity="évolity", optymo="réseau urbain optymo", duobus="duobus").items():
        if w in t: ids[k] = e
for k, e in ids.items():
    r = subprocess.run(["curl", "-fsSL", "--retry", "3", "-m", "200", "-o", f"diag/gtfs_{k}.zip", e["url2"] or e["url"]])
    print(k, e["id"], r.returncode, e["url2"])
for u in ["https://www.viamobigo.fr/", "https://www.optymo.fr/", "https://www.evolity.fr/", "https://www.duobus.fr/", "https://www.duobus.com/", "https://www.tcp.voyage/", "https://tcp.voyage/", "https://www.auvergnerhonealpes.fr/carsregion", "https://carsregionexpress.auvergnerhonealpes.fr/", "https://carsregionain.auvergnerhonealpes.fr/", "https://www.mobivals.fr/", "https://www.mobi-vals.fr/", "https://www.valserhone.fr/", "https://www.ter.sncf.com/bourgogne-franche-comte", "https://www.ter.sncf.com/auvergne-rhone-alpes","https://www.saint-claude.fr/"]:
    try:
        r = requests.get(u, timeout=20, headers={"User-Agent": "Mozilla/5.0"}); t = r.text; i = t.lower().find("<title")
        print(u, r.status_code, r.url, t[i:i + 120].replace("\n", " "))
    except Exception as x: print(u, "FEHLER", str(x)[:80])
