"""Download cyclone tracks that came near Bangladesh, from IBTrACS.

Source: IBTrACS v04r01, North Indian basin (NOAA NCEI), public domain.
https://www.ncei.noaa.gov/products/international-best-track-archive

A storm is kept when any point of its track is within NEAR_KM of a point
inside Bangladesh's rough outline (the box BD_BOX, sampled on a grid).
Only the part of each track inside the wider region REGION is stored.

Output: data/cyclones.json
  {"updated": ..., "storms": [{"id", "name", "year", "maxWind",
    "points": [[lat, lon, wind_kt, "YYYY-MM-DD HH"], ...]}]}

Uses only the Python standard library.
"""
import csv
import io
import json
import math
import pathlib
import urllib.request
from datetime import datetime, timezone

URL = ("https://www.ncei.noaa.gov/data/international-best-track-archive-for-"
       "climate-stewardship-ibtracs/v04r01/access/csv/ibtracs.NI.list.v04r01.csv")
OUT = pathlib.Path(__file__).resolve().parent.parent / "data" / "cyclones.json"

FIRST_YEAR = 1960
NEAR_KM = 150
BD_BOX = (20.6, 26.7, 88.0, 92.7)          # lat min, lat max, lon min, lon max
REGION = (8.0, 30.0, 78.0, 100.0)          # area of track kept for drawing
# First column with a value wins. Older storms (before about 1977) often have
# no WMO or New Delhi wind, so historical datasets kept in IBTrACS fill the gap.
WIND_COLS = ["WMO_WIND", "NEWDELHI_WIND", "USA_WIND", "TD9636_WIND",
             "DS824_WIND", "NEUMANN_WIND", "MLC_WIND"]


def haversine(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


# Grid of reference points over Bangladesh's box, every ~0.5 degree
BD_GRID = [(BD_BOX[0] + i * 0.5, BD_BOX[2] + j * 0.5)
           for i in range(int((BD_BOX[1] - BD_BOX[0]) / 0.5) + 1)
           for j in range(int((BD_BOX[3] - BD_BOX[2]) / 0.5) + 1)]


def near_bangladesh(lat, lon):
    if not (BD_BOX[0] - 2 <= lat <= BD_BOX[1] + 2 and BD_BOX[2] - 2 <= lon <= BD_BOX[3] + 2):
        return False
    return any(haversine(lat, lon, a, b) <= NEAR_KM for a, b in BD_GRID)


def num(v):
    try:
        v = v.strip()
        return float(v) if v else None
    except (AttributeError, ValueError):
        return None


def main():
    req = urllib.request.Request(URL, headers={"User-Agent": "hazard-map-explorer"})
    with urllib.request.urlopen(req, timeout=300) as r:
        text = r.read().decode("utf-8", errors="replace")

    reader = csv.DictReader(io.StringIO(text))
    storms = {}
    for row in reader:
        if row["SID"].strip() == "" or row["SEASON"].strip() == "Year":
            continue  # second header line holds units
        year = int(row["SEASON"])
        if year < FIRST_YEAR:
            continue
        lat, lon = num(row["LAT"]), num(row["LON"])
        if lat is None or lon is None:
            continue
        wind = next((num(row[c]) for c in WIND_COLS if c in row and num(row[c]) is not None), None)
        s = storms.setdefault(row["SID"], {
            "id": row["SID"], "name": row["NAME"].strip().title(),
            "year": year, "near": False, "points": []})
        if near_bangladesh(lat, lon):
            s["near"] = True
        if REGION[0] <= lat <= REGION[1] and REGION[2] <= lon <= REGION[3]:
            s["points"].append([round(lat, 2), round(lon, 2),
                                None if wind is None else int(wind),
                                row["ISO_TIME"][:13]])

    kept = []
    for s in storms.values():
        if not s["near"] or len(s["points"]) < 2:
            continue
        winds = [p[2] for p in s["points"] if p[2] is not None]
        if s["name"] in ("", "Unnamed", "Not_Named", "Not Named", "Noname"):
            s["name"] = None
        kept.append({"id": s["id"], "name": s["name"], "year": s["year"],
                     "maxWind": max(winds) if winds else None, "points": s["points"]})
    kept.sort(key=lambda s: (s["year"], s["points"][0][3]))

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "source": "IBTrACS v04r01 (NOAA NCEI), North Indian basin",
        "firstYear": FIRST_YEAR, "nearKm": NEAR_KM, "storms": kept,
    }, separators=(",", ":")))
    print(f"kept {len(kept)} storms near Bangladesh since {FIRST_YEAR}")


if __name__ == "__main__":
    main()
