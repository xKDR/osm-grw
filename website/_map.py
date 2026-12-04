"""Fallback maps for browsers that cannot render WebGL2.

Plotly's ``choroplethmap`` and ``scattermap`` traces are drawn by MapLibre and
need WebGL2. The geo traces below are rendered as SVG by Plotly and work
without WebGL, so they are used when the browser reports no WebGL2 support.
"""

from __future__ import annotations

import plotly.graph_objects as go

HOVER_TEMPLATE = (
    "<b>Cluster %{location}</b><br>"
    "State: %{customdata[0]}<br>"
    "Capacity: %{z:.3f} GW<br>"
    "Area: %{customdata[1]:.2f} km²<br>"
    "Lat: %{customdata[2]:.5f}<br>"
    "Lon: %{customdata[3]:.5f}<extra></extra>"
)


def fallback_figure(clusters, geojson: str, *, height: int, marker_size, zmax: float):
    """Build a WebGL-free map with the same data as the interactive map."""
    fig = go.Figure()
    fig.add_trace(
        go.Choropleth(
            geojson=geojson,
            locations=clusters["cluster_id"],
            z=clusters["capacity_gw"],
            featureidkey="properties.cluster_id",
            colorscale="Viridis",
            zmin=0,
            zmax=zmax,
            marker_opacity=0.78,
            marker_line_width=0,
            colorbar=dict(title="GW"),
            customdata=clusters[["state", "area_sq_km", "latitude", "longitude"]],
            hovertemplate=HOVER_TEMPLATE,
        )
    )
    fig.add_trace(
        go.Scattergeo(
            lat=clusters["latitude"],
            lon=clusters["longitude"],
            mode="markers",
            marker=dict(
                size=marker_size,
                color=clusters["capacity_gw"],
                colorscale="Viridis",
                cmin=0,
                cmax=zmax,
                opacity=0.9,
            ),
            hoverinfo="skip",
            showlegend=False,
        )
    )
    fig.update_layout(
        geo=dict(
            fitbounds="locations",
            visible=False,
            showcountries=True,
            countrycolor="#d9d6d2",
            showland=True,
            landcolor="#f2f1f0",
            showocean=True,
            oceancolor="#e9eef2",
            showlakes=True,
            lakecolor="#e9eef2",
            projection=dict(type="mercator"),
        ),
        height=height,
        margin=dict(l=0, r=0, t=0, b=0),
        paper_bgcolor="#f2f1f0",
        font=dict(family="Montserrat, sans-serif", size=12, color="#000000"),
    )
    return fig


def fallback_block(fig, *, main_id: str, fallback_id: str) -> str:
    """Return the hidden fallback div plus the code that swaps it in."""
    spec = fig.to_json().replace("</", "<\\/")
    return f"""
<div id="{fallback_id}" style="display:none"></div>
<p id="{fallback_id}-note" class="map-fallback-note" style="display:none">
This is the simplified vector map. The exact polygons are in the
<a href="data.qmd">data release</a>.
</p>
<script>
(function () {{
  function hasWebGL2() {{
    try {{
      var canvas = document.createElement("canvas");
      return !!(window.WebGL2RenderingContext && canvas.getContext("webgl2"));
    }} catch (err) {{
      return false;
    }}
  }}
  var forced = /[?&]fallback=1(?:&|$)/.test(window.location.search);
  var main = document.getElementById("{main_id}");
  var target = document.getElementById("{fallback_id}");
  if (!main || !target) return;
  var shown = false;
  function showFallback() {{
    if (shown) return;
    shown = true;
    main.style.display = "none";
    target.style.display = "block";
    var note = document.getElementById("{fallback_id}-note");
    if (note) note.style.display = "block";
    var spec = {spec};
    Plotly.newPlot(target, spec.data, spec.layout, {{responsive: true}});
  }}
  if (forced || !hasWebGL2()) showFallback();
  window.addEventListener("unhandledrejection", function (event) {{
    var reason = event.reason;
    var message = String((reason && reason.message) || reason || "");
    if (/WebGL2|GPUInitialization/i.test(message)) showFallback();
  }});
}})();
</script>
"""
