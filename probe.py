from playwright.sync_api import sync_playwright
import time
out=open("diag/log.txt","w")
with sync_playwright() as p:
    b=p.chromium.launch(); c=b.new_context(locale="de-CH"); pg=c.new_page()
    pg.goto("https://www.oev-info.ch/de/fahrplan-aktuell/fahrplan-abfragen/fahrplanabfrage-streckenfahrplan-und-abfahrtsplakate?tab=tab-3",wait_until="load"); pg.wait_for_timeout(5000)
    print("Reiter 3 aktiv:",pg.evaluate("document.querySelector('#tab-3-button').getAttribute('aria-selected')"),file=out)
    for n in ("31.003","30.010","70.031","900","800.06","3310","60.211","250.1","62.118"):
        r=c.request.fetch(f"https://widgets.oev-info.ch/publikation/jahresfpl/{n}.pdf",method="HEAD"); print(n,r.status,r.headers.get("content-type"),r.headers.get("last-modified"),file=out); time.sleep(3)
out.close()
