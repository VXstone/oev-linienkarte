"""Liniennummer -> Farbe aus einem Liniennetzplan (PDF, Vektor). Aufruf: python pipeline/farben_aus_plan.py plan.pdf
Für jede Textstelle, die wie eine Liniennummer aussieht, wird die gefüllte Fläche darunter gesucht
(kleinste umschliessende Fläche, nicht weiss/schwarz/grau). Mehrheitsentscheid über alle Vorkommen."""
import sys, re, json, collections, pymupdf

def hexc(c):
    return "%02x%02x%02x" % tuple(int(round(x * 255)) for x in c[:3])

def grau(c):
    r, g, b = c[:3]
    return max(r, g, b) - min(r, g, b) < 0.06   # weiss, schwarz, grau

def pastell(c):
    """Helle Flächen wie Tarifzonen-Kästchen: hell und wenig gesättigt."""
    r, g, b = c[:3]
    return 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.85

def analyse(path, mehr=False):
    """mehr=True: zusätzlich farbige Ziffern ohne Kästchen und weisse Kästchen mit farbigem Rand."""
    doc = pymupdf.open(path); out = {}
    for page in doc:
        fills = [(d["rect"], d["fill"]) for d in page.get_drawings()
                 if d.get("fill") and d["rect"].width < 60 and d["rect"].height < 30]
        raender = [(d["rect"], d["color"]) for d in page.get_drawings()
                   if mehr and d.get("color") and d["rect"].width < 60 and d["rect"].height < 30]
        votes = collections.defaultdict(collections.Counter)
        textcol = collections.defaultdict(collections.Counter)
        for b in page.get_text("dict")["blocks"]:
            for l in b.get("lines", []):
                for sp in l["spans"]:
                    t = sp["text"].strip()
                    if not re.fullmatch(r"\d{1,3}", t):
                        continue
                    r = pymupdf.Rect(sp["bbox"]); cx, cy = (r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2
                    cand = [(fr, fc) for fr, fc in fills
                            if fr.x0 <= cx <= fr.x1 and fr.y0 <= cy <= fr.y1 and fr.width * fr.height < 12 * r.width * r.height]
                    tcol = "%06x" % sp["color"]
                    if cand:   # Kästchen, dessen Mitte der Nummer am nächsten liegt
                        fr, fc = min(cand, key=lambda x: (((x[0].x0 + x[0].x1) / 2 - cx) ** 2 + ((x[0].y0 + x[0].y1) / 2 - cy) ** 2))
                        if not grau(fc) and not pastell(fc):
                            votes[t][hexc(fc)] += 1
                            continue
                        if grau(fc) and max(fc[:3]) < 0.5 and tcol not in ("000000", "ffffff"):
                            textcol[t][tcol] += 1   # dunkles Kästchen mit farbiger Schrift (z. B. Nachtbus)
                            continue
                    if mehr:
                        rgb = tuple((sp["color"] >> k & 255) / 255 for k in (16, 8, 0))
                        rand = [(fr, fc) for fr, fc in raender if fr.x0 <= cx <= fr.x1 and fr.y0 <= cy <= fr.y1
                                and fr.width * fr.height < 12 * r.width * r.height]
                        if rand:
                            fc = min(rand, key=lambda x: x[0].width * x[0].height)[1]
                            if not grau(fc) and not pastell(fc):
                                textcol[t][hexc(fc)] += 1
                        elif not grau(rgb) and not pastell(rgb):
                            textcol[t][tcol] += 1
        for n in set(votes) | set(textcol):
            src = votes[n] if votes[n] else textcol[n]
            col, k = src.most_common(1)[0]
            out[n] = {"farbe": col, "stimmen": k, "von": sum(src.values()), "art": "Kasten" if votes[n] else "Schrift",
                      "andere": dict(src.most_common(4)[1:])}
    return out

if __name__ == "__main__":
    res = analyse(sys.argv[1])
    for n in sorted(res, key=lambda x: int(x)):
        print(n, res[n])
