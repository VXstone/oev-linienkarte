"""Logische Fahrwege der Bahn: Wendezug, paralleles Gleis, echte Verzweigung"""
import pathlib
import sys

from shapely.geometry import LineString

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "pipeline"))
from bahnwege import KX, KY, entwirren, logisch  # noqa: E402
from tf2loom import durchfahrt  # noqa: E402

X, Y = 7.4 * KX, 46.9 * KY
L = lambda *ps: LineString([((X + x) / KX, (Y + y) / KY) for x, y in ps])
O = lambda n, x, y, r=100: (n, (X + x) / KX, (Y + y) / KY, r)
B = [O("Mitte", 0, 0, 150), O("Ost", 5000, 0), O("Nord", 5000, 3000), O("Mitte Tief", -20, 120, 60), O("Mitte RBS", 30, -150, 60), O("Wank", 9000, 9045, 130)]
T = {"a": (L((0, 10), (2500, 20), (5000, 0)), {"Mitte", "Ost"}), "a2": (L((0, 10), (2500, 20), (5000, 0)), {"Mitte", "Ost"}),
     "parallel": (L((0, -40), (2500, -80), (5000, 10)), {"Mitte", "Ost"}),
     "wende": (L((5000, 0), (0, 0), (-600, 5), (0, 40), (5000, 30)), {"Mitte", "Ost"}),
     "abzweig": (L((0, -30), (1500, -60), (2500, 25), (5000, 3000)), {"Mitte", "Nord"}),
     "tief": (L((-20, 120), (1000, 60), (2500, 20), (5000, 0)), {"Mitte Tief", "Ost"}), "w1": (L((7000, 8600), (9000, 9090), (10000, 11000)), {"Wank"}), "w1b": (L((7000, 8600), (9000, 9080), (10000, 11000)), {"Wank"}),
     "w2": (L((7000, 8560), (9000, 9000), (11000, 8200)), {"Wank"}), "w2b": (L((7000, 8560), (9000, 8995), (11000, 8200)), {"Wank"}), "w2x": (L((7000, 8550), (9000, 8990), (11000, 8200)), set()), "rbs": (L((30, -150), (0, -3000)), {"Mitte RBS"})}
W = {k: [(x * KX - X, y * KY - Y) for x, y in v[0].coords] for k, v in logisch(T, B, durchfahrt).items()}
ok = True


def pruefe(name, gut):
    global ok
    ok &= bool(gut)
    print("OK  " if gut else "FEHLT", name)


pruefe("paralleles Gleis liegt auf dem gemeinsamen Weg", LineString(W["parallel"]).hausdorff_distance(LineString(W["a"])) < 1)
pruefe("Wendezug fährt nicht über den Bahnhof hinaus", min(x for x, _ in W["wende"]) > -1)
pruefe("Abzweigung trennt sich erst an der Weiche", all(LineString(W["a"]).distance(LineString([p, p])) < 1 for p in W["abzweig"] if p[0] < 2300)
       and abs(W["abzweig"][-1][1] - 3000) < 1)
pruefe("Tiefbahnhof ist eigener Bahnhof, Zufahrt gemeinsam", min(abs(x + 20) + abs(y - 120) for x, y in W["tief"]) < 1
       and all(LineString(W["a"]).distance(LineString([p, p])) < 1 for p in W["tief"] if p[0] > 300))
pruefe("Bahnhofteil mit eigener Strecke bleibt für sich", min(abs(x - 30) + abs(y + 150) for x, y in W["rbs"]) < 1)
w = LineString(W["w2"])
pruefe("Perrons auf zwei Ästen: kein Spitz", abs(w.distance(LineString([(9000, 9000)] * 2))) < 6 and w.length < LineString([(7000, 8560), (9000, 9000), (11000, 8200)]).length + 60)


class R:
    pass


r, h = R(), []
for x in (0, 3000, 6000):
    st = R()
    st.name, st.lon, st.lat = f"H{x}", (X + x) / KX, Y / KY
    h.append(st)
o = [(x, 0) for x in range(0, 6001, 500)]
r.geometry, r.stops, r.ref = L(*o[6:], *o[6:][::-1], *o[:7], *o[:7][::-1], *o), [h[1], h[0], h[2], h[1]], "151"
entwirren([r])
pruefe("ungeordnete Relation wird ein einfacher Weg", abs(r.geometry.length * KX - 6000) < 5 and [s.name for s in r.stops] == ["H0", "H3000", "H6000"])
sys.exit(not ok)
