"""Bahnhofsname auf dem Nebengleis (wie Basel SBB) muss auf den Knoten mit den meisten haltenden Linien."""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "pipeline"))
from run_regions import namen_versetzen
P = lambda i, x, **k: {"geometry": {"type": "Point", "coordinates": [x, 47.0]}, "properties": {"id": i, **k}}
S = lambda a, b, *l: {"geometry": {"type": "LineString", "coordinates": []}, "properties": {"from": a, "to": b, "lines": [{"id": q} for q in l]}}
graph = [P("a", 7.0, station_label="Basel SBB#1"), P("b", 7.1, station_label="Olten#2"), S("a", "b", "A", "B", "C")]
neben, haupt, fern = P("n", 7.0, station_label="Basel SBB", not_serving=["Z"]), P("h", 7.0003), P("f", 7.1, station_label="Olten")
n = namen_versetzen([neben, haupt, fern, S("n", "h", "A"), S("h", "f", "A", "B", "C", "X")], graph)
ok = n == 1 and haupt["properties"]["station_label"] == "Basel SBB" and "station_label" not in neben["properties"] \
    and haupt["properties"]["not_serving"] == ["X"] and fern["properties"]["station_label"] == "Olten"
print(("OK   " if ok else "FEHLT ") + "Bahnhofsname sitzt am Hauptknoten")
sys.exit(0 if ok else 1)
