"""Pfeile, wo Hin- und Rückweg getrennt sind: Rampe mit Brücke (ohne gemeinsamen Punkt), nicht bei einseitig erfassten Linien und Strassen dicht nebeneinander."""
import sys

sys.path.insert(0, "pipeline")
from einrichtung import Gitter, als_text, aus_text, einrichtung  # noqa: E402
from takt import richtung  # noqa: E402

P = lambda x, y: (round(7 + x / 76000, 6), round(47 + y / 111000, 6))
dorf, gabel, ost = [P(0, 600), P(0, 300)], P(0, 200), [P(400, 0), P(900, 0)]
rampe = [P(0, 100), P(0, -100), P(-100, -60), P(-60, 0)]      # unter der Hauptstrasse durch, Schlaufe, auf die Hauptstrasse
haupt, aus = [P(100, 0)], [P(200, 90)]                       # über die Brücke; Gegenrichtung: direkte Ausfahrt
hin = [*dorf, gabel, *rampe, *haupt, *ost]
her = [*ost[::-1], *aus, gabel, *dorf[::-1]]
nur, _ = einrichtung([hin, her])
assert nur == set(zip(hin[2:], hin[3:-1])) | set(zip(her[1:], her[2:4])), nur
assert set(aus_text(als_text(nur))) == nur
G = Gitter(nur)
assert richtung([P(-10, 0), P(100, 0)], G) == 1 and richtung([gabel, P(0, -90)], G) == 1 and richtung([P(0, -90), gabel], G) == 2
assert richtung([gabel, P(200, 90), P(400, 0)], G) == 2 and richtung([dorf[0], dorf[1]], G) == 0
assert einrichtung([hin]) == (set(), set()), "nur eine Richtung erfasst: kein Pfeil"
assert not einrichtung([[P(-300, 0), P(0, 0), P(500, 0), P(900, 0)], [P(900, 0), P(500, 0), P(500, 10), P(0, 10), P(0, 0), P(-300, 0)]])[0]
print("Hin- und Rückweg getrennt: ok")
