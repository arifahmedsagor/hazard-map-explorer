"""Build the Hazard Map Explorer base map with QGIS.

Makes, from open data:
  qgis/hazard-map-explorer.qgz   a styled QGIS project you can open and edit
  qgis/basemap.gpkg              the layers it uses (one GeoPackage)
  tiles/{z}/{x}/{y}.png          web map tiles rendered by QGIS
  docs/map-preview.png           a poster-style preview with cyclone tracks

Run with the Python that ships with QGIS 3.28+:
  QT_QPA_PLATFORM=offscreen python3 qgis/build_basemap.py --raw <folder>

<folder> must hold Natural Earth 10m GeoJSON files and the project's
boundaries (see .github/workflows/basemap.yml for the exact list).
"""
import argparse
import json
import os
import pathlib
import sys

from qgis.core import (
    QgsApplication, QgsProject, QgsVectorLayer, QgsFeature, QgsGeometry, QgsField,
    QgsFields, QgsWkbTypes, QgsCoordinateReferenceSystem, QgsCoordinateTransform,
    QgsRectangle, QgsVectorFileWriter, QgsSpatialIndex, QgsPointXY,
    QgsFillSymbol, QgsLineSymbol, QgsMarkerSymbol, QgsSingleSymbolRenderer,
    QgsPalLayerSettings, QgsTextFormat, QgsTextBufferSettings, QgsVectorLayerSimpleLabeling,
    QgsMapSettings, QgsMapRendererParallelJob, QgsMapRendererSequentialJob, QgsRuleBasedRenderer, QgsProperty,
    QgsSymbolLayer,
)
from qgis.PyQt.QtCore import QVariant, QSize, Qt
from qgis.PyQt.QtGui import QColor, QFont, QImage, QPainter

ROOT = pathlib.Path(__file__).resolve().parent.parent
REGION = (81.0, 16.0, 99.0, 30.5)          # lon min, lat min, lon max, lat max (zooms 5-9)
REGION_DETAIL = (87.6, 20.3, 93.0, 26.9)   # Bangladesh, for the detailed zooms 10-11
WGS84 = WEB = None  # set in main() once QGIS has started; CRS made earlier do not reproject

# Colours
OCEAN = "#d3e5f0"
LAND_OTHER = "#eeece6"
LAND_BD = "#fdfcf8"
BORDER_OTHER = "#c4beb2"
OUTLINE_BD = "#5a6a80"
DIVISION = "#7b889c"
DISTRICT = "#b9c1cd"
RIVER = "#86b6d6"
LABEL_DARK = "#2e3d54"
LABEL_MID = "#5d6a7e"
LABEL_SEA = "#5f88a6"

# Division names: geoBoundaries name -> (English, Bangla)
DIVISIONS = {
    "Barisal": ("Barishal", "বরিশাল"), "Chittagong": ("Chattogram", "চট্টগ্রাম"),
    "Dhaka": ("Dhaka", "ঢাকা"), "Khulna": ("Khulna", "খুলনা"),
    "Mymensingh": ("Mymensingh", "ময়মনসিংহ"), "Rajshani": ("Rajshahi", "রাজশাহী"),
    "Rajshahi": ("Rajshahi", "রাজশাহী"), "Rangpur": ("Rangpur", "রংপুর"),
    "Sylhet": ("Sylhet", "সিলেট"),
}

# Map scale at 96 dpi for web zoom levels (used for scale-dependent styles)
ZOOM_SCALE = {z: 559082264.028 / (2 ** z) for z in range(0, 20)}


def load(path, name):
    lyr = QgsVectorLayer(str(path), name, "ogr")
    if not lyr.isValid():
        sys.exit(f"cannot open {path}")
    return lyr


def clip_to_region(lyr, name):
    """Copy features that touch REGION into a memory layer, clipped to it."""
    box = QgsGeometry.fromRect(QgsRectangle(*REGION))
    geom_type = QgsWkbTypes.displayString(lyr.wkbType()).replace("25D", "").replace("Z", "")
    out = QgsVectorLayer(f"{geom_type}?crs=EPSG:4326", name, "memory")
    out.dataProvider().addAttributes(lyr.fields())
    out.updateFields()
    feats = []
    for f in lyr.getFeatures():
        g = f.geometry()
        if g.isEmpty() or not g.intersects(box):
            continue
        g = g.intersection(box)
        if g.isEmpty():
            continue
        nf = QgsFeature(out.fields())
        nf.setAttributes(f.attributes())
        nf.setGeometry(g)
        feats.append(nf)
    out.dataProvider().addFeatures(feats)
    return out


def dissolve_by(upazilas, parents, field_name, name):
    """Group upazila shapes by the parent polygon that holds each one's interior
    point, so district and division lines match upazila lines exactly."""
    idx = QgsSpatialIndex(parents.getFeatures())
    pfeats = {f.id(): f for f in parents.getFeatures()}
    groups = {}
    for f in upazilas.getFeatures():
        pt = f.geometry().pointOnSurface()
        owner = None
        for pid in idx.intersects(pt.boundingBox()):
            if pfeats[pid].geometry().contains(pt):
                owner = pfeats[pid]["name"]
                break
        if owner is None:  # fall back to nearest parent
            pid = idx.nearestNeighbor(pt.asPoint(), 1)[0]
            owner = pfeats[pid]["name"]
        groups.setdefault(owner, []).append(f.geometry())
    out = QgsVectorLayer("MultiPolygon?crs=EPSG:4326", name, "memory")
    out.dataProvider().addAttributes([QgsField(field_name, QVariant.String)])
    out.updateFields()
    feats = []
    for key, geoms in groups.items():
        # simplified upazila shapes leave hairline gaps; grow, merge, shrink back
        g = QgsGeometry.unaryUnion([x.buffer(0.002, 4) for x in geoms]).buffer(-0.002, 4)
        nf = QgsFeature(out.fields())
        nf.setAttributes([key])
        nf.setGeometry(g)
        feats.append(nf)
    out.dataProvider().addFeatures(feats)
    return out


def write_gpkg(layers, path):
    if path.exists():
        path.unlink()
    ctx = QgsProject.instance().transformContext()
    first = True
    for lyr in layers:
        opts = QgsVectorFileWriter.SaveVectorOptions()
        opts.driverName = "GPKG"
        opts.layerName = lyr.name()
        opts.actionOnExistingFile = (QgsVectorFileWriter.CreateOrOverwriteFile if first
                                     else QgsVectorFileWriter.CreateOrOverwriteLayer)
        err = QgsVectorFileWriter.writeAsVectorFormatV3(lyr, str(path), ctx, opts)
        if err[0] != QgsVectorFileWriter.NoError:
            sys.exit(f"write {lyr.name()}: {err}")
        first = False
    return {lyr.name(): QgsVectorLayer(f"{path}|layername={lyr.name()}", lyr.name(), "ogr")
            for lyr in layers}


def text_format(size, color, bold=False, italic=False, buffer=True, family="Noto Sans", spacing=0.0):
    fmt = QgsTextFormat()
    font = QFont(family)
    font.setBold(bold)
    font.setItalic(italic)
    font.setLetterSpacing(QFont.AbsoluteSpacing, spacing)
    fmt.setFont(font)
    fmt.setSize(size)
    fmt.setColor(QColor(color))
    if buffer:
        b = QgsTextBufferSettings()
        b.setEnabled(True)
        b.setSize(1.0)
        b.setColor(QColor(255, 255, 255, 220))
        fmt.setBuffer(b)
    return fmt


def set_labels(lyr, expression, fmt, min_zoom=None, max_zoom=None, placement=None, priority=5):
    s = QgsPalLayerSettings()
    s.fieldName = expression
    s.isExpression = True
    s.setFormat(fmt)
    s.priority = priority
    s.multilineAlign = QgsPalLayerSettings.MultiCenter
    if placement is not None:
        s.placement = placement
    if min_zoom is not None or max_zoom is not None:
        s.scaleVisibility = True
        s.minimumScale = ZOOM_SCALE[min_zoom] * 1.4 if min_zoom is not None else 0   # most zoomed out
        s.maximumScale = ZOOM_SCALE[max_zoom] / 1.4 if max_zoom is not None else 0   # most zoomed in
    lyr.setLabeling(QgsVectorLayerSimpleLabeling(s))
    lyr.setLabelsEnabled(True)


def style(layers):
    L = layers
    L["neighbours"].setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple(
        {"color": LAND_OTHER, "outline_style": "no"})))
    L["country_borders"].setRenderer(QgsSingleSymbolRenderer(QgsLineSymbol.createSimple(
        {"color": BORDER_OTHER, "width": "0.35", "line_style": "dash", "customdash": "2;1"})))
    L["lakes"].setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple(
        {"color": OCEAN, "outline_color": RIVER, "outline_width": "0.15"})))

    # Rivers: width by Natural Earth scalerank, wider for major rivers
    river = QgsLineSymbol.createSimple({"color": RIVER, "width": "0.6", "capstyle": "round", "joinstyle": "round"})
    river.symbolLayer(0).setDataDefinedProperty(
        QgsSymbolLayer.PropertyStrokeWidth,
        QgsProperty.fromExpression('max(0.25, 1.4 - 0.12 * coalesce("scalerank", 8))'))
    L["rivers"].setRenderer(QgsSingleSymbolRenderer(river))

    L["bangladesh"].setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple(
        {"color": LAND_BD, "outline_color": OUTLINE_BD, "outline_width": "0.4"})))

    # Division lines always; district lines from zoom 7
    L["divisions"].setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple(
        {"color": "0,0,0,0", "outline_color": DIVISION, "outline_width": "0.4"})))
    L["districts"].setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple(
        {"color": "0,0,0,0", "outline_color": DISTRICT, "outline_width": "0.2"})))
    L["districts"].setScaleBasedVisibility(True)
    L["districts"].setMinimumScale(ZOOM_SCALE[7] * 1.4)

    # Labels
    set_labels(L["country_labels"], '"label"',
               text_format(9, "#a39d90", spacing=2.5, buffer=False), max_zoom=9, priority=2)
    L["country_labels"].setRenderer(QgsSingleSymbolRenderer(QgsMarkerSymbol.createSimple({"size": "0", "color": "0,0,0,0", "outline_style": "no"})))
    nomark = {"size": "0", "color": "0,0,0,0", "outline_style": "no"}
    set_labels(L["division_labels"], '"name_en" || \'\\n\' || "name_bn"',
               text_format(10, LABEL_DARK, bold=True), min_zoom=6, max_zoom=8, priority=9)
    set_labels(L["district_labels"], '"name"', text_format(8, LABEL_MID), min_zoom=8, priority=6)
    for n in ("division_labels", "district_labels"):
        L[n].setRenderer(QgsSingleSymbolRenderer(QgsMarkerSymbol.createSimple(nomark)))
    set_labels(L["sea"], '"label"', text_format(11, LABEL_SEA, buffer=False),
               max_zoom=9, priority=3)
    # the sea layer only carries a label, so draw no marker
    L["sea"].setRenderer(QgsSingleSymbolRenderer(QgsMarkerSymbol.createSimple({"size": "0", "color": "0,0,0,0", "outline_style": "no"})))


COUNTRY_LABELS = [("INDIA", 87.4, 23.2), ("INDIA", 92.9, 26.1), ("INDIA", 91.95, 23.85),
                  ("MYANMAR", 93.9, 21.6), ("BHUTAN", 90.5, 27.35), ("NEPAL", 85.6, 27.3)]


def make_country_labels():
    lyr = QgsVectorLayer("Point?crs=EPSG:4326", "country_labels", "memory")
    lyr.dataProvider().addAttributes([QgsField("label", QVariant.String)])
    lyr.updateFields()
    feats = []
    for name, lon, lat in COUNTRY_LABELS:
        f = QgsFeature(lyr.fields())
        f.setAttributes([name])
        f.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(lon, lat)))
        feats.append(f)
    lyr.dataProvider().addFeatures(feats)
    return lyr


def label_points(polys, fields, name):
    """One label point per polygon, inside its largest part, so each name is
    placed exactly once whatever tile it falls on."""
    lyr = QgsVectorLayer("Point?crs=EPSG:4326", name, "memory")
    lyr.dataProvider().addAttributes([QgsField(f, QVariant.String) for f in fields])
    lyr.updateFields()
    feats = []
    for f in polys.getFeatures():
        parts = f.geometry().asGeometryCollection() or [f.geometry()]
        biggest = max(parts, key=lambda g: g.area())
        nf = QgsFeature(lyr.fields())
        nf.setAttributes([f[x] for x in fields])
        nf.setGeometry(biggest.pointOnSurface())
        feats.append(nf)
    lyr.dataProvider().addFeatures(feats)
    return lyr


def make_sea_label():
    lyr = QgsVectorLayer("Point?crs=EPSG:4326", "sea", "memory")
    lyr.dataProvider().addAttributes([QgsField("label", QVariant.String)])
    lyr.updateFields()
    f = QgsFeature(lyr.fields())
    f.setAttributes(["Bay of Bengal\nবঙ্গোপসাগর"])
    f.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(89.9, 20.4)))
    lyr.dataProvider().addFeatures([f])
    return lyr


def render_preview(project, layers, raw, out_png):
    """Poster-style PNG: the base map with every storm of cyclone strength."""
    cyc = json.loads((raw / "cyclones.json").read_text())
    tracks = QgsVectorLayer("LineString?crs=EPSG:4326", "cyclone_tracks", "memory")
    tracks.dataProvider().addAttributes([QgsField("wind", QVariant.Int), QgsField("year", QVariant.Int)])
    tracks.updateFields()
    feats = []
    for s in cyc["storms"]:
        if (s.get("maxWind") or 0) < 34:
            continue
        pts = s["points"]
        for a, b in zip(pts, pts[1:]):
            w = b[2] if b[2] is not None else a[2]
            f = QgsFeature(tracks.fields())
            f.setAttributes([w or 0, s["year"]])
            f.setGeometry(QgsGeometry.fromPolylineXY([QgsPointXY(a[1], a[0]), QgsPointXY(b[1], b[0])]))
            feats.append(f)
    tracks.dataProvider().addFeatures(feats)
    root = QgsRuleBasedRenderer.Rule(None)
    for expr, col, w in [('"wind" < 34', "246,195,67,90", 0.3), ('"wind" >= 34 and "wind" < 64', "242,140,40,200", 0.5),
                         ('"wind" >= 64 and "wind" < 90', "224,69,43,220", 0.7), ('"wind" >= 90', "122,15,58,235", 0.9)]:
        root.appendChild(QgsRuleBasedRenderer.Rule(
            QgsLineSymbol.createSimple({"color": col, "width": str(w), "capstyle": "round"}), filterExp=expr))
    tracks.setRenderer(QgsRuleBasedRenderer(root))

    ms = QgsMapSettings()
    order = ["sea", "country_labels", "division_labels", "district_labels", "divisions", "districts", "rivers", "lakes", "bangladesh", "country_borders", "neighbours"]
    ms.setLayers([layers["sea"], tracks] + [layers[n] for n in order if n != "sea"])
    ms.setDestinationCrs(WEB)
    ms.setTransformContext(project.transformContext())
    ext = QgsCoordinateTransform(WGS84, WEB, project).transformBoundingBox(QgsRectangle(86.8, 20.2, 93.4, 26.9))
    ms.setExtent(ext)
    ms.setOutputSize(QSize(1600, 1800))
    ms.setOutputDpi(150)
    ms.setBackgroundColor(QColor(OCEAN))
    ms.setFlag(QgsMapSettings.Antialiasing, True)
    job = QgsMapRendererSequentialJob(ms)
    job.start()
    job.waitForFinished()
    img = job.renderedImage()

    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    panel = QColor(255, 255, 255, 225)
    p.setPen(Qt.NoPen)
    p.setBrush(panel)
    p.drawRoundedRect(36, 36, 900, 186, 18, 18)
    p.drawRoundedRect(36, 1548, 640, 150, 18, 18)
    p.drawRoundedRect(36, 1738, 1260, 46, 12, 12)
    p.setPen(QColor(LABEL_DARK))
    f = QFont("Noto Sans"); f.setPixelSize(54); f.setBold(True); p.setFont(f)
    p.drawText(60, 100, "Cyclones near Bangladesh")
    f.setPixelSize(30); f.setBold(False); p.setFont(f); p.setPen(QColor(LABEL_MID))
    years = [s["year"] for s in cyc["storms"]]
    p.drawText(60, 148, f"Storms of cyclone strength, {min(years)}–{max(years)}  ·  IBTrACS (NOAA)")
    p.drawText(60, 190, "বাংলাদেশের কাছ দিয়ে যাওয়া ঘূর্ণিঝড়")
    # legend
    y = 1590
    for col, label in [("#f28c28", "Cyclonic / severe (34–63 kt)"), ("#e0452b", "Very severe (64–89 kt)"),
                       ("#7a0f3a", "Extremely severe and super (90+ kt)")]:
        p.fillRect(60, y - 18, 46, 10, QColor(col))
        p.setPen(QColor(LABEL_DARK)); f.setPixelSize(26); p.setFont(f)
        p.drawText(122, y - 6, label)
        y += 44
    p.setPen(QColor(LABEL_MID)); f.setPixelSize(22); p.setFont(f)
    p.drawText(60, 1769, "Base map: Natural Earth · Boundaries: geoBoundaries (OCHA/BBS) · Made with QGIS · Hazard Map Explorer")
    p.end()
    out_png.parent.mkdir(parents=True, exist_ok=True)
    img.save(str(out_png), "PNG")


def render_tiles(project, layers, out_dir, zmin, zmax, region):
    sys.path.append(os.path.join(QgsApplication.prefixPath(), "share", "qgis", "python", "plugins"))
    import processing
    from processing.core.Processing import Processing
    Processing.initialize()   # also registers QGIS's native algorithms
    order = ["sea", "country_labels", "division_labels", "district_labels", "divisions", "districts", "rivers", "lakes", "bangladesh", "country_borders", "neighbours"]
    root = project.layerTreeRoot()
    for i, n in enumerate(order):
        node = root.findLayer(layers[n].id())
        clone = node.clone()
        root.insertChildNode(i, clone)
        node.parent().removeChildNode(node)
    ext = QgsCoordinateTransform(WGS84, WEB, project).transformBoundingBox(QgsRectangle(*region))
    processing.run("native:tilesxyzdirectory", {
        "EXTENT": f"{ext.xMinimum()},{ext.xMaximum()},{ext.yMinimum()},{ext.yMaximum()} [EPSG:3857]",
        "ZOOM_MIN": zmin, "ZOOM_MAX": zmax, "DPI": 96,
        "BACKGROUND_COLOR": QColor(OCEAN), "ANTIALIAS": True,
        "TILE_FORMAT": 0, "QUALITY": 75, "METATILESIZE": 20,
        "TILE_WIDTH": 256, "TILE_HEIGHT": 256, "TMS_CONVENTION": False,
        "OUTPUT_DIRECTORY": str(out_dir), "OUTPUT_HTML": "TEMPORARY_OUTPUT",
    })


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True, type=pathlib.Path)
    ap.add_argument("--zmin", type=int, default=5)
    ap.add_argument("--zmax", type=int, default=10)
    ap.add_argument("--no-tiles", action="store_true")
    a = ap.parse_args()

    QgsApplication.setPrefixPath(os.environ.get("QGIS_PREFIX_PATH", "/usr"), True)
    qgs = QgsApplication([], False)
    qgs.initQgis()
    global WGS84, WEB
    WGS84 = QgsCoordinateReferenceSystem("EPSG:4326")
    WEB = QgsCoordinateReferenceSystem("EPSG:3857")
    project = QgsProject.instance()
    project.setCrs(WEB)
    project.setTitle("Hazard Map Explorer · Bangladesh base map")
    raw = a.raw

    countries = clip_to_region(load(raw / "ne_10m_admin_0_countries.geojson", "c"), "neighbours")
    nb = QgsVectorLayer("MultiPolygon?crs=EPSG:4326", "neighbours", "memory")
    nb.dataProvider().addAttributes([QgsField("NAME", QVariant.String)]); nb.updateFields()
    nb.dataProvider().addFeatures([_feat(nb, [f["NAME"]], f.geometry()) for f in countries.getFeatures()
                                   if f["ADM0_A3"] != "BGD"])
    borders = clip_to_region(load(raw / "ne_10m_admin_0_boundary_lines_land.geojson", "b"), "country_borders")
    rivers = clip_to_region(load(raw / "ne_10m_rivers_lake_centerlines_scale_rank.geojson", "r"), "rivers")
    lakes = clip_to_region(load(raw / "ne_10m_lakes.geojson", "l"), "lakes")

    adm1 = load(raw / "adm1.geojson", "adm1")
    adm2 = load(raw / "adm2.geojson", "adm2")
    adm3 = load(raw / "adm3.geojson", "adm3")
    districts = dissolve_by(adm3, adm2, "name", "districts")
    divisions = dissolve_by(adm3, adm1, "gb_name", "divisions")
    divisions.dataProvider().addAttributes([QgsField("name_en", QVariant.String), QgsField("name_bn", QVariant.String)])
    divisions.updateFields()
    divisions.startEditing()
    for f in divisions.getFeatures():
        en, bn = DIVISIONS.get(f["gb_name"], (f["gb_name"], ""))
        divisions.changeAttributeValue(f.id(), 1, en)
        divisions.changeAttributeValue(f.id(), 2, bn)
    divisions.commitChanges()
    bd = QgsVectorLayer("MultiPolygon?crs=EPSG:4326", "bangladesh", "memory")
    bd.dataProvider().addAttributes([QgsField("name", QVariant.String)]); bd.updateFields()
    bd.dataProvider().addFeatures([_feat(bd, ["Bangladesh"], QgsGeometry.unaryUnion(
        [f.geometry() for f in divisions.getFeatures()]))])

    gpkg = ROOT / "qgis" / "basemap.gpkg"
    layers = write_gpkg([nb, borders, lakes, rivers, bd, divisions, districts,
                         label_points(divisions, ["name_en", "name_bn"], "division_labels"),
                         label_points(districts, ["name"], "district_labels"),
                         make_sea_label(), make_country_labels()], gpkg)
    for lyr in layers.values():
        project.addMapLayer(lyr)
    style(layers)
    project.writeEntry("Paths", "/Absolute", False)
    project.write(str(ROOT / "qgis" / "hazard-map-explorer.qgz"))
    print("project written", flush=True)

    render_preview(project, layers, raw, ROOT / "docs" / "map-preview.png")
    print("preview written", flush=True)
    if not a.no_tiles:
        out = ROOT / "tiles"
        render_tiles(project, layers, out, a.zmin, min(a.zmax, 9), REGION)
        if a.zmax >= 10:
            # layer order is already set by the first call
            import processing
            ext = QgsCoordinateTransform(WGS84, WEB, project).transformBoundingBox(QgsRectangle(*REGION_DETAIL))
            processing.run("native:tilesxyzdirectory", {
                "EXTENT": f"{ext.xMinimum()},{ext.xMaximum()},{ext.yMinimum()},{ext.yMaximum()} [EPSG:3857]",
                "ZOOM_MIN": 10, "ZOOM_MAX": a.zmax, "DPI": 96,
                "BACKGROUND_COLOR": QColor(OCEAN), "ANTIALIAS": True,
                "TILE_FORMAT": 0, "QUALITY": 75, "METATILESIZE": 20,
                "TILE_WIDTH": 256, "TILE_HEIGHT": 256, "TMS_CONVENTION": False,
                "OUTPUT_DIRECTORY": str(out), "OUTPUT_HTML": "TEMPORARY_OUTPUT",
            })
        print("tiles written", flush=True)
    # QGIS can crash while shutting down in headless runs; all files are
    # written by now, so leave without the shutdown step.
    sys.stdout.flush()
    os._exit(0)


def _feat(lyr, attrs, geom):
    f = QgsFeature(lyr.fields())
    f.setAttributes(attrs)
    f.setGeometry(geom)
    return f


if __name__ == "__main__":
    main()
