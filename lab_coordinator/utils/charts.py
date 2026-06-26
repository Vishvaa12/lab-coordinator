from __future__ import annotations

import math

import numpy as np
import pandas as pd
import plotly.graph_objects as go


def _point_status(value: float, ref_low: float, ref_high: float) -> str:
    """Classify one plotted point as normal, borderline, or out_of_range."""
    if value < ref_low or value > ref_high:
        return "out_of_range"
    if math.isinf(ref_high):
        near_low_boundary = ref_low * (1 + 0.10)
        if value <= near_low_boundary:
            return "borderline"
        return "normal"

    range_width = ref_high - ref_low
    near_low_boundary = ref_low + (range_width * 0.10)
    near_high_boundary = ref_high - (range_width * 0.10)
    if value <= near_low_boundary or value >= near_high_boundary:
        return "borderline"
    return "normal"


def build_marker_chart(
    marker_name: str,
    history_df: pd.DataFrame,
    trend_entry: dict,
    flag_entry: dict | None,
) -> go.Figure:
    """
    Build a Plotly time-series figure for one marker.
    Returns a go.Figure object.
    """
    marker_df = (
        history_df[history_df["marker_name"] == marker_name]
        .sort_values("test_date")
        .copy()
    )
    values = marker_df["value"].astype(float).values
    dates = pd.to_datetime(marker_df["test_date"])
    unit = str(marker_df["unit"].iloc[-1])
    ref_low = float(marker_df["ref_range_low"].iloc[-1])
    ref_high = float(marker_df["ref_range_high"].iloc[-1])
    range_width = ref_high - ref_low
    y_min = min(values) * 0.85
    y_max = max(values) * 1.15

    fig = go.Figure()

    normal_y1 = y_max if math.isinf(ref_high) else ref_high
    fig.add_hrect(
        y0=ref_low,
        y1=normal_y1,
        fillcolor="rgba(0,200,100,0.12)",
        line_width=0,
    )
    if not math.isinf(ref_high):
        fig.add_hrect(
            y0=ref_high,
            y1=y_max,
            fillcolor="rgba(255,80,80,0.10)",
            line_width=0,
        )
    fig.add_hrect(
        y0=y_min,
        y1=ref_low,
        fillcolor="rgba(255,140,0,0.10)",
        line_width=0,
    )
    if not math.isinf(ref_high):
        fig.add_hrect(
            y0=ref_high - 0.1 * range_width,
            y1=ref_high,
            fillcolor="rgba(255,200,0,0.15)",
            line_width=0,
        )
        fig.add_hrect(
            y0=ref_low,
            y1=ref_low + 0.1 * range_width,
            fillcolor="rgba(255,200,0,0.15)",
            line_width=0,
        )

    fig.add_hline(y=ref_low, line_dash="dash", annotation_text="Normal Low")
    if not math.isinf(ref_high):
        fig.add_hline(y=ref_high, line_dash="dash", annotation_text="Normal High")

    status_styles: dict[str, dict[str, object]] = {
        "normal": {"color": "#2ecc71", "size": 10, "symbol": "circle"},
        "borderline": {"color": "#f39c12", "size": 12, "symbol": "diamond"},
        "out_of_range": {"color": "#e74c3c", "size": 14, "symbol": "circle-open"},
    }
    statuses = [
        _point_status(float(value), ref_low, ref_high)
        for value in values
    ]

    fig.add_trace(
        go.Scatter(
            x=dates,
            y=values,
            mode="lines+markers",
            name=marker_name,
            marker=dict(
                color=[status_styles[status]["color"] for status in statuses],
                size=[status_styles[status]["size"] for status in statuses],
                symbol=[status_styles[status]["symbol"] for status in statuses],
            ),
            line=dict(color="#34495e"),
        )
    )

    if trend_entry["r_squared"] >= 0.5:
        x_days = (dates - dates.iloc[0]).dt.days.values
        slope = float(trend_entry["linear_slope"])
        intercept = float(np.mean(values) - slope * np.mean(x_days))
        y_fit = intercept + slope * x_days
        fig.add_trace(
            go.Scatter(
                x=dates,
                y=y_fit,
                mode="lines",
                name="Trend",
                line=dict(dash="dot", color="#3498db"),
            )
        )
    else:
        fig.add_annotation(
            text="Non-linear trend",
            xref="paper",
            yref="paper",
            x=0.98,
            y=0.95,
            showarrow=False,
        )

    inflection_points = trend_entry["inflection_points"]
    if inflection_points:
        fig.add_trace(
            go.Scatter(
                x=[point["test_date"] for point in inflection_points],
                y=[point["value"] for point in inflection_points],
                mode="markers",
                name="Inflection",
                marker=dict(symbol="star", color="#9b59b6", size=16),
            )
        )

    latest_row = marker_df.iloc[-1]
    latest_text = f"{float(latest_row['value'])} {unit}"
    if flag_entry is not None:
        latest_text = f"{latest_text}<br>{flag_entry['flag_type']}"
    fig.add_annotation(
        x=pd.to_datetime(latest_row["test_date"]),
        y=float(latest_row["value"]),
        text=latest_text,
        showarrow=True,
        arrowhead=2,
        ax=30,
        ay=-30,
    )

    fig.update_layout(
        title=f"{marker_name} Over Time ({unit})",
        xaxis_title="Test Date",
        yaxis_title=f"Value ({unit})",
        xaxis=dict(tickformat="%b %Y"),
        height=380,
        template="plotly_white",
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
        hovermode="x unified",
    )

    return fig
