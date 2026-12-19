import io
from xml.sax.saxutils import escape
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

LEVEL_COLORS = {"Good": colors.HexColor("#16a34a"),
                "Moderate": colors.HexColor("#f59e0b"),
                "Poor": colors.HexColor("#dc2626")}


def build_pdf(doc, reqs) -> bytes:
    buf = io.BytesIO()
    pdf = SimpleDocTemplate(buf, pagesize=A4, leftMargin=36, rightMargin=36,
                            topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()
    small = styles["BodyText"].clone("small")
    small.fontSize = 8
    small.leading = 10

    def p(text):
        return Paragraph(escape("" if text is None else str(text)), small)

    story = [
        Paragraph("ReqGenAI - Requirement Quality Report", styles["Title"]),
        Paragraph(f"Document: {escape(doc.filename)}", styles["Normal"]),
        Paragraph(f"Overall score: {doc.overall_score} / 100", styles["Heading2"]),
    ]

    counts = {lvl: sum(1 for r in reqs if r.level == lvl)
              for lvl in ("Good", "Moderate", "Poor")}
    story.append(Paragraph(
        f"Requirements: {len(reqs)} &nbsp;|&nbsp; Good: {counts['Good']} "
        f"&nbsp;|&nbsp; Moderate: {counts['Moderate']} &nbsp;|&nbsp; Poor: {counts['Poor']}",
        styles["Normal"]))
    story.append(Spacer(1, 12))

    rows = [["ID", "Original", "Improved (AI)", "Score", "Level", "Issues"]]
    for r in reqs:
        issues = "; ".join(
            f"{i.kind.replace('_', ' ')}" + (f" ({i.span})" if i.span else "")
            for i in r.issues) or "None"
        rows.append([p(r.req_id), p(r.text), p(r.improved_text),
                     p(r.score), p(r.level), p(issues)])

    table = Table(rows, colWidths=[50, 118, 133, 34, 48, 146], repeatRows=1)
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e5e7eb")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("FONTSIZE", (0, 0), (-1, 0), 8),
    ]
    for idx, r in enumerate(reqs, start=1):
        if r.level in LEVEL_COLORS:
            style.append(("TEXTCOLOR", (4, idx), (4, idx), LEVEL_COLORS[r.level]))
    table.setStyle(TableStyle(style))
    story.append(table)

    pdf.build(story)
    return buf.getvalue()