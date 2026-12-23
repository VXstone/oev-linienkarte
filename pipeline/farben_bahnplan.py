"""Linienfarben aus einem Bahn-Liniennetzplan der SBB (PDF, Vektor): S 1, IR 26, RE 7 … -> Farbe des Kästchens.

Aufruf: python pipeline/farben_bahnplan.py plan.pdf [weitere.pdf]
Wie farben_aus_plan.py, aber die Bezeichnung besteht aus Gattung und Nummer, oft in zwei Textstücken («S» «26»).
"""
import collections
import json
import re
import sys

import pymupdf

from farben_aus_plan import grau, hexc, pastell

NAME = re.compile(r"(SN|S|IR|IC|RE|R|EC|ICE|TGV|TER|RB|PE|RL|L|N)\s?(\d{1,2})?")


def analyse(pfad):
    stimmen = collections.defaultdict(collections.Counter)
    for seite in pymupdf.open(pfad):
        flaechen = [(d["rect"], d["fill"]) for d in seite.get_drawings() if d.get("fill") and d["rect"].width < 90 and d["rect"].height < 45]
        w = [(pymupdf.Rect(x[:4]), x[4]) for x in seite.get_text("words")]
        i = 0
        while i < len(w):
            r, t = w[i]
            if i + 1 < len(w) and re.fullmatch("SN|S|IR|IC|RE|R|RB|L|N|RL", t) and re.fullmatch(r"\d{1,2}", w[i + 1][1]) and abs(w[i + 1][0].y0 - r.y0) < 3 and w[i + 1][0].x0 - r.x1 < r.height:
                r, t, i = r | w[i + 1][0], t + w[i + 1][1], i + 1
            i += 1
            if not NAME.fullmatch(t):
                continue
            cx, cy = (r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2
            k = [(f.width * f.height, c) for f, c in flaechen if f.x0 <= cx <= f.x1 and f.y0 <= cy <= f.y1 and f.width * f.height < 12 * r.width * r.height and f.height > .5 * r.height]
            k = [x for x in k if not grau(x[1]) and not pastell(x[1])]
            if k:
                stimmen[t.replace(" ", "")][hexc(min(k)[1])] += 1
    return {n: (c.most_common(1)[0][0], c.most_common(1)[0][1], dict(c.most_common(3)[1:])) for n, c in stimmen.items()}


if __name__ == "__main__":
    for p in sys.argv[1:]:
        print(json.dumps({"plan": p, "farben": analyse(p)}, ensure_ascii=False))
