from __future__ import annotations

import pandas as pd


REQUIRED_COLUMNS: list[str] = [
    "patient_id",
    "test_date",
    "marker_name",
    "value",
    "unit",
    "ref_range_low",
    "ref_range_high",
    "ref_range_source",
]


def _print_warning(message: str) -> None:
    """Print a warning message in a form that can be surfaced by Streamlit."""
    print(f"WARNING: {message}")


def preprocess(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Validate, clean, and split raw CSV data.

    Args:
        df: Raw DataFrame from pd.read_csv()

    Returns:
        (latest_df, history_df)
        latest_df  — one row per marker, most recent date only
        history_df — all rows, sorted by (marker_name, test_date)

    Raises:
        ValueError: if required columns are missing
        ValueError: if more than one patient_id is found
    """
    missing = [column for column in REQUIRED_COLUMNS if column not in df.columns]
    if missing:
        raise ValueError(f"Missing columns: {missing}")

    if df["patient_id"].nunique() > 1:
        raise ValueError("File contains multiple patients. Upload one patient at a time.")

    cleaned_df = df.copy()
    cleaned_df["test_date"] = pd.to_datetime(cleaned_df["test_date"], errors="coerce")
    invalid_date_mask = cleaned_df["test_date"].isna()
    for index in cleaned_df[invalid_date_mask].index:
        _print_warning(f"Dropping row {index}: invalid test_date.")
    cleaned_df = cleaned_df[~invalid_date_mask].copy()

    cleaned_df["value"] = pd.to_numeric(cleaned_df["value"], errors="coerce")
    missing_value_mask = cleaned_df["value"].isna()
    for index in cleaned_df[missing_value_mask].index:
        _print_warning(f"Dropping row {index}: missing value.")
    cleaned_df = cleaned_df[~missing_value_mask].copy()

    cleaned_df["ref_range_low"] = (
        pd.to_numeric(cleaned_df["ref_range_low"], errors="coerce")
        .fillna(0.0)
        .astype(float)
    )
    cleaned_df["ref_range_high"] = (
        pd.to_numeric(cleaned_df["ref_range_high"], errors="coerce")
        .fillna(float("inf"))
        .astype(float)
    )
    cleaned_df["value"] = cleaned_df["value"].astype(float)

    cleaned_df = cleaned_df.drop_duplicates(
        subset=["marker_name", "test_date"],
        keep="last",
    )

    history_df = (
        cleaned_df.sort_values(["marker_name", "test_date"])
        .reset_index(drop=True)
    )
    latest_indices = history_df.groupby("marker_name")["test_date"].idxmax()
    latest_df = (
        history_df.loc[latest_indices]
        .sort_values(["marker_name"])
        .reset_index(drop=True)
    )

    return latest_df, history_df
