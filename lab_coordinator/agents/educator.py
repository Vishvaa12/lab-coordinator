from __future__ import annotations

from datetime import datetime

import pandas as pd

from utils.marker_context import JARGON_MAP, MARKER_CLUSTER


SEVERITY_ORDER: dict[str, int] = {
    "critical": 0,
    "abnormal": 1,
    "borderline": 2,
}


def plain_name(marker_name: str) -> str:
    """Return a patient-friendly marker name when one is available."""
    return JARGON_MAP.get(marker_name, marker_name)


def _replace_jargon(text: str) -> str:
    """Apply JARGON_MAP substitutions to text."""
    updated_text = text
    for clinical_term, replacement in JARGON_MAP.items():
        updated_text = updated_text.replace(clinical_term, replacement)
    return updated_text


def _latest_labs_reviewed_date(trends: list[dict]) -> str:
    """Find the latest lab date represented in the trend data points."""
    dates: list[pd.Timestamp] = []
    for trend in trends:
        for point in trend["data_points"]:
            dates.append(pd.to_datetime(point["test_date"]))
    if not dates:
        return ""
    return max(dates).strftime("%Y-%m-%d")


def _trend_lookup(trend_analysis: dict) -> dict[str, dict]:
    """Build a marker-name lookup for trend entries."""
    return {
        trend["marker_name"]: trend
        for trend in trend_analysis["trends"]
    }


def _doctor_questions(flags: list[dict], trends: list[dict]) -> list[str]:
    """Generate doctor questions from the specified priority queue."""
    questions: list[str] = []
    trend_by_marker = {
        trend["marker_name"]: trend
        for trend in trends
    }

    for flag in flags:
        if flag["severity"] == "critical":
            questions.append(
                f"My {plain_name(flag['marker_name'])} result was {flag['value']} {flag['unit']}, "
                f"which is flagged as critical. What should we do next?"
            )
            if len(questions) == 5:
                return questions[:5]

    for trend in trends:
        if trend["trend_classification"] == "worsening":
            first_date = pd.to_datetime(trend["data_points"][0]["test_date"])
            latest_date = pd.to_datetime(trend["data_points"][-1]["test_date"])
            n_months = round((latest_date - first_date).days / 30.44)
            questions.append(
                f"My {plain_name(trend['marker_name'])} has been increasing for about "
                f"{n_months} months. What might be causing this?"
            )
            if len(questions) == 5:
                return questions[:5]

    for flag in flags:
        trend = trend_by_marker.get(flag["marker_name"])
        if trend is not None and trend["trend_classification"] == "newly_abnormal":
            questions.append(
                f"My {plain_name(flag['marker_name'])} is out of range for the first time. "
                f"Is this something I should be concerned about?"
            )
            if len(questions) == 5:
                return questions[:5]

    for trend in trends:
        if trend["trend_classification"] == "improving":
            questions.append(
                f"My {plain_name(trend['marker_name'])} seems to be improving. "
                f"Is there anything specific I should keep doing?"
            )
            if len(questions) == 5:
                return questions[:5]

    questions.append(
        "When should I schedule my next blood work, and which tests should be repeated?"
    )

    return questions[:5]


def _cluster_synthesis(flags: list[dict]) -> list[str]:
    """Create cluster-level synthesis paragraphs for flagged markers."""
    markers_by_cluster: dict[str, list[str]] = {}
    for flag in flags:
        marker_name = flag["marker_name"]
        cluster = MARKER_CLUSTER.get(marker_name)
        if cluster is not None:
            markers_by_cluster.setdefault(cluster, []).append(plain_name(marker_name))

    paragraphs: list[str] = []
    for cluster, marker_names in markers_by_cluster.items():
        if len(marker_names) >= 2:
            paragraphs.append(
                f"Several results in your {cluster} group need attention: "
                f"{', '.join(marker_names)}. Looking at these together may help your doctor "
                f"understand whether they are connected."
            )

    if not paragraphs:
        paragraphs.append(
            "Your flagged results do not cluster strongly into one body system. "
            "It may still be helpful to review each result with your doctor in the context "
            "of your symptoms, medications, and health history."
        )

    return paragraphs


def run(
    flagged_results: dict,
    trend_analysis: dict,
    patient_name: str = "",
) -> str:
    """
    Synthesize interpreter and historian outputs into a patient-friendly
    Markdown report string.

    Args:
        flagged_results: Output of interpreter.run()
        trend_analysis:  Output of historian.run()
        patient_name:    Optional display name for the report header.

    Returns:
        Markdown string — the full patient_summary.md content.
    """
    flags = sorted(
        flagged_results["flags"],
        key=lambda flag: SEVERITY_ORDER.get(flag["severity"], 99),
    )
    capped_flags = flags[:8]
    healthy_markers = flagged_results["healthy_markers"]
    trends = trend_analysis["trends"]
    trend_by_marker = _trend_lookup(trend_analysis)
    patient_id = flagged_results["patient_id"]
    report_date = datetime.utcnow().date().isoformat()
    labs_reviewed_date = _latest_labs_reviewed_date(trends)

    lines: list[str] = [
        "# Your Lab Results Summary",
        "",
        f"Patient ID: {patient_id}",
    ]
    if patient_name:
        lines.append(f"Patient name: {patient_name}")
    lines.extend(
        [
            f"Report date: {report_date}",
            f"Labs reviewed date: {labs_reviewed_date}",
            "",
            "---",
            "",
            "## What We Found",
            "",
            "### ⚠️ Results That Need Attention",
        ]
    )

    if capped_flags:
        for flag in capped_flags:
            trend = trend_by_marker.get(flag["marker_name"])
            trend_note = (
                f"Trend note: {trend['trend_summary_sentence']}"
                if trend is not None
                else "Trend note: Trend information was not available."
            )
            lines.append(
                f"- **{plain_name(flag['marker_name'])}**: {flag['value']} {flag['unit']}. "
                f"{_replace_jargon(flag['plain_language_explanation'])} {trend_note}"
            )
    else:
        lines.append("No results need attention based on the provided reference ranges.")

    lines.extend(
        [
            "",
            "### ✅ Results That Look Good",
        ]
    )

    if healthy_markers:
        for marker_name in healthy_markers:
            lines.append(f"- Your {plain_name(marker_name)} is within the normal range.")
    else:
        lines.append("No markers were categorized as within the normal range.")

    lines.extend(
        [
            "",
            "---",
            "",
            "## How Your Results Have Changed Over Time",
        ]
    )

    changed_trends = [
        trend
        for trend in trends
        if trend["trend_classification"] != "stable_normal"
    ]
    if changed_trends:
        for trend in changed_trends:
            lines.append(f"- {trend['trend_summary_sentence']}")
    else:
        lines.append("Your tracked results have stayed within the normal range.")

    lines.extend(
        [
            "",
            "---",
            "",
            "## What This Might Mean for You",
        ]
    )
    lines.extend(_cluster_synthesis(flags))

    lines.extend(
        [
            "",
            "---",
            "",
            "## Questions to Ask Your Doctor",
        ]
    )
    for index, question in enumerate(_doctor_questions(flags, trends), start=1):
        lines.append(f"{index}. {question}")

    lines.extend(
        [
            "",
            "---",
            "",
            "## Important Disclaimer",
            "*This report was generated by an AI tool to help you prepare for a",
            "conversation with your healthcare provider. It is not a medical diagnosis.",
            "Always consult your doctor before making any health or treatment decisions.*",
        ]
    )

    return "\n".join(lines)
