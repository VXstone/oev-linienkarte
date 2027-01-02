"""Rufangebot in der Fläche wird nicht als Linie gezeichnet, Rufbus auf einer Strecke schon; feste Kurse gehen vor."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "pipeline"))
from fahrplan_linien import flaeche, nur_bestellung  # noqa: E402

n = lambda h: h
assert not flaeche([([1, 2, 3, 4], 5), ([4, 3, 2, 1], 5), ([1, 2], 9)], n)
assert flaeche([([1, 2, 3], 5), ([1, 4, 5], 5), ([1, 6], 9)], n)
assert nur_bestellung([("RUB", [1, 2], 3), ("B", [1, 2, 3], 4)]) == ([([1, 2, 3], 4)], False)
assert nur_bestellung([("RUB", [1, 2], 3)]) == ([([1, 2], 3)], True)
print("Rufbus in der Fläche: ok")
