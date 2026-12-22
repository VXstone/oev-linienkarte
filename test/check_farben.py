"""Farbregeln: Zürich und Basel, gleiche Nummern bei Tram und Bus, Weiss aus OSM."""
import pathlib
import sys
import types

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))
import tf2loom  # noqa: E402

R = tf2loom.load_rules(str(ROOT / "config/farben.json"))
ZH, BS, BE = (47.38, 8.54), (47.56, 7.60), (46.95, 7.44)


def f(art, ref, op, ort, ersatz=False):
    return tf2loom.rule_colour(R, types.SimpleNamespace(route_type=art, ref=ref, operator=op, network=None), ort, op, ersatz)[0]


H = tf2loom.load_betreiberfarben(str(ROOT / "config/farben.json"))


def g(art, ref, op, ort, osm=None, name=""):
    mode = {"trolleybus": "bus"}.get(art, art)
    return tf2loom.farbe_bestimmen(R, H, types.SimpleNamespace(route_type=art, ref=ref, operator=op, network=None, name=name), mode, ort, op, osm)


faelle = [
    ("Plan geht vor OSM: Genf 12 orange", g("tram", "12", "TPG", (46.20, 6.15), "112233")[0] == "ffa500"),
    ("IC 1 mit und ohne Leerzeichen aus dem Fernverkehrsplan", g("train", "IC 1", "SBB", BE)[0] == g("train", "IC1", "SBB", BE)[0] == "e33d2d"),
    ("OSM-Farbe geht vor Hausfarbe", g("bus", "999", "PostAuto AG", BE, "123456") == ("123456", "OSM")),
    ("Postauto ohne Farbe gelb, tpf weinrot", g("bus", "999", "PostAuto AG", BE)[0] == "ffcc00" and g("bus", "999", "TPF Auto", BE)[0] == "8c1d40"),
    ("Basel: Bus in OSM grau -> BLT gelb; Schwarz bleibt", g("bus", "64", "BLT Auto", BS, "c0c0c0")[0] == "f7d417" and g("bus", "N1", "BLT Auto", BS, "000000")[0] == "000000"),
    ("Unbekannter Betreiber bleibt grau", g("bus", "999", "Irgendwer", BE)[1] == "unbekannt"),
    ("Zürich Tram 13 gelb", f("tram", "13", "VBZ", ZH) == "ffd200"),
    ("Zürich Bus 46 grün", f("trolleybus", "46", "VBZ", ZH) == "c5dfa5"),
    ("Zürich Bus 66 hellblau nur als Ersatz", f("bus", "66", "VBZ", ZH) is None and f("bus", "66", "VBZ", ZH, True) == "82bfe7"),
    ("Postauto in Zürich nicht hellblau", f("bus", "220", "PAZ", ZH, True) is None),
    ("Basel Tram 6 blau, deutscher Bus 6 nicht", f("tram", "6", "BVB", BS) == "0068b2" and f("bus", "6", "SWEG", BS) is None),
    ("Bern Tram 6 nicht von Basel/Zürich übernommen", f("tram", "6", "Bernmobil", BE) not in ("0068b2", "d89d3e")),
    ("Weiss gilt als keine Farbe", tf2loom.fast_weiss("ffffff") and not tf2loom.fast_weiss("fec800")),
]
for t, ok in faelle:
    print(("OK   " if ok else "FEHLT ") + t)
sys.exit(0 if all(ok for _, ok in faelle) else 1)
