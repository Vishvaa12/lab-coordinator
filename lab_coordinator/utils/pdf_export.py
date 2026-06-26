from __future__ import annotations

import base64
import logging

import markdown
import plotly.graph_objects as go
from weasyprint import HTML


LOGGER = logging.getLogger(__name__)


def _chart_images_html(figures: dict[str, go.Figure]) -> str:
    """Render Plotly figures to base64 image tags for PDF export."""
    image_tags: list[str] = []
    for figure in figures.values():
        try:
            png_bytes = figure.to_image(format="png", width=700, height=380)
        except ImportError:
            LOGGER.warning("kaleido is not installed; skipping chart images.")
            return ""
        except ValueError as exc:
            if "kaleido" in str(exc).lower():
                LOGGER.warning("kaleido is not installed; skipping chart images.")
                return ""
            raise

        encoded = base64.b64encode(png_bytes).decode("ascii")
        image_tags.append(
            f'<img src="data:image/png;base64,{encoded}" alt="Lab trend chart" />'
        )
    return "\n".join(image_tags)


def _insert_charts(summary_html: str, charts_html: str) -> str:
    """Insert chart HTML after the results-changed section heading."""
    if not charts_html:
        return summary_html

    heading = "<h2>How Your Results Have Changed Over Time</h2>"
    if heading in summary_html:
        return summary_html.replace(heading, f"{heading}\n{charts_html}", 1)
    return f"{summary_html}\n{charts_html}"


def export_pdf(
    patient_summary_md: str,
    figures: dict[str, go.Figure],
) -> bytes:
    """
    Convert the Markdown summary + Plotly charts to a PDF byte string.

    Steps:
    1. Convert patient_summary_md to HTML using the `markdown` library
       with extensions=["tables", "fenced_code"].
    2. For each figure in figures.values():
       a. Export to PNG bytes: fig.to_image(format="png", width=700, height=380)
       b. Encode as base64 data URI
       c. Insert as <img> tag after the "How Your Results Have Changed" section
          (append all charts together at the end if section not found).
    3. Wrap in a minimal HTML shell with inline CSS for readable typography:
       - Font: system-ui, sans-serif; font-size 14px; line-height 1.6
       - Max-width 800px, margin auto, padding 40px
       - h1 color #1a1a2e; h2 color #16213e; h3 color #0f3460
       - Table borders collapsed, th background #f0f4f8
    4. Convert HTML to PDF using WeasyPrint:
       pdf_bytes = HTML(string=full_html).write_pdf()
    5. Return pdf_bytes.

    Error handling:
      - If kaleido is not installed, skip chart images; log a warning.
      - If WeasyPrint fails, raise RuntimeError("PDF export failed: {e}")
        so the caller (app.py) can catch it and offer .md download fallback.
    """
    summary_html = markdown.markdown(
        patient_summary_md,
        extensions=["tables", "fenced_code"],
    )
    charts_html = _chart_images_html(figures)
    body_html = _insert_charts(summary_html, charts_html)
    full_html = f"""
<!doctype html>
<html>
<head>
  <meta charset="utf-8">
  <style>
    body {{
      font-family: system-ui, sans-serif;
      font-size: 14px;
      line-height: 1.6;
      max-width: 800px;
      margin: auto;
      padding: 40px;
    }}
    h1 {{ color: #1a1a2e; }}
    h2 {{ color: #16213e; }}
    h3 {{ color: #0f3460; }}
    table {{
      border-collapse: collapse;
      width: 100%;
    }}
    th, td {{
      border: 1px solid #cbd5e1;
      padding: 8px;
      text-align: left;
    }}
    th {{ background: #f0f4f8; }}
    img {{
      display: block;
      max-width: 100%;
      margin: 24px auto;
    }}
  </style>
</head>
<body>
{body_html}
</body>
</html>
"""

    try:
        pdf_bytes = HTML(string=full_html).write_pdf()
    except Exception as exc:
        raise RuntimeError(f"PDF export failed: {exc}") from exc

    return pdf_bytes
