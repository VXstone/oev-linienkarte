# Vermutliche Restanzen in OSM

Automatisch erzeugt von `pipeline/osm_restanzen.py`: Linien, die in OSM stehen, aber in den Bezugswochen (Winter und Sommer) keinen Kurs haben.
Vor dem Ändern in OSM einzeln prüfen. Endstücke von Linien, die sonst fahren: [osm_relikte.md](osm_relikte.md).

## Geprüft und von der Karte genommen

| Linie | Grund | OSM |
|---|---|---|
| SBB 151 Genève – Bellegarde | Nummer kommt im Fahrplan nicht vor, sieht nach altem Fahrplanfeld aus. Auf der Strecke fahren L6, TER und TGV, alle eigens erfasst. | [4533789](https://www.openstreetmap.org/relation/4533789) |
| TGV 750 Genève – Lyon – Marseille – Nice | Kein direkter Zug bis Nizza im Fahrplan; doppelt zum Lyria Genève – Marseille (Relation 5948662). | [3876792](https://www.openstreetmap.org/relation/3876792) |

## Alte Nummer, auf der Karte mit neuer Nummer

| In OSM | Heute | Grund | OSM |
|---|---|---|---|
| TGV 519 Paris – Saint-Gervais | 621I | Im Fahrplan 2027 fährt dieselbe Strecke als 621I. | [3989312](https://www.openstreetmap.org/relation/3989312) |
| TGV 521 Paris – Évian | 621H | Im Fahrplan 2027 fährt dieselbe Strecke als 621H. | [3989313](https://www.openstreetmap.org/relation/3989313) |
| Lyria Nice – Genève | Lyria | Direkter Lyria nur noch bis Marseille, im Sommerhalbjahr (Zug 9756 und Gegenzug). | [5948662](https://www.openstreetmap.org/relation/5948662) |

## Vermutliche Restanzen: Auf der Strecke fahren heute andere Linien (113)

Die Nummer kommt hier im Fahrplan nicht vor, die Halte bedient eine andere Linie. Wahrscheinlich umbenannt, ersetzt oder doppelt erfasst.

| Betreiber | Linie | Strecke | Teil | Fahrplan auf denselben Halten | OSM |
|---|---|---|---|---|---|
| AAGL | N53 | Liestal Bahnhof – Waldenburg Station | basel | 19 (8/10), 71 (6/10), 70 (6/10) | [11793943](https://www.openstreetmap.org/relation/11793943), [11793944](https://www.openstreetmap.org/relation/11793944) |
| BLS | S43 | Thun – Konolfingen | bahn | S42 (9/9), S41 (9/9), S21 (8/9) | [17721915](https://www.openstreetmap.org/relation/17721915), [17721916](https://www.openstreetmap.org/relation/17721916) |
| BLS | S51 | Bern Brünnen Westside – Bern | bahn | IR66 (3/3), S52 (3/3), S5 (3/3) | [371336](https://www.openstreetmap.org/relation/371336), [9584649](https://www.openstreetmap.org/relation/9584649) |
| BMH | 31.163 | Alpbach Sportanlage – Meiringen Bahnhof | zentralschweiz | 162 (13/20) | [4456951](https://www.openstreetmap.org/relation/4456951), [4456952](https://www.openstreetmap.org/relation/4456952) |
| BOGG | S23 | Däniken Bahnhof | basel | N23 (4/4) | [12042257](https://www.openstreetmap.org/relation/12042257) |
| BOS | 335 | Büchel bei Rüthi – Altstätten Stadt | ostschweiz | 300 (29/33), N32 (26/33) | [2219692](https://www.openstreetmap.org/relation/2219692), [10947035](https://www.openstreetmap.org/relation/10947035), [11988664](https://www.openstreetmap.org/relation/11988664), [20421739](https://www.openstreetmap.org/relation/20421739) |
| BOS | 410 | Grabs Post – Buchs Bahnhof | ostschweiz | 797 (17/17), 12 (16/17) | [11998205](https://www.openstreetmap.org/relation/11998205), [11998206](https://www.openstreetmap.org/relation/11998206), [11998207](https://www.openstreetmap.org/relation/11998207), [11998208](https://www.openstreetmap.org/relation/11998208) |
| BOS | 738 | Uzwil Bahnhof – Wil Bahnhof | ostschweiz | 72 (36/43), 729 (27/43) | [12105525](https://www.openstreetmap.org/relation/12105525), [12105526](https://www.openstreetmap.org/relation/12105526), [12105527](https://www.openstreetmap.org/relation/12105527), [12105528](https://www.openstreetmap.org/relation/12105528) |
| BOS | 820 | Ermatingen Bahnhof – Kreuzlingen Bahnhof | ostschweiz | N8 (5/5), 907 (3/5) | [20440435](https://www.openstreetmap.org/relation/20440435), [20440436](https://www.openstreetmap.org/relation/20440436), [20440437](https://www.openstreetmap.org/relation/20440437), [20440438](https://www.openstreetmap.org/relation/20440438) |
| BRB | 475 | Brienz – Brienzer Rothorn | bahn | T7 (3/3) | [1335549](https://www.openstreetmap.org/relation/1335549), [3383868](https://www.openstreetmap.org/relation/3383868) |
| BSGU | Hockeyexpress EHC Biel-Bienne | Biel/Bienne TISSOT ARENA – Passionsplatz | bern-jura | 26 (15/23), M30 (15/23) | [20072747](https://www.openstreetmap.org/relation/20072747), [20072748](https://www.openstreetmap.org/relation/20072748) |
| BSGU | M99 | Kofmehl – Amthausplatz | bern-jura | M53 (2/2) | [18277430](https://www.openstreetmap.org/relation/18277430) |
| BVB | 21 | Bahnhof St. Johann – Basel, Badischer Bahnhof | basel | 1 (19/19), 6 (19/19), EV21 (17/19), 2 (14/19) | [9414062](https://www.openstreetmap.org/relation/9414062), [9414063](https://www.openstreetmap.org/relation/9414063) |
| BuS | 5 | Bahnhofplatz | graubuenden-tessin | 2 (10/10), N21 (9/10) | [15406053](https://www.openstreetmap.org/relation/15406053) |
| Buchard | 1 | Ovronnaz (télésiège) | wallis | 312 (12/12) | [12471480](https://www.openstreetmap.org/relation/12471480) |
| Buchard | 2 | Ovronnaz (télésiège) – Temps de Vivre | wallis | 314 (7/10), 312 (6/10) | [12477718](https://www.openstreetmap.org/relation/12477718), [12477719](https://www.openstreetmap.org/relation/12477719) |
| Buchard | 3 | Ovronnaz (télésiège) – Mayen-Blanc | wallis | 312 (9/9), 314 (6/9) | [12477854](https://www.openstreetmap.org/relation/12477854), [12478305](https://www.openstreetmap.org/relation/12478305) |
| Bus navettes | 1 | Le Chaédo – Télécabine Stop 1 | wallis | 362 (4/5) | [3609683](https://www.openstreetmap.org/relation/3609683), [18901000](https://www.openstreetmap.org/relation/18901000) |
| Bus navettes | 3 | Télécabine Stop 1 – Bernoud | wallis | 362 (5/8) | [3613309](https://www.openstreetmap.org/relation/3613309) |
| Bus navettes | 6 | Télécabine Stop 1 – Siviez (Super-Nendaz) | wallis | 362 (8/8) | [3613237](https://www.openstreetmap.org/relation/3613237), [18899249](https://www.openstreetmap.org/relation/18899249) |
| BüBu | 469 | Hellsau, Feuerwehrmagazin – Koppigen, Aspi | bern-jura | M12 (9/15) | [4808438](https://www.openstreetmap.org/relation/4808438), [4808509](https://www.openstreetmap.org/relation/4808509) |
| Commune d'Anniviers | DFBD | La Duit | wallis | 456 (14/17), 452 (14/17) | [18906350](https://www.openstreetmap.org/relation/18906350) |
| Commune d'Anniviers | DFD | Les Flives – Route de Roua | wallis | 456 (14/15), 452 (14/15) | [18906353](https://www.openstreetmap.org/relation/18906353), [18906354](https://www.openstreetmap.org/relation/18906354) |
| Commune d'Anniviers | PBP | Rte de Beauregard – Poste | wallis | 456 (8/10), 452 (8/10), 455 (7/10) | [18906351](https://www.openstreetmap.org/relation/18906351), [18906352](https://www.openstreetmap.org/relation/18906352) |
| DB Fernverkehr | 730 | Schaffhausen – Singen (Hohentwiel) | bahn | S62 (5/6) | [11110611](https://www.openstreetmap.org/relation/11110611) |
| DB Fernverkehr | ICE 60 | Basel Badischer Bahnhof – Bad Krozingen | bahn | 27 (7/7), RE7 (7/7) | [2890957](https://www.openstreetmap.org/relation/2890957), [6167773](https://www.openstreetmap.org/relation/6167773) |
| DB Regio AG Baden-Württemberg | RB 27 | Norsingen – Basel Badischer Bahnhof | bahn | 27 (12/12), RE7 (12/12) | [10249735](https://www.openstreetmap.org/relation/10249735), [10249736](https://www.openstreetmap.org/relation/10249736) |
| Dampfbahn Furka-Bergstrecke | 1 | Realp DFB – Oberwald | bahn | T1 (6/6) | [12225506](https://www.openstreetmap.org/relation/12225506), [12225507](https://www.openstreetmap.org/relation/12225507) |
| Dampfbahn Zürcher Oberland | DVZO: Bauma => Hinwil | Bauma – Hinwil | bahn | EXT (5/5) | [22054325](https://www.openstreetmap.org/relation/22054325) |
| Dampfbahn Zürcher Oberland | DVZO: Hinwil => Bauma | Hinwil – Bauma | bahn | EXT (5/5) | [2709768](https://www.openstreetmap.org/relation/2709768) |
| FART | PE72 | Domodossola SSIF – Locarno | bahn | RE73 (17/20), R70 (12/20), 72 (12/20) | [3717615](https://www.openstreetmap.org/relation/3717615), [20699164](https://www.openstreetmap.org/relation/20699164) |
| Gemeinde Sedrun | BT | Sedrun, Tgèsa Communala – Staziun Sedrun | graubuenden-tessin | 45 (9/14) | [18763552](https://www.openstreetmap.org/relation/18763552) |
| Heuberge AG | 225 | Küblis, Bahnhof – Fideris, Heuberg Arflina | graubuenden-tessin | 221 (2/3) | [12231001](https://www.openstreetmap.org/relation/12231001), [12231003](https://www.openstreetmap.org/relation/12231003) |
| MGB | RE41 | Zermatt – Visp | bahn | R42 (8/8), R41 (8/8) | [19761068](https://www.openstreetmap.org/relation/19761068), [19761069](https://www.openstreetmap.org/relation/19761069) |
| MGB | RE42 | Zermatt – Fiesch | bahn | R42 (17/17) | [12263341](https://www.openstreetmap.org/relation/12263341), [12263365](https://www.openstreetmap.org/relation/12263365) |
| OSF | 1 | Saas-Fee, Royal – Saas-Fee, Gletscherbrücke | wallis | 502 (5/5), 504 (5/5), 501 (5/5), 503 (5/5) | [8065705](https://www.openstreetmap.org/relation/8065705), [8065706](https://www.openstreetmap.org/relation/8065706) |
| OSF | 2 | Saas-Fee, Gletscherbrücke – Saas-Fee, Grosses Moos | wallis | 502 (7/7), 644 (7/7), 504 (7/7), 501 (7/7) | [8064874](https://www.openstreetmap.org/relation/8064874), [8064914](https://www.openstreetmap.org/relation/8064914) |
| OSF | 3 | Saas-Fee, Gletscherbrücke – Saas-Fee, Alphitta | wallis | 504 (7/7), 503 (7/7), 502 (6/7), 501 (6/7) | [8065013](https://www.openstreetmap.org/relation/8065013) |
| OSF | 4 | Saas-Fee, All In – Saas-Fee, Gletscherbrücke | wallis | 504 (9/9), 503 (9/9), 502 (8/9), 501 (8/9) | [8065012](https://www.openstreetmap.org/relation/8065012), [8065853](https://www.openstreetmap.org/relation/8065853) |
| OSF | 5 | Saas-Fee, AlpinExpress – Saas-Fee, Parkhaus | wallis | 502 (2/2), 644 (2/2), 504 (2/2), 642 (2/2) | [8065807](https://www.openstreetmap.org/relation/8065807), [8065808](https://www.openstreetmap.org/relation/8065808) |
| PostAuto AG | 1 | Tamins, Unterdorf – Felsberg, Post | graubuenden-tessin | N1 (3/3), 83 (3/3), 11 (2/3) | [12210412](https://www.openstreetmap.org/relation/12210412), [12210440](https://www.openstreetmap.org/relation/12210440) |
| PostAuto AG | 101 | Fidaz, Dorf – Falera, center | graubuenden-tessin | 81 (27/33), 80 (26/33), 411 (25/33) | [12209910](https://www.openstreetmap.org/relation/12209910), [12209911](https://www.openstreetmap.org/relation/12209911), [12210050](https://www.openstreetmap.org/relation/12210050), [12210052](https://www.openstreetmap.org/relation/12210052) |
| PostAuto AG | 192 | Saint-Maurice Gare | fribourg-chablais | 120 (7/7) | [1976629](https://www.openstreetmap.org/relation/1976629), [14639816](https://www.openstreetmap.org/relation/14639816) |
| PostAuto AG | 214 | Pany, Börtji – Pany, Dorf | graubuenden-tessin | 218 (23/23) | [12219893](https://www.openstreetmap.org/relation/12219893), [12219894](https://www.openstreetmap.org/relation/12219894), [12219895](https://www.openstreetmap.org/relation/12219895), [12219896](https://www.openstreetmap.org/relation/12219896) |
| PostAuto AG | 3 | Austrasse – Untervaz, Dorf | graubuenden-tessin | 30 (45/51), 31 (34/51), N30 (34/51), N35 (34/51) | [157109](https://www.openstreetmap.org/relation/157109), [9166565](https://www.openstreetmap.org/relation/9166565), [9167898](https://www.openstreetmap.org/relation/9167898), [9168540](https://www.openstreetmap.org/relation/9168540) |
| PostAuto AG | 382 | Arolla, poste – Les Haudères, centre | wallis | 381 (12/12) | [14141141](https://www.openstreetmap.org/relation/14141141), [14141142](https://www.openstreetmap.org/relation/14141142) |
| PostAuto AG | 420 | Echallens Gare – Chavornay Gare | genf-waadt | 428 (15/15) | [2756229](https://www.openstreetmap.org/relation/2756229), [12611991](https://www.openstreetmap.org/relation/12611991), [12611992](https://www.openstreetmap.org/relation/12611992), [12611993](https://www.openstreetmap.org/relation/12611993) |
| PostAuto AG | 434 | Echallens Gare – Poliez-Pittet, collège | genf-waadt | 440 (19/22), 428 (16/22), 670 (14/22) | [12620137](https://www.openstreetmap.org/relation/12620137), [12620150](https://www.openstreetmap.org/relation/12620150), [12620172](https://www.openstreetmap.org/relation/12620172), [12620173](https://www.openstreetmap.org/relation/12620173) |
| PostAuto AG | 444 | Degen, vitg – Vella, posta | graubuenden-tessin | 443 (5/5), 449 (5/5), 441 (5/5) | [12244810](https://www.openstreetmap.org/relation/12244810), [12244811](https://www.openstreetmap.org/relation/12244811) |
| PostAuto AG | 522 | Erlach Stedtli (S) – Ins Bahnhof | bern-jura | 521 (13/13), M32 (11/13), 527 (8/13) | [12442330](https://www.openstreetmap.org/relation/12442330), [12442333](https://www.openstreetmap.org/relation/12442333) |
| PostAuto AG | 523 | Erlach Stedtli (V) – Ins Bahnhof | bern-jura | 521 (8/8), 527 (7/8), M32 (6/8) | [12442326](https://www.openstreetmap.org/relation/12442326), [12442327](https://www.openstreetmap.org/relation/12442327) |
| PostAuto AG | 524 | Erlach Stedtli (S) – Ins Bahnhof | bern-jura | 521 (19/19), M32 (17/19) | [12442328](https://www.openstreetmap.org/relation/12442328), [12442331](https://www.openstreetmap.org/relation/12442331) |
| PostAuto AG | 573 | Stierva – Tiefencastel, staziun | graubuenden-tessin | 571 (4/4) | [12270155](https://www.openstreetmap.org/relation/12270155), [12270156](https://www.openstreetmap.org/relation/12270156) |
| PostAuto AG | 682 | Yverdon-les-Bains Gare – Arnex Gare | genf-waadt | 680 (30/39), 681 (26/39) | [1634261](https://www.openstreetmap.org/relation/1634261), [12683448](https://www.openstreetmap.org/relation/12683448) |
| PostAuto AG | 82 | Fidaz, Dorf – Falera, center | graubuenden-tessin | 81 (25/28), 80 (24/28), 411 (22/28) | [2620947](https://www.openstreetmap.org/relation/2620947), [10927278](https://www.openstreetmap.org/relation/10927278) |
| PostAuto AG | 822 | Talstation Minschuns – Müstair Cunfin | graubuenden-tessin | 811 (19/19), 832 (15/19) | [12290049](https://www.openstreetmap.org/relation/12290049), [12290050](https://www.openstreetmap.org/relation/12290050) |
| PostAuto AG | 832 | La Bichette – La Lignère | genf-waadt | 831 (9/12) | [17979649](https://www.openstreetmap.org/relation/17979649), [17979650](https://www.openstreetmap.org/relation/17979650) |
| PostAuto AG | 842 | Rolle Gare nord | genf-waadt | 841 (27/27), 835 (19/27) | [17969252](https://www.openstreetmap.org/relation/17969252), [19948844](https://www.openstreetmap.org/relation/19948844) |
| PostAuto AG | EV | Moutier Gare – Gänsbrunnen Bahnhof | bern-jura | 22 (5/7) | [17298302](https://www.openstreetmap.org/relation/17298302), [17298303](https://www.openstreetmap.org/relation/17298303) |
| PostAuto AG | OW1 | Wohlen Bahnhof | zuerich-aargau | 1 (21/21) | [11560963](https://www.openstreetmap.org/relation/11560963) |
| PostAuto AG | OW2 | Sportanlagen – Wohlen Bahnhof | zuerich-aargau | 4 (2/2) | [16946486](https://www.openstreetmap.org/relation/16946486), [16946487](https://www.openstreetmap.org/relation/16946487) |
| PostAuto AG | OW3 | Planzer – Wohlen Bahnhof | zuerich-aargau | 3 (11/11) | [11560961](https://www.openstreetmap.org/relation/11560961), [11560962](https://www.openstreetmap.org/relation/11560962) |
| PostAuto AG | OW4 | Brändliacker – Wohlen Bahnhof | zuerich-aargau | 4 (24/24), N92 (18/24), 345 (18/24) | [11560957](https://www.openstreetmap.org/relation/11560957), [11560958](https://www.openstreetmap.org/relation/11560958) |
| PostAuto AG | OW5 | Schulen Junkholz – Wohlen Bahnhof | zuerich-aargau | 5 (18/18), 342 (14/18), 341 (11/18), N32 (11/18) | [11560955](https://www.openstreetmap.org/relation/11560955), [11560956](https://www.openstreetmap.org/relation/11560956) |
| PostAuto AG | OW8 | Wohlen Bahnhof | zuerich-aargau | 8 (9/9), N92 (7/9), 345 (7/9), 4 (7/9) | [11560959](https://www.openstreetmap.org/relation/11560959) |
| PostAuto AG | OW9 | Wohlen Bahnhof | zuerich-aargau | 9 (7/7), 1 (7/7), 341 (6/7), N32 (6/7) | [11560960](https://www.openstreetmap.org/relation/11560960) |
| PostAuto AG | ZB1 | Bad Zurzach Bahnhof | zuerich-aargau | 2 (3/3), 1 (3/3), 4 (3/3), 358 (3/3) | [10966169](https://www.openstreetmap.org/relation/10966169) |
| PostAuto AG | ZB2 | Bad Zurzach Bahnhof | zuerich-aargau | 2 (13/13), 3 (10/13), 4 (10/13), 1 (9/13) | [10966167](https://www.openstreetmap.org/relation/10966167) |
| PostAuto AG | ZB3 | Bad Zurzach Bahnhof | zuerich-aargau | 3 (14/14), 2 (10/14), 4 (10/14) | [10966168](https://www.openstreetmap.org/relation/10966168) |
| PostAuto AG | ZB4 | Bad Zurzach Bahnhof | zuerich-aargau | 4 (14/14), 2 (10/14), 358 (10/14), 3 (10/14) | [10966165](https://www.openstreetmap.org/relation/10966165), [10966166](https://www.openstreetmap.org/relation/10966166) |
| REGO | N72 | Uzwil Bahnhof – Wil Bahnhof | ostschweiz | 72 (38/38), 730 (25/38) | [21052084](https://www.openstreetmap.org/relation/21052084), [21052085](https://www.openstreetmap.org/relation/21052085) |
| RhB | 915 | Davos Platz – Filisur | bahn | RE2 (6/6), R21 (6/6), RE1 (6/6) | [89834](https://www.openstreetmap.org/relation/89834), [19392910](https://www.openstreetmap.org/relation/19392910) |
| RhB | BE | Lugano Stazione – Tirano Stazione | graubuenden-tessin | BEX (2/3), 6 (2/3), EV1 (2/3), 15 (2/3) | [12286618](https://www.openstreetmap.org/relation/12286618), [12289165](https://www.openstreetmap.org/relation/12289165) |
| SAT Annemasse | Y11 | Lycée de Staël – Jean Monnet P+R | genf-waadt | 4 (19/22) | [1362652](https://www.openstreetmap.org/relation/1362652), [11577501](https://www.openstreetmap.org/relation/11577501) |
| SBB-EV | EV21 | Travers Gare – Buttes Gare | genf-waadt | 591 (5/8) | [18015048](https://www.openstreetmap.org/relation/18015048), [18015049](https://www.openstreetmap.org/relation/18015049) |
| SMC | 434 | Crans-Montana, Ycoor – Crans-Montana, Plans Mayens | wallis | 433 (9/12) | [2681625](https://www.openstreetmap.org/relation/2681625), [20736458](https://www.openstreetmap.org/relation/20736458) |
| SNCF Voyageurs | K1+ | Culoz – Genève-Cornavin | bahn | RL6 (8/8), RL7 (7/8), RL5 (7/8) | [21733952](https://www.openstreetmap.org/relation/21733952), [21734058](https://www.openstreetmap.org/relation/21734058) |
| SNCF Voyageurs | K11 | Genève-Cornavin – Quai voie A | bahn | RL6 (8/8), RL7 (7/8), RL5 (7/8) | [9755792](https://www.openstreetmap.org/relation/9755792), [9755793](https://www.openstreetmap.org/relation/9755793) |
| STI | 120 | Terminal A – Wasserbühlen | zentralschweiz | 121 (14/19), 123 (13/19), 122 (12/19) | [20666234](https://www.openstreetmap.org/relation/20666234), [20666235](https://www.openstreetmap.org/relation/20666235) |
| SWEG | 55 | Claraplatz – Kandern Busbahnhof | basel | 200 (33/41), 265 (26/41) | [3802452](https://www.openstreetmap.org/relation/3802452), [3802453](https://www.openstreetmap.org/relation/3802453), [10649422](https://www.openstreetmap.org/relation/10649422), [10649423](https://www.openstreetmap.org/relation/10649423) |
| TER Auvergne-Rhône-Alpes | RE02 | Annemasse-Gare routière – Gare SNCF | genf-waadt | E02 (6/6), E13 (6/6), C33 (5/6), L1 (4/6) | [20392564](https://www.openstreetmap.org/relation/20392564), [20392565](https://www.openstreetmap.org/relation/20392565), [20392566](https://www.openstreetmap.org/relation/20392566), [20392567](https://www.openstreetmap.org/relation/20392567) |
| TGV Lyria | Lyria | Genève-Cornavin – Culoz | bahn | RL6 (8/8), RL7 (7/8), RL5 (7/8) | [5948662](https://www.openstreetmap.org/relation/5948662) |
| TL | 19 | Renens-14 Avril – Chauderon | genf-waadt | N4 (19/20), 5 (17/20), 18 (12/20) | [12382096](https://www.openstreetmap.org/relation/12382096), [12382097](https://www.openstreetmap.org/relation/12382097) |
| TMR | MBX | Martigny – Vallorcine | bahn | R85 (11/11) | [6690547](https://www.openstreetmap.org/relation/6690547), [6690551](https://www.openstreetmap.org/relation/6690551) |
| TPG | 56 | Hôpital de La Tour – Genève-Aéroport, Terminal | genf-waadt | 57 (20/21) | [9130748](https://www.openstreetmap.org/relation/9130748), [9130749](https://www.openstreetmap.org/relation/9130749) |
| TPG | 86 | Annemasse Gare Rotonde – Presinge-Village | genf-waadt | 32 (13/15), 37 (11/15) | [13766601](https://www.openstreetmap.org/relation/13766601), [13766602](https://www.openstreetmap.org/relation/13766602) |
| TPG | A | Rive – Gy-Temple | genf-waadt | 36 (48/48) | [1274860](https://www.openstreetmap.org/relation/1274860), [9516496](https://www.openstreetmap.org/relation/9516496), [9516497](https://www.openstreetmap.org/relation/9516497) |
| TPG | E | Rive – Hermance-Village | genf-waadt | 30 (54/59), 30+ (44/59) | [1287398](https://www.openstreetmap.org/relation/1287398), [9516615](https://www.openstreetmap.org/relation/9516615), [11544254](https://www.openstreetmap.org/relation/11544254), [11544450](https://www.openstreetmap.org/relation/11544450) |
| TPG | G | Rive – Veigy-Douane | genf-waadt | 35 (42/47) | [1289582](https://www.openstreetmap.org/relation/1289582), [9517437](https://www.openstreetmap.org/relation/9517437), [9517438](https://www.openstreetmap.org/relation/9517438), [9517439](https://www.openstreetmap.org/relation/9517439) |
| TPG | L | Confignon-Croisée – Athenaz-Ecole | genf-waadt | 76 (29/29) | [408132](https://www.openstreetmap.org/relation/408132), [408133](https://www.openstreetmap.org/relation/408133) |
| TRAVYS | B11 | Chavornay Gare – Orbe Poste | genf-waadt | 680 (7/7), 692 (6/7), 693 (6/7) | [19981974](https://www.openstreetmap.org/relation/19981974), [19981975](https://www.openstreetmap.org/relation/19981975) |
| VBSG | Bäderbus | Dreilinden – St. Gallen Bahnhof | ostschweiz | EV22 (7/8), B21 (7/8) | [12333944](https://www.openstreetmap.org/relation/12333944), [12333945](https://www.openstreetmap.org/relation/12333945) |
| VBZ | 23E | Rigiblick – Seilbahn Rigiblick | zuerich-aargau | 39 (6/8) | [15283815](https://www.openstreetmap.org/relation/15283815), [15283816](https://www.openstreetmap.org/relation/15283816) |
| VBZ | 7E | Bahnhof Stettbach – Milchbuck | zuerich-aargau | N7 (16/16), 7 (13/16) | [15092799](https://www.openstreetmap.org/relation/15092799), [15092800](https://www.openstreetmap.org/relation/15092800) |
| VBZ | 9E | Milchbuck – Hirzenbach | zuerich-aargau | 9 (14/17), N7 (13/17) | [15092797](https://www.openstreetmap.org/relation/15092797), [15092798](https://www.openstreetmap.org/relation/15092798) |
| VMCV | 206 | Casino | fribourg-chablais | 205 (14/14), 201 (9/14), N20 (9/14) | [9531103](https://www.openstreetmap.org/relation/9531103), [12483500](https://www.openstreetmap.org/relation/12483500) |
| VMCV | 290 | Casino – Vevey Gare | fribourg-chablais | N20 (64/64), 201 (64/64) | [12659336](https://www.openstreetmap.org/relation/12659336), [12659337](https://www.openstreetmap.org/relation/12659337), [12659338](https://www.openstreetmap.org/relation/12659338), [12659339](https://www.openstreetmap.org/relation/12659339) |
| VMCV | 291 | Casino – Vevey Gare | fribourg-chablais | N21 (57/57) | [12496125](https://www.openstreetmap.org/relation/12496125), [12496226](https://www.openstreetmap.org/relation/12496226) |
| VZO | 853 | Wetzikon Bahnhof | zuerich-aargau | 850 (9/9), 852 (9/9), N87 (7/9) | [2997531](https://www.openstreetmap.org/relation/2997531) |
| ZB | PE82 | Luzern – Interlaken Ost | bahn | 82 (14/23) | [2344785](https://www.openstreetmap.org/relation/2344785), [2344787](https://www.openstreetmap.org/relation/2344787) |
| belalp blatten | SbBl | Stalden Parkplatz – Soll | wallis | 624 (6/10) | [18906555](https://www.openstreetmap.org/relation/18906555), [18906556](https://www.openstreetmap.org/relation/18906556) |
| ohne Betreiber | Blau | Lenzerheide/Lai, Tankstelle | graubuenden-tessin | 191 (15/15), 182 (14/15) | [12217094](https://www.openstreetmap.org/relation/12217094) |
| ohne Betreiber | NAV-TT | Téléphérique – Télécabine | wallis | 441 (4/5) | [4629667](https://www.openstreetmap.org/relation/4629667), [18886347](https://www.openstreetmap.org/relation/18886347) |
| ohne Betreiber | Riffelalptram | Riffelalp – Riffelalp - Resort | wallis | 580 (2/2) | [20355768](https://www.openstreetmap.org/relation/20355768), [20823879](https://www.openstreetmap.org/relation/20823879) |
| ohne Betreiber | Rot | Lenzerheide/Lai, Tankstelle | graubuenden-tessin | 191 (15/15), 182 (14/15) | [6792423](https://www.openstreetmap.org/relation/6792423) |
| ohne Betreiber | TTL | Lugano Centrale | graubuenden-tessin | 431 (2/2), 1 (2/2), 439 (2/2), 4 (2/2) | [8542738](https://www.openstreetmap.org/relation/8542738) |
| tpf | 256 | Broc-Fabrique Gare – Place du Taureau | fribourg-chablais | N22 (6/8), 263 (5/8) | [12636814](https://www.openstreetmap.org/relation/12636814), [12636815](https://www.openstreetmap.org/relation/12636815) |
| tpf | 266 | Montbovon, gare – Place du Taureau | fribourg-chablais | N26 (3/4), 263 (3/4), N22 (3/4) | [12641974](https://www.openstreetmap.org/relation/12641974), [12641975](https://www.openstreetmap.org/relation/12641975) |
| tpf | 361 | Fribourg/Freiburg, gare routière – Place de la Gare | fribourg-chablais | N3 (4/6), 11 (4/6) | [2465032](https://www.openstreetmap.org/relation/2465032), [12663414](https://www.openstreetmap.org/relation/12663414) |
| tpf | 8 | Marly, piscine – Corminboeuf, anc. poste | fribourg-chablais | 3 (46/46) | [12458590](https://www.openstreetmap.org/relation/12458590), [12458591](https://www.openstreetmap.org/relation/12458591), [12458593](https://www.openstreetmap.org/relation/12458593), [13565928](https://www.openstreetmap.org/relation/13565928) |
| transN | 352 | Hôpital – Gare | bern-jura | 302 (15/22), 304 (14/22) | [15053408](https://www.openstreetmap.org/relation/15053408), [15053409](https://www.openstreetmap.org/relation/15053409) |
| transN | 353 | Foulets – Gare | bern-jura | 303 (17/17) | [15053368](https://www.openstreetmap.org/relation/15053368), [15053369](https://www.openstreetmap.org/relation/15053369) |
| transN | 354 | Eplatures Nord – Gare | bern-jura | 304 (16/18), 360 (14/18), 302 (14/18) | [15053502](https://www.openstreetmap.org/relation/15053502), [15053503](https://www.openstreetmap.org/relation/15053503) |

## Kein Kurs auf der Strecke (40)

Weder die Nummer noch eine andere Linie bedient diese Halte. Aufgehoben, oder Rufbus, Museumsbahn, Ausflugs- und Ersatzverkehr, der im Fahrplan fehlt.

| Betreiber | Linie | Strecke | Teil | Fahrplan auf denselben Halten | OSM |
|---|---|---|---|---|---|
| AFA | 271 | Sparenmoos – Zweisimmen, Bahnhof | zentralschweiz |  | [3613959](https://www.openstreetmap.org/relation/3613959), [3613969](https://www.openstreetmap.org/relation/3613969) |
| BOS | 737 | Uzwil Bahnhof – Wil Bahnhof | ostschweiz |  | [12105391](https://www.openstreetmap.org/relation/12105391), [12105392](https://www.openstreetmap.org/relation/12105392) |
| Bernmobil | 25 | Gäbelbach – Bümpliz | bern-jura |  | [9981185](https://www.openstreetmap.org/relation/9981185), [9981186](https://www.openstreetmap.org/relation/9981186) |
| Bus navettes | 2 | Haute-Nendaz, La Péroua – Les Veillaz | wallis |  | [3613275](https://www.openstreetmap.org/relation/3613275) |
| Bus navettes | 5 | Haute-Nendaz, Tourism – Pracondu | wallis |  | [3613277](https://www.openstreetmap.org/relation/3613277), [18900999](https://www.openstreetmap.org/relation/18900999) |
| DB Regio AG Baden-Württemberg | RB 30 | Lauchringen – Basel Badischer Bahnhof | bahn |  | [10249807](https://www.openstreetmap.org/relation/10249807), [10249814](https://www.openstreetmap.org/relation/10249814), [20387725](https://www.openstreetmap.org/relation/20387725), [20387726](https://www.openstreetmap.org/relation/20387726) |
| DB Regio AG Baden-Württemberg | RB 37 | Weizen STO – Waldshut | bahn |  | [11888318](https://www.openstreetmap.org/relation/11888318), [11888319](https://www.openstreetmap.org/relation/11888319) |
| EuroNight | EN 40462/40467 | Bludenz – Zürich Hauptbahnhof | bahn |  | [8834319](https://www.openstreetmap.org/relation/8834319), [8834320](https://www.openstreetmap.org/relation/8834320) |
| EuroNight | EN 414/40465 | Zürich Hauptbahnhof – Landeck-Zams | bahn |  | [8836491](https://www.openstreetmap.org/relation/8836491), [8841213](https://www.openstreetmap.org/relation/8841213) |
| European Sleeper | ES | Aarau – Como San Giovanni | bahn |  | [20804372](https://www.openstreetmap.org/relation/20804372) |
| FB | S18 | Bahnhof Stadelhofen – Esslingen | bahn |  | [2727252](https://www.openstreetmap.org/relation/2727252), [2727409](https://www.openstreetmap.org/relation/2727409), [20153407](https://www.openstreetmap.org/relation/20153407), [20153408](https://www.openstreetmap.org/relation/20153408) |
| Funiculaire St.Luc Chandolin | NAV_A | Funiculaire | wallis |  | [18950280](https://www.openstreetmap.org/relation/18950280) |
| Funiculaire St.Luc Chandolin | NAV_M | Funiculaire | wallis |  | [18950281](https://www.openstreetmap.org/relation/18950281) |
| LTUO | LTUO | Oberems, Seilbahn – Gruben, Turtmanntal | wallis |  | [18950126](https://www.openstreetmap.org/relation/18950126), [18950127](https://www.openstreetmap.org/relation/18950127) |
| Office du Tourisme de Chandolin | NAV | Télésiège – Office de Tourisme | wallis |  | [3106762](https://www.openstreetmap.org/relation/3106762) |
| PostAuto AG | 404 | Valendas, Imschlacht – Laax GR, posta | graubuenden-tessin |  | [12237424](https://www.openstreetmap.org/relation/12237424), [12237425](https://www.openstreetmap.org/relation/12237425) |
| PostAuto AG | 457 | Vercorin Poste – Vissoie, poste | wallis |  | [18975254](https://www.openstreetmap.org/relation/18975254), [18975255](https://www.openstreetmap.org/relation/18975255) |
| PostAuto AG | 661 | Finstersee, Bostadel – Menzingen Dorf | zentralschweiz |  | [2016170](https://www.openstreetmap.org/relation/2016170), [2016171](https://www.openstreetmap.org/relation/2016171) |
| RegionAlps | 130 | St-Gingolph (Suisse), gare – Vouvry Gare | fribourg-chablais |  | [15031183](https://www.openstreetmap.org/relation/15031183), [15031184](https://www.openstreetmap.org/relation/15031184) |
| RhB | PE BEX | St. Moritz – Tirano | bahn |  | [20698414](https://www.openstreetmap.org/relation/20698414), [20698416](https://www.openstreetmap.org/relation/20698416), [20796925](https://www.openstreetmap.org/relation/20796925), [20796926](https://www.openstreetmap.org/relation/20796926) |
| SAT - Mont Blanc / Borini | 82 | Chamonix Sud – Genève - Gare Routière | genf-waadt |  | [5817882](https://www.openstreetmap.org/relation/5817882), [5817883](https://www.openstreetmap.org/relation/5817883) |
| SMC | 2225 | Sierre/Siders (funi) – Crans-Montana Gare | bahn |  | [3747091](https://www.openstreetmap.org/relation/3747091), [20678095](https://www.openstreetmap.org/relation/20678095) |
| SNCF Voyageurs | TER 13 | Frasne – Vallorbe Gare | genf-waadt |  | [226467](https://www.openstreetmap.org/relation/226467), [21395809](https://www.openstreetmap.org/relation/21395809) |
| TMR | Navette | Lac d'Émosson – Collecteur Ouest | fribourg-chablais |  | [5475183](https://www.openstreetmap.org/relation/5475183), [5475185](https://www.openstreetmap.org/relation/5475185) |
| TP2A | A | Grande Pièce – Pas-de-l'Échelle Gare | genf-waadt |  | [15001159](https://www.openstreetmap.org/relation/15001159), [15001160](https://www.openstreetmap.org/relation/15001160), [15001161](https://www.openstreetmap.org/relation/15001161), [15001162](https://www.openstreetmap.org/relation/15001162) |
| TPG | 29 | Bois-Caran – Versoix-La Scie | genf-waadt |  | [21364580](https://www.openstreetmap.org/relation/21364580), [21366586](https://www.openstreetmap.org/relation/21366586) |
| TPN | 891 | Coppet Gare | genf-waadt |  | [17976489](https://www.openstreetmap.org/relation/17976489) |
| Zoo Zürich | Masoala Express | Feuerland/Haupteingang – Lewa Savanne | zuerich-aargau |  | [11546354](https://www.openstreetmap.org/relation/11546354), [20947547](https://www.openstreetmap.org/relation/20947547) |
| maxexcursions | NAV | Mayens-de-Nax, télésiège – St-Martin VS, centre | wallis |  | [18909746](https://www.openstreetmap.org/relation/18909746), [18909747](https://www.openstreetmap.org/relation/18909747) |
| ohne Betreiber | 5 |  | genf-waadt |  | [23109399](https://www.openstreetmap.org/relation/23109399), [23109400](https://www.openstreetmap.org/relation/23109400) |
| ohne Betreiber | Ballenberg-Bahn | Eingang West – Eingang Ost | zentralschweiz |  | [21157399](https://www.openstreetmap.org/relation/21157399), [21210508](https://www.openstreetmap.org/relation/21210508) |
| ohne Betreiber | NAV-JTLT | Jardins – Téléphérique | wallis |  | [18887307](https://www.openstreetmap.org/relation/18887307) |
| ohne Betreiber | NAV-LMT | Le Mont – Télécabine | wallis |  | [4629648](https://www.openstreetmap.org/relation/4629648) |
| ohne Betreiber | NAV-LT | Bisse – Télécabine | wallis |  | [18886472](https://www.openstreetmap.org/relation/18886472), [18887306](https://www.openstreetmap.org/relation/18887306), [18887309](https://www.openstreetmap.org/relation/18887309) |
| ohne Betreiber | NAV-TL | Télécabine – Bisse | wallis |  | [4624662](https://www.openstreetmap.org/relation/4624662), [18887305](https://www.openstreetmap.org/relation/18887305) |
| ohne Betreiber | NAV-TLM | Télécabine – Le Mont | wallis |  | [18886346](https://www.openstreetmap.org/relation/18886346) |
| ohne Betreiber | NAV-TLTJ | Téléphérique – Jardins | wallis |  | [18887308](https://www.openstreetmap.org/relation/18887308) |
| ÖBB-Personenverkehr AG | R5/S5 | St. Margrethen SG – Feldkirch | bahn |  | [13544807](https://www.openstreetmap.org/relation/13544807), [15050085](https://www.openstreetmap.org/relation/15050085) |
| ÖBB-Personenverkehr AG | REX7/S7 | St. Margrethen SG – Lindau-Insel | bahn |  | [15037196](https://www.openstreetmap.org/relation/15037196), [15037197](https://www.openstreetmap.org/relation/15037197) |
| ÖBB-Personenverkehr AG | RJ | Zürich Hauptbahnhof – Landeck-Zams | bahn |  | [3654418](https://www.openstreetmap.org/relation/3654418), [3654420](https://www.openstreetmap.org/relation/3654420) |

## Schiffe, Stand- und Zahnradbahnen (62)

Der Fahrplan führt sie meist nur unter der Nummer des Fahrplanfelds. Selten eine Restanz, eher eine Lücke in unserer Zuordnung.

| Betreiber | Linie | Strecke | Teil | Fahrplan auf denselben Halten | OSM |
|---|---|---|---|---|---|
| BSB | 1 | Friedrichshafen 4 – Mainau (Bodensee) | ostschweiz | 3802 (6/6) | [6188579](https://www.openstreetmap.org/relation/6188579) |
| BSB | 3 | Überlingen – Anlegestelle-BSB-Konstanz | ostschweiz | 3804 (6/6) | [14147949](https://www.openstreetmap.org/relation/14147949) |
| CGN | Navibus N2 : Evian-les-Bains → Thonon-les-Bains → Lausanne-Ouchy | Évian-les-Bains – Lausanne-Ouchy | genf-waadt | N2 (2/3), N1 (2/3) | [13333826](https://www.openstreetmap.org/relation/13333826) |
| DBZ | 25 | Römerhof – Bergstation Dolderbahn | bahn |  | [53793](https://www.openstreetmap.org/relation/53793), [15283723](https://www.openstreetmap.org/relation/15283723) |
| DIH | 2360 | Heimwehfluh – Heimwehfluhbahn | bahn |  | [2446254](https://www.openstreetmap.org/relation/2446254), [2446255](https://www.openstreetmap.org/relation/2446255) |
| Ernst Mändli AG Nohl Tel. 052 659 69 00 | 3760 | Eglisau bei der Kirche – Anlegestelle Schlösschen Wörth (Linie 1,3A,3B,5) | zuerich-aargau | 3762 (4/6) | [19542177](https://www.openstreetmap.org/relation/19542177), [19542180](https://www.openstreetmap.org/relation/19542180) |
| Förderverein Aare-Fähre | 18079636 | Altreu – Leuzigen | bern-jura |  | [18079636](https://www.openstreetmap.org/relation/18079636) |
| Katamaran-Reederei Bodensee | Kat | Anlegestelle-Katamaran-Konstanz – Anlegestelle-Katamaran-Friedrichshafen | ostschweiz | 3802 (2/2) | [18535850](https://www.openstreetmap.org/relation/18535850), [18535878](https://www.openstreetmap.org/relation/18535878) |
| LNM | 3211 | Yverdon-les-Bains | genf-waadt | 3211 (2/2) | [18642768](https://www.openstreetmap.org/relation/18642768) |
| LNM/BSG | 3212 | Murten/Morat (Schiff/bateau) – Neuchâtel | bern-jura | 3215 (5/5), 3212 (5/5) | [18644536](https://www.openstreetmap.org/relation/18644536) |
| MS Seestern | BAT | Sarnen Seefeld | zentralschweiz | 3500 (6/6) | [18629254](https://www.openstreetmap.org/relation/18629254), [18629374](https://www.openstreetmap.org/relation/18629374) |
| NLM | LA | Brissago – Cannero Riviera | graubuenden-tessin |  | [18696021](https://www.openstreetmap.org/relation/18696021), [18696022](https://www.openstreetmap.org/relation/18696022), [18696023](https://www.openstreetmap.org/relation/18696023), [18696024](https://www.openstreetmap.org/relation/18696024) |
| Personenschiffahrt Wilfried Griess | Mö | Anlegestelle-Möwe-Hafen-Konstanz | ostschweiz |  | [18535807](https://www.openstreetmap.org/relation/18535807) |
| SBS | 3800: Rorschach->Wasserburg->Lindau | Rorschach Hafen (See) | ostschweiz | 3800 (2/2) | [18274693](https://www.openstreetmap.org/relation/18274693) |
| SBS | DLE | Rorschach Hafen (See) – Romanshorn (See) | ostschweiz | 3800 (6/6) | [18528328](https://www.openstreetmap.org/relation/18528328), [18998561](https://www.openstreetmap.org/relation/18998561), [18998562](https://www.openstreetmap.org/relation/18998562), [18998563](https://www.openstreetmap.org/relation/18998563) |
| SBS | LA | Arbon (See) – Romanshorn (See) | ostschweiz | 3800 (5/5) | [18528664](https://www.openstreetmap.org/relation/18528664), [18528666](https://www.openstreetmap.org/relation/18528666) |
| SBS | MA | Romanshorn (See) | ostschweiz | 3800 (8/8) | [18531924](https://www.openstreetmap.org/relation/18531924), [18531925](https://www.openstreetmap.org/relation/18531925) |
| SGV | Luzern-Kehrsiten Burgenstock | Luzern-Kehrsiten Burgenstock | zentralschweiz | 3600 (2/2), 3601 (2/2), 3602 (2/2) | [16236676](https://www.openstreetmap.org/relation/16236676) |
| SNL | 188 | Lugano Centrale | graubuenden-tessin |  | [18650050](https://www.openstreetmap.org/relation/18650050) |
| SNL | 189 | Lugano Centrale | graubuenden-tessin |  | [18657185](https://www.openstreetmap.org/relation/18657185) |
| SNL | 351 | Locarno – Magadino (lago) | graubuenden-tessin |  | [18661571](https://www.openstreetmap.org/relation/18661571), [18661572](https://www.openstreetmap.org/relation/18661572), [18661573](https://www.openstreetmap.org/relation/18661573), [18661574](https://www.openstreetmap.org/relation/18661574) |
| SNL | 3621 | Ponte Tresa CH – Lugano Centrale | graubuenden-tessin |  | [18649237](https://www.openstreetmap.org/relation/18649237), [18649238](https://www.openstreetmap.org/relation/18649238), [18649686](https://www.openstreetmap.org/relation/18649686), [18659978](https://www.openstreetmap.org/relation/18659978) |
| SNL | 3622 | Lugano Centrale – Porlezza | graubuenden-tessin |  | [18650048](https://www.openstreetmap.org/relation/18650048), [18650202](https://www.openstreetmap.org/relation/18650202), [18650203](https://www.openstreetmap.org/relation/18650203), [18650204](https://www.openstreetmap.org/relation/18650204) |
| SNL | 3623 | Gandria SNL – Lugano Centrale | graubuenden-tessin |  | [18650043](https://www.openstreetmap.org/relation/18650043), [18650044](https://www.openstreetmap.org/relation/18650044), [18650045](https://www.openstreetmap.org/relation/18650045), [18650046](https://www.openstreetmap.org/relation/18650046) |
| SNL | 3624 | Morcote – Melide Swissminiatur | graubuenden-tessin |  | [18649681](https://www.openstreetmap.org/relation/18649681), [18649682](https://www.openstreetmap.org/relation/18649682), [18649683](https://www.openstreetmap.org/relation/18649683), [18649684](https://www.openstreetmap.org/relation/18649684) |
| SNL | Lt90 | Lugano Centrale | graubuenden-tessin |  | [18652333](https://www.openstreetmap.org/relation/18652333) |
| SNL | Lt91 | Lugano Centrale | graubuenden-tessin |  | [18652335](https://www.openstreetmap.org/relation/18652335) |
| SNL | Lt92&94 | Lugano Centrale | graubuenden-tessin |  | [18649691](https://www.openstreetmap.org/relation/18649691) |
| SNL | Lt93 | Lugano Centrale | graubuenden-tessin |  | [18652334](https://www.openstreetmap.org/relation/18652334) |
| Schifffahrt Lang | SeeS | Horn | ostschweiz | 3820 (4/5) | [18542125](https://www.openstreetmap.org/relation/18542125) |
| Schiffsbetrieb Walensee AG | 10 | Unterterzen (See) – Weesen (See) | ostschweiz | 3900 (4/4) | [15904941](https://www.openstreetmap.org/relation/15904941) |
| Schiffsbetrieb Walensee AG | 2;102 | Unterterzen (See) – Weesen (See) | ostschweiz | 3900 (5/5) | [15904930](https://www.openstreetmap.org/relation/15904930) |
| Schiffsbetrieb Walensee AG | 5 | Weesen (See) – Unterterzen (See) | ostschweiz | 3900 (5/5) | [15902576](https://www.openstreetmap.org/relation/15902576) |
| Schiffsbetrieb Walensee AG | 6 | Walenstadt (See) – Quinten | ostschweiz | 3900 (5/5), 3901 (3/5) | [15904942](https://www.openstreetmap.org/relation/15904942) |
| Schiffsbetrieb Walensee AG | 9 | Quinten – Walenstadt (See) | ostschweiz | 3900 (5/5), 3901 (3/5) | [15902945](https://www.openstreetmap.org/relation/15902945) |
| Tourismus Erlach | TA | St. Petersinsel Süd – Erlach, Brücke | bern-jura |  | [18642862](https://www.openstreetmap.org/relation/18642862), [18642863](https://www.openstreetmap.org/relation/18642863) |
| VB-be | 23 | Leubringenbahn/Funi Evilard – Evilard/Leubringen | bahn |  | [3554348](https://www.openstreetmap.org/relation/3554348), [20670082](https://www.openstreetmap.org/relation/20670082) |
| VB-bm | 22 | Magglingenbahn/Funi Macolin – Magglingen/Macolin | bahn |  | [3554347](https://www.openstreetmap.org/relation/3554347), [20670076](https://www.openstreetmap.org/relation/20670076) |
| Verkehrshaus | 3600: Vitznau Luzern Kurs 6,12,14,18,20,24,26,30,32 | Vitznau – Landungssteg 4 | zentralschweiz | 3600 (5/5), 3603 (3/5) | [18623434](https://www.openstreetmap.org/relation/18623434) |
| Verticalp Emosson | Funiculaire | Le Châtelard VS Funiculaire – Le Châtelard VS | bahn | R85 (2/2) | [5475428](https://www.openstreetmap.org/relation/5475428), [5475429](https://www.openstreetmap.org/relation/5475429), [5475430](https://www.openstreetmap.org/relation/5475430), [5475431](https://www.openstreetmap.org/relation/5475431) |
| Verticalp Emosson | Minifunic | Lac d'Émosson – Pied du Barrage | bahn | T4 (2/2) | [5477307](https://www.openstreetmap.org/relation/5477307), [5477308](https://www.openstreetmap.org/relation/5477308), [5477309](https://www.openstreetmap.org/relation/5477309), [5477310](https://www.openstreetmap.org/relation/5477310) |
| Wanderland Schweiz | 52 | Sentiero Lago di Lugano - section ferry Morcote to Brusino Arsizio | graubuenden-tessin |  | [8728594](https://www.openstreetmap.org/relation/8728594) |
| ZSG | Limmatschiff | Zürich Landesmuseum – Zürichhorn (See) | zuerich-aargau | 3734 (5/5) | [51190](https://www.openstreetmap.org/relation/51190) |
| ZSG | Zuerichseeschiff |  | zuerich-aargau | 3731 (2/2), 3732 (2/2), 3730 (2/2) | [145523](https://www.openstreetmap.org/relation/145523) |
| https://am4962.wixsite.com/solarfaehre-rau/ | SAE_SOL | Solarfähre Reichenau – Solarfähre Mannenbach | ostschweiz | 3820 (2/2), BAT (2/2) | [18542127](https://www.openstreetmap.org/relation/18542127) |
| ohne Betreiber | 106;110 | Walenstadt (See) – Weesen (See) | ostschweiz | 3900 (7/7) | [15904997](https://www.openstreetmap.org/relation/15904997) |
| ohne Betreiber | 116;126 | Walenstadt (See) – Weesen (See) | ostschweiz | 3900 (8/8) | [15904998](https://www.openstreetmap.org/relation/15904998) |
| ohne Betreiber | 125 | Weesen (See) – Walenstadt (See) | ostschweiz | 3900 (8/8) | [15904553](https://www.openstreetmap.org/relation/15904553) |
| ohne Betreiber | 15;105;109;115;119 | Weesen (See) – Walenstadt (See) | ostschweiz | 3900 (8/8) | [15904554](https://www.openstreetmap.org/relation/15904554) |
| ohne Betreiber | 16;20;120 | Walenstadt (See) – Weesen (See) | ostschweiz | 3900 (7/7) | [15904999](https://www.openstreetmap.org/relation/15904999) |
| ohne Betreiber | 19 | Weesen (See) – Walenstadt (See) | ostschweiz | 3900 (7/7) | [15904552](https://www.openstreetmap.org/relation/15904552) |
| ohne Betreiber | 1;101 | Unterterzen (See) – Walenstadt (See) | ostschweiz | 3900 (3/3) | [15902554](https://www.openstreetmap.org/relation/15902554) |
| ohne Betreiber | 205;210;215;225;230;250;260;265;270;275;280;285;290 | Murg West (See) | ostschweiz | 3901 (3/3), 3900 (2/3) | [15905021](https://www.openstreetmap.org/relation/15905021) |
| ohne Betreiber | 3600 | Flüelen (See) – Brunnen (See) | zentralschweiz | 3600 (5/5) | [18615633](https://www.openstreetmap.org/relation/18615633) |
| ohne Betreiber | 3624 | Melide Swissminiatur – Porto Ceresio | graubuenden-tessin |  | [18649688](https://www.openstreetmap.org/relation/18649688) |
| ohne Betreiber | 3700 | Basel Schifflände | basel |  | [19540700](https://www.openstreetmap.org/relation/19540700) |
| ohne Betreiber | 3801: Hagnau: Immenstaad->Immenstaad | Immenstaad | ostschweiz | 3801 (4/4) | [18274692](https://www.openstreetmap.org/relation/18274692) |
| ohne Betreiber | 3810 | Romanshorn Autoquai – Friedrichshafen Fähre | ostschweiz | 3810 (2/2) | [18527886](https://www.openstreetmap.org/relation/18527886) |
| ohne Betreiber | 410;415;425;430;440;450;465;470;480;485;490;495;500;505;510 | Murg West (See) | ostschweiz | 3901 (3/4) | [15905022](https://www.openstreetmap.org/relation/15905022) |
| ohne Betreiber | LA | Romanshorn (See) – Arbon (See) | ostschweiz | 3800 (5/5) | [18528665](https://www.openstreetmap.org/relation/18528665) |
| ohne Betreiber | Rheinfähre Mumpf | Mumpfer Rheinfähre Süd – Mumpfer Rheinfähre Nord | basel |  | [13027655](https://www.openstreetmap.org/relation/13027655) |
| ohne Betreiber | SAE_SOL | Solarfähre Reichenau – Solarfähre Mannenbach | ostschweiz | 3820 (2/2), BAT (2/2) | [18542126](https://www.openstreetmap.org/relation/18542126) |

## Nummer vorhanden, Zuordnung unklar (15)

Die Nummer fährt in dieser Gegend, passt aber nicht auf den Verlauf in OSM. Geänderte Strecke in OSM oder Lücke in unserer Zuordnung.

| Betreiber | Linie | Strecke | Teil | Fahrplan auf denselben Halten | OSM |
|---|---|---|---|---|---|
| AFA | 233 | Adelboden, Geils – Adelboden, Post | zentralschweiz | 237 (6/10) | [12185115](https://www.openstreetmap.org/relation/12185115), [12185116](https://www.openstreetmap.org/relation/12185116) |
| LLB | 481 | Leukerbad, Busterminal – Therme/Rehazentrum | wallis | 481 (2/2) | [14551379](https://www.openstreetmap.org/relation/14551379) |
| PostAuto AG | 31.061 | Aeschi, Post – Spiez Schiffstation | zentralschweiz | 61 (26/26) | [1738714](https://www.openstreetmap.org/relation/1738714), [1738715](https://www.openstreetmap.org/relation/1738715) |
| PostAuto AG | 31.062 | Spiez, Bahnhof – Aeschiried, Schulhaus | zentralschweiz | 62 (28/28) | [9329141](https://www.openstreetmap.org/relation/9329141), [9329202](https://www.openstreetmap.org/relation/9329202) |
| PostAuto AG | 31.067 | Aeschiried, Schulhaus – Aeschiried, Suld Pochtenfall | zentralschweiz | 67 (5/5) | [19679571](https://www.openstreetmap.org/relation/19679571), [20739617](https://www.openstreetmap.org/relation/20739617) |
| PostAuto AG | 31.151 | Rössliplatz – Brienzwiler, Bahnhof | zentralschweiz | 151 (43/44) | [3391088](https://www.openstreetmap.org/relation/3391088), [3391727](https://www.openstreetmap.org/relation/3391727), [4430507](https://www.openstreetmap.org/relation/4430507), [4430508](https://www.openstreetmap.org/relation/4430508) |
| PostAuto AG | 31.162 | Andermatt Bahnhof – Steingletscher | zentralschweiz | 162 (12/12) | [4482139](https://www.openstreetmap.org/relation/4482139), [4482141](https://www.openstreetmap.org/relation/4482141) |
| RBL | 389 | Lenzburg Bahnhof | zuerich-aargau | 389 (5/5), 396 (3/5), 394 (3/5), 392 (3/5) | [1865297](https://www.openstreetmap.org/relation/1865297), [10861604](https://www.openstreetmap.org/relation/10861604) |
| SUTU | 475 | Rabius-Surrein, staziun | graubuenden-tessin |  | [12252105](https://www.openstreetmap.org/relation/12252105), [12252106](https://www.openstreetmap.org/relation/12252106) |
| TGV Lyria | 612E | Mouchard – Lausanne | bahn | SN (13/15), R3 (12/15), R4 (12/15) | [331730](https://www.openstreetmap.org/relation/331730), [6166346](https://www.openstreetmap.org/relation/6166346) |
| TPC | 145 | Ollon VD, Gare | fribourg-chablais | 145 (3/3) | [920023](https://www.openstreetmap.org/relation/920023) |
| tpf | 340 | Rosé Gare – Grolley Gare | fribourg-chablais | 340 (3/4) | [12663415](https://www.openstreetmap.org/relation/12663415), [12663416](https://www.openstreetmap.org/relation/12663416), [12663417](https://www.openstreetmap.org/relation/12663417), [12663418](https://www.openstreetmap.org/relation/12663418) |
| tpf | 471 | Romont Gare | fribourg-chablais | 471 (3/3), N24 (3/3), 454 (3/3), N21 (2/3) | [12665091](https://www.openstreetmap.org/relation/12665091), [12665092](https://www.openstreetmap.org/relation/12665092) |
| tpf | 476 | Romont Gare | fribourg-chablais | 476 (2/2) | [12665093](https://www.openstreetmap.org/relation/12665093), [12665094](https://www.openstreetmap.org/relation/12665094) |
| tpf | 542 | Belfaux Gare – Chésopelloz, Champ-Montant | fribourg-chablais | 542 (3/3) | [1224329](https://www.openstreetmap.org/relation/1224329), [12706415](https://www.openstreetmap.org/relation/12706415) |
