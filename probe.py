from playwright.sync_api import sync_playwright
P="https://www.oev-info.ch/de/fahrplan-aktuell/fahrplan-abfragen/fahrplanabfrage-streckenfahrplan-und-abfahrtsplakate"
F="https://www.oev-info.ch/de/fahrplan-aktuell/fahrplanfelder-abfragen"
U=[("feld",F+"#/31.044"),("halt",F+"#/stop/8507100"),("plakat",P+"?id=8507100&name=Thun")]
out=open("diag/log.txt","w")
with sync_playwright() as p:
    b=p.chromium.launch(); c=b.new_context(viewport=dict(width=1100,height=1500),locale="de-CH")
    def zu(pg):
        try: pg.get_by_role("button",name="Auswahl speichern").click(timeout=4000); pg.wait_for_timeout(1500)
        except Exception as e: print("kein Hinweis",file=out)
    for n,u in U:
        pg=c.new_page()
        try:
            pg.goto(u,wait_until="load",timeout=60000); pg.wait_for_timeout(4000); zu(pg); pg.wait_for_timeout(4000)
            print("==",n,pg.url,file=out)
            pg.screenshot(path=f"diag/{n}.png")
            print([a for a in pg.evaluate("(()=>{const r=[];const w=n=>{for(const e of n.querySelectorAll('*')){if(e.shadowRoot)w(e.shadowRoot);if(e.tagName=='A'&&/publikation|#\\//.test(e.href))r.push(e.href)}};w(document);return r})()")][:8],file=out)
            if n=="plakat":
                pg.evaluate("document.querySelector('#tab-3-button').click()"); pg.wait_for_timeout(2500); pg.screenshot(path="diag/plakat_tab.png")
                i=pg.locator("abfahrts-plakat input").first
                print("Eingabe:",repr(i.input_value()),file=out)
                rq=[]; pg.on("request",lambda r:rq.append(r.url[:300]))
                i.click(); i.press_sequentially("Blumenstein, Dorf",delay=80); pg.wait_for_timeout(4000); pg.screenshot(path="diag/plakat_eingabe.png")
                i.press("ArrowDown"); i.press("Enter"); pg.wait_for_timeout(2500)
                print("\n".join(rq),"\nURL danach",pg.url,file=out); pg.screenshot(path="diag/plakat_wahl.png")
        except Exception as e: print(n,"FEHLER",e,file=out)
    r=c.request.get("https://widgets.oev-info.ch/publikation/jahresfpl/31.044.pdf"); print("PDF",r.status,r.headers.get("content-type"),len(r.body()),r.headers.get("last-modified"),file=out)
out.close()
