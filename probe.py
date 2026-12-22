from playwright.sync_api import sync_playwright
P="https://www.oev-info.ch/de/fahrplan-aktuell/fahrplan-abfragen/fahrplanabfrage-streckenfahrplan-und-abfahrtsplakate"
F="https://www.oev-info.ch/de/fahrplan-aktuell/fahrplanfelder-abfragen"
U=[("feld",F+"#/31.044"),("plakat",P+"?id=8507100&name=Thun#tab-3"),("plakat2",P+"?id=8508379&name=Blumenstein,%20Dorf#tab-3")]
with sync_playwright() as p:
    b=p.chromium.launch(); 
    for n,u in U:
        pg=b.new_page(viewport=dict(width=1100,height=1500)); rq=[]
        pg.on("response",lambda r:rq.append(f"{r.status} {r.request.method} {r.url[:200]} {(r.request.post_data or '')[:900]}") if any(k in r.url for k in("opch","opentransport","publikation","efa")) else None)
        try:
            pg.goto(u,wait_until="load",timeout=60000); pg.wait_for_timeout(9000)
            pg.screenshot(path=f"diag/{n}.png")
            t=pg.evaluate("document.querySelector('main').innerText"); open(f"diag/{n}.txt","w").write(pg.url+"\n"+t+"\n----\n"+"\n".join(rq))
            print(n,[a for a in pg.evaluate("[...document.querySelectorAll('a[href*=publikation]')].map(a=>a.href)")])
            if n!="feld":
                pg.evaluate("document.querySelector('#tab-3-button').click()"); pg.wait_for_timeout(4000); pg.screenshot(path=f"diag/{n}_tab.png")
            else: open("diag/links.txt","w").write("\n".join(pg.evaluate("[...document.querySelectorAll('main a')].map(a=>a.href)")))
        except Exception as e: open(f"diag/{n}.txt","w").write(str(e))
