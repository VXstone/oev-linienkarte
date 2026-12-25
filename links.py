import requests
for u in "https://www.asfautolinee.it/ https://www.ctpi.it/ https://www.autolineevaresine.it/ https://www.fnmautoservizi.it/ https://www.leccotrasporti.it/ https://www.lineelecco.it/ https://www.stie.it/ https://www.amsc.it/ https://www.vcotrasporti.it/ https://www.safduemila.com/ https://www.comazzibus.com/ https://www.svap.it/ https://aosta.arriva.it/ https://www.regione.vda.it/trasporti/ https://www.vitagroup.it/ https://www.muoversiinpiemonte.it/ https://bip.piemonte.it/ https://www.atapspa.it/".split():
    try:
        r = requests.get(u, timeout=15, headers={"User-Agent": "Mozilla/5.0"}); t = r.text; i = t.lower().find("<title")
        print(u, r.status_code, r.url[:70], t[i:i + 90].replace("\n", " "))
    except Exception as x: print(u, "FEHLER", type(x).__name__)

