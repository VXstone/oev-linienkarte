"""Erzeugt ein kleines synthetisches OSM-Netz rund um Bern als .osm.pbf.

Ein Stamm (Bahnhof -> Zytglogge) wird von vier Linien geteilt, die von
verschiedenen Seiten zu- und wegfahren. So muss loom eine Reihenfolge
finden, die Kreuzungen vermeidet. Jede Buslinie gibt es in beiden
Richtungen (zwei Relationen), wie in echten PTv2-Daten.
"""
import sys
import osmium

out = sys.argv[1] if len(sys.argv) > 1 else "test.osm.pbf"

# Knoten (lon, lat)
P = {
    "W1": (7.4300, 46.9530),  # Zulauf West-Nord (Linie 12)
    "W2": (7.4300, 46.9470),  # Zulauf West-Süd (Tram 9)
    "A": (7.4360, 46.9500),   # Stammanfang
    "B": (7.4400, 46.9500),
    "C": (7.4440, 46.9500),   # Stammende
    "E1": (7.4500, 46.9540),  # Ast Ost-Nord (Linie 10)
    "E2": (7.4500, 46.9460),  # Ast Ost-Süd (Linie 19)
    "S": (7.4360, 46.9440),   # Zulauf Süd (Linie 10 Start)
    "N": (7.4360, 46.9560),   # Zulauf Nord (Linie 19 Start)
    # S-Bahn kreuzt den Busstamm in spitzem Winkel (~15°) beim Bärenplatz (wie Bern Fischermätteli)
    "TA": (7.4365, 46.9506),
    "TB": (7.4400, 46.9500),
    "TC": (7.4435, 46.9494),
    "TB2": (7.4400, 46.94946),  # zweites Perrongleis desselben Bahnhofs, 60 m südlich
    # Linie mit Wende am Ende (wie STI 50 Blumenstein): fährt bis Y3 und auf derselben Strasse zurück bis Y2
    "Y1": (7.4270, 46.9550), "Y2": (7.4300, 46.9550), "Y3": (7.4320, 46.9550),
    # Kreisel zwischen Z1 und Z2: befahren wird nur der untere Bogen
    "Z1": (7.4350, 46.9550), "K1": (7.4370, 46.9550), "K2": (7.4375, 46.9547), "K3": (7.4380, 46.9550), "K4": (7.4375, 46.9553), "Z2": (7.4400, 46.9550),
    # Anfang: Haltekante als Weg gezeichnet (wie Oberdiessbach Bahnhof); Ende: Halt steht nicht in der Relation (wie Blumenstein Dorf)
    "V1": (7.4340, 46.9410), "V2": (7.4370, 46.9410), "V3": (7.4400, 46.9410), "V4": (7.4430, 46.9410),
    "H1": (7.4339, 46.94105), "H2": (7.4342, 46.94105),
    # Fahrweg fehlt zwischen U2 und U3 (Ausland): nicht mit einer Geraden überbrücken
    "U1": (7.4270, 46.9562), "U2": (7.4300, 46.9562), "U3": (7.4350, 46.9562), "U4": (7.4380, 46.9562),
    # Linie, die sich selbst kreuzt (wie Bus 73 Porrentruy, Route de Fahy)
    "X1": (7.4270, 46.9425), "L1": (7.4300, 46.9425), "L2": (7.4300, 46.9440), "L3": (7.4285, 46.9440),
    "L4": (7.4285, 46.9415), "X2": (7.4320, 46.9415),
}
nid = {k: i + 1 for i, k in enumerate(P)}

# Wege: id -> Knotenfolge
W = {
    101: ["A", "B"],
    102: ["B", "C"],
    103: ["C", "E1"],
    104: ["C", "E2"],
    105: ["W1", "A"],
    106: ["W2", "A"],
    107: ["S", "A"],
    108: ["N", "A"],
    201: ["TA", "TB"],
    202: ["TB", "TC"],
    203: ["TA", "TB2"],
    204: ["TB2", "TC"],
    311: ["Y1", "Y2"],
    312: ["Y2", "Y3"],
    321: ["Z1", "K1"], 322: ["K1", "K2", "K3", "K4", "K1"], 323: ["K3", "Z2"],
    331: ["V1", "V2"], 332: ["V2", "V3"], 333: ["V3", "V4"], 339: ["H1", "H2"],
    341: ["U1", "U2"], 343: ["U3", "U4"],
    301: ["X1", "L1", "L2", "L3"],
    302: ["L3", "L4", "X2"],
}

# Linien: (rel_id, route, ref, operator, colour, wege in Fahrtrichtung)
R = [
    (1001, "bus", "10", "BERNMOBIL", "#00963f", [107, 101, 102, 103]),
    (1002, "bus", "10", "BERNMOBIL", "#00963f", [103, 102, 101, 107]),  # Gegenrichtung
    (1003, "bus", "19", "BERNMOBIL", "#84003f", [108, 101, 102, 104]),
    (1004, "bus", "19", "BERNMOBIL", "#84003f", [104, 102, 101, 108]),
    (1005, "bus", "12", "BERNMOBIL", "#f39100", [105, 101, 102, 103]),
    (1006, "tram", "9", "BERNMOBIL", "#fdc300", [106, 101, 102, 104]),
    (1007, "bus", "77", "Testbus AG", None, [105, 101]),              # ohne Farbe
    (1011, "bus", "86", "Testbus AG", None, [311, 312, 312]),        # Wende am Ende
    (1012, "bus", "85", "Testbus AG", None, [321, 322, 323]),        # Kreisel
    (1014, "bus", "83", "Testbus AG", None, [341, 342, 343]),        # Weg 342 fehlt im Auszug
    (1013, "bus", "84", "Testbus AG", None, [331, 332, 333]),        # Haltekante als Weg, Endhalt fehlt in der Relation
    (1010, "bus", "88", "Testbus AG", None, [301, 302]),              # Schlaufe über die eigene Strecke
    (1008, "train", "S1", "BLS AG", "#4fb848", [201, 202]),           # S-Bahn kreuzt den Busstamm
    (1009, "train", "S2", "BLS AG", "#00abe6", [203, 204]),           # andere S-Bahn, anderes Perrongleis
]

# Haltestellen auf A, B, C
STOP = {"U1": "Lücke A", "U2": "Lücke B", "U3": "Lücke C", "U4": "Lücke D", "V2": "Kante Mitte", "V3": "Kante Ost", "V4": "Kante Ende", "A": "Bahnhof", "B": "Bärenplatz", "C": "Zytglogge", "W1": "Bierhübeli", "W2": "Inselspital", "S": "Monbijou", "N": "Lorraine", "Y1": "Wende Anfang", "Y3": "Wende Ende", "Z1": "Kreisel West", "Z2": "Kreisel Ost", "X1": "Schlaufe West", "X2": "Schlaufe Ost", "E1": "Wankdorf", "E2": "Ostring", "TA": "Bern Wankdorf Nord", "TB": "Bern Fischermätteli", "TB2": "Bern Fischermätteli", "TC": "Bern Weissenbühl"}

w = osmium.SimpleWriter(out)
for k, (lon, lat) in P.items():
    tags = {}
    if k in STOP:
        tags = {"public_transport": "stop_position", "name": STOP[k]}
    w.add_node(osmium.osm.mutable.Node(id=nid[k], location=(lon, lat), tags=tags, version=1))
for wid, ns in W.items():
    w.add_way(osmium.osm.mutable.Way(id=wid, nodes=[nid[n] for n in ns], tags={"highway": "platform", "public_transport": "platform", "name": "Kante Anfang"} if wid == 339 else {"highway": "primary"}, version=1))
for rid, route, ref, op, col, ways in R:
    members = []
    seen = []
    for wid in ways:
        for n in W.get(wid, []):
            if n in STOP and n not in seen and n != "V4":
                seen.append(n)
    members += [("n", nid[n], "stop") for n in seen]
    if ref == "84":
        members.insert(0, ("w", 339, "platform"))
    members += [("w", wid, "") for wid in ways]
    tags = {"type": "route", "route": route, "ref": ref, "operator": op,
            "network": "Libero", "name": f"{route} {ref}", "public_transport:version": "2"}
    if col:
        tags["colour"] = col
    w.add_relation(osmium.osm.mutable.Relation(id=rid, members=members, tags=tags, version=1))
w.close()
print("geschrieben:", out)
