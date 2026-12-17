from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

from config import GENERATED_REPORTS_DIR
from modules.safety_validator import MEDICAL_DISCLAIMER


def generate_report_pdf(filename, extracted_text, analysis_content, medical_values, food_recommendations=None):
    safe_name = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in Path(filename).stem)
    output_path = GENERATED_REPORTS_DIR / f"{safe_name}_summary.pdf"
    document = SimpleDocTemplate(str(output_path), pagesize=A4)
    styles = getSampleStyleSheet()
    story = [
        Paragraph("MediExplain AI - Medical Report Summary", styles["Title"]),
        Spacer(1, 12),
        Paragraph(f"<b>Source:</b> {filename}", styles["Normal"]),
        Spacer(1, 12),
        Paragraph("AI-generated Analysis", styles["Heading2"]),
    ]
    for line in analysis_content.splitlines():
        if line.strip():
            story.append(Paragraph(line.replace("&", "&amp;"), styles["BodyText"]))
        else:
            story.append(Spacer(1, 6))

    if medical_values:
        story.append(Spacer(1, 12))
        story.append(Paragraph("Structured Medical Values", styles["Heading2"]))
        data = [["Test", "Result", "Unit", "Reference Range", "Status"]]
        for value in medical_values:
            data.append([
                str(value.get("test_name") or ""),
                str(value.get("result") or ""),
                str(value.get("unit") or ""),
                str(value.get("reference_range") or ""),
                str(value.get("status") or ""),
            ])
        table = Table(data, repeatRows=1, colWidths=[95, 55, 55, 85, 155])
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#DDEFF7")),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
        ]))
        story.append(table)

    recommendations = food_recommendations or {"cards": []}
    story.append(Spacer(1, 12))
    story.append(Paragraph("Personalized Food &amp; Nutrition Recommendations", styles["Heading2"]))
    if recommendations.get("cards"):
        if recommendations.get("combined_analysis"):
            story.append(Paragraph("Combined Parameter Analysis", styles["Heading3"]))
            for pattern in recommendations["combined_analysis"]:
                story.append(Paragraph(
                    f"<b>{_pdf_text(pattern['title'])}:</b> {_pdf_text(pattern['explanation'])}",
                    styles["BodyText"],
                ))
        for card in recommendations["cards"]:
            story.append(Spacer(1, 8))
            story.append(Paragraph(
                f"{_pdf_text(card['parameter'])} – {card['status']}", styles["Heading3"]
            ))
            result = f"{_pdf_text(card['result'])} {_pdf_text(card['unit'])}".strip()
            story.append(Paragraph(
                f"Result: {result} | Laboratory reference range: {_pdf_text(card['reference_range'])}",
                styles["BodyText"],
            ))
            story.append(Paragraph(f"What this means: {_pdf_text(card['explanation'])}", styles["BodyText"]))
            story.append(Paragraph(
                f"Possible nutritional factors: {_pdf_text(card.get('possible_nutritional_factors') or card.get('nutritional_relevance') or card['why'])}",
                styles["BodyText"],
            ))
            for title, key in (("Foods", "foods"), ("Fruits", "fruits"), ("Vegetables", "vegetables")):
                story.append(Paragraph(title, styles["Heading4"]))
                items = card.get(key) or []
                if items:
                    for item in items:
                        story.append(Paragraph(
                            f"• {_pdf_text(item['name'])} — provides {_pdf_text(item['nutrients'])}. {_pdf_text(item['why'])}",
                            styles["BodyText"],
                        ))
                else:
                    story.append(Paragraph("No specific suggestions established for this result.", styles["BodyText"]))
            if card.get("nutrients"):
                story.append(Paragraph("Important nutrients", styles["Heading4"]))
                story.append(Paragraph(_pdf_text(", ".join(card["nutrients"])), styles["BodyText"]))
            story.append(Paragraph("Nutritional Benefits", styles["Heading4"]))
            benefits = card.get("nutrient_benefits") or []
            if benefits:
                for benefit in benefits:
                    story.append(Paragraph(f"• {_pdf_text(benefit)}", styles["BodyText"]))
            else:
                story.append(Paragraph("No nutrient-specific benefit is established by this result.", styles["BodyText"]))
            for note in card.get("combined_analysis") or []:
                story.append(Paragraph(f"Combined result context: {_pdf_text(note)}", styles["BodyText"]))
            story.append(Paragraph(f"Medical guidance: {_pdf_text(card['guidance'])}", styles["BodyText"]))
            if card.get("dietary_note"):
                story.append(Paragraph(_pdf_text(card["dietary_note"]), styles["BodyText"]))
            if card.get("overlap_note"):
                story.append(Paragraph(_pdf_text(card["overlap_note"]), styles["BodyText"]))
    else:
        story.append(Paragraph(
            "No abnormal parameters requiring dietary recommendations were identified in this report.",
            styles["BodyText"],
        ))

    story.append(Spacer(1, 16))
    story.append(Paragraph("Disclaimer", styles["Heading2"]))
    story.append(Paragraph(_pdf_text(recommendations.get("disclaimer") or MEDICAL_DISCLAIMER), styles["Normal"]))
    document.build(story)
    return output_path


def _pdf_text(value):
    """Escape user- and extraction-supplied text before ReportLab Paragraph parsing."""
    return (str(value or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))
