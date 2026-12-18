# AQI Pulse

Wildfires, wind, and air quality for Los Angeles, Denver, and Seattle.

## Run

You need Python 3. Do not open `index.html` as a file — use the local server.

**Windows**

```powershell
py server.py
```

**Mac**

```bash
python3 server.py
```

Then open [http://127.0.0.1:8000/](http://127.0.0.1:8000/).

## NASA key (optional)

Without a key, the map shows demo fire points so you can still try the page. Wind and air quality still load live.

For live fire data:

1. Get a key from the [NASA FIRMS API page](https://firms.modaps.eosdis.nasa.gov/api).
2. Create a `.env` file in this folder:

```text
MAP_KEY=your_key_here
```

3. Restart the server.

## Data

- [NASA FIRMS](https://firms.modaps.eosdis.nasa.gov/)
- [Open-Meteo Air Quality](https://open-meteo.com/en/docs/air-quality-api)
- [Open-Meteo Weather](https://open-meteo.com/en/docs)
- [OpenFreeMap](https://openfreemap.org/)

COMP 6934 group project, Memorial University of Newfoundland.
