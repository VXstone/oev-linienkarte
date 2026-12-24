import requests
for u in "https://www.vmobil.at/ https://www.suedtirolmobil.info/ https://www.stps.it/ https://www.busperego.com/ https://www.silvestribus.it/ https://www.gianolinibus.it/ https://www.muoversi.regione.lombardia.it/ https://www.vvt.at/ https://www.trenord.it/ https://www.oebb.at/".split():
    try:
        r = requests.get(u, timeout=15, headers={"User-Agent": "Mozilla/5.0"}); t = r.text; i = t.lower().find("<title")
        print(u, r.status_code, r.url[:70], t[i:i + 90].replace("\n", " "))
    except Exception as x: print(u, "FEHLER", type(x).__name__)

r = requests.get("https://www.cciss.it/nap/mmtis/public/api/v1/download/blob/Asset/132275/checkedResource", timeout=60, headers={"User-Agent": "Mozilla/5.0"}); open("diag/132275.xml.gz", "wb").write(r.content); print(r.status_code, len(r.content))
