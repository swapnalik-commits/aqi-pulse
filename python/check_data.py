"""Check the fixed analysis files before generating report figures."""

from __future__ import annotations

from generate_all_figures import load_inputs


def describe_range(name, frame, time_column):
    print(f"{name}: {len(frame):,} rows")
    print(f"  {frame[time_column].min()}  ->  {frame[time_column].max()}")


def main():
    aqi, weather, fires = load_inputs()
    describe_range("AQI", aqi, "time_utc")
    describe_range("Weather", weather, "time_utc")
    describe_range("FIRMS", fires, "detected_at_utc")

    print("\nAQI rows by city:")
    print(aqi.groupby("city").size().to_string())
    print("\nWeather rows by city:")
    print(weather.groupby("city").size().to_string())
    print("\nInput files passed validation.")


if __name__ == "__main__":
    main()
