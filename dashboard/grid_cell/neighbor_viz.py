import plotly.graph_objects as go

_POSITIONS = {
    "NW": (-1, 1), "N": (0, 1), "NE": (1, 1),
    "W": (-1, 0), "CENTER": (0, 0), "E": (1, 0),
    "SW": (-1, -1), "S": (0, -1), "SE": (1, -1),
}

_BUCKETS = [
    (0, "#E8F5E9", "0"),
    (10, "#90EE90", "1-10"),
    (100, "#FFD700", "11-100"),
    (1000, "#FF8C42", "101-1k"),
    (float("inf"), "#FF6B6B", "1k+"),
]


def _color_for_value(value):
    if value is None:
        return "#EEEEEE"
    if value == 0:
        return _BUCKETS[0][1]
    for threshold, color, _ in _BUCKETS[1:]:
        if value <= threshold:
            return color
    return _BUCKETS[-1][1]


def _position(focal_lon, focal_lat, lon, lat) -> str:
    ns = "N" if lat > focal_lat else ("S" if lat < focal_lat else "")
    ew = "E" if lon > focal_lon else ("W" if lon < focal_lon else "")
    return (ns + ew) or "CENTER"


def build_neighbor_figure(detail: dict) -> go.Figure:
    """'Geographic context' panel: 3x3 grid of focal cell + up to 8 neighbors, color-coded by fatality bucket."""
    focal_lon, focal_lat = detail["centroid_lon"], detail["centroid_lat"]

    cells = {"CENTER": {
        "value": detail["target_fatalities"], "country": detail["country_name"], "gid": detail["gid"],
    }}
    for gid, info in detail["neighbor_values"].items():
        if info["centroid_lon"] is None:
            continue
        pos = _position(focal_lon, focal_lat, info["centroid_lon"], info["centroid_lat"])
        cells[pos] = {"value": info["predicted_fatalities"], "country": info["country_name"], "gid": gid}

    fig = go.Figure()
    shapes = []
    annotations = []

    for pos, (x, y) in _POSITIONS.items():
        cell = cells.get(pos)
        color = _color_for_value(cell["value"]) if cell else "#FAFAFA"
        shapes.append(dict(
            type="rect", x0=x - 0.48, x1=x + 0.48, y0=y - 0.48, y1=y + 0.48,
            line=dict(color="black", width=1.5), fillcolor=color,
        ))
        if cell:
            value_text = f"{cell['value']:.1f}" if cell["value"] is not None else "N/A"
            country = cell["country"] or ""
            country_short = (country[:12] + "...") if len(country) > 12 else country
            annotations.append(dict(x=x, y=y + 0.12, text=f"<b>{value_text}</b>", showarrow=False, font=dict(size=14)))
            annotations.append(dict(x=x, y=y - 0.05, text=f"<i>{cell['gid']}</i>", showarrow=False, font=dict(size=9, color="gray")))
            annotations.append(dict(x=x, y=y - 0.25, text=country_short, showarrow=False, font=dict(size=10)))
        else:
            annotations.append(dict(x=x, y=y, text="N/A", showarrow=False, font=dict(size=12, color="#bbb")))

    for threshold, color, label in _BUCKETS:
        fig.add_trace(go.Scatter(
            x=[None], y=[None], mode="markers",
            marker=dict(size=12, color=color, symbol="square", line=dict(color="black", width=1)),
            name=label, showlegend=True,
        ))

    fig.update_layout(
        title="Geographic context",
        shapes=shapes, annotations=annotations,
        xaxis=dict(range=[-1.7, 1.7], visible=False),
        yaxis=dict(range=[-1.7, 1.7], visible=False, scaleanchor="x"),
        margin=dict(l=10, r=10, t=40, b=10), height=320,
        legend=dict(orientation="v", yanchor="middle", y=0.5, x=1.02),
    )
    return fig
