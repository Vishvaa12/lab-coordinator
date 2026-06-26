from __future__ import annotations

import pandas as pd
import streamlit as st

from agents import educator, historian, interpreter
from pipeline import preprocessor
from utils import charts, pdf_export


st.set_page_config(
    page_title="Lab Result Care-Coordinator",
    page_icon="🩺",
    layout="wide",
    initial_sidebar_state="expanded",
)


SEVERITY_ORDER: dict[str, int] = {
    "critical": 0,
    "abnormal": 1,
    "borderline": 2,
}
SEVERITY_EMOJI: dict[str, str] = {
    "critical": "🔴",
    "abnormal": "🟠",
    "borderline": "🟡",
}
CLASSIFICATION_COLORS: dict[str, str] = {
    "stable_normal": "#2ecc71",
    "improving": "#1abc9c",
    "newly_abnormal": "#e67e22",
    "worsening": "#e74c3c",
    "chronic": "#8b0000",
    "stable_abnormal": "#f39c12",
}
TREND_ARROWS: dict[str, str] = {
    "up": "↑",
    "down": "↓",
    "flat": "→",
}


def _classification_badge(classification: str) -> str:
    """Build an inline HTML badge for a trend classification."""
    color = CLASSIFICATION_COLORS.get(classification, "#7f8c8d")
    return (
        f'<span style="background:{color}; color:white; padding:0.2rem 0.55rem; '
        f'border-radius:0.35rem; font-size:0.85rem;">{classification}</span>'
    )


with st.sidebar:
    st.header("Settings")
    patient_name = st.text_input("Patient name (optional)", value="")
    near_threshold = st.slider("Near-range threshold (%)", 5, 20, 10) / 100
    show_borderline = st.toggle("Show borderline results", value=True)
    show_all_normal = st.toggle("Include all-normal markers in summary", value=False)
    st.divider()
    with st.expander("About & Disclaimer"):
        st.markdown(
            "This tool helps you understand your lab results and prepare "
            "questions for your doctor. It is **not a medical diagnosis**."
        )

st.title("🩺 Lab Result Care-Coordinator")
uploaded_file = st.file_uploader("Upload your lab results CSV", type=["csv"])

if uploaded_file:
    raw_df = pd.read_csv(uploaded_file)
    st.subheader("Data Preview")
    st.dataframe(raw_df.head(10), use_container_width=True)
    n_markers = raw_df["marker_name"].nunique() if "marker_name" in raw_df.columns else "?"
    n_dates = raw_df["test_date"].nunique() if "test_date" in raw_df.columns else "?"
    st.caption(f"{n_markers} markers · {n_dates} test dates · uploaded")

    try:
        latest_df, history_df = preprocessor.preprocess(raw_df)
    except ValueError as e:
        st.error(str(e))
        st.stop()

    if st.button("▶ Run Analysis", type="primary"):
        with st.spinner("Analyzing your results…"):
            st.session_state["flagged"] = interpreter.run(latest_df, near_threshold)
            st.session_state["trends"] = historian.run(
                history_df,
                st.session_state["flagged"],
            )
            st.session_state["summary"] = educator.run(
                st.session_state["flagged"],
                st.session_state["trends"],
                patient_name,
            )
            st.session_state["figures"] = {
                m: charts.build_marker_chart(
                    m,
                    history_df,
                    next(
                        t
                        for t in st.session_state["trends"]["trends"]
                        if t["marker_name"] == m
                    ),
                    next(
                        (
                            f
                            for f in st.session_state["flagged"]["flags"]
                            if f["marker_name"] == m
                        ),
                        None,
                    ),
                )
                for m in history_df["marker_name"].unique()
            }
            st.session_state["history_df"] = history_df
        st.success("Analysis complete!")

if "flagged" in st.session_state and "history_df" in st.session_state:
    history_df = st.session_state["history_df"]
    for m in history_df["marker_name"].unique():
        if len(history_df[history_df["marker_name"] == m]) < 2:
            st.info(f"Trend analysis unavailable for {m}: only 1 data point found.")

if "flagged" in st.session_state:
    if len(st.session_state["flagged"]["flags"]) == 0:
        st.success("Great news — all your lab results are within the normal range!")

    tab1, tab2, tab3 = st.tabs(["🚨 Flagged Results", "📈 Trends", "📋 Summary"])

    with tab1:
        flags = st.session_state["flagged"]["flags"]
        n_critical = sum(1 for flag in flags if flag["severity"] == "critical")
        n_abnormal = sum(1 for flag in flags if flag["severity"] == "abnormal")
        n_borderline = sum(1 for flag in flags if flag["severity"] == "borderline")
        st.subheader(
            f"{n_critical} critical · {n_abnormal} abnormal · {n_borderline} borderline"
        )

        sorted_flags = sorted(
            flags,
            key=lambda flag: SEVERITY_ORDER.get(flag["severity"], 99),
        )
        if not show_borderline:
            sorted_flags = [
                flag
                for flag in sorted_flags
                if flag["severity"] != "borderline"
            ]

        if sorted_flags:
            for flag in sorted_flags:
                is_high = "high" in flag["flag_type"]
                arrow = "↑" if is_high else "↓"
                direction = "above" if is_high else "below"
                emoji = SEVERITY_EMOJI[flag["severity"]]
                title = (
                    f"{emoji} {flag['marker_name']}  {flag['value']} {flag['unit']}  "
                    f"{arrow} {abs(flag['deviation_pct']):.1f}% {direction} normal"
                )
                with st.expander(title):
                    st.write(flag["plain_language_explanation"])
                    st.info(flag["action_hint"])
        else:
            st.info("No flagged results to display.")

        st.divider()
        st.subheader("✅ Markers Within Normal Range")
        healthy_markers = st.session_state["flagged"]["healthy_markers"]
        st.write(", ".join(healthy_markers) if healthy_markers else "None")

    with tab2:
        figures = st.session_state["figures"]
        marker_select = st.selectbox("Select marker", options=list(figures.keys()))
        st.plotly_chart(figures[marker_select], use_container_width=True)

        trend_entry = next(
            trend
            for trend in st.session_state["trends"]["trends"]
            if trend["marker_name"] == marker_select
        )
        st.markdown(
            _classification_badge(trend_entry["trend_classification"]),
            unsafe_allow_html=True,
        )
        st.write(
            f"Rate of change per month: "
            f"{trend_entry['rate_of_change_per_month']:.2f} {trend_entry['unit']}"
        )
        st.write(trend_entry["trend_summary_sentence"])
        st.divider()
        st.subheader("Quick Trend Overview")

        trend_entries = st.session_state["trends"]["trends"]
        for start in range(0, len(trend_entries), 4):
            columns = st.columns(4)
            for column, trend in zip(columns, trend_entries[start:start + 4]):
                arrow = TREND_ARROWS.get(trend["trend_direction"], "→")
                with column:
                    st.markdown(
                        f"**{trend['marker_name']}**  {arrow}<br>"
                        f"{_classification_badge(trend['trend_classification'])}",
                        unsafe_allow_html=True,
                    )

    with tab3:
        st.markdown(st.session_state["summary"])
        st.divider()
        col1, col2 = st.columns(2)
        with col1:
            try:
                pdf_bytes = pdf_export.export_pdf(
                    st.session_state["summary"],
                    st.session_state["figures"],
                )
                st.download_button(
                    "⬇ Download PDF Report",
                    pdf_bytes,
                    file_name="lab_report.pdf",
                    mime="application/pdf",
                )
            except RuntimeError as e:
                st.error(f"PDF export failed: {e}")
        with col2:
            st.download_button(
                "⬇ Download Markdown",
                st.session_state["summary"],
                file_name="lab_report.md",
                mime="text/markdown",
            )
