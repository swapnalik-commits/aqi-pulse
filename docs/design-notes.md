# Design notes: Air quality chart and trend label

Issues #4 and #7. Why the air-quality part of the page looks the way it does.

## Who it's for and what they need to do

Our proposal names parents, schools, outdoor workers, and people with breathing problems. They need to answer three quick questions:

1. **How is the air right now?** The "Now" value and the health message.
2. **Which way is it heading?** The trend label.
3. **Is this normal for today?** The 24-hour line.

The proposal points out that most tools show "a single AQI number with no real context". Every choice below is meant to add that context without making the page harder to read.

## Choices

| Choice | Why |
|---|---|
| **Line chart** of hourly AQI | This is a time series. Position along a shared axis is the most accurately read visual channel, and a connected line makes rises and falls easy to see. |
| **One line only** (US AQI) | The issue asked for one clear signal. Adding PM2.5, PM10, and ozone would mean four lines with different units, and that hurts the main task. |
| **Last 24 hours** | Long enough to show the daily pattern and today's change, short enough that each hour is still visible. |
| **Local time of the place** | "6 PM in Denver" is what a Denver parent means. Using the viewer's own clock would shift the line by hours. |
| **Y-axis starts at 0** | Small changes don't look dramatic. The top grows with the data (always at least 100), so a smoke spike stays in view. |
| **Faint official AQI color bands** | People can read "Good / Moderate / Unhealthy" without memorizing numbers. The colors are the official US EPA ones people already know. They're kept at 12% opacity so they sit behind the data instead of competing with it. |
| **Direct labels** (band names, "Now: 53") | No legend to look back and forth at. |
| **Plain-language health message** | Turns the number into a decision ("reduce long outdoor activity"), which is what the proposal's audience actually needs. The wording follows the US EPA / AirNow guidance for each level. |
| **Trend label: word + arrow + color** | The word carries the meaning. The arrow (↑ → ↓) means color-blind viewers don't have to rely on red vs green. The color is only a quick extra cue. |
| **Shaded "last 1 h" window and hollow dot** | Shows exactly which two readings the trend label compares, so the label and the chart tell one story and the label can be checked by eye. |
| **The number next to the label** ("+8 AQI in the last 1 hour") | Shows the evidence, and says plainly that the label describes the past, not a forecast (see `findings.md`, Q2). |
| **Hover a dot for the exact value** | Exact numbers are there when you want them without crowding the chart. The same hours are also listed in a table under the chart, so a phone does not have to rely on hover. |
| **Loading and error messages** | Live data can fail. The page says so instead of showing an empty box. |
| **Fits the screen width** | The chart is drawn at its real width (and redrawn when the window is resized), so the text stays readable on a phone and there's no sideways scroll. |

## The trend rule

`js/trend.js`: compare the latest AQI with the value 1 hour earlier. A rise of more than 5 points is **Worsening**, a fall of more than 5 is **Improving**, anything else is **Stable**. The rule lives in one file, so the page and the tests always use the same rule.

We started with 3 hours / 10 points. `findings.md` (Q2) tested that rule and 11 other versions, and 1 hour / 5 points worked best, so we switched (issue #17).

## Map

The fire layer is a different clock from the 1-hour trend (see `findings.md`, Q3).

- **5 days, not “today” only.** FIRMS day range 1 is the current UTC day. The page requests 5 days so a detection from yesterday, or from a satellite that posted late, still appears.
- **One dot per hotspot.** Detections within 1.5 km are treated as the same fire. The newest time is kept. The rule is `FIRE_DEDUPE_KM` in `js/geo.js` and `DEDUPE_KM` in `server.py`.
- **Age and upwind are drawn, not only described.** Upwind dots are darker. Older dots are fainter. A dashed circle is the 275 km search, and a pale wedge is the 45° upwind sector.
- **Three sentences.** “What changed” is one line for fires, one for this hour’s wind, and one for the air-quality trend.

## Testing

- `node --test` runs the trend rule, the fire dedupe and upwind math, and the story lines (`tests/`).
- `python3 python/generate_all_figures.py` re-runs the trend-rule check on the saved data (Figure 6 in the report).
- Checked in a browser: all three places, a failed request, a request that never answers (gives up after 10 seconds), switching places quickly, and a phone-sized screen.
