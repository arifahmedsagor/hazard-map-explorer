/* Hazard Map Explorer: Bangladesh
 * Layers: cyclone tracks (IBTrACS) with a year slider, JRC Global Surface
 * Water tiles, and geoBoundaries admin boundaries. Clicking a place lists
 * the cyclones that passed near it and a simple exposure level.
 */
(function () {
  "use strict";

  const NEAR_KM = 100;           // radius used in the place panel
  const BD_BOUNDS = [[20.5, 88.0], [26.7, 92.7]];

  // IMD categories by maximum sustained wind (knots)
  const CATS = [
    { key: "SuCS", min: 120, color: "#5b0a32" },
    { key: "ESCS", min: 90,  color: "#a3123a" },
    { key: "VSCS", min: 64,  color: "#e0452b" },
    { key: "SCS",  min: 48,  color: "#f28c28" },
    { key: "CS",   min: 34,  color: "#f6c343" },
    { key: "DD",   min: 28,  color: "#b49fd6" },
    { key: "D",    min: 0,   color: "#a9b8c6" },
  ];
  const UNKNOWN = { key: "NA", color: "#b8c0cc" };
  const catOf = w => w == null ? UNKNOWN : CATS.find(c => w >= c.min);

  // ---------- state ----------
  const state = {
    lang: safeGet("hme-lang") || "en",
    storms: [],
    year: 2024,
    cumulative: false,
    adm: {},
    admLevel: "adm3",
    lastClick: null,
  };
  const t = (k, ...a) => { const v = I18N[state.lang][k]; return typeof v === "function" ? v(...a) : v; };

  function safeGet(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
  function safeSet(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* ignore */ } }

  // ---------- map ----------
  const map = L.map("map", { zoomControl: false, minZoom: 6, maxZoom: 13, worldCopyJump: false, maxBoundsViscosity: 0.8 })
    .fitBounds(BD_BOUNDS, { padding: [20, 20] });
  L.control.zoom({ position: "topright" }).addTo(map);
  map.attributionControl.setPrefix('<a href="https://leafletjs.com">Leaflet</a>');
  L.control.scale({ position: "bottomright", imperial: false }).addTo(map);

  // Base map: our own tiles, styled and rendered in QGIS (qgis/build_basemap.py).
  // No outside map service, so no API key is ever needed.
  const REGION = [[16.0, 81.0], [30.5, 99.0]];        // zooms 5-9
  const REGION_DETAIL = [[20.3, 87.6], [26.9, 93.0]];  // zooms 10-11, Bangladesh
  const baseAttr = 'Base map: <a href="https://github.com/arifahmedsagor/hazard-map-explorer/tree/main/qgis">QGIS</a> · <a href="https://www.naturalearthdata.com/">Natural Earth</a> · <a href="https://www.geoboundaries.org/">geoBoundaries</a>';
  L.tileLayer("tiles/{z}/{x}/{y}.png", {
    minZoom: 5, maxNativeZoom: 9, maxZoom: 13, bounds: REGION, attribution: baseAttr,
  }).addTo(map);
  L.tileLayer("tiles/{z}/{x}/{y}.png", {
    minZoom: 10, minNativeZoom: 10, maxNativeZoom: 11, maxZoom: 13, bounds: REGION_DETAIL,
  }).addTo(map);
  map.setMaxBounds(L.latLngBounds(REGION).pad(0.05));

  const gswAttr = 'Surface water: <a href="https://global-surface-water.appspot.com/">EC JRC/Google</a>';
  const gsw = name => L.tileLayer(
    `https://storage.googleapis.com/global-surface-water/tiles2021/${name}/{z}/{x}/{y}.png`,
    { maxNativeZoom: 13, maxZoom: 13, opacity: 0.85, attribution: gswAttr });
  const waterLayers = { occurrence: gsw("occurrence"), change: gsw("change") };

  const admPane = map.createPane("adm"); admPane.style.zIndex = 420;
  const stormPane = map.createPane("storms"); stormPane.style.zIndex = 450;
  const cycloneLayer = L.layerGroup().addTo(map);
  let admLayer = null;
  let clickMarker = null;

  // ---------- data ----------
  async function loadJSON(url) {
    const r = await fetch(url);
    if (!r.ok) throw new Error(url + " " + r.status);
    return r.json();
  }

  async function loadAdm(level) {
    if (!state.adm[level]) {
      try { state.adm[level] = await loadJSON(`data/boundaries/${level}.geojson`); }
      catch (e) { state.adm[level] = null; }
    }
    return state.adm[level];
  }

  async function init() {
    applyLang();
    buildLegend();
    try {
      const d = await loadJSON("data/cyclones.json");
      state.storms = d.storms || [];
      const years = state.storms.map(s => s.year);
      const yr = document.getElementById("year");
      yr.min = d.firstYear || Math.min(...years);
      yr.max = Math.max(...years, new Date().getFullYear() - 1);
      // Start on the latest year that had a storm of cyclone strength
      const strongYears = state.storms.filter(s => (s.maxWind ?? 0) >= 34).map(s => s.year);
      state.year = strongYears.length ? Math.max(...strongYears) : Math.max(...years);
      yr.value = state.year;
    } catch (e) {
      document.getElementById("storm-count").textContent = t("noData");
    }
    drawStorms();
    await drawAdm();
  }

  // ---------- cyclones ----------
  function visibleStorms() {
    return state.storms.filter(s => state.cumulative ? s.year <= state.year : s.year === state.year);
  }

  function drawStorms() {
    cycloneLayer.clearLayers();
    document.getElementById("year-label").textContent = state.lang === "bn" ? toBn(state.year) : state.year;
    if (!document.getElementById("lyr-cyclone").checked) return;
    const list = visibleStorms();
    const faded = state.cumulative && list.length > 40;
    for (const s of list) {
      const pts = s.points;
      for (let i = 1; i < pts.length; i++) {
        const c = catOf(pts[i][2] ?? pts[i - 1][2] ?? s.maxWind);
        L.polyline([[pts[i - 1][0], pts[i - 1][1]], [pts[i][0], pts[i][1]]], {
          pane: "storms", color: c.color, weight: faded ? 2 : 3.5,
          opacity: faded ? 0.45 : 0.9, lineCap: "round",
        }).bindTooltip(stormLabel(s), { sticky: true }).addTo(cycloneLayer);
      }
    }
    if (state.storms.length) {
      document.getElementById("storm-count").textContent = t("storms", list.length);
    }
  }

  const MONTHS = {
    en: ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
    bn: ["জানু", "ফেব্রু", "মার্চ", "এপ্রি", "মে", "জুন", "জুলা", "আগ", "সেপ্টে", "অক্টো", "নভে", "ডিসে"],
  };
  function stormName(s) {
    if (s.name) return s.name;
    const m = Number(String(s.points[0][3]).slice(5, 7));
    return m ? `${t("unnamed")} (${MONTHS[state.lang][m - 1]})` : t("unnamed");
  }

  function stormLabel(s) {
    const name = stormName(s);
    const cat = catOf(s.maxWind);
    const yr = state.lang === "bn" ? toBn(s.year) : s.year;
    const w = s.maxWind == null ? "" : ` · ${t("maxWind")} ${state.lang === "bn" ? toBn(s.maxWind) : s.maxWind} ${t("kt")}`;
    return `<strong>${escapeHtml(name)}</strong> (${yr})<br>${t("cat")[cat.key]}${w}`;
  }

  // ---------- boundaries ----------
  async function drawAdm() {
    if (admLayer) { map.removeLayer(admLayer); admLayer = null; }
    if (!document.getElementById("lyr-adm").checked) return;
    const gj = await loadAdm(state.admLevel);
    if (!gj) return;
    admLayer = L.geoJSON(gj, {
      pane: "adm",
      style: { color: "#6b7a90", weight: 0.6, opacity: 0.7, fill: false },
      interactive: false,
    }).addTo(map);
  }

  // ---------- place panel ----------
  map.on("click", e => showPlace(e.latlng));

  async function showPlace(ll) {
    state.lastClick = ll;
    if (clickMarker) clickMarker.setLatLng(ll); else
      clickMarker = L.circleMarker(ll, { radius: 7, color: "#fff", weight: 2, fillColor: "#1f4fd1", fillOpacity: 1 }).addTo(map);

    const [div, dist, upa] = await Promise.all(["adm1", "adm2", "adm3"].map(l => loadAdm(l)));
    const names = [findName(upa, ll), findName(dist, ll), findName(div, ll)].filter(Boolean);
    const body = document.getElementById("place-body");
    const panel = document.getElementById("place");
    panel.hidden = false;
    document.body.classList.add("place-open");

    const inside = names.length > 0 || !(div || dist || upa);
    if (!inside) { body.innerHTML = `<h2 class="place-title">${t("place")}</h2><p class="muted">${t("outside")}</p>`; return; }

    const near = [];
    for (const s of state.storms) {
      let best = Infinity, wind = null;
      for (let i = 1; i < s.points.length; i++) {
        const d = distToSegment(ll.lat, ll.lng, s.points[i - 1], s.points[i]);
        if (d < best) { best = d; wind = s.points[i][2] ?? s.points[i - 1][2]; }
      }
      if (best <= NEAR_KM) near.push({ s, km: Math.round(best), wind });
    }
    near.sort((a, b) => b.s.year - a.s.year);

    // Exposure: storms of cyclonic strength (34 kt or more) at their closest
    // point to this place, per decade since the first year in the data.
    const firstYear = Number(document.getElementById("year").min);
    const decades = Math.max(1, (new Date().getFullYear() - firstYear) / 10);
    const cyclonic = near.filter(n => (n.wind ?? 0) >= 34).length;
    const rate = cyclonic / decades;
    const level = rate >= 2 ? "high" : rate >= 0.8 ? "medium" : "low";
    const fmt = n => state.lang === "bn" ? toBn(n) : n;

    body.innerHTML = `
      <h2 class="place-title">${escapeHtml(names[0] || t("place"))}</h2>
      <p class="muted">${names.slice(1).map(escapeHtml).join(", ")}</p>
      <p class="coords">${ll.lat.toFixed(3)}°N, ${ll.lng.toFixed(3)}°E</p>
      <div class="exposure exp-${level}">
        <span>${t("exposure")}</span>
        <strong>${t(level)}</strong>
        <small>${fmt(rate.toFixed(1))} ${t("perDecade")}</small>
      </div>
      <p class="note">${t("expNote")}</p>
      <h3>${t("pastCyclones", NEAR_KM)} <span class="badge">${fmt(near.length)}</span></h3>
      ${near.length ? `<ul class="storm-list">${near.map(n => {
        const c = catOf(n.s.maxWind);
        return `<li><span class="dot" style="background:${c.color}"></span>
          <div><strong>${escapeHtml(stormName(n.s))}</strong> · ${fmt(n.s.year)}<br>
          <small>${t("cat")[c.key]} · ${t("closest")} ${fmt(n.km)} ${t("km")}${n.wind != null ? ` (${fmt(n.wind)} ${t("kt")})` : ""}</small></div></li>`;
      }).join("")}</ul>` : `<p class="muted">${state.storms.length ? t("none") : t("noData")}</p>`}
      <p class="note">${t("waterNote")}</p>`;
  }

  function findName(gj, ll) {
    if (!gj) return null;
    for (const f of gj.features) {
      const g = f.geometry; if (!g) continue;
      const polys = g.type === "Polygon" ? [g.coordinates] : g.type === "MultiPolygon" ? g.coordinates : [];
      for (const p of polys) if (inPolygon(ll.lng, ll.lat, p)) return f.properties.name;
    }
    return null;
  }

  function inPolygon(x, y, rings) {
    let inside = false;
    for (let r = 0; r < rings.length; r++) {
      const ring = rings[r];
      for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
        const xi = ring[i][0], yi = ring[i][1], xj = ring[j][0], yj = ring[j][1];
        if ((yi > y) !== (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi) + xi) inside = !inside;
      }
    }
    return inside;
  }

  // Distance (km) from a point to a track segment, on a local flat projection
  function distToSegment(lat, lon, a, b) {
    const k = 111.32, c = Math.cos(lat * Math.PI / 180);
    const ax = (a[1] - lon) * k * c, ay = (a[0] - lat) * k;
    const bx = (b[1] - lon) * k * c, by = (b[0] - lat) * k;
    const dx = bx - ax, dy = by - ay, L2 = dx * dx + dy * dy;
    const tt = L2 ? Math.max(0, Math.min(1, -(ax * dx + ay * dy) / L2)) : 0;
    const px = ax + tt * dx, py = ay + tt * dy;
    return Math.sqrt(px * px + py * py);
  }

  function escapeHtml(s) {
    return String(s).replace(/[&<>"']/g, ch => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]));
  }

  // ---------- legend & language ----------
  function buildLegend() {
    const ul = document.getElementById("legend-list");
    ul.innerHTML = [UNKNOWN, ...CATS.slice().reverse()].map(c =>
      `<li><span class="sw" style="background:${c.color}"></span>${t("cat")[c.key]}</li>`).join("");
    const extra = [];
    if (document.getElementById("lyr-occurrence").checked)
      extra.push(`<li class="ramp"><span class="ramp-bar occ"></span>${t("occLegend")}</li>`);
    if (document.getElementById("lyr-change").checked)
      extra.push(`<li class="ramp"><span class="ramp-bar chg"></span>${t("changeLegend")}</li>`);
    ul.insertAdjacentHTML("beforeend", extra.join(""));
  }

  function applyLang() {
    document.documentElement.lang = state.lang;
    document.body.classList.toggle("bn", state.lang === "bn");
    document.querySelectorAll("[data-i18n]").forEach(el => {
      const v = t(el.dataset.i18n); if (typeof v === "string") el.textContent = v;
    });
    document.getElementById("lang").textContent = state.lang === "en" ? "বাংলা" : "English";
    document.title = `${t("title")} · ${state.lang === "bn" ? "বাংলাদেশ" : "Bangladesh"}`;
  }

  // ---------- controls ----------
  const $ = id => document.getElementById(id);
  $("lang").onclick = () => {
    state.lang = state.lang === "en" ? "bn" : "en"; safeSet("hme-lang", state.lang);
    applyLang(); buildLegend(); drawStorms();
    if (state.lastClick && !$("place").hidden) showPlace(state.lastClick);
  };
  $("year").oninput = e => { state.year = Number(e.target.value); drawStorms(); };
  $("cumulative").onchange = e => { state.cumulative = e.target.checked; drawStorms(); };
  $("lyr-cyclone").onchange = drawStorms;
  $("lyr-adm").onchange = drawAdm;
  for (const k of ["occurrence", "change"]) {
    $("lyr-" + k).onchange = e => {
      if (e.target.checked) waterLayers[k].addTo(map); else map.removeLayer(waterLayers[k]);
      buildLegend();
    };
  }
  $("place-close").onclick = () => {
    $("place").hidden = true;
    document.body.classList.remove("place-open");
    if (clickMarker) { map.removeLayer(clickMarker); clickMarker = null; }
  };

  let timer = null;
  $("play").onclick = () => {
    if (timer) { clearInterval(timer); timer = null; $("play").textContent = "▶"; return; }
    const yr = $("year");
    if (Number(yr.value) >= Number(yr.max)) yr.value = yr.min;
    $("play").textContent = "❚❚";
    timer = setInterval(() => {
      if (Number(yr.value) >= Number(yr.max)) { $("play").click(); return; }
      yr.value = Number(yr.value) + 1; state.year = Number(yr.value); drawStorms();
    }, 700);
  };

  init();
})();
