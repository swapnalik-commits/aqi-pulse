// Shared hover tooltip + helpers for interactive charts.

function ensureChartTooltip() {
  let tip = document.querySelector("#chart-tooltip");
  if (tip) return tip;
  tip = document.createElement("div");
  tip.id = "chart-tooltip";
  tip.className = "chart-tooltip";
  tip.hidden = true;
  tip.setAttribute("role", "tooltip");
  document.body.appendChild(tip);
  return tip;
}

function showChartTooltip(html, event) {
  const tip = ensureChartTooltip();
  tip.innerHTML = html;
  tip.hidden = false;
  const pad = 14;
  const x = Math.min(window.innerWidth - tip.offsetWidth - pad, event.clientX + 12);
  const y = Math.min(window.innerHeight - tip.offsetHeight - pad, event.clientY + 12);
  tip.style.left = Math.max(pad, x) + "px";
  tip.style.top = Math.max(pad, y) + "px";
}

function hideChartTooltip() {
  const tip = document.querySelector("#chart-tooltip");
  if (tip) tip.hidden = true;
}

function selectPlaceByName(name) {
  const place = typeof PLACES !== "undefined" ? PLACES.find(p => p.name === name) : null;
  const select = document.querySelector("#place");
  if (!place || !select) return;
  if (select.value === place.coords) return;
  select.value = place.coords;
  select.dispatchEvent(new Event("change"));
}
