"""Zwei verschiedene Strassen zwischen denselben zwei Haltestellen: LOOM kennt je Knotenpaar nur eine Kante, darum teilen."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "pipeline"))
from tf2loom import doppelkanten_teilen  # noqa: E402

E = lambda i, a, b, *c: {"type": "Feature", "geometry": {"type": "LineString", "coordinates": [list(x) for x in c]}, "properties": {"id": i, "from": a, "to": b, "lines": [{"id": "1"}]}}
A, B = (9.96, 46.6), (9.963, 46.6)
aus = doppelkanten_teilen([E("e1", "a", "b", A, B), E("e2", "b", "a", B, (9.9615, 46.602), A), E("e3", "a", "b", A, (9.9615, 46.60005), B)])
K = [f for f in aus if f["geometry"]["type"] == "LineString"]
paare = sorted(tuple(sorted((f["properties"]["from"], f["properties"]["to"]))) for f in K)
ok = len(K) == 4 and paare.count(("a", "b")) == 2 and sum(f["geometry"]["type"] == "Point" for f in aus) == 1
print(("OK   " if ok else "FEHLT ") + "zwei Strassen zwischen denselben Haltestellen bleiben getrennt")
sys.exit(not ok)
