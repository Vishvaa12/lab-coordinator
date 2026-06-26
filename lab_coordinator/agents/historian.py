from __future__ import annotations

from datetime import datetime
import math

import numpy as np
import pandas as pd

from utils.marker_context import JARGON_MAP


TREND_TEMPLATES: dict[str, str] = {
    "stable_normal": "Your {m} has stayed within the normal range.",
    "newly_abnormal": "Your {m} has moved outside the normal range for the first time.",
    "improving": "Your {m} has been moving back toward the normal range.",
    "worsening": "Your {m} has been moving further from the normal range over time.",
    "chronic": "Your {m} has been outside the normal range for more than 6 months.",
    "stable_abnormal": "Your {m} is outside the normal range but has been relatively stable.",
}


def _plain_name(marker_name: str) -> str:
    """Replace a marker name with its patient-friendly wording when available."""
    return JARGON_MAP.get(marker_name, marker_name)


def _is_abnormal(row: pd.Series) -> bool:
    """Return True when a row is outside its reference range."""
    value = float(row["value"])
    ref_low = float(row["ref_range_low"])
    ref_high = float(row["ref_range_high"])
    return value < ref_low or value > ref_high


def _trend_direction(slope_month: float, range_width: float) -> str:
    """Classify slope direction as up, down, or flat."""
    if abs(slope_month) < 0.01 * range_width:
        return "flat"
    if slope_month > 0:
        return "up"
    return "down"


def _inflection_points(
    dates: pd.Series,
    values: np.ndarray,
    range_width: float,
) -> list[dict]:
    """Detect trend inflection points using first-difference sign changes."""
    inflection_points: list[dict] = []
    diffs = np.diff(values)
    signs = np.sign(diffs)
    mag_threshold = 0.05 * range_width

    for index in range(1, len(signs)):
        if signs[index] != signs[index - 1] and signs[index - 1] != 0:
            mag_before = abs(diffs[index - 1])
            mag_after = abs(diffs[index])
            if mag_before >= mag_threshold and mag_after >= mag_threshold:
                inflection_type = (
                    "peak"
                    if signs[index - 1] > 0
                    else "trough"
                    if signs[index - 1] < 0
                    else "direction_change"
                )
                inflection_points.append(
                    {
                        "test_date": dates.iloc[index].strftime("%Y-%m-%d"),
                        "value": float(values[index]),
                        "inflection_type": inflection_type,
                    }
                )

    return inflection_points


def _classification(
    marker_name: str,
    group: pd.DataFrame,
    flagged_results: dict,
    slope_month: float,
    range_width: float,
) -> str:
    """Classify a marker trend using the specified abnormality and slope rules."""
    out_of_range_types = {"out_of_range_high", "out_of_range_low"}
    flagged_names = {
        flag["marker_name"]
        for flag in flagged_results["flags"]
        if flag["flag_type"] in out_of_range_types
    }
    is_currently_abnormal = marker_name in flagged_names

    latest_date = group["test_date"].max()
    prior_rows = group[group["test_date"] != latest_date]
    was_previously_abnormal = any(
        row["value"] < row["ref_range_low"] or row["value"] > row["ref_range_high"]
        for _, row in prior_rows.iterrows()
    )

    current_flag = next(
        (
            flag
            for flag in flagged_results["flags"]
            if flag["marker_name"] == marker_name
        ),
        None,
    )
    if current_flag is not None and current_flag["flag_type"] == "out_of_range_high":
        slope_toward_normal = slope_month < 0
    elif current_flag is not None and current_flag["flag_type"] == "out_of_range_low":
        slope_toward_normal = slope_month > 0
    else:
        slope_toward_normal = False

    abnormal_rows = group[
        (group["value"] < group["ref_range_low"])
        | (group["value"] > group["ref_range_high"])
    ]
    first_abnormal_date = (
        abnormal_rows["test_date"].min() if not abnormal_rows.empty else None
    )
    days_since_first_abnormal = 0
    if first_abnormal_date is not None:
        days_since_first_abnormal = int((latest_date - first_abnormal_date).days)

    if not is_currently_abnormal and not was_previously_abnormal:
        return "stable_normal"
    if is_currently_abnormal and not was_previously_abnormal:
        return "newly_abnormal"
    if is_currently_abnormal and was_previously_abnormal and slope_toward_normal:
        return "improving"
    if is_currently_abnormal and was_previously_abnormal and not slope_toward_normal:
        if abs(slope_month) < 0.02 * range_width:
            return "stable_abnormal"
        if days_since_first_abnormal > 180:
            return "chronic"
        return "worsening"
    return "stable_normal"


def run(history_df: pd.DataFrame, flagged_results: dict) -> dict:
    """
    Analyze trend trajectory for each marker across all time points.

    Args:
        history_df:      All rows sorted by (marker_name, test_date).
        flagged_results: Output dict from interpreter.run().

    Returns:
        A dict matching the trend_analysis schema below.
    """
    trends: list[dict] = []
    patient_id = str(history_df["patient_id"].iloc[0]) if not history_df.empty else ""
    sorted_df = history_df.sort_values(["marker_name", "test_date"]).copy()

    for marker_name, group in sorted_df.groupby("marker_name", sort=True):
        group = group.sort_values("test_date").reset_index(drop=True)
        dates = pd.to_datetime(group["test_date"])
        values = group["value"].astype(float).values
        ref_range_low = float(group["ref_range_low"].iloc[-1])
        ref_range_high = float(group["ref_range_high"].iloc[-1])
        range_width = ref_range_high - ref_range_low
        insufficient_data = len(group) < 2

        slope_month = 0.0
        linear_slope = 0.0
        r_squared = 0.0
        inflection_points: list[dict] = []

        if not insufficient_data:
            x = (dates - dates.iloc[0]).dt.days.values
            y = values

            coeffs = np.polyfit(x, y, 1)
            slope_day = float(coeffs[0])
            linear_slope = slope_day
            slope_month = slope_day * 30.44

            r_matrix = np.corrcoef(x, y)
            r_squared = float(r_matrix[0, 1] ** 2)
            if math.isnan(r_squared):
                r_squared = 0.0

            if r_squared < 0.5:
                diffs = np.diff(y)
                median_days = float(np.median(np.diff(x)))
                if median_days != 0:
                    slope_month = float(np.median(diffs)) / (median_days / 30.44)

            inflection_points = _inflection_points(dates, values, range_width)

        trend_direction = _trend_direction(slope_month, range_width)
        trend_classification = _classification(
            str(marker_name),
            group,
            flagged_results,
            slope_month,
            range_width,
        )
        trend_summary_sentence = TREND_TEMPLATES[trend_classification].format(
            m=_plain_name(str(marker_name))
        )

        trends.append(
            {
                "marker_name": str(marker_name),
                "unit": str(group["unit"].iloc[-1]),
                "ref_range_low": ref_range_low,
                "ref_range_high": ref_range_high,
                "data_points": [
                    {
                        "test_date": pd.to_datetime(row["test_date"]).strftime("%Y-%m-%d"),
                        "value": float(row["value"]),
                    }
                    for _, row in group.iterrows()
                ],
                "trend_classification": trend_classification,
                "trend_direction": trend_direction,
                "rate_of_change_per_month": float(slope_month),
                "linear_slope": float(linear_slope),
                "r_squared": float(r_squared),
                "inflection_points": inflection_points,
                "trend_summary_sentence": trend_summary_sentence,
                "insufficient_data": insufficient_data,
            }
        )

    return {
        "generated_at": datetime.utcnow().isoformat(),
        "patient_id": patient_id,
        "trends": trends,
    }
