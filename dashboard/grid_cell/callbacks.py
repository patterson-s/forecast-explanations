import re
from dash import Input, Output, State, html
from dash.exceptions import PreventUpdate

from app import app
from data_loader import get_loader, CANONICAL_MONTH_IDS
from layout import create_landing_page, create_detail_page, build_map_figure

_DETAIL_RE = re.compile(r"^/grid/(\d+)/(\d+)$")


@app.callback(Output("page-content", "children"), Input("url", "pathname"))
def route(pathname):
    if pathname:
        m = _DETAIL_RE.match(pathname)
        if m:
            gid, month_id = int(m.group(1)), int(m.group(2))
            return create_detail_page(gid, month_id)
    return create_landing_page()


@app.callback(
    Output("grid-map", "figure"),
    Input("month-dropdown", "value"),
    Input("variant-radio", "value"),
    Input("color-mode-radio", "value"),
)
def update_map(month_id, variant, color_mode):
    loader = get_loader()
    df = loader.get_grid_summary(month_id, variant)
    geojson = loader.get_geojson()
    return build_map_figure(df, geojson, color_mode)


@app.callback(
    Output("url", "pathname"),
    Input("grid-map", "clickData"),
    State("month-dropdown", "value"),
    prevent_initial_call=True,
)
def navigate_to_detail(click_data, month_id):
    if not click_data:
        raise PreventUpdate
    gid = click_data["points"][0]["location"]
    return f"/grid/{gid}/{month_id}"


@app.callback(
    Output("url", "pathname", allow_duplicate=True),
    Input("detail-month-dropdown", "value"),
    State("detail-gid-store", "children"),
    prevent_initial_call=True,
)
def switch_detail_month(month_id, gid_str):
    if month_id is None or gid_str is None:
        raise PreventUpdate
    return f"/grid/{gid_str}/{month_id}"
