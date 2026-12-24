"""Fahrpläne eines Grenzgürtels herunterladen: python pipeline/fahrplan_holen.py <id> <ordner>

url in config/guertel.json: eine Adresse, oder «schweiz» für den Schweizer Fahrplan (enthält z. B. ganz Vorarlberg).
NeTEx-Dateien (gepacktes XML) werden in GTFS umgewandelt."""
import csv
import io
import json
import pathlib
import subprocess
import sys
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]


def uebersetzen(ziel, sprache):
    """Haltestellennamen aus translations.txt übernehmen (Südtirol: «Silandro» → «Schlanders»)"""
    alt = zipfile.ZipFile(ziel)
    lies = lambda n: csv.DictReader(io.TextIOWrapper(alt.open(n), "utf-8-sig"))
    name = {t["record_id"]: t["translation"] for t in lies("translations.txt")
            if t["table_name"] == "stops" and t["field_name"] == "stop_name" and t["language"] == sprache and t["translation"].strip()}
    zeilen = [{**s, "stop_name": name.get(s["stop_id"], s["stop_name"])} for s in lies("stops.txt")]
    b = io.StringIO()
    w = csv.DictWriter(b, list(zeilen[0]))
    w.writeheader()
    w.writerows(zeilen)
    neu = ziel.with_suffix(".neu")
    with zipfile.ZipFile(neu, "w", zipfile.ZIP_DEFLATED) as z:
        for n in alt.namelist():
            if n not in ("stops.txt", "translations.txt"):
                z.writestr(n, alt.read(n))
        z.writestr("stops.txt", b.getvalue())
    neu.replace(ziel)


def main():
    gid, ordner = sys.argv[1], pathlib.Path(sys.argv[2])
    ordner.mkdir(parents=True, exist_ok=True)
    g = next(x for x in json.load(open(ROOT / "config/guertel.json", encoding="utf-8"))["guertel"] if x["id"] == gid)
    for q in g["fahrplaene"]:
        ziel, url = ordner / f"{q['id']}.zip", q["url"]
        try:
            if url == "schweiz":
                url = subprocess.run([sys.executable, str(ROOT / "pipeline/gtfs_find.py")], check=True, capture_output=True, text=True).stdout.strip().splitlines()[-1]
            subprocess.run(["curl", "-fsSL", "--retry", "5", "--retry-all-errors", "-m", "900", "-A", "Mozilla/5.0 (oev-linienkarte)", "-o", str(ziel), url], check=True)
            if ziel.open("rb").read(2) == b"\x1f\x8b":
                roh = ziel.with_suffix(".xml.gz")
                ziel.rename(roh)
                subprocess.run([sys.executable, str(ROOT / "pipeline/netex_gtfs.py"), str(roh), str(ziel)], check=True)
            if q.get("sprache"):
                uebersetzen(ziel, q["sprache"])
        except subprocess.CalledProcessError as e:
            print(f"::warning::Fahrplan {q['name']} nicht geladen ({e.returncode})")
            ziel.unlink(missing_ok=True)
    print("Fahrpläne:", ", ".join(f"{p.stem} {p.stat().st_size / 1e6:.1f} MB" for p in sorted(ordner.glob("*.zip"))))


if __name__ == "__main__":
    main()
