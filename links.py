import requests
for u in "https://www.fluo.eu/ https://www.solea.info/ https://www.distribus.com/ https://www.sibra.fr/ https://www.tac-mobilites.fr/ https://www.star-t.fr/ https://www.start-mobilite.fr/ https://www.thononagglo.fr/ https://www.arvimobilite.fr/ https://www.arvi-mobilites.fr/ https://www.2ccam.fr/ https://www.chamonix-mobilite.com/ https://chamonix-mobilites.com/ https://www.chamonix.montblancbus.com/ https://www.jybus.fr/ https://www.rumilly-terredesavoie.fr/ https://www.rvl-online.de/ https://www.wtv-online.de/ https://www.vhb-info.de/ https://www.bodo.de/ https://www.mein-move.de/ https://www.move-verbund.de/ https://www.rvf.de/ https://www.evad.fr/ https://www.eva-d.fr/ https://www.proximiti.fr/ https://www.montblancbus.com/ https://www.bahn.de/".split():
    try:
        r = requests.get(u, timeout=15, headers={"User-Agent": "Mozilla/5.0"}); t = r.text; i = t.lower().find("<title")
        print(u, r.status_code, r.url[:70], t[i:i + 90].replace("\n", " "))
    except Exception as x: print(u, "FEHLER", type(x).__name__)
