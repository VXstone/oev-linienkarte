# Entwurf: Meldung an TransitForge (github.com/EPFL-LASUR/transitforge)

**Title:** First way of a route is never oriented – dropped by loop removal when mapped against travel direction

**Body:**

In `TransitRouteBuilder._build_route_geometry` (v0.2.0), each way is oriented relative
to the end of the previous one, but the first way is taken as-is (`previous_end is None`).
If the first way is mapped against the direction of travel, the merged line starts with
a spike (A → B, then back from B), and `_remove_repeated_loops()` removes it together
with the whole first way.

Minimal example: route with ways `[w1 (C→E1), w2 (C→B), w3 (B→A)]`, travel direction
E1 → C → B → A. Result: `C, B, A` instead of `E1, C, B, A`. With PTv2 data this affects
roughly every second return-direction variant at its first terminus.

Possible fix: before the loop, if there are at least two ways, reverse the first way
when its start is closer to either end of the second way than its end is.

Workaround we use (monkeypatch, same idea):
see `pipeline/build_network.py` in our repo.

Two smaller notes:
- `pip install` fails because of `dataclasses>=0.8` (only for Python < 3.7);
  `uv sync --frozen` works. The dependency can probably be dropped.
- The OSM tag `colour` of route relations is not kept in `TransitRoute`; it would be
  useful for map rendering.

Thanks for the package – it fits our use case (route geometries for a LOOM line graph) well.
