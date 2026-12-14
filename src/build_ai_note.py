"""Render the Markdown AI disclosure as a one-page companion to the brief."""

import re
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph


def main():
    folder = Path(__file__).resolve().parents[1] / "deliverables"
    title, *blocks = (folder / "ai_usage_note.md").read_text(encoding="utf-8").strip().split("\n\n")
    width, height = A4
    ink, teal = HexColor("#122B42"), HexColor("#096C64")
    page = Canvas(str(folder / "ai_usage_note.pdf"), pagesize=A4)
    name = title.removeprefix("# ")
    page.setTitle(name)
    page.setFillColor(teal)
    page.setFont("Helvetica-Bold", 9)
    page.drawString(39, height-39, "INDIA EQUITIES    /    RESEARCH METHODS")
    page.drawRightString(width-39, height-39, "CRUDE, RUPEE AND NIFTY")
    page.setStrokeColor(teal)
    page.line(39, height-50, width-39, height-50)
    page.setFont("Helvetica-Bold", 25)
    page.setFillColor(ink)
    page.drawString(39, height-85, name)
    y = height-100
    for block in blocks:
        heading = block.startswith("## ")
        body = escape(block.removeprefix("## "))
        # Relative files are linked in the Markdown companion. Public URLs also work in the PDF.
        body = re.sub(r"\[([^]]+)\]\((https://[^)]+)\)", r'<a href="\2" color="#096C64"><u>\1</u></a>', body)
        body = re.sub(r"\[([^]]+)\]\([^)]+\)", r"\1", body)
        body = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", body)
        body = re.sub(r"`([^`]+)`", r'<font name="Courier" size="10">\1</font>', body)
        style = ParagraphStyle("note", fontName="Helvetica-Bold" if heading else "Helvetica",
                               fontSize=13 if heading else 11, leading=17 if heading else 15,
                               textColor=teal if heading else ink)
        item = Paragraph(body, style)
        y -= item.wrap(width-78, y)[1] + (6 if heading else 0)
        if y < 59:
            raise ValueError("AI disclosure exceeds one page")
        item.drawOn(page, 39, y)
        y -= 8
    page.setFillColor(teal)
    page.setFont("Helvetica", 9)
    page.line(39, 47, width-39, 47)
    page.drawString(39, 30, "File references and verification code are linked in deliverables/ai_usage_note.md.")
    page.save()


if __name__ == "__main__":
    main()
