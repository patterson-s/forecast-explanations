from pathlib import Path
import pandas as pd
from typing import Set, Tuple, Optional, Dict
from datetime import datetime

_DATA_DIR = Path(__file__).parent / "data"


class GridDataProvider:
    """
    Loads grid-cell forecast + historical data.

    The set of "relevant" grids is derived from the forecast files
    (dorazio_base/dorazio_climate priogrid_gid union), not from pgm_data's
    in_africa/in_middle_east flags. The flags exclude 703 grids (e.g. Bulgaria,
    Georgia, Greece) that the forecast model covers but that aren't flagged
    Africa/ME -- this is what caused ~2,109 missing grid-months in the original
    Sept 2025 submission (703 grids x 3 horizons). Using the forecast files as
    the source of truth for which grids are in scope fixes that at the root.
    """

    def __init__(self):
        self.pgm_path = _DATA_DIR / "pgm_data.parquet"
        self.baseline_path = _DATA_DIR / "dorazio_base.parquet"
        self.climate_path = _DATA_DIR / "dorazio_climate.parquet"
        self.historical_data = None
        self.baseline_forecast = None
        self.climate_forecast = None
        self.relevant_grids = None
        self.grid_country_map = None

    def _load_relevant_grids(self) -> Set[int]:
        if self.relevant_grids is not None:
            return self.relevant_grids

        self.load_data()
        relevant = set(self.baseline_forecast['priogrid_gid'].unique()) | \
            set(self.climate_forecast['priogrid_gid'].unique())

        if not relevant:
            raise ValueError("No grids found in forecast data")

        self.relevant_grids = relevant
        return self.relevant_grids

    def _build_grid_country_map(self) -> Dict[int, str]:
        if self.grid_country_map is not None:
            return self.grid_country_map

        if self.historical_data is None:
            self.load_data()

        grid_country = self.historical_data[['priogrid_gid', 'name']].drop_duplicates('priogrid_gid')
        self.grid_country_map = dict(zip(grid_country['priogrid_gid'].astype(int), grid_country['name']))

        return self.grid_country_map

    def get_country_name(self, priogrid_gid: int) -> Optional[str]:
        country_map = self._build_grid_country_map()
        return country_map.get(priogrid_gid)

    def load_data(self):
        if self.historical_data is None:
            self.historical_data = pd.read_parquet(self.pgm_path)

        if self.baseline_forecast is None:
            self.baseline_forecast = pd.read_parquet(self.baseline_path)

        if self.climate_forecast is None:
            self.climate_forecast = pd.read_parquet(self.climate_path)

    def get_historical_data(self) -> pd.DataFrame:
        self.load_data()
        relevant_grids = self._load_relevant_grids()
        return self.historical_data[self.historical_data['priogrid_gid'].isin(relevant_grids)].copy()

    def get_baseline_forecast(self) -> pd.DataFrame:
        self.load_data()
        relevant_grids = self._load_relevant_grids()
        return self.baseline_forecast[self.baseline_forecast['priogrid_gid'].isin(relevant_grids)].copy()

    def get_climate_forecast(self) -> pd.DataFrame:
        self.load_data()
        relevant_grids = self._load_relevant_grids()
        return self.climate_forecast[self.climate_forecast['priogrid_gid'].isin(relevant_grids)].copy()

    def month_id_to_date(self, month_id: int) -> Tuple[int, int]:
        months_since_jan_2020 = month_id - 481
        year = 2020 + (months_since_jan_2020 // 12)
        month = (months_since_jan_2020 % 12) + 1
        return year, month

    def month_id_to_string(self, month_id: int) -> str:
        year, month = self.month_id_to_date(month_id)
        return datetime(year, month, 1).strftime("%B %Y")
