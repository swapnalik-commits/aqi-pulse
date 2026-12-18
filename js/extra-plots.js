// Course-aligned plots (DV lectures):
// 2) multi-city line  3) heatmap  4) wind rose  5) violin / KDE
// Plot 1 (proportional-symbol map) lives in js/fires.js.

const PLACES = [
  { name: "Los Angeles", coords: "34.05,-118.24", color: "#1d4ed8" },
  { name: "Denver", coords: "39.74,-104.99", color: "#be123c" },
  { name: "Seattle", coords: "47.61,-122.33", color: "#6d28d9" }
];

const RANGE_META = {
  day: { label: "Last 24 hours", days: 1, grain: "hour", xFormat: "%-I %p" },
  month: { label: "Last month", days: 31, grain: "day", xFormat: "%b %-d" },
  year: { label: "Last year", days: 365, grain: "month", xFormat: "%b" }
};

const heatmapBox = document.querySelector("#aqi-heatmap");
const heatmapStatus = document.querySelector("#heatmap-status");
const windRoseBox = document.querySelector("#wind-rose");
const windRoseStatus = document.querySelector("#wind-rose-status");
const violinBox = document.querySelector("#aqi-violin");
const violinStatus = document.querySelector("#violin-status");
const chartStatusEl = document.querySelector("#chart-status");

let cityHourlyCache = {}; // rangeKey -> { cityName: [{time,aqi}] }
let citySeries = {}; // currently shown on line chart (aggregated)
let heatSeries = {};
let violinSeries = {};
let windHourly = [];
let windRoseRequest = 0;
let rosePinned = null;

let lineRange = "day";
let heatRange = "day";
let violinRange = "day";
let roseRange = "day";
let violinCities = { "Los Angeles": true, Denver: true, Seattle: true };

function plotSize(box, fallbackWidth, tall) {
  const width = Math.max(280, Math.round(box.clientWidth || fallbackWidth || 480));
  const height = tall ? (width < 420 ? 280 : 320) : (width < 420 ? 240 : 280);
  return {
    width,
    height,
    margin: { top: 16, right: 18, bottom: 48, left: 56 }
  };
}

function clearPlot(box, kind, text) {
  if (!box) return;
  box.replaceChildren();
  const placeholder = document.createElement("p");
  placeholder.className = "chart-placeholder status-msg is-" + kind;
  placeholder.textContent = text;
  box.appendChild(placeholder);
}

function showHeatmapPlaceholder(kind, text) {
  if (heatmapStatus) setStatus(heatmapStatus, kind, text);
  clearPlot(heatmapBox, kind, text);
}

function showWindRosePlaceholder(kind, text) {
  if (windRoseStatus) setStatus(windRoseStatus, kind, text);
  clearPlot(windRoseBox, kind, text);
}

function showViolinPlaceholder(kind, text) {
  if (violinStatus) setStatus(violinStatus, kind, text);
  clearPlot(violinBox, kind, text);
}

function showComparePlaceholders(kind, text) {
  showHeatmapPlaceholder(kind, text);
  showViolinPlaceholder(kind, text);
}

function isoDate(daysAgo) {
  const d = new Date();
  d.setUTCDate(d.getUTCDate() - daysAgo);
  return d.toISOString().slice(0, 10);
}

function aggregatePoints(hourly, grain) {
  if (!hourly.length) return [];
  if (grain === "hour") return hourly.slice(-24);

  const groups = new Map();
  hourly.forEach(point => {
    const dt = point.time;
    let key;
    let stamp;
    if (grain === "day") {
      key = dt.getUTCFullYear() + "-" + dt.getUTCMonth() + "-" + dt.getUTCDate();
      stamp = Date.UTC(dt.getUTCFullYear(), dt.getUTCMonth(), dt.getUTCDate(), 12);
    } else if (grain === "week") {
      const day = new Date(Date.UTC(dt.getUTCFullYear(), dt.getUTCMonth(), dt.getUTCDate()));
      const weekStart = new Date(day);
      weekStart.setUTCDate(day.getUTCDate() - day.getUTCDay());
      key = weekStart.toISOString().slice(0, 10);
      stamp = weekStart.getTime();
    } else {
      // Monthly points for the last-year charts so every month can appear on the axis.
      key = dt.getUTCFullYear() + "-" + dt.getUTCMonth();
      stamp = Date.UTC(dt.getUTCFullYear(), dt.getUTCMonth(), 15);
    }
    if (!groups.has(key)) groups.set(key, { stamp, values: [] });
    groups.get(key).values.push(point.aqi);
  });

  return Array.from(groups.values())
    .sort((a, b) => a.stamp - b.stamp)
    .map(group => ({
      time: new Date(group.stamp),
      aqi: Math.round(d3.mean(group.values))
    }));
}

function heatCellsFromSeries(seriesMap, rangeKey) {
  const meta = RANGE_META[rangeKey];
  const rows = PLACES.map(place => ({
    place,
    points: (seriesMap[place.name] || []).slice()
  })).filter(row => row.points.length);

  if (!rows.length) return { rows: [], cells: [], label: "period" };

  // Align by index from the end so cities share columns.
  const width = d3.min(rows, row => row.points.length);
  const cells = [];
  rows.forEach(row => {
    const pts = row.points.slice(-width);
    pts.forEach((point, xi) => {
      cells.push({
        city: row.place.name,
        xi,
        periodsAgo: pts.length - 1 - xi,
        aqi: point.aqi,
        time: point.time
      });
    });
  });

  const unit = meta.grain === "hour" ? "h"
    : meta.grain === "day" ? "d"
    : meta.grain === "month" ? "mo"
    : "wk";
  return { rows, cells, width, unit, label: meta.grain };
}

// UTC offset (seconds) of each city, so the multi-city chart can align real times.
const cityUtcOffsets = {};

async function fetchCityAqiHourly(place, rangeKey) {
  const [lat, lon] = place.coords.split(",");
  const meta = RANGE_META[rangeKey];
  let url;
  if (rangeKey === "day") {
    url = "https://air-quality-api.open-meteo.com/v1/air-quality" +
      "?latitude=" + lat + "&longitude=" + lon +
      "&hourly=us_aqi&past_days=1&forecast_days=1" +
      "&timezone=auto&timeformat=unixtime";
  } else {
    url = "https://air-quality-api.open-meteo.com/v1/air-quality" +
      "?latitude=" + lat + "&longitude=" + lon +
      "&hourly=us_aqi" +
      "&start_date=" + isoDate(meta.days) +
      "&end_date=" + isoDate(0) +
      "&timezone=auto&timeformat=unixtime";
  }

  const response = await fetch(url, { signal: AbortSignal.timeout(60000) });
  if (!response.ok) throw new Error("HTTP " + response.status);
  const data = await response.json();
  const nowSeconds = Date.now() / 1000;
  const offset = data.utc_offset_seconds;
  cityUtcOffsets[place.name] = offset;
  return data.hourly.time
    .map((t, i) => ({ t, aqi: data.hourly.us_aqi[i] }))
    .filter(p => p.t <= nowSeconds && p.aqi !== null)
    .map(p => ({ time: new Date((p.t + offset) * 1000), aqi: p.aqi }));
}

async function ensureCityRange(rangeKey) {
  if (cityHourlyCache[rangeKey]) return cityHourlyCache[rangeKey];
  const results = await Promise.all(PLACES.map(async place => {
    const hourly = await fetchCityAqiHourly(place, rangeKey);
    return { name: place.name, hourly };
  }));
  const pack = {};
  results.forEach(row => { pack[row.name] = row.hourly; });
  cityHourlyCache[rangeKey] = pack;
  return pack;
}

function seriesForRange(rangeKey, hourlyPack) {
  const grain = RANGE_META[rangeKey].grain;
  const out = {};
  Object.keys(hourlyPack).forEach(name => {
    out[name] = aggregatePoints(hourlyPack[name], grain);
  });
  return out;
}

function clearCityAirCache() {
  cityHourlyCache = {};
}

async function loadAllCityAir(selectedName) {
  showComparePlaceholders("loading", "Loading air quality for all cities…");
  try {
    const needed = new Set(["day", lineRange, heatRange, violinRange]);
    await Promise.all(Array.from(needed).map(range => ensureCityRange(range)));

    const hourlyDay = cityHourlyCache.day;
    window.dayCityHourly = hourlyDay;
    window.dayCitySeries = seriesForRange("day", hourlyDay);

    citySeries = seriesForRange(lineRange, cityHourlyCache[lineRange]);
    heatSeries = seriesForRange(heatRange, cityHourlyCache[heatRange]);

    violinSeries = {};
    Object.keys(cityHourlyCache[violinRange]).forEach(name => {
      const values = cityHourlyCache[violinRange][name];
      violinSeries[name] = violinRange === "day" ? values.slice(-24) : values;
    });

    drawAqiHeatmap();
    drawAqiViolin();
    return window.dayCitySeries;
  } catch (error) {
    citySeries = {};
    heatSeries = {};
    violinSeries = {};
    showComparePlaceholders("error", "Could not load city comparison plots. Try Refresh.");
    return {};
  }
}

async function reloadLineRange(selectedName) {
  if (chartStatusEl) setStatus(chartStatusEl, "loading", "Loading " + RANGE_META[lineRange].label.toLowerCase() + "…");
  try {
    citySeries = seriesForRange(lineRange, await ensureCityRange(lineRange));
    drawMultiCityLine(selectedName || lastPlaceName);
    if (chartStatusEl) {
      setStatus(
        chartStatusEl,
        "ok",
        RANGE_META[lineRange].label + " · comparing all three cities. " +
          (selectedName || lastPlaceName) + " is emphasized."
      );
    }
  } catch (error) {
    if (chartStatusEl) setStatus(chartStatusEl, "error", "Could not load that time range.");
  }
}

async function reloadHeatRange() {
  showHeatmapPlaceholder("loading", "Loading heatmap…");
  try {
    heatSeries = seriesForRange(heatRange, await ensureCityRange(heatRange));
    drawAqiHeatmap();
  } catch (error) {
    showHeatmapPlaceholder("error", "Could not load that heatmap range.");
  }
}

async function reloadViolinRange() {
  showViolinPlaceholder("loading", "Loading distribution…");
  try {
    const pack = await ensureCityRange(violinRange);
    violinSeries = {};
    Object.keys(pack).forEach(name => {
      violinSeries[name] = violinRange === "day" ? pack[name].slice(-24) : pack[name];
    });
    drawAqiViolin();
  } catch (error) {
    showViolinPlaceholder("error", "Could not load that distribution range.");
  }
}

async function loadWindRose(coords, placeName) {
  const thisRequest = ++windRoseRequest;
  showWindRosePlaceholder("loading", "Loading wind history…");
  rosePinned = null;
  const [latitude, longitude] = coords.split(",");
  const meta = RANGE_META[roseRange];
  let url;
  if (roseRange === "day") {
    const query = new URLSearchParams({
      latitude, longitude,
      hourly: "wind_speed_10m,wind_direction_10m",
      past_days: "1",
      forecast_days: "1",
      wind_speed_unit: "kmh",
      timezone: "auto",
      timeformat: "unixtime"
    });
    url = "https://api.open-meteo.com/v1/forecast?" + query;
  } else if (roseRange === "month") {
    const query = new URLSearchParams({
      latitude, longitude,
      hourly: "wind_speed_10m,wind_direction_10m",
      past_days: "31",
      forecast_days: "1",
      wind_speed_unit: "kmh",
      timezone: "auto",
      timeformat: "unixtime"
    });
    url = "https://api.open-meteo.com/v1/forecast?" + query;
  } else {
    const query = new URLSearchParams({
      latitude, longitude,
      hourly: "wind_speed_10m,wind_direction_10m",
      start_date: isoDate(365),
      end_date: isoDate(0),
      wind_speed_unit: "kmh",
      timezone: "auto",
      timeformat: "unixtime"
    });
    url = "https://archive-api.open-meteo.com/v1/archive?" + query;
  }

  try {
    const response = await fetch(url, { signal: AbortSignal.timeout(60000) });
    if (!response.ok) throw new Error("HTTP " + response.status);
    const data = await response.json();
    if (thisRequest !== windRoseRequest) return;
    const nowSeconds = Date.now() / 1000;
    let rows = data.hourly.time
      .map((t, i) => ({
        t,
        speed: data.hourly.wind_speed_10m[i],
        directionFrom: data.hourly.wind_direction_10m[i]
      }))
      .filter(row => row.t <= nowSeconds &&
        row.speed !== null && row.directionFrom !== null);
    if (roseRange === "day") rows = rows.slice(-24);
    // For year, downsample to every 6th hour so the rose stays responsive.
    if (roseRange === "year") rows = rows.filter((_, i) => i % 6 === 0);
    windHourly = rows;
    drawWindRose(placeName);
  } catch (error) {
    if (thisRequest !== windRoseRequest) return;
    windHourly = [];
    showWindRosePlaceholder("error", "Could not load wind rose. Try Refresh.");
  }
}

function setRangeButtons(attr, value) {
  document.querySelectorAll("[" + attr + "]").forEach(btn => {
    btn.classList.toggle("is-active", btn.getAttribute(attr) === value);
  });
}

function bindRangeControls() {
  document.querySelectorAll("[data-line-range]").forEach(btn => {
    btn.addEventListener("click", () => {
      lineRange = btn.getAttribute("data-line-range");
      setRangeButtons("data-line-range", lineRange);
      reloadLineRange(lastPlaceName);
    });
  });
  document.querySelectorAll("[data-heat-range]").forEach(btn => {
    btn.addEventListener("click", () => {
      heatRange = btn.getAttribute("data-heat-range");
      setRangeButtons("data-heat-range", heatRange);
      reloadHeatRange();
    });
  });
  document.querySelectorAll("[data-violin-range]").forEach(btn => {
    btn.addEventListener("click", () => {
      violinRange = btn.getAttribute("data-violin-range");
      setRangeButtons("data-violin-range", violinRange);
      reloadViolinRange();
    });
  });
  document.querySelectorAll("[data-rose-range]").forEach(btn => {
    btn.addEventListener("click", () => {
      roseRange = btn.getAttribute("data-rose-range");
      setRangeButtons("data-rose-range", roseRange);
      const select = document.querySelector("#place");
      if (select) loadWindRose(select.value, select.selectedOptions[0].textContent);
    });
  });
  document.querySelectorAll("[data-violin-city]").forEach(input => {
    input.addEventListener("change", () => {
      violinCities[input.getAttribute("data-violin-city")] = input.checked;
      drawAqiViolin();
    });
  });
  const reset = document.querySelector("#rose-reset");
  if (reset) {
    reset.addEventListener("click", () => {
      rosePinned = null;
      const select = document.querySelector("#place");
      if (select) drawWindRose(select.selectedOptions[0].textContent);
    });
  }
}

// Plot 2: multi-city line chart.
function drawMultiCityLine(selectedName) {
  const chartBox = document.querySelector("#aqi-chart");
  if (!chartBox || typeof d3 === "undefined") return false;
  const meta = RANGE_META[lineRange];
  // Hourly points are stored on each city's own clock (Denver is 1 h ahead of
  // LA and Seattle). For the shared hourly axis, move every city onto the
  // selected city's clock so the same moment lines up vertically.
  const refOffset = cityUtcOffsets[selectedName];
  const alignHours = meta.grain === "hour" && Number.isFinite(refOffset);
  const series = PLACES.map(place => {
    const points = citySeries[place.name] || [];
    const shiftMs = alignHours && Number.isFinite(cityUtcOffsets[place.name])
      ? (cityUtcOffsets[place.name] - refOffset) * 1000
      : 0;
    return {
      place,
      points: shiftMs ? points.map(p => ({ ...p, time: new Date(p.time.getTime() - shiftMs) })) : points
    };
  }).filter(row => row.points.length >= 2);
  if (!series.length) return false;

  const width = Math.max(300, Math.round(chartBox.clientWidth || 720));
  const height = width < 520 ? 260 : 320;
  const margin = { top: 16, right: 24, bottom: lineRange === "year" ? 52 : 36, left: 56 };
  const allPoints = series.flatMap(row => row.points);
  const highest = d3.max(allPoints, p => p.aqi);
  const topOfChart = Math.max(100, Math.ceil((highest + 10) / 50) * 50);
  // Keep a full month span so every month label has room on the year view.
  const xDomain = d3.extent(allPoints, p => p.time);
  if (lineRange === "year" && xDomain[0] && xDomain[1]) {
    xDomain[0] = d3.utcMonth.floor(xDomain[0]);
    xDomain[1] = d3.utcMonth.ceil(xDomain[1]);
  }
  const x = d3.scaleUtc()
    .domain(xDomain)
    .range([margin.left, width - margin.right]);
  const y = d3.scaleLinear()
    .domain([0, topOfChart])
    .range([height - margin.bottom, margin.top]);

  chartBox.replaceChildren();
  const svg = d3.select(chartBox)
    .append("svg")
    .attr("viewBox", [0, 0, width, height])
    .attr("role", "img")
    .attr("aria-label", "Line chart comparing US AQI across cities for " + meta.label + ".");

  let bottom = 0;
  AQI_LEVELS.forEach(level => {
    const bandTop = Math.min(level.max, topOfChart);
    if (bottom < topOfChart) {
      svg.append("rect")
        .attr("x", margin.left)
        .attr("width", width - margin.left - margin.right)
        .attr("y", y(bandTop))
        .attr("height", y(bottom) - y(bandTop))
        .attr("fill", level.color)
        .attr("opacity", 0.1);
    }
    bottom = level.max;
  });

  const linePath = d3.line()
    .x(p => x(p.time))
    .y(p => y(p.aqi));

  series.forEach(row => {
    const selected = row.place.name === selectedName;
    // White halo so the line stays readable over pastel AQI bands.
    svg.append("path")
      .datum(row.points)
      .attr("class", "aqi-line-halo")
      .attr("stroke", "#ffffff")
      .attr("stroke-width", selected ? 6 : 4.5)
      .attr("opacity", 0.95)
      .attr("d", linePath)
      .attr("pointer-events", "none");
    svg.append("path")
      .datum(row.points)
      .attr("class", selected ? "aqi-line is-selected" : "aqi-line is-other")
      .attr("stroke", row.place.color)
      .attr("stroke-width", selected ? 3.25 : 2.5)
      .attr("opacity", selected ? 1 : 0.9)
      .attr("d", linePath)
      .style("cursor", "pointer")
      .on("click", () => selectPlaceByName(row.place.name));
  });

  const focus = svg.append("g").attr("class", "hover-focus").style("display", "none");
  focus.append("line")
    .attr("class", "hover-rule")
    .attr("y1", margin.top)
    .attr("y2", height - margin.bottom);
  const focusDots = series.map(row => focus.append("circle")
    .attr("r", 4.5)
    .attr("fill", row.place.color)
    .attr("stroke", "#ffffff")
    .attr("stroke-width", 1.5));

  const tickFormat = lineRange === "day" ? d3.utcFormat("%-I %p")
    : lineRange === "month" ? d3.utcFormat("%b %-d")
    : d3.utcFormat("%b");

  const xAxis = d3.axisBottom(x).tickFormat(tickFormat);
  if (lineRange === "year") {
    // One tick per calendar month so all months in the window stay visible.
    xAxis.ticks(d3.utcMonth.every(1));
  } else {
    xAxis.ticks(width < 520 ? 4 : 6);
  }

  svg.append("g")
    .attr("class", "axis")
    .attr("transform", "translate(0," + (height - margin.bottom) + ")")
    .call(xAxis)
    .selectAll("text")
    .attr("transform", lineRange === "year" && width < 640 ? "rotate(-35)" : null)
    .style("text-anchor", lineRange === "year" && width < 640 ? "end" : "middle");

  svg.append("g")
    .attr("class", "axis")
    .attr("transform", "translate(" + margin.left + ",0)")
    .call(d3.axisLeft(y).ticks(5));

  svg.append("text")
    .attr("class", "axis-title")
    .attr("transform", "rotate(-90)")
    .attr("x", -(margin.top + (height - margin.top - margin.bottom) / 2))
    .attr("y", 14)
    .attr("text-anchor", "middle")
    .text("US AQI");

  svg.append("rect")
    .attr("class", "hover-capture")
    .attr("x", margin.left)
    .attr("y", margin.top)
    .attr("width", width - margin.left - margin.right)
    .attr("height", height - margin.top - margin.bottom)
    .attr("fill", "transparent")
    .on("mousemove", function (event) {
      const [mx] = d3.pointer(event, this);
      const t = x.invert(mx + margin.left);
      focus.style("display", null);
      focus.select(".hover-rule").attr("x1", x(t)).attr("x2", x(t));
      const lines = [];
      series.forEach((row, i) => {
        const bisect = d3.bisector(p => p.time).center;
        const idx = bisect(row.points, t);
        const point = row.points[Math.max(0, Math.min(row.points.length - 1, idx))];
        focusDots[i].attr("cx", x(point.time)).attr("cy", y(point.aqi));
        lines.push(
          "<strong style=\"color:" + row.place.color + "\">" + row.place.name +
            "</strong>: " + point.aqi + " US AQI"
        );
      });
      showChartTooltip("<div class=\"tip-time\">" + tickFormat(t) + " · " + meta.label + "</div>" +
        lines.join("<br>"), event);
    })
    .on("mouseleave", () => {
      focus.style("display", "none");
      hideChartTooltip();
    });

  const legend = svg.append("g")
    .attr("transform", "translate(" + (margin.left + 8) + "," + (margin.top + 4) + ")");
  series.forEach((row, i) => {
    const item = legend.append("g")
      .attr("transform", "translate(0," + (i * 18) + ")")
      .style("cursor", "pointer")
      .on("click", () => selectPlaceByName(row.place.name));
    item.append("line")
      .attr("x1", 0).attr("x2", 16).attr("y1", 0).attr("y2", 0)
      .attr("stroke", row.place.color)
      .attr("stroke-width", row.place.name === selectedName ? 3 : 2);
    item.append("text")
      .attr("x", 22).attr("y", 3)
      .attr("class", "band-label")
      .text(row.place.name + (row.place.name === selectedName ? " (selected)" : ""));
  });

  return true;
}

function drawAqiHeatmap() {
  if (!heatmapBox || typeof d3 === "undefined") return;
  const built = heatCellsFromSeries(heatSeries, heatRange);
  if (!built.cells.length) {
    showHeatmapPlaceholder("empty", "No air-quality values to map.");
    return;
  }

  if (heatmapStatus) {
    const hottest = built.cells.slice().sort((a, b) => b.aqi - a.aqi)[0];
    setStatus(
      heatmapStatus,
      "ok",
      RANGE_META[heatRange].label + " · highest: " + hottest.city + " at " +
        hottest.aqi + " US AQI. Darker = worse air. Click a cell to select that city on the map."
    );
  }

  const { width, height, margin } = plotSize(heatmapBox, 480, true);
  margin.left = 78;
  margin.bottom = 74;
  const innerW = width - margin.left - margin.right;
  const innerH = height - margin.top - margin.bottom;
  const x = d3.scaleBand().domain(d3.range(built.width)).range([0, innerW]).padding(0.05);
  const y = d3.scaleBand().domain(built.rows.map(r => r.place.name)).range([0, innerH]).padding(0.08);
  // Fixed 0–200 scale (Good to Unhealthy) so colours mean the same thing every
  // time: Moderate air stays light orange and only truly bad air turns red.
  const fillMax = Math.max(200, d3.max(built.cells, d => d.aqi));
  const fill = d3.scaleSequential(d3.interpolateYlOrRd).domain([0, fillMax]);

  heatmapBox.replaceChildren();
  const svg = d3.select(heatmapBox)
    .append("svg")
    .attr("viewBox", [0, 0, width, height])
    .attr("role", "img")
    .attr("aria-label", "Heatmap of US AQI by city for " + RANGE_META[heatRange].label + ".");

  const g = svg.append("g").attr("transform", "translate(" + margin.left + "," + margin.top + ")");
  g.selectAll("rect.heat-cell")
    .data(built.cells)
    .join("rect")
    .attr("class", "heat-cell")
    .attr("x", d => x(d.xi))
    .attr("y", d => y(d.city))
    .attr("width", x.bandwidth())
    .attr("height", y.bandwidth())
    .attr("fill", d => fill(d.aqi))
    .attr("rx", 2)
    .style("cursor", "pointer")
    .on("mousemove", (event, d) => {
      d3.select(event.currentTarget).attr("stroke", "#1d2433").attr("stroke-width", 1.5);
      showChartTooltip(
        "<strong>" + d.city + "</strong><br>AQI " + d.aqi + "<br>" +
          d.periodsAgo + " " + built.unit + " ago<br><em>Click to select city</em>",
        event
      );
    })
    .on("mouseleave", (event) => {
      d3.select(event.currentTarget).attr("stroke", null).attr("stroke-width", null);
      hideChartTooltip();
    })
    .on("click", (event, d) => selectPlaceByName(d.city));

  g.append("g")
    .attr("class", "axis")
    .call(d3.axisLeft(y))
    .selectAll("text")
    .style("cursor", "pointer")
    .on("click", (event, city) => selectPlaceByName(city));

  const tickEvery = built.width > 16 ? 4 : 2;
  g.append("g")
    .attr("class", "axis")
    .attr("transform", "translate(0," + innerH + ")")
    .call(d3.axisBottom(x)
      .tickValues(d3.range(0, built.width, tickEvery))
      .tickFormat(i => (built.width - 1 - i) + built.unit));

  g.append("text")
    .attr("class", "axis-title")
    .attr("x", innerW / 2)
    .attr("y", innerH + 32)
    .attr("text-anchor", "middle")
    .text(built.unit + " ago (newest on the right)");

  // Colour legend.
  // Leave room on the right for the "US AQI" label so it is never clipped.
  const labelRoom = 50;
  const legendW = Math.max(80, Math.min(200, innerW - labelRoom));
  const legendX = Math.max(0, (innerW - legendW - labelRoom) / 2);
  const legendY = innerH + 46;
  const gradId = "heat-gradient";
  const defs = svg.append("defs").append("linearGradient").attr("id", gradId);
  d3.range(0, 1.01, 0.1).forEach(t => {
    defs.append("stop").attr("offset", (t * 100) + "%").attr("stop-color", fill(t * fillMax));
  });
  const legend = g.append("g").attr("transform", "translate(" + legendX + "," + legendY + ")");
  legend.append("rect").attr("width", legendW).attr("height", 8).attr("fill", "url(#" + gradId + ")");
  const legendScale = d3.scaleLinear().domain([0, fillMax]).range([0, legendW]);
  legend.append("g")
    .attr("class", "axis")
    .attr("transform", "translate(0,8)")
    .call(d3.axisBottom(legendScale).tickValues([0, 50, 100, 150, 200].filter(v => v <= fillMax)).tickSize(3));
  legend.append("text")
    .attr("class", "axis-title")
    .attr("x", legendW + 6)
    .attr("y", 8)
    .text("US AQI");
}

function kernelDensity(values, bandwidth, samples) {
  const n = values.length;
  if (!n) return [];
  const x0 = d3.min(values);
  const x1 = d3.max(values);
  const pad = bandwidth * 3;
  const xs = d3.range(Math.max(0, x0 - pad), x1 + pad + 1e-6, Math.max(1, (x1 - x0 + 2 * pad) / samples));
  const gauss = v => Math.exp(-0.5 * v * v) / Math.sqrt(2 * Math.PI);
  return xs.map(x => ({
    x,
    y: d3.mean(values, v => gauss((x - v) / bandwidth)) / bandwidth
  }));
}

function drawAqiViolin() {
  if (!violinBox || typeof d3 === "undefined") return;
  const rows = PLACES.map(place => ({
    place,
    values: (violinSeries[place.name] || []).map(p => p.aqi)
  })).filter(row => violinCities[row.place.name] && row.values.length >= 3);

  if (!rows.length) {
    showViolinPlaceholder("empty", "Turn on at least one city with enough data.");
    return;
  }

  if (violinStatus) {
    setStatus(
      violinStatus,
      "ok",
      RANGE_META[violinRange].label +
        " · wider sections mean more readings near that AQI. Toggle cities or click a violin to select it."
    );
  }

  const { width, height, margin } = plotSize(violinBox, 480, true);
  margin.bottom = 40;
  const innerW = width - margin.left - margin.right;
  const innerH = height - margin.top - margin.bottom;
  const allValues = rows.flatMap(row => row.values);
  const y = d3.scaleLinear()
    .domain([0, Math.max(100, d3.max(allValues) + 10)])
    .nice()
    .range([innerH, 0]);
  const x = d3.scaleBand()
    .domain(rows.map(row => row.place.name))
    .range([0, innerW])
    .padding(0.35);

  violinBox.replaceChildren();
  const svg = d3.select(violinBox)
    .append("svg")
    .attr("viewBox", [0, 0, width, height])
    .attr("role", "img")
    .attr("aria-label", "Violin plots of US AQI for " + RANGE_META[violinRange].label + ".");

  const g = svg.append("g").attr("transform", "translate(" + margin.left + "," + margin.top + ")");
  const bandwidth = Math.max(4, (d3.max(allValues) - d3.min(allValues)) / 12 || 8);

  rows.forEach(row => {
    // Subsample very large year series for KDE speed.
    let values = row.values;
    if (values.length > 2000) {
      const step = Math.ceil(values.length / 1500);
      values = values.filter((_, i) => i % step === 0);
    }
    const density = kernelDensity(values, bandwidth, 40);
    const maxY = d3.max(density, d => d.y) || 1;
    const w = x.bandwidth() / 2;
    const area = d3.area()
      .x0(d => x(row.place.name) + w - (d.y / maxY) * w)
      .x1(d => x(row.place.name) + w + (d.y / maxY) * w)
      .y(d => y(d.x))
      .curve(d3.curveBasis);
    const sorted = values.slice().sort(d3.ascending);
    const q1 = d3.quantile(sorted, 0.25);
    const q2 = d3.quantile(sorted, 0.5);
    const q3 = d3.quantile(sorted, 0.75);
    const cx = x(row.place.name) + w;
    const group = g.append("g")
      .attr("class", "violin-group")
      .style("cursor", "pointer")
      .on("mousemove", (event) => {
        group.select(".violin-shape").attr("opacity", 0.55);
        showChartTooltip(
          "<strong>" + row.place.name + "</strong><br>" +
            RANGE_META[violinRange].label + "<br>" +
            "Median " + Math.round(q2) + " · IQR " + Math.round(q1) + "–" + Math.round(q3) +
            "<br>" + row.values.length + " readings<br><em>Click to select city on the map</em>",
          event
        );
      })
      .on("mouseleave", () => {
        group.select(".violin-shape").attr("opacity", 0.35);
        hideChartTooltip();
      })
      .on("click", () => selectPlaceByName(row.place.name));

    group.append("path")
      .datum(density)
      .attr("class", "violin-shape")
      .attr("fill", row.place.color)
      .attr("opacity", 0.35)
      .attr("d", area);
    group.append("path")
      .datum(density)
      .attr("fill", "none")
      .attr("stroke", row.place.color)
      .attr("stroke-width", 1.5)
      .attr("d", area);
    group.append("line")
      .attr("x1", cx).attr("x2", cx)
      .attr("y1", y(q1)).attr("y2", y(q3))
      .attr("stroke", row.place.color)
      .attr("stroke-width", 3);
    group.append("circle")
      .attr("cx", cx).attr("cy", y(q2)).attr("r", 3.5)
      .attr("fill", "#ffffff")
      .attr("stroke", row.place.color)
      .attr("stroke-width", 2);
  });

  g.append("g")
    .attr("class", "axis")
    .attr("transform", "translate(0," + innerH + ")")
    .call(d3.axisBottom(x));
  g.append("g")
    .attr("class", "axis")
    .call(d3.axisLeft(y).ticks(5));
  g.append("text")
    .attr("class", "axis-title")
    .attr("transform", "rotate(-90)")
    .attr("x", -innerH / 2)
    .attr("y", -40)
    .attr("text-anchor", "middle")
    .text("US AQI");
}

function drawWindRose(placeName) {
  if (!windRoseBox || typeof d3 === "undefined") return;
  if (!windHourly.length) {
    showWindRosePlaceholder("empty", "No hourly wind history to plot.");
    return;
  }

  const bins = d3.range(8).map(i => ({
    i,
    label: ["N", "NE", "E", "SE", "S", "SW", "W", "NW"][i],
    count: 0,
    speedSum: 0
  }));

  windHourly.forEach(row => {
    const toward = (Number(row.directionFrom) + 180) % 360;
    const i = Math.round(toward / 45) % 8;
    bins[i].count += 1;
    bins[i].speedSum += Number(row.speed) || 0;
  });
  bins.forEach(bin => {
    bin.avgSpeed = bin.count ? bin.speedSum / bin.count : 0;
  });

  const peak = bins.slice().sort((a, b) => b.count - a.count)[0];
  if (windRoseStatus) {
    setStatus(
      windRoseStatus,
      "ok",
      RANGE_META[roseRange].label + " in " + placeName +
        " · most hours blew toward " + peak.label +
        " (avg " + peak.avgSpeed.toFixed(1) + " km/h). Hover or pin a petal."
    );
  }

  const { width } = plotSize(windRoseBox, 420);
  const height = width;
  const radius = Math.min(width, height) / 2 - 36;
  const maxCount = Math.max(1, d3.max(bins, d => d.count));
  const r = d3.scaleLinear().domain([0, maxCount]).range([0, radius]);
  const speedColor = d3.scaleSequential(d3.interpolateBlues)
    .domain([0, Math.max(5, d3.max(bins, d => d.avgSpeed))]);

  windRoseBox.replaceChildren();
  const svg = d3.select(windRoseBox)
    .append("svg")
    .attr("viewBox", [0, 0, width, height])
    .attr("role", "img")
    .attr("aria-label", "Wind rose for " + placeName + ", " + RANGE_META[roseRange].label + ".");

  const g = svg.append("g").attr("transform", "translate(" + (width / 2) + "," + (height / 2) + ")");
  [0.25, 0.5, 0.75, 1].forEach(frac => {
    g.append("circle")
      .attr("r", radius * frac)
      .attr("fill", "none")
      .attr("stroke", "#d9dee6");
  });

  bins.forEach(bin => {
    const start = ((bin.i * 45) - 22.5) * Math.PI / 180;
    const end = ((bin.i * 45) + 22.5) * Math.PI / 180;
    const arc = d3.arc()
      .innerRadius(4)
      .outerRadius(Math.max(6, r(bin.count)))
      .startAngle(start)
      .endAngle(end);
    const petal = g.append("path")
      .attr("class", "rose-petal")
      .attr("d", arc)
      .attr("fill", speedColor(bin.avgSpeed))
      .attr("stroke", rosePinned === bin.label ? "#1d2433" : "#ffffff")
      .attr("stroke-width", rosePinned === bin.label ? 2 : 1)
      .attr("opacity", rosePinned && rosePinned !== bin.label ? 0.35 : 1)
      .style("cursor", "pointer")
      .on("mousemove", (event) => {
        petal.attr("stroke", "#1d2433").attr("stroke-width", 2);
        showChartTooltip(
          "<strong>Toward " + bin.label + "</strong><br>" +
            RANGE_META[roseRange].label + "<br>" +
            bin.count + " samples<br>" +
            "Avg speed " + bin.avgSpeed.toFixed(1) + " km/h<br>" +
            "<em>Click to pin</em>",
          event
        );
      })
      .on("mouseleave", () => {
        if (rosePinned !== bin.label) {
          petal.attr("stroke", "#ffffff").attr("stroke-width", 1);
        }
        hideChartTooltip();
      })
      .on("click", () => {
        rosePinned = bin.label;
        drawWindRose(placeName);
        if (windRoseStatus) {
          setStatus(
            windRoseStatus,
            "ok",
            "Pinned: wind toward " + bin.label + " (" + bin.count +
              " samples, avg " + bin.avgSpeed.toFixed(1) + " km/h). Use Clear to reset."
          );
        }
      });

    const labelR = radius + 14;
    const ang = bin.i * 45 * Math.PI / 180;
    g.append("text")
      .attr("class", "axis-title")
      .attr("x", Math.sin(ang) * labelR)
      .attr("y", -Math.cos(ang) * labelR + 3)
      .attr("text-anchor", "middle")
      .text(bin.label);
  });
}

function redrawExtraPlots(selectedName) {
  const name = selectedName || (typeof lastPlaceName !== "undefined" ? lastPlaceName : "Los Angeles");
  if (Object.keys(citySeries).length) drawMultiCityLine(name);
  if (Object.keys(heatSeries).length) drawAqiHeatmap();
  if (Object.keys(violinSeries).length) drawAqiViolin();
  if (windHourly.length) drawWindRose(name);
}

bindRangeControls();
