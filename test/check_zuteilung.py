"""Zuteilung zu eingefrorenen Teilregionen: bekannt bleibt, neu nach gemeinsamer Strecke, Regeln gehen vor."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "pipeline"))
from zuteilung import lage, zuteilen  # noqa: E402

fehler = 0


def need(ok, text):
    global fehler
    print(("OK   " if ok else "FEHLT ") + text)
    fehler += not ok


def linie(ref, betreiber, y, x0, x1, selten=False):
    return {"ref": ref, "betreiber": betreiber, "selten": selten, "namen": set(), "zellen": {(y, x) for x in range(x0, x1)}}


conf = {"regionen": [{"id": "west"}, {"id": "ost"}, {"id": "fern", "fern": True}],
        "regeln": [{"region": "west", "betreiber": "^sonder", "gebiet": [46.9, 9.0, 47.1, 9.6], "anteil": .8},
                   {"region": "fern", "linienname": r"\bflixbus\b"}]}
Y = 23500   # 47.0 Grad
alt = {"bus_A_1": linie("1", "A", Y, 2400, 2430), "bus_B_1": linie("1", "B", Y, 3100, 3130),
       "bus_P_631": linie("631", "P", Y, 2400, 2420), "bus_P_631~47.00_9.31": linie("631", "P", Y, 3095, 3115)}
bekannt = {"bus_A_1": [["west", *lage(alt["bus_A_1"]["zellen"]), 0]], "bus_B_1": [["ost", *lage(alt["bus_B_1"]["zellen"]), 0]],
           "bus_P_631": [["west", *lage(alt["bus_P_631"]["zellen"]), 0], ["ost", *lage(alt["bus_P_631~47.00_9.31"]["zellen"]), 0]]}

zu, neu = zuteilen({k: dict(v) for k, v in alt.items()}, conf, bekannt)
need(zu["bus_A_1"] == "west" and zu["bus_P_631~47.00_9.31"] == "ost" and not neu, "bekannte Linien bleiben in ihrer Teilregion")

tausch = {"bus_A_1": alt["bus_A_1"], "bus_B_1": alt["bus_B_1"],
          "bus_P_631": alt["bus_P_631~47.00_9.31"], "bus_P_631~47.00_7.23": alt["bus_P_631"]}
zu, neu = zuteilen({k: dict(v) for k, v in tausch.items()}, conf, bekannt)
need(zu["bus_P_631"] == "ost" and zu["bus_P_631~47.00_7.23"] == "west" and not neu,
     "vertauschte IDs bei gleicher Nummer (631): Zuteilung nach Lage bleibt richtig")

n = dict(alt)
n["bus_C_7"] = linie("7", "C", Y, 3120, 3150)                    # teilt Strecke mit B 1
n["bus_C_8"] = linie("8", "C", Y + 40, 2405, 2415)               # keine gemeinsame Strecke, nahe bei West
n["bus_Flix_N1"] = linie("N1", "Flixbus", Y, 2300, 3200, True)   # selten und weit
n["bus_S_5"] = linie("5", "Sonderbus", Y, 3100, 3110)            # läge bei Ost, Regel sagt West
n["bus_X_405"] = {**linie("405", "Subunternehmer", Y, 2400, 2405), "namen": {"Flixbus 405: Ljubljana => Genf"}}
zu, neu = zuteilen({k: dict(v) for k, v in n.items()}, conf, bekannt)
need(zu["bus_X_405"] == "fern", "Flixbus eines Subunternehmers, in der Schweiz nur kurz: Fernbusse")
need(zu["bus_C_7"] == "ost", "neue Linie: Teilregion mit der meisten gemeinsamen Strecke")
need(zu["bus_C_8"] == "west", "neue Linie ohne gemeinsame Strecke: nächstgelegene Teilregion")
need(zu["bus_Flix_N1"] == "fern", "seltene Linie über weite Strecke: Fernbusse")
need(zu["bus_S_5"] == "west", "Regel von Hand geht vor")
need(all(zu[k] == r for k, r in [("bus_A_1", "west"), ("bus_B_1", "ost")]) and sorted(neu) == ["bus_C_7", "bus_C_8", "bus_Flix_N1", "bus_S_5", "bus_X_405"],
     "neue Linien verschieben die bestehenden nicht")
sys.exit(1 if fehler else 0)
