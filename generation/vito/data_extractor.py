from pathlib import Path
import pandas as pd
import numpy as np
from typing import Dict, Any, Optional, List

from data_provider import GridDataProvider


class GridBLUFDataExtractor:
    """
    Extracts BLUF template variables for a single grid-month.

    Performance note: the original fast_pipelines/vito implementation built a
    fresh GridSpatialModule per call inside _get_neighbor_context, which reloaded
    the full ~257k-row global PRIO-GRID shapefile from disk and ran a spatial
    .touches() join against it on every single grid-month pair (~49,600 times for
    a full run) -- this is why the full-scale run never completed. Here,
    neighbor_gids is precomputed once (by etl/grid_cell/load_grid_geometry.py) and
    passed in as a plain dict, so no shapefile/geopandas access happens at
    generation time at all.　Country rank is also precomputed once per month_id
    (vectorized) instead of being re-sorted from scratch for every grid.
    """

    def __init__(self, baseline_forecast: pd.DataFrame, climate_forecast: pd.DataFrame,
                 historical_data: pd.DataFrame, data_provider: GridDataProvider,
                 neighbor_lookup: Dict[int, List[int]]):
        self._baseline_forecast = baseline_forecast
        self._climate_forecast = climate_forecast
        self._historical_data = historical_data
        self._data_provider = data_provider
        self._neighbor_lookup = neighbor_lookup
        self._rank_cache: Dict[int, pd.DataFrame] = {}

    def extract_bluf_data(self, priogrid_gid: int, target_month_id: int) -> Dict[str, Any]:
        data_provider = self._data_provider
        country_name = data_provider.get_country_name(priogrid_gid)
        month_str = data_provider.month_id_to_string(target_month_id)

        baseline_target = self._baseline_forecast[
            (self._baseline_forecast['priogrid_gid'] == priogrid_gid) &
            (self._baseline_forecast['month_id'] == target_month_id)
        ]
        climate_target = self._climate_forecast[
            (self._climate_forecast['priogrid_gid'] == priogrid_gid) &
            (self._climate_forecast['month_id'] == target_month_id)
        ]

        if baseline_target.empty:
            raise ValueError(f"No baseline forecast for grid {priogrid_gid} at month {target_month_id}")

        baseline_row = baseline_target.iloc[0]
        baseline_prob = float(baseline_row['outcome_p'])
        baseline_fatalities = float(baseline_row['outcome_n'])

        climate_prob = None
        climate_fatalities = None
        if not climate_target.empty:
            climate_row = climate_target.iloc[0]
            climate_prob = float(climate_row['outcome_p'])
            climate_fatalities = float(climate_row['outcome_n'])

        risk_category = self._categorize_risk(baseline_prob)

        historical_avg, historical_trend = self._get_historical_context(priogrid_gid)

        neighbor_context = self._get_neighbor_context(priogrid_gid, target_month_id)

        country_rank = self._get_country_rank(priogrid_gid, target_month_id)

        global_category = self._get_global_category(baseline_fatalities)

        climate_diff = None
        if climate_fatalities is not None:
            climate_diff = climate_fatalities - baseline_fatalities

        return {
            'grid_id': priogrid_gid,
            'country': country_name,
            'month_str': month_str,
            'baseline_prob': baseline_prob,
            'baseline_prob_percent': f"{baseline_prob:.1%}",
            'baseline_fatalities': baseline_fatalities,
            'baseline_fatalities_str': f"{baseline_fatalities:.1f}",
            'climate_prob': climate_prob,
            'climate_fatalities': climate_fatalities,
            'climate_diff': climate_diff,
            'climate_diff_str': self._format_climate_diff(climate_diff),
            'risk_category': risk_category,
            'historical_avg': historical_avg,
            'historical_avg_str': f"{historical_avg:.1f}",
            'historical_trend': historical_trend,
            'forecast_vs_historical': self._compare_forecast_to_historical(baseline_fatalities, historical_avg),
            'neighbor_avg': neighbor_context['avg'],
            'neighbor_avg_str': f"{neighbor_context['avg']:.1f}",
            'neighbor_max': neighbor_context['max'],
            'neighbor_max_str': f"{neighbor_context['max']:.1f}",
            'neighbor_comparison': neighbor_context['comparison'],
            'country_rank': country_rank['rank'],
            'country_total': country_rank['total'],
            'country_higher': country_rank['higher'],
            'country_lower': country_rank['lower'],
            'global_category': global_category['name'],
            'global_category_range': global_category['range'],
            'global_category_count': global_category['count'],
        }

    def _categorize_risk(self, probability: float) -> str:
        if probability >= 0.95:
            return "Near-certain conflict"
        elif probability >= 0.75:
            return "Highly probable conflict"
        elif probability >= 0.50:
            return "Probable conflict"
        elif probability >= 0.25:
            return "Possible conflict"
        elif probability >= 0.05:
            return "Unlikely conflict"
        else:
            return "Near-certain no conflict"

    def _get_historical_context(self, priogrid_gid: int) -> tuple:
        grid_hist = self._historical_data[self._historical_data['priogrid_gid'] == priogrid_gid]

        if grid_hist.empty:
            return 0.0, "no historical data"

        grid_hist = grid_hist.sort_values('month_id')
        values = grid_hist['ged_sb'].values
        avg = float(np.mean(values))

        if len(values) < 6:
            return avg, "limited data"

        recent_values = values[-12:]
        recent_avg = np.mean(recent_values)

        if len(values) >= 12:
            trend_slope = np.polyfit(range(len(recent_values)), recent_values, 1)[0]
            if abs(trend_slope) < 1:
                trend = "stable"
            elif trend_slope > 0:
                trend = "increasing"
            else:
                trend = "decreasing"
        else:
            trend = "stable"

        if recent_avg > 100:
            level = "high"
        elif recent_avg > 10:
            level = "moderate"
        elif recent_avg > 0:
            level = "low"
        else:
            level = "minimal"

        return avg, f"{level} and {trend}"

    def _get_neighbor_context(self, priogrid_gid: int, target_month_id: int) -> Dict[str, Any]:
        neighbor_gids = self._neighbor_lookup.get(priogrid_gid, [])

        if not neighbor_gids:
            return {'avg': 0.0, 'max': 0.0, 'comparison': 'no neighbors'}

        neighbor_data = self._baseline_forecast[
            (self._baseline_forecast['priogrid_gid'].isin(neighbor_gids)) &
            (self._baseline_forecast['month_id'] == target_month_id)
        ]
        neighbor_values = neighbor_data['outcome_n'].tolist()

        if not neighbor_values:
            return {'avg': 0.0, 'max': 0.0, 'comparison': 'no neighbor data'}

        avg = float(np.mean(neighbor_values))
        max_val = float(max(neighbor_values))

        focal_data = self._baseline_forecast[
            (self._baseline_forecast['priogrid_gid'] == priogrid_gid) &
            (self._baseline_forecast['month_id'] == target_month_id)
        ]

        if focal_data.empty:
            comparison = "similar to neighbors"
        else:
            focal_val = float(focal_data.iloc[0]['outcome_n'])
            if focal_val > avg * 1.5:
                comparison = "substantially higher than neighbors"
            elif focal_val > avg * 1.2:
                comparison = "higher than neighbors"
            elif focal_val < avg * 0.5:
                comparison = "substantially lower than neighbors"
            elif focal_val < avg * 0.8:
                comparison = "lower than neighbors"
            else:
                comparison = "similar to neighbors"

        return {'avg': avg, 'max': max_val, 'comparison': comparison}

    def _get_country_rank_table(self, target_month_id: int) -> pd.DataFrame:
        """Computed once per month_id (not once per grid): rank within country by predicted fatalities."""
        if target_month_id in self._rank_cache:
            return self._rank_cache[target_month_id]

        month_df = self._baseline_forecast[self._baseline_forecast['month_id'] == target_month_id].copy()
        country_map = self._data_provider._build_grid_country_map()
        month_df['country'] = month_df['priogrid_gid'].map(country_map)

        month_df = month_df.sort_values(['country', 'outcome_n'], ascending=[True, False])
        month_df['rank_in_country'] = month_df.groupby('country').cumcount() + 1
        month_df['total_in_country'] = month_df.groupby('country')['priogrid_gid'].transform('count')

        result = month_df.set_index('priogrid_gid')[['rank_in_country', 'total_in_country']]
        self._rank_cache[target_month_id] = result
        return result

    def _get_country_rank(self, priogrid_gid: int, target_month_id: int) -> Dict[str, Any]:
        rank_table = self._get_country_rank_table(target_month_id)

        if priogrid_gid not in rank_table.index:
            return {'rank': 0, 'total': 0, 'higher': 0, 'lower': 0}

        row = rank_table.loc[priogrid_gid]
        rank = int(row['rank_in_country'])
        total = int(row['total_in_country'])

        return {'rank': rank, 'total': total, 'higher': rank - 1, 'lower': total - rank}

    def _get_global_category(self, fatalities: float) -> Dict[str, Any]:
        if fatalities == 0:
            return {'name': 'lowest', 'range': '0 fatalities', 'count': 0}
        elif fatalities <= 10:
            return {'name': 'second lowest', 'range': '1-10 fatalities', 'count': 0}
        elif fatalities <= 100:
            return {'name': 'second highest', 'range': '11-100 fatalities', 'count': 0}
        else:
            return {'name': 'highest', 'range': '101-1000 fatalities', 'count': 0}

    def _compare_forecast_to_historical(self, forecast: float, historical: float) -> str:
        if historical == 0:
            return "higher than" if forecast > 0 else "consistent with"

        ratio = forecast / historical
        if ratio > 1.2:
            return "higher than"
        elif ratio < 0.8:
            return "lower than"
        else:
            return "consistent with"

    def _format_climate_diff(self, diff: Optional[float]) -> str:
        if diff is None:
            return "no climate data"
        if abs(diff) < 1:
            return "nearly identical"
        elif diff > 0:
            return f"{diff:.1f} higher"
        else:
            return f"{abs(diff):.1f} lower"
