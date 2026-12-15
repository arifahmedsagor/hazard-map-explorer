"""Download Bangladesh administrative boundaries from geoBoundaries.

Levels: ADM1 = division, ADM2 = district, ADM3 = upazila.
Source: geoBoundaries gbOpen (CC BY 4.0), https://www.geoboundaries.org
Output: data/boundaries/adm1.geojson, adm2.geojson, adm3.geojson

Uses only the Python standard library.
"""
import json
import pathlib
import urllib.request

API = "https://www.geoboundaries.org/api/current/gbOpen/BGD/{level}/"
OUT = pathlib.Path(__file__).resolve().parent.parent / "data" / "boundaries"
LEVELS = {"ADM1": "adm1", "ADM2": "adm2", "ADM3": "adm3"}
DECIMALS = 4  # about 11 m, plenty for a web map


def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "hazard-map-explorer"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)


def round_coords(obj):
    if isinstance(obj, list):
        if obj and isinstance(obj[0], (int, float)):
            return [round(v, DECIMALS) for v in obj]
        return [round_coords(v) for v in obj]
    return obj


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    sources = {}
    for level, name in LEVELS.items():
        meta = get_json(API.format(level=level))
        gj = get_json(meta["simplifiedGeometryGeoJSON"])
        features = []
        for f in gj["features"]:
            p = f.get("properties", {})
            features.append({
                "type": "Feature",
                "properties": {"name": p.get("shapeName"), "id": p.get("shapeID")},
                "geometry": {
                    "type": f["geometry"]["type"],
                    "coordinates": round_coords(f["geometry"]["coordinates"]),
                },
            })
        out = {"type": "FeatureCollection", "features": features}
        (OUT / f"{name}.geojson").write_text(json.dumps(out, separators=(",", ":")))
        sources[name] = {
            "level": level,
            "features": len(features),
            "source": meta.get("sourceDataUpdateDate") or meta.get("buildDate"),
            "license": meta.get("boundaryLicense"),
        }
        print(f"{level}: {len(features)} features")
    (OUT / "sources.json").write_text(json.dumps(sources, indent=2))


if __name__ == "__main__":
    main()
