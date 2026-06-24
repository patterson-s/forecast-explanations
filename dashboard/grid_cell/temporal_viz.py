import plotly.graph_objects as go
from datetime import date

from data_loader import month_id_to_date


def build_temporal_figure(detail: dict) -> go.Figure:
    """'Violence trend' panel: historical fatalities + forecast point, probability as marker color."""
    historical = detail["historical"]
    x_hist = [date(*month_id_to_date(r["month_id"]), 1) for r in historical]
    y_hist = [r["fatalities"] for r in historical]

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=x_hist, y=y_hist, mode="lines", name="Historical",
        line=dict(color="#888", width=1.5),
    ))

    if len(y_hist) >= 6:
        rolling = []
        window = 6
        for i in range(len(y_hist)):
            lo = max(0, i - window + 1)
            rolling.append(sum(y_hist[lo:i + 1]) / (i - lo + 1))
        fig.add_trace(go.Scatter(
            x=x_hist, y=rolling, mode="lines", name="6-mo avg",
            line=dict(color="#4477AA", width=2, dash="dot"),
        ))

    target_date = date(*month_id_to_date(detail["target_month_id"]), 1)
    fatalities = detail["target_fatalities"]
    probability = detail["target_probability"]

    if fatalities is not None:
        fig.add_trace(go.Scatter(
            x=[target_date], y=[fatalities], mode="markers", name="Forecast",
            marker=dict(
                size=18, color=[probability], colorscale="RdYlGn_r", cmin=0, cmax=1,
                colorbar=dict(title="Prob.", tickformat=".0%", len=0.6),
                line=dict(color="black", width=1.5),
            ),
        ))
        fig.add_vline(x=target_date, line_dash="dash", line_color="#aaa")

    fig.update_layout(
        title="Violence trend",
        xaxis_title=None, yaxis_title="Fatalities",
        margin=dict(l=40, r=10, t=40, b=30), height=320,
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
    )
    return fig
