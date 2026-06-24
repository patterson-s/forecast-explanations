import numpy as np
import plotly.graph_objects as go
from dash import dcc, html

from data_loader import get_loader, CANONICAL_MONTH_IDS, MONTH_LABELS
from temporal_viz import build_temporal_figure
from comparison_viz import build_comparison_figure
from neighbor_viz import build_neighbor_figure

_RISK_COLORS = {
    "Near-certain no conflict": "#2A6F2A",
    "Unlikely conflict": "#90C290",
    "Possible conflict": "#F5D547",
    "Probable conflict": "#F0883E",
    "Highly probable conflict": "#D9534F",
    "Near-certain conflict": "#8B0000",
}


# Served by Dash's built-in /assets/ static route. Passing this as a URL (rather
# than the loaded dict) means the browser fetches+caches the 2.6MB file ONCE,
# instead of it being re-embedded in every callback response -- inlining it was
# the cause of the severe lag on every click.
_GEOJSON_URL = "/assets/grid_cells.geojson"


def build_map_figure(df, color_mode: str) -> go.Figure:
    if color_mode == "risk_category":
        df = df.copy()
        df["color_value"] = df["risk_category"].map(lambda c: list(_RISK_COLORS.keys()).index(c) if c in _RISK_COLORS else 0)
        trace = go.Choroplethmapbox(
            geojson=_GEOJSON_URL, locations=df["gid"], z=df["color_value"],
            featureidkey="properties.gid",
            colorscale=[[i / (len(_RISK_COLORS) - 1), c] for i, c in enumerate(_RISK_COLORS.values())],
            zmin=0, zmax=len(_RISK_COLORS) - 1,
            marker_line_width=0, marker_opacity=0.85,
            customdata=df[["country_name", "risk_category", "predicted_fatalities", "probability"]],
            hovertemplate="Grid %{location}<br>%{customdata[0]}<br>%{customdata[1]}<br>"
                          "Fatalities: %{customdata[2]:.1f}<br>Probability: %{customdata[3]:.1%}<extra></extra>",
            showscale=False,
        )
    else:
        values = df["predicted_fatalities"]
        if color_mode == "log":
            values = np.log1p(values)
        trace = go.Choroplethmapbox(
            geojson=_GEOJSON_URL, locations=df["gid"], z=values,
            featureidkey="properties.gid",
            colorscale="YlOrRd", marker_line_width=0, marker_opacity=0.85,
            customdata=df[["country_name", "risk_category", "predicted_fatalities", "probability"]],
            hovertemplate="Grid %{location}<br>%{customdata[0]}<br>%{customdata[1]}<br>"
                          "Fatalities: %{customdata[2]:.1f}<br>Probability: %{customdata[3]:.1%}<extra></extra>",
            colorbar=dict(title="Fatalities" if color_mode == "linear" else "log(1+Fatalities)"),
        )

    fig = go.Figure(trace)
    fig.update_layout(
        mapbox_style="carto-positron",
        mapbox_zoom=3, mapbox_center={"lat": 10, "lon": 20},
        margin=dict(l=0, r=0, t=0, b=0), height=650,
    )
    return fig


def create_landing_page():
    loader = get_loader()
    month_id = CANONICAL_MONTH_IDS[0]
    variant = "baseline"
    df = loader.get_grid_summary(month_id, variant)
    fig = build_map_figure(df, "linear")

    return html.Div([
        html.H2("Grid-Cell Conflict Forecast Explanations"),
        html.Div([
            html.Div([
                html.Label("Forecast horizon"),
                dcc.Dropdown(
                    id="month-dropdown",
                    options=[{"label": MONTH_LABELS[m], "value": m} for m in CANONICAL_MONTH_IDS],
                    value=month_id, clearable=False,
                ),
            ], style={"width": "30%", "display": "inline-block", "marginRight": "20px"}),
            html.Div([
                html.Label("Model variant"),
                dcc.RadioItems(
                    id="variant-radio",
                    options=[{"label": "Baseline", "value": "baseline"}, {"label": "Climate", "value": "climate"}],
                    value=variant, inline=True,
                ),
            ], style={"width": "25%", "display": "inline-block", "marginRight": "20px"}),
            html.Div([
                html.Label("Color by"),
                dcc.RadioItems(
                    id="color-mode-radio",
                    options=[
                        {"label": "Fatalities (linear)", "value": "linear"},
                        {"label": "Fatalities (log)", "value": "log"},
                        {"label": "Risk category", "value": "risk_category"},
                    ],
                    value="linear", inline=True,
                ),
            ], style={"width": "40%", "display": "inline-block"}),
        ], style={"marginBottom": "15px"}),
        dcc.Graph(id="grid-map", figure=fig),
        html.P("Click a grid cell to view its forecast explanation.", style={"color": "#666"}),
    ])


def create_detail_page(gid: int, month_id: int):
    loader = get_loader()
    detail = loader.get_grid_detail(gid, month_id)

    if detail is None:
        return html.Div([
            dcc.Link("← Back to map", href="/"),
            html.H3(f"Grid {gid} not found."),
        ])

    temporal_fig = build_temporal_figure(detail)
    comparison_fig = build_comparison_figure(detail)
    neighbor_fig = build_neighbor_figure(detail)

    bluf_text = detail["bluf_text"] or "No explanation available for this grid/month."

    return html.Div([
        dcc.Link("← Back to map", href="/"),
        html.H2(f"Grid {gid} ({detail['country_name']}), {MONTH_LABELS.get(month_id, month_id)}"),
        html.Div([
            dcc.Dropdown(
                id="detail-month-dropdown",
                options=[{"label": MONTH_LABELS[m], "value": m} for m in CANONICAL_MONTH_IDS],
                value=month_id, clearable=False,
                style={"width": "320px"},
            ),
        ], style={"marginBottom": "15px"}),
        html.Div(id="detail-gid-store", style={"display": "none"}, children=str(gid)),
        html.Div([
            html.Div([
                html.H4("Summary"),
                html.P(bluf_text),
            ], style={"width": "48%", "display": "inline-block", "verticalAlign": "top", "padding": "10px"}),
            html.Div([
                dcc.Graph(figure=temporal_fig),
            ], style={"width": "48%", "display": "inline-block", "verticalAlign": "top"}),
        ]),
        html.Div([
            html.Div([
                dcc.Graph(figure=neighbor_fig),
            ], style={"width": "48%", "display": "inline-block", "verticalAlign": "top"}),
            html.Div([
                dcc.Graph(figure=comparison_fig),
            ], style={"width": "48%", "display": "inline-block", "verticalAlign": "top"}),
        ]),
    ])
