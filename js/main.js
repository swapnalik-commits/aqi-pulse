const placeSelect = document.querySelector("#place");
const refreshBtn = document.querySelector("#refresh");
const chartStatus = document.querySelector("#chart-status");
const storyFires = document.querySelector("#story-fires");
const storyWind = document.querySelector("#story-wind");
const storyAir = document.querySelector("#story-air");
const aqiTable = document.querySelector("#aqi-table");

const chartBox = document.querySelector("#aqi-chart");
const trendBox = document.querySelector("#trend");
const adviceBox = document.querySelector("#advice");
const skyBand = document.querySelector("#now");
const nowTitle = document.querySelector("#now-title");
const nowAqi = document.querySelector("#now-aqi");
const updatedBox = document.querySelector("#updated");

// Latest trend for the selected place (the "What changed" text can reuse it).
let currentTrend = null;
let lastPoints = null;
let lastPlaceName = "";
let airReady = false;
const feeds = { fires: "loading", wind: "loading", air: "loading" };

function resetFeeds() {
  feeds.fires = "loading";
  feeds.wind = "loading";
  feeds.air = "loading";
  if (refreshBtn) refreshBtn.disabled = true;
  updatedBox.textContent = "Refreshing…";
}

// Called when fires, wind, or air quality finish. "partial" means some satellite feeds failed.
function noteFeed(name, state) {
  feeds[name] = state;
  if (feeds.fires === "loading" || feeds.wind === "loading" || feeds.air === "loading") return;
  if (refreshBtn) refreshBtn.disabled = false;
  const failed = feeds.fires === "error" || feeds.wind === "error" || feeds.air === "error";
  if (failed) {
    updatedBox.textContent = "Some data did not load. Try Refresh.";
    return;
  }
  markUpdated();
  if (feeds.fires === "partial") {
    updatedBox.textContent += " One or more satellite feeds did not respond.";
  }
}

// US EPA AQI levels: used for the chart bands and the health message.
const AQI_LEVELS = [
  { max: 50, name: "Good", color: "#00e400",
    advice: "Air quality is satisfactory. Outdoor activity is fine for everyone." },
  { max: 100, name: "Moderate", color: "#ffff00",
    advice: "Acceptable for most people. People who are unusually sensitive to air pollution should consider shorter or lighter outdoor activity." },
  { max: 150, name: "Unhealthy for sensitive groups", color: "#ff7e00",
    advice: "Children, older adults, and people with asthma or heart or lung disease should reduce long or heavy outdoor activity." },
  { max: 200, name: "Unhealthy", color: "#ff0000",
    advice: "Everyone may begin to feel effects. Sensitive groups should avoid long or heavy outdoor activity; everyone else should cut back." },
  { max: 300, name: "Very unhealthy", color: "#8f3f97",
    advice: "Health alert: everyone is at higher risk. Avoid long or heavy outdoor activity." },
  { max: 500, name: "Hazardous", color: "#7e0023",
    advice: "Health warning: everyone should avoid outdoor activity and stay indoors where possible." }
];

function levelFor(aqi) {
  return AQI_LEVELS.find(level => aqi <= level.max) || AQI_LEVELS[AQI_LEVELS.length - 1];
}

// Used to ignore a slow response if the user has already picked another place.
let requestCount = 0;

function markUpdated() {
  updatedBox.textContent = "Updated " + new Date().toLocaleTimeString([], {
    hour: "numeric",
    minute: "2-digit"
  }) + " (your time).";
}

// Plain-language summary for issue #8.
function updateStory() {
  const placeName = lastPlaceName || placeSelect.selectedOptions[0].textContent;
  const fires = fireStory(latestFireInfo, placeName);
  const wind = windStory(windReading, placeName, countUpwindFires(), latestFireInfo.count);
  const air = airStory({ ready: airReady, trend: currentTrend, points: lastPoints });
  setStatus(storyFires, fires.kind, fires.text);
  setStatus(storyWind, wind.kind, wind.text);
  setStatus(storyAir, air.kind, air.text);
}

function showChartPlaceholder(kind, text) {
  chartBox.replaceChildren();
  const placeholder = document.createElement("p");
  placeholder.className = "chart-placeholder status-msg is-" + kind;
  placeholder.textContent = text;
  chartBox.appendChild(placeholder);
  fillAqiTable([]);
  if (typeof showComparePlaceholders === "function") showComparePlaceholders(kind, text);
}

function setSkyState(kind, title) {
  skyBand.classList.remove("is-loading", "is-empty", "is-error");
  if (kind) skyBand.classList.add("is-" + kind);
  nowTitle.textContent = title;
}

function showPlace() {
  const placeName = placeSelect.selectedOptions[0].textContent;
  lastPlaceName = placeName;
  airReady = false;
  currentTrend = null;
  lastPoints = null;
  resetFeeds();
  showFires(placeSelect.value, placeName);
  loadWind(placeSelect.value, placeName);
  if (typeof loadWindRose === "function") loadWindRose(placeSelect.value, placeName);
  loadAirQuality(placeSelect.value, placeName);
  updateStory();
}

// Load selected-city AQI for the sky band, plus all-city series for comparison plots.
async function loadAirQuality(coords, placeName) {
  const thisRequest = ++requestCount;

  setStatus(chartStatus, "loading", "Loading air quality…");
  setSkyState("loading", "Checking the air in " + placeName + "…");
  nowAqi.hidden = true;
  skyBand.style.removeProperty("--level");
  trendBox.hidden = true;
  adviceBox.hidden = true;
  showChartPlaceholder("loading", "Loading…");
  currentTrend = null;
  lastPoints = null;
  airReady = false;
  updateStory();

  try {
    if (typeof loadAllCityAir === "function") {
      await loadAllCityAir(placeName);
    }
    if (thisRequest !== requestCount) return;

    // Sky band / trend / table always use the last 24 hours for the selected city.
    const dayPoints = (typeof dayCityHourly !== "undefined" && dayCityHourly[placeName])
      ? dayCityHourly[placeName].slice(-24)
      : (typeof dayCitySeries !== "undefined" && dayCitySeries[placeName])
        ? dayCitySeries[placeName]
        : [];

    if (!dayPoints || dayPoints.length < 2) {
      setStatus(chartStatus, "empty", "No air-quality data right now.");
      setSkyState("empty", "No air-quality data for " + placeName + " right now.");
      showChartPlaceholder("empty", "No air-quality data to chart.");
      airReady = true;
      updateStory();
      noteFeed("air", "ok");
      return;
    }

    chartStatus.hidden = true;
    chartStatus.classList.remove("is-loading", "is-empty", "is-error", "is-ok");
    skyBand.classList.remove("is-loading", "is-empty", "is-error");
    currentTrend = trendFor(dayPoints);
    lastPoints = dayPoints;
    airReady = true;

    const drewMulti = typeof drawMultiCityLine === "function" && drawMultiCityLine(placeName);
    if (!drewMulti) drawChart(dayPoints, currentTrend);

    const rangeLabel = (typeof RANGE_META !== "undefined" && typeof lineRange !== "undefined")
      ? RANGE_META[lineRange].label
      : "Last 24 hours";
    setStatus(
      chartStatus,
      "ok",
      rangeLabel + " · comparing Los Angeles, Denver, and Seattle. " +
        placeName + " is emphasized."
    );
    chartStatus.hidden = false;
    showTrend();
    showNow(dayPoints[dayPoints.length - 1], placeName);
    fillAqiTable(dayPoints);
    updateStory();
    noteFeed("air", "ok");
  } catch (error) {
    if (thisRequest !== requestCount) return;
    setStatus(chartStatus, "error", "Could not load air quality. Try Refresh.");
    setSkyState("error", "Could not load air quality for " + placeName + ".");
    showChartPlaceholder("error", "Could not load data.");
    adviceBox.hidden = true;
    airReady = true;
    updateStory();
    noteFeed("air", "error");
  }
}

// Only show a trend if the two readings are exactly TREND_RULE.hours apart
// (if an hour is missing, the comparison would be wrong).
function trendFor(points) {
  const trend = getTrend(points.map(p => p.aqi));
  if (!trend) return null;
  const start = points[points.length - 1 - TREND_RULE.hours];
  const end = points[points.length - 1];
  const hoursApart = (end.time - start.time) / 3600000;
  if (hoursApart !== TREND_RULE.hours) return null;
  return { ...trend, start, end };
}

// Line chart of the last 24 hours.
function drawChart(points, trend) {
  // draw at the real on-screen width so text stays readable on phones
  const width = Math.max(300, Math.round(chartBox.clientWidth || 720));
  const height = width < 520 ? 260 : 320;
  const margin = { top: 16, right: 24, bottom: 36, left: 56 };

  const highest = d3.max(points, p => p.aqi);
  const topOfChart = Math.max(100, Math.ceil((highest + 10) / 50) * 50);

  const x = d3.scaleUtc()
    .domain(d3.extent(points, p => p.time))
    .range([margin.left, width - margin.right]);

  const y = d3.scaleLinear()
    .domain([0, topOfChart])
    .range([height - margin.bottom, margin.top]);

  chartBox.replaceChildren();
  const svg = d3.select(chartBox)
    .append("svg")
    .attr("viewBox", [0, 0, width, height])
    .attr("role", "img")
    .attr("aria-label", "Line chart of hourly US AQI over the last 24 hours. Latest value: " +
      points[points.length - 1].aqi + ".");

  // AQI level bands behind the line.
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
        .attr("opacity", 0.12);
      svg.append("text")
        .attr("class", "band-label")
        .attr("x", margin.left + 6)
        .attr("y", y(bandTop) + 13)
        .attr("text-anchor", "start")
        .text(level.name);
    }
    bottom = level.max;
  });

  // Shade the hours the trend label compares.
  if (trend) {
    const { start, end } = trend;
    svg.append("rect")
      .attr("class", "trend-window")
      .attr("x", x(start.time))
      .attr("width", x(end.time) - x(start.time))
      .attr("y", margin.top)
      .attr("height", height - margin.top - margin.bottom);
    svg.append("text")
      .attr("class", "trend-window-label")
      // right-aligned so it stays inside the chart even when the window is narrow
      .attr("x", x(end.time) - 4)
      .attr("y", height - margin.bottom - 6)
      .attr("text-anchor", "end")
      .text("last " + TREND_RULE.hours + " h");
  }

  svg.append("g")
    .attr("class", "axis")
    .attr("transform", "translate(0," + (height - margin.bottom) + ")")
    .call(d3.axisBottom(x).ticks(width < 520 ? 4 : 6).tickFormat(d3.utcFormat("%-I %p")));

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

  const line = d3.line()
    .x(p => x(p.time))
    .y(p => y(p.aqi));

  svg.append("path")
    .datum(points)
    .attr("class", "aqi-line")
    .attr("d", line);

  // Dots with a tooltip showing the exact value.
  svg.selectAll(".aqi-dot")
    .data(points)
    .join("circle")
    .attr("class", "aqi-dot")
    .attr("cx", p => x(p.time))
    .attr("cy", p => y(p.aqi))
    .attr("r", 3)
    .append("title")
    .text(p => d3.utcFormat("%b %-d, %-I %p")(p.time) + ": AQI " + p.aqi);

  // Hollow dot marks the earlier reading used for the trend.
  if (trend) {
    svg.append("circle")
      .attr("class", "trend-start")
      .attr("cx", x(trend.start.time))
      .attr("cy", y(trend.start.aqi))
      .attr("r", 5)
      .append("title")
      .text(hoursText(TREND_RULE.hours) + " ago: AQI " + trend.start.aqi);
  }

  // "Now" label on the latest point.
  const last = points[points.length - 1];
  svg.append("text")
    .attr("class", "now-label")
    .attr("x", x(last.time) - 6)
    // move it below the point if it would go off the top
    .attr("y", y(last.aqi) < margin.top + 20 ? y(last.aqi) + 20 : y(last.aqi) - 10)
    .attr("text-anchor", "end")
    .text("Now: " + last.aqi);

  fillAqiTable(points);
}

function fillAqiTable(points) {
  if (!aqiTable) return;
  aqiTable.replaceChildren();
  if (!points.length) return;

  const caption = document.createElement("caption");
  caption.textContent = "Hourly US AQI, newest first";
  aqiTable.appendChild(caption);

  const head = document.createElement("thead");
  const headRow = document.createElement("tr");
  ["Time at the place", "US AQI"].forEach(label => {
    const cell = document.createElement("th");
    cell.textContent = label;
    cell.scope = "col";
    headRow.appendChild(cell);
  });
  head.appendChild(headRow);

  const body = document.createElement("tbody");
  points.slice().reverse().forEach(point => {
    const row = document.createElement("tr");
    const time = document.createElement("td");
    time.textContent = d3.utcFormat("%b %-d, %-I %p")(point.time);
    const value = document.createElement("td");
    value.textContent = String(point.aqi);
    row.append(time, value);
    body.appendChild(row);
  });
  aqiTable.append(head, body);
}

// Trend badge (rule is in js/trend.js).
function showTrend() {
  if (!currentTrend) return;

  const detail = document.createElement("small");
  detail.textContent = "(" + changeText(currentTrend.change) + ")";

  trendBox.style.background = TREND_COLORS[currentTrend.label];
  trendBox.replaceChildren(TREND_ARROWS[currentTrend.label] + " " + currentTrend.label, detail);
  trendBox.hidden = false;
}

// Top band: headline, current AQI, health message, and the level color.
function showNow(latest, placeName) {
  const level = levelFor(latest.aqi);
  skyBand.style.setProperty("--level", level.color);
  nowTitle.textContent = "The air in " + placeName + " is " + level.name.toLowerCase() + " right now.";

  const value = document.createElement("strong");
  value.textContent = latest.aqi;
  nowAqi.replaceChildren(value, "US AQI");
  nowAqi.hidden = false;

  adviceBox.textContent = level.advice;
  adviceBox.hidden = false;
}

// Redraw the chart when the window size changes.
let resizeTimer = null;
window.addEventListener("resize", () => {
  clearTimeout(resizeTimer);
  resizeTimer = setTimeout(() => {
    if (typeof redrawExtraPlots === "function") {
      redrawExtraPlots(lastPlaceName);
    } else if (lastPoints) {
      drawChart(lastPoints, currentTrend);
    }
  }, 150);
});

placeSelect.addEventListener("change", showPlace);
if (refreshBtn) {
  refreshBtn.addEventListener("click", () => {
    if (typeof clearCityAirCache === "function") clearCityAirCache();
    showPlace();
  });
}
showPlace();
