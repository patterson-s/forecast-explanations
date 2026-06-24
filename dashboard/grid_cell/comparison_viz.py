import plotly.graph_objects as go
from datetime import date

from data_loader import month_id_to_date, CANONICAL_MONTH_IDS, MONTH_LABELS


def build_comparison_figure(detail: dict) -> go.Figure:
    """'Climate and food security model' panel: baseline vs climate forecast across horizons."""
    x = [date(*month_id_to_date(m), 1) for m in CANONICAL_MONTH_IDS]
    baseline_y = [detail["all_horizon_forecasts"][m]["baseline"] for m in CANONICAL_MONTH_IDS]
    climate_y = [detail["all_horizon_forecasts"][m]["climate"] for m in CANONICAL_MONTH_IDS]

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=baseline_y, mode="lines+markers", name="Baseline", line=dict(color="#4477AA", width=2)))
    fig.add_trace(go.Scatter(x=x, y=climate_y, mode="lines+markers", name="Climate", line=dict(color="#CC6677", width=2)))

    target_date = date(*month_id_to_date(detail["target_month_id"]), 1)
    fig.add_vline(x=target_date, line_dash="dash", line_color="#aaa")

    fig.update_layout(
        title="Climate and food security model",
        xaxis_title=None, yaxis_title="Predicted fatalities",
        margin=dict(l=40, r=10, t=40, b=30), height=320,
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
    )
    return fig
