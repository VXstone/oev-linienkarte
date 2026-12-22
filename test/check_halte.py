"""Rundfahrt: Die Linie kommt am Halt «Post» zweimal vorbei, die spätere Durchfahrt liegt näher am Haltepunkt."""
import pathlib, sys, types
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "pipeline"))
from shapely.geometry import LineString
from tf2loom import stop_cuts
H = lambda n, x, y: types.SimpleNamespace(name=n, lon=x, lat=y, osm_id=1)
g = LineString([(0, 0), (.01, 0), (.01, .02), (.03, .02), (.03, .0001), (.0095, .0001)])
c = [x[2] for x in stop_cuts(g, [H("Anfang", 0, 0), H("Post", .0098, .00012), H("Nord", .02, .02), H("Ost", .03, .01), H("Post", .0098, .00012)])]
ok = c == ["Anfang", "Post", "Nord", "Ost", "Post"]
print(("OK   " if ok else "FEHLT ") + f"Rundfahrt: alle Halte in Reihenfolge ({c})")
sys.exit(0 if ok else 1)
