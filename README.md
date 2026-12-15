# Hazard Map Explorer · Bangladesh

**[Open the live map →](https://arifahmedsagor.github.io/hazard-map-explorer/)**

![Cyclone tracks near Bangladesh, map made with QGIS](docs/map-preview.png)

An open, interactive map of natural hazards in Bangladesh. Move through time to see how hazards have changed, and click any place to see what it has faced.

বাংলাদেশের প্রাকৃতিক দুর্যোগের একটি উন্মুক্ত, ইন্টারঅ্যাকটিভ ম্যাপ। সময়ের সাথে দুর্যোগ কীভাবে বদলেছে দেখুন, আর যেকোনো জায়গায় ক্লিক করে জানুন সেখানে কী কী হয়েছে।

## What it does now (v0.1)

- **Cyclone tracks since 1960**: every storm that passed within 150 km of Bangladesh, coloured by IMD strength. A year slider and play button move through time.
- **Click a place**: shows its upazila, district and division, the cyclones that passed within 100 km, and a simple exposure level: how many storms of cyclone strength passed within 100 km per decade.
- **River and flood water history**: JRC Global Surface Water layers show how often each pixel was water (1984–2021) and where water was gained or lost, which highlights river erosion and accretion.
- **Boundaries** at division, district and upazila level.
- **Bangla and English** interface.

## Roadmap

The full research plan is in [docs/project-plan.md](docs/project-plan.md).

- [x] Cyclone tracks with time slider (IBTrACS)
- [x] Surface water history (JRC)
- [x] Place panel with past cyclones and exposure
- [ ] Yearly flood extent from Sentinel-1 radar (Google Earth Engine)
- [ ] River erosion and coastline change by year (Landsat, Sentinel-2)
- [ ] Exposure of people, homes and farmland (WorldPop, GHSL, ESA WorldCover)
- [ ] Hazard statistics for every upazila
- [ ] Validation against recorded disasters (FFWC, DDM, UNOSAT) with published accuracy
- [ ] Flash flood, salinity, landslide, drought, earthquake

## How it works

| Part | Where |
|---|---|
| Web map (Leaflet, no build step) | `index.html`, `js/`, `css/` |
| Base map, styled in QGIS | `qgis/hazard-map-explorer.qgz`, built by `qgis/build_basemap.py` |
| Base map tiles rendered by QGIS | `tiles/` |
| Data download scripts (Python, standard library only) | `scripts/` |
| Generated data | `data/` |
| Automatic data updates (monthly) | `.github/workflows/update-data.yml` |
| Automatic base map rebuild in QGIS | `.github/workflows/basemap.yml` |

To refresh the data yourself:

```bash
python scripts/fetch_boundaries.py
python scripts/fetch_cyclones.py
```

### The base map is made in QGIS

The map's background (sea, rivers, neighbouring countries, divisions and districts with English and Bangla names) is styled and rendered in QGIS, so the site needs no outside map service or API key. Open `qgis/hazard-map-explorer.qgz` in QGIS 3.28 or newer to see or change the styles. The GitHub workflow rebuilds the project, the tiles and the preview image with:

```bash
QT_QPA_PLATFORM=offscreen python3 qgis/build_basemap.py --raw <folder with Natural Earth and boundary files>
```

To run the map locally, serve the folder with any static server, for example `python -m http.server`, and open `http://localhost:8000`.

## Data sources

| Data | Source | License |
|---|---|---|
| Cyclone tracks | [IBTrACS v04r01](https://www.ncei.noaa.gov/products/international-best-track-archive), NOAA NCEI | Public domain |
| Surface water | [JRC Global Surface Water](https://global-surface-water.appspot.com/), Pekel et al. 2016 | Free use with credit |
| Boundaries | [geoBoundaries](https://www.geoboundaries.org), from OCHA/BBS | CC BY 3.0 IGO (districts, upazilas), CC0 (divisions) |
| Base map layers | [Natural Earth](https://www.naturalearthdata.com/) | Public domain |

## Limits

- The exposure level counts how often storms passed nearby. It is a measure of likelihood, not a forecast, and it does not yet include storm surge, population or building strength.
- Wind speeds for storms before about 1977 come from older historical datasets and are less reliable; a few have no wind recorded.
- Surface water layers end in 2021 and cannot tell river floods from permanent rivers on their own.

## Contributing

Ideas, bug reports and pull requests are welcome. Good first contributions: Bangla translations, checking district and upazila names, adding recorded disaster events, and improving the design for phones. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Author

**Arif Ahmed Sagor**, Department of Geography & Environment, Jahangirnagar University · [arifahmedsagor.web.app](https://arifahmedsagor.web.app)

Code: [MIT License](LICENSE). Data keeps the license of its source.
