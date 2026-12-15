**Hazard Map Explorer**

Bangladesh Hazard Map Explorer

**Introduction**

Hazard Map Explorer is an interactive map of natural hazards in Bangladesh, built with GIS and satellite remote sensing. It lets anyone see how hazards have changed over time and what a specific place has faced, or may face.

Bangladesh is one of the most disaster-prone countries in the world. Floods, river erosion, cyclones and coastal change affect the lives and livelihoods of millions of people every year. Hazard maps of Bangladesh already exist, but most show a single moment in time and are rarely checked against what actually happened.

**What the map does**

- **Move through time:** a time slider shows how floods, river erosion and the coastline have changed, year by year.

- **Click any place:** a panel shows which hazards have hit that location, when they happened, and how many people, homes and farmland were affected.

- **See what may come:** the same panel shows which hazards the place is most exposed to in the future, based on past patterns and current exposure. This is a measure of likelihood, not an exact forecast.

- **Trust the results:** the map is tested against recorded disasters, and its accuracy is reported openly.

**Outputs:** a bilingual (Bangla and English) interactive web map, a research paper, and an open GitHub repository with all scripts and methods, so that students, researchers, journalists and disaster managers can use and verify the work.

**Hazards covered**

- River flood

- Flash flood

- River erosion

- Cyclone and storm surge

- Coastal change

Later versions: salinity intrusion, landslide, drought. Earthquake

**  
**

**Study area**

The whole of Bangladesh, mapped at three administrative levels


**Data, methods and tools**

**Data**

- Satellite imagery: Sentinel-1 (radar), Sentinel-2, Landsat, MODIS

- Surface water history: JRC Global Surface Water

- Population and settlements: WorldPop, GHSL

- Land cover: ESA WorldCover, Dynamic World

- Elevation: SRTM, Copernicus DEM

- Cyclone tracks: IBTrACS

- Administrative boundaries: BBS / HDX

- Recorded disaster events: FFWC, DDM, UNOSAT reports

**Methods**

- Flood mapping from radar and optical imagery

- Change detection for river erosion and coastline shifts

- Exposure analysis: overlay of hazard layers with population, settlements and farmland

- Zonal statistics by division, district and upazila

- Hazard likelihood from past frequency and current exposure

- Validation against recorded disaster events (accuracy assessment)

**Tools**

- Google Earth Engine: satellite data processing

- QGIS: mapping, checking and map design

- Python (GeoPandas, Rasterio): analysis and automation

- Leaflet: interactive web map

- GitHub: code, data links and version control

**Validation**

- Independent validation points from high-resolution imagery (not used in training)

- Accuracy assessment: confusion matrix, overall accuracy, Kappa, user's and producer's accuracy

- Comparison with published flood extents (UNOSAT) for the same dates

- Event check: do high-hazard upazilas match areas damaged in recorded floods and cyclones?

- Comparison with the INFORM Sub-National Risk Index

- Field or news reports for selected locations, where available

- Uncertainty and limitations reported openly (cloud cover, radar limits in cities, population data error)

**Similar work**

| **\#** | **Study**                                                                                                                                            | **Type**        | **Data and method**                                                       | **Key finding**                                            | **Gap for this project**                 |
|--------|------------------------------------------------------------------------------------------------------------------------------------------------------|-----------------|---------------------------------------------------------------------------|------------------------------------------------------------|------------------------------------------|
| 1      | [INFORM Sub-National Risk Index 2022](https://drmkc.jrc.ec.europa.eu/inform-index/INFORM-Subnational-Risk/Bangladesh) (MoDMR and UN)                 | Index           | Hazard and exposure, vulnerability, coping capacity; district and upazila | Official risk score for every district and upazila         | Single year; no satellite view of change |
| 2      | [NIRAPAD Multi-Hazard Risk Analysis 2021](https://reliefweb.int/report/bangladesh/multi-hazard-risk-analysis-climate-related-disasters-bangladesh)   | Index           | INFORM method, 24 indicators                                              | Kurigram, Gaibandha, Jamalpur, Sirajganj at very high risk | District level, static, not validated    |
| 3      | [Murshed et al. 2022](https://doaj.org/article/01d267db168f4ba1bca384a5002d1bf4)                                                                     | Index           | Fuzzy logic, 23 environmental and human factors                           | 32% of the western coast under high threat                 | Static; theoretical weights              |
| 4      | [Sarker & Adnan](https://bura.brunel.ac.uk/bitstream/2438/28977/1/FullText.pdf)                                                                      | Index           | Fuzzy AHP; hazard, exposure, vulnerability, mitigation                    | Shelters, hospitals and warnings raise coping capacity     | Expert weights, subjective               |
| 5      | [Sunamganj flood risk 2024](https://link.springer.com/article/10.1007/s12517-024-11907-6)                                                            | Index           | Hazard, exposure, sensitivity, resilience                                 | Dharampasha upazila at highest risk                        | One district, static                     |
| 6      | [Tellman et al. 2021, Nature](https://www.nature.com/articles/s41586-021-03695-w)                                                                    | Satellite flood | MODIS 250 m, 913 floods                                                   | Share of people exposed to floods rose 20–24% worldwide    | Coarse; no upazila detail                |
| 7      | [Haghighi 2022](https://isprs-archives.copernicus.org/articles/XLIII-B3-2022/1097/2022/)                                                             | Satellite flood | Sentinel-1 in Google Earth Engine, 12-day mosaics                         | Bangladesh-wide flood frequency and population risk        | Five years, floods only, not validated   |
| 8      | [Sylhet 2022 flood](https://www.tandfonline.com/doi/full/10.1080/19475705.2026.2614729) and [MIT study](https://dspace.mit.edu/handle/1721.1/165213) | Satellite flood | Sentinel-1 SAR, Otsu threshold                                            | About 40.9 km² of built-up area flooded                    | One event only                           |
| 9      | [GeoAI flood risk 2026](https://www.frontiersin.org/journals/climate/articles/10.3389/fclim.2026.1831382/full)                                       | Satellite flood | Multi-source satellite and social data                                    | Union-level exposure of people and cropland                | Very close work: check area and period   |
| 10     | [Greater Dhaka flood and pollution 2024](https://doaj.org/article/7e93af64c1384386b3ebe1753193fae4)                                                  | Satellite flood | Sentinel-1 with river water samples                                       | Exposed population rose 1.53 times in one year             | Two years, Dhaka only                    |
| 11     | [Jamuna east bank study](https://link.springer.com/article/10.1007/s41748-024-00460-7)                                                               | River erosion   | Landsat and gridded population, 30 years                                  | Long-term erosion and displacement                         | One hazard only                          |
| 12     | [Freihardt & Frey 2023](https://nhess.copernicus.org/articles/23/751/2023/)                                                                          | River erosion   | Sentinel-1 time series in Google Earth Engine                             | Radar can detect erosion events                            | No exposure analysis                     |
| 13     | [Sirajganj erosion study](https://jjees.hu.edu.jo/files/Vol17/No2/JJEES_Vol_17_No_2_P6.pdf)                                                          | River erosion   | Landsat, three time points                                                | Erosion and accretion in four upazilas                     | Three dates, one district                |
