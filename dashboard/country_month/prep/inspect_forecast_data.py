import json
from pathlib import Path


def load_data() -> dict:
    """Load forecast_data.json relative to the project root."""
    # This file lives in prep/, data is in ../data/
    base_dir = Path(__file__).resolve().parents[1]
    data_path = base_dir / "data" / "forecast_data.json"

    print(f"Loading data from: {data_path}")
    with data_path.open("r", encoding="utf-8") as f:
        return json.load(f)


def summarize_top_level(data: dict) -> None:
    print("\n=== Top-level structure ===")
    print("Top-level keys:", list(data.keys()))

    forecasts = data.get("forecasts", [])
    print(f"Type of 'forecasts': {type(forecasts).__name__}")
    print(f"Number of forecasts: {len(forecasts)}")

    metadata = data.get("metadata")
    print(f"Metadata present: {metadata is not None}")
    if isinstance(metadata, dict):
        print("Metadata keys:", list(metadata.keys()))


def summarize_forecasts(forecasts: list, max_examples: int = 1) -> None:
    if not forecasts:
        print("\nNo forecasts found.")
        return

    print("\n=== Forecast index info ===")
    country_codes = sorted({f.get("country_code") for f in forecasts})
    year_months = sorted({(f.get("year"), f.get("month")) for f in forecasts})

    print(f"Unique country codes: {len(country_codes)}")
    print(f"Unique (year, month) combos: {len(year_months)}")

    print("\nSample of (year, month) combos (up to 10):")
    for ym in year_months[:10]:
        print("  ", ym)

    print("\n=== Example forecast object(s) ===")
    for i, forecast in enumerate(forecasts[:max_examples], start=1):
        print(f"\n--- Example forecast #{i} ---")
        print("country_code:", forecast.get("country_code"))
        print("country_name:", forecast.get("country_name"))
        print("year:", forecast.get("year"))
        print("month:", forecast.get("month"))
        print("cohort:", forecast.get("cohort"))
        print("risk_category (if present):", forecast.get("forecast", {}).get("risk_category"))
        print("predicted_fatalities (if present):", forecast.get("forecast", {}).get("predicted_fatalities"))
        print("bluf present:", "bluf" in forecast)

        print("\nKeys on forecast object:")
        print(" ", list(forecast.keys()))

        # Forecast sub-dict
        forecast_block = forecast.get("forecast")
        print("\n'forecast' block:")
        if isinstance(forecast_block, dict):
            print("  keys:", list(forecast_block.keys()))
        else:
            print("  None or not a dict")

        # Historical block
        historical = forecast.get("historical")
        print("\n'historical' block:")
        if isinstance(historical, dict):
            print("  keys:", list(historical.keys()))
            monthly_data = historical.get("monthly_data")
            if isinstance(monthly_data, list):
                print("  monthly_data length:", len(monthly_data))
                if monthly_data:
                    print("  first monthly_data element keys:", list(monthly_data[0].keys()))
        else:
            print("  None or not a dict")

        # Covariates
        covariates = forecast.get("covariates")
        print("\n'covariates' block:")
        if isinstance(covariates, dict):
            print("  keys:", list(covariates.keys()))
            # show a few key:value pairs
            for k in list(covariates.keys())[:5]:
                print(f"    {k}: {covariates[k]}")
        else:
            print("  None or not a dict")

        # Regional context
        regional_context = forecast.get("regional_context")
        print("\n'regional_context' block:")
        if isinstance(regional_context, list):
            print("  length:", len(regional_context))
            if regional_context:
                first_rc = regional_context[0]
                print("  first element keys:", list(first_rc.keys()))
        else:
            print("  None or not a list")

        # Any other nested blocks we might care about, if they exist
        for extra_key in ("model_info", "uncertainty", "notes"):
            if extra_key in forecast:
                print(f"\nExtra block '{extra_key}' present; type:", type(forecast[extra_key]).__name__)


def main() -> None:
    data = load_data()
    summarize_top_level(data)

    forecasts = data.get("forecasts", [])
    summarize_forecasts(forecasts, max_examples=2)


if __name__ == "__main__":
    main()
