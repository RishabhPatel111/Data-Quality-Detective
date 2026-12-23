from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether
from xml.sax.saxutils import escape


def create_pdf_report(record, output_path):
    result = record["result"]
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="SmallNote", parent=styles["Normal"], fontSize=8, leading=11, textColor=colors.HexColor("#596579")))
    doc = SimpleDocTemplate(str(output_path), pagesize=A4, rightMargin=17*mm, leftMargin=17*mm,
                            topMargin=16*mm, bottomMargin=16*mm)
    story = [
        Paragraph("Data Quality Report", styles["Title"]),
        Paragraph(f"File: {escape(record['filename'])}", styles["Normal"]),
        Paragraph(f"Analysed: {escape(record['analysed_at'])}", styles["SmallNote"]),
        Spacer(1, 8*mm)
    ]
    overview = result["overview"]
    score = result["score"]
    story.append(Paragraph(f"Overall quality score: <b>{score['overall']}/100</b>", styles["Heading2"]))
    story.append(Paragraph(
        f"{overview['rows']:,} rows · {overview['columns']} columns · "
        f"{overview['missing_cells']} missing cells · {overview['duplicate_rows']} potential matching records",
        styles["Normal"]))
    story.append(Spacer(1, 4*mm))
    score_rows = [["Dimension", "Score"]] + [[name.title(), f"{value:.1f}/100"]
        for name, value in score["dimensions"].items()]
    table = Table(score_rows, colWidths=[90*mm, 45*mm])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#eaf0f8")),
        ("TEXTCOLOR", (0,0), (-1,0), colors.HexColor("#23324a")),
        ("GRID", (0,0), (-1,-1), .4, colors.HexColor("#d8e0ea")),
        ("PADDING", (0,0), (-1,-1), 7), ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold")
    ]))
    story += [table, Spacer(1, 6*mm), Paragraph("Detected issues", styles["Heading2"])]
    issues = result.get("issues", [])
    if issues:
        data = [["Issue", "Column", "Count", "Severity", "Recommendation"]]
        for issue in issues:
            data.append([
                Paragraph(escape(issue["type"]), styles["SmallNote"]),
                Paragraph(escape(issue["column"]), styles["SmallNote"]),
                str(issue["count"]), escape(issue["severity"]),
                Paragraph(escape(issue["recommendation"]), styles["SmallNote"])
            ])
        issue_table = Table(data, colWidths=[32*mm, 28*mm, 13*mm, 20*mm, 65*mm], repeatRows=1)
        issue_table.setStyle(TableStyle([
            ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#eaf0f8")),
            ("GRID", (0,0), (-1,-1), .35, colors.HexColor("#d8e0ea")),
            ("VALIGN", (0,0), (-1,-1), "TOP"), ("PADDING", (0,0), (-1,-1), 5)
        ]))
        story.append(issue_table)
    else:
        story.append(Paragraph("No issues were detected by the checks included in this report.", styles["Normal"]))
    story += [Spacer(1, 6*mm), Paragraph("How to read this score", styles["Heading2"]),
              Paragraph("The score is a rule-based summary of completeness, uniqueness, validity and consistency. "
                        "Potential outliers are flagged for review, not automatically treated as incorrect. "
                        "The score is an aid to investigation and does not replace knowledge of the dataset.", styles["SmallNote"])]
    doc.build(story)
