from __future__ import annotations

from datetime import datetime
import math

import pandas as pd

from utils.marker_context import MARKER_CONTEXT


ACTION_HINTS: dict[str, str] = {
    "critical": "Contact your doctor soon to discuss this result.",
    "abnormal": "Mention this result at your next doctor's appointment.",
    "borderline": "Keep an eye on this. Bring it up at your next check-up.",
}


def _date_string(value: object) -> str:
    """Format a test date value as YYYY-MM-DD."""
    return pd.to_datetime(value).strftime("%Y-%m-%d")


def _deviation_pct(value: float, boundary: float) -> float:
    """Calculate percentage deviation from the reference boundary."""
    if boundary == 0:
        if value == boundary:
            return 0.0
        return float("inf") if value > boundary else float("-inf")
    return ((value - boundary) / boundary) * 100


def _explanation(
    marker_name: str,
    value: float,
    unit: str,
    ref_range_low: float,
    ref_range_high: float,
    flag_type: str,
    boundary_value: float,
) -> str:
    """Build a plain-language explanation for one flagged lab value."""
    context = MARKER_CONTEXT.get(marker_name)
    if context is None:
        return (
            f"Your {marker_name} of {value} {unit} is outside the expected range "
            f"({ref_range_low}–{ref_range_high} {unit}). Please discuss this with your doctor."
        )

    direction = "above" if "high" in flag_type else "below"
    boundary_word = "upper limit" if "high" in flag_type else "lower limit"
    implication = (
        context["high_implication"]
        if "high" in flag_type
        else context["low_implication"]
    )
    return (
        f"Your {marker_name} of {value} {unit} is {direction} "
        f"the normal {boundary_word} of {boundary_value} {unit}. "
        f"{context['what_it_measures']} {implication}"
    )


def run(latest_df: pd.DataFrame, near_threshold: float = 0.10) -> dict:
    """
    Examine each lab value against its reference range.

    Args:
        latest_df:       One row per marker, most recent values only.
        near_threshold:  Fraction of range_width defining the borderline zone.
                         Default 0.10 (10%).

    Returns:
        A dict matching the flagged_results schema below.
    """
    flags: list[dict] = []
    healthy_markers: list[str] = []
    patient_id = str(latest_df["patient_id"].iloc[0]) if not latest_df.empty else ""

    for _, row in latest_df.iterrows():
        marker_name = str(row["marker_name"])
        value = float(row["value"])
        unit = str(row["unit"])
        ref_range_low = float(row["ref_range_low"])
        ref_range_high = float(row["ref_range_high"])

        flag_type: str | None = None
        severity: str | None = None
        deviation_pct = 0.0
        boundary_value = ref_range_low

        if math.isinf(ref_range_high):
            near_low_boundary = ref_range_low * (1 + near_threshold)
            if value < ref_range_low:
                flag_type = "out_of_range_low"
                boundary_value = ref_range_low
                deviation_pct = _deviation_pct(value, ref_range_low)
                severity = "critical" if deviation_pct < -50 else "abnormal"
            elif value <= near_low_boundary:
                flag_type = "near_low"
                boundary_value = ref_range_low
                severity = "borderline"
                deviation_pct = _deviation_pct(value, ref_range_low)
            else:
                healthy_markers.append(marker_name)
        else:
            range_width = ref_range_high - ref_range_low
            near_low_boundary = ref_range_low + (range_width * near_threshold)
            near_high_boundary = ref_range_high - (range_width * near_threshold)

            if value < ref_range_low:
                flag_type = "out_of_range_low"
                boundary_value = ref_range_low
                deviation_pct = _deviation_pct(value, ref_range_low)
                severity = "critical" if deviation_pct < -50 else "abnormal"
            elif value > ref_range_high:
                flag_type = "out_of_range_high"
                boundary_value = ref_range_high
                deviation_pct = _deviation_pct(value, ref_range_high)
                severity = "critical" if deviation_pct > 50 else "abnormal"
            elif value <= near_low_boundary:
                flag_type = "near_low"
                boundary_value = ref_range_low
                deviation_pct = _deviation_pct(value, ref_range_low)
                severity = "borderline"
            elif value >= near_high_boundary:
                flag_type = "near_high"
                boundary_value = ref_range_high
                deviation_pct = _deviation_pct(value, ref_range_high)
                severity = "borderline"
            else:
                healthy_markers.append(marker_name)

        if flag_type is not None and severity is not None:
            flags.append(
                {
                    "marker_name": marker_name,
                    "test_date": _date_string(row["test_date"]),
                    "value": value,
                    "unit": unit,
                    "ref_range_low": ref_range_low,
                    "ref_range_high": ref_range_high,
                    "flag_type": flag_type,
                    "severity": severity,
                    "deviation_pct": float(deviation_pct),
                    "plain_language_explanation": _explanation(
                        marker_name,
                        value,
                        unit,
                        ref_range_low,
                        ref_range_high,
                        flag_type,
                        boundary_value,
                    ),
                    "action_hint": ACTION_HINTS[severity],
                }
            )

    return {
        "generated_at": datetime.utcnow().isoformat(),
        "patient_id": patient_id,
        "flags": flags,
        "healthy_markers": healthy_markers,
    }
