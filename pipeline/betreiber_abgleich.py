"""Betreibernamen aus OSM über den Fahrplan zusammenführen (BOB = Berner Oberland-Bahnen, BLS-ths = BLS Schiff).

Grundlage ist die Prüfliste (gtfs_check.py): Dort ist jede OSM-Linie über Nummer und Haltefolge einem Betreiber im
Fahrplan zugeordnet. Führt der Fahrplan zwei OSM-Namen unter demselben Betreiber UND sind die Namen ähnlich, werden sie
zusammengelegt (config/betreiber_auto.json). Gleich im Fahrplan, aber anders benannt: nur auf die Kontrollliste
(web/data/teile/betreiber.md). Einträge von Hand in config/betreiber.json gehen immer vor.

Aufruf: python pipeline/betreiber_abgleich.py web/data/schweiz/pruefliste.json [weitere Prüflisten]
"""
import collections
import json
import pathlib
import re
import sys
import unicodedata

HAND, AUTO, LISTE = (pathlib.Path(x) for x in ("config/betreiber.json", "config/betreiber_auto.json", "web/data/teile/betreiber.md"))
FUELL = {"ag", "sa", "gmbh", "und", "de", "du", "la", "le", "les", "des", "der", "die", "sur", "lac", "bus", "auto", "bahn", "bahnen",
         "transports", "publics", "service", "automobiles", "verkehrsbetriebe", "verkehrsbetrieb", "busbetrieb", "schweizerische", "schweiz"}


def flach(s):
    s = unicodedata.normalize("NFKD", s.lower().replace("ß", "ss"))
    return "".join(c for c in s if not unicodedata.combining(c))


def worte(s):
    return re.findall(r"[a-z0-9]+", flach(s))


def stamm(s):
    """«BLS-ths», «TPG: Globe Limo», «BOS/rtb», «TPF Auto», «MGB (fo)» -> Teil vor dem Zusatz"""
    return flach(re.split(r"\s*[:/(]|-(?=[a-z]{2,4}$)|\s+(?:auto|bus|ag|sa|gmbh)$", s.strip(), flags=re.I)[0]).strip()


def kuerzel(name, kurz):
    """Ist kurz aus den Anfangsbuchstaben von name gebildet? (Berner Oberland-Bahnen -> bob)"""
    w, k = worte(name), "".join(worte(kurz))
    anfang = "".join(x[0] for x in w)
    return 2 <= len(k) <= 6 and (anfang == k or anfang.startswith(k) and len(k) >= 3)


def aehnlich(a, b):
    if stamm(a) == stamm(b) or kuerzel(a, stamm(b)) or kuerzel(b, stamm(a)):
        return True
    wa, wb = set(worte(a)) - FUELL, set(worte(b)) - FUELL
    return bool({x for x in wa & wb if len(x) >= 4})


def main():
    hand = {k.lower(): v for k, v in json.load(open(HAND, encoding="utf-8"))["namen"].items()}
    kanon = lambda n: hand.get(n.lower(), n)
    stimmen, linien = collections.defaultdict(collections.Counter), collections.Counter()
    for p in sys.argv[1:]:
        for x in json.load(open(p, encoding="utf-8"))["linien"]:
            if x.get("betreiber") and x.get("fahrplan_betreiber"):
                stimmen[kanon(x["betreiber"])][kanon(x["fahrplan_betreiber"])] += 1
                linien[kanon(x["betreiber"])] += 1
    gruppen = collections.defaultdict(list)
    for o, c in stimmen.items():
        f, n = c.most_common(1)[0]
        if n >= .8 * sum(c.values()):
            gruppen[f].append(o)
    auto, zeilen = {}, []
    for f, namen in sorted(gruppen.items()):
        # Anzeigename: der häufigste Name aus OSM, bei Zusätzen der Stamm
        haupt = max(namen, key=lambda o: (linien[o], -len(o)))
        for n in set(namen) | {f}:
            if n == haupt:
                continue
            if aehnlich(n, haupt) or n == f and linien[haupt] >= 4 or aehnlich(n, f) and aehnlich(haupt, f):
                if n.lower() not in hand:
                    auto[n] = haupt
            elif n in stimmen:
                zeilen.append(f"| {n} | {haupt} | {f} | {linien[n]} |")
    AUTO.write_text(json.dumps({"_info": "Automatisch erzeugt von pipeline/betreiber_abgleich.py – nicht von Hand ändern. "
                                         "betreiber.json geht vor.", "namen": dict(sorted(auto.items()))}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    LISTE.write_text("# Betreiber: gleich im Fahrplan, aber anders benannt\n\nNicht zusammengelegt. Soll es doch sein: in `config/betreiber.json` eintragen.\n\n"
                     "| Name in OSM | gleicher Betreiber wie | Name im Fahrplan | Varianten |\n|---|---|---|---|\n" + "\n".join(zeilen) + "\n", encoding="utf-8")
    print(f"Betreiber: {len(stimmen)} Namen, {len(auto)} automatisch zusammengelegt, {len(zeilen)} zur Kontrolle")


if __name__ == "__main__":
    main()
