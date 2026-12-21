"""Gleiche Nummer und Betreiber, weit auseinander -> zwei Linien (Postauto 631 Köniz / St. Moritz)."""
import sys, types, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "pipeline"))
from shapely.geometry import LineString
import tf2loom

R = lambda rid, ref, op, coords: types.SimpleNamespace(route_type="bus", ref=ref, name=f"Bus {ref}", operator=op,
                                                       network=None, geometry=LineString(coords))
net = types.SimpleNamespace(routes={
    1: R(1, "631", "PostAuto AG", [(7.41, 46.92), (7.48, 46.81)]),     # Köniz–Riggisberg
    2: R(2, "631", "PostAuto AG", [(7.48, 46.81), (7.41, 46.92)]),     # Gegenrichtung
    3: R(3, "631", "PostAuto AG", [(9.84, 46.49), (8.95, 46.00)]),     # St. Moritz–Lugano
    4: R(4, "10", "Bernmobil", [(7.40, 46.94), (7.47, 46.95)]),
})
c = tf2loom.line_clusters(net, {"bus"}, {})
ok = 1 not in c and 2 not in c and c.get(3, "").startswith("~") and 4 not in c
print(("OK   " if ok else "FEHLT ") + "631 Köniz und 631 St. Moritz sind getrennte Linien, Hin/Rück bleiben zusammen", c)
sys.exit(0 if ok else 1)
