"""One page per student, for parents. Uses the fonts built into every PDF reader, so Latin letters only."""
from __future__ import annotations

from io import BytesIO
from xml.sax.saxutils import escape

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Flowable, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table

from .insights import latest, per_subject
from .read import MarkList

INK, RED, RULE = colors.HexColor("#1d3f8f"), colors.HexColor("#c22a2a"), colors.HexColor("#c9d5ec")
TEXT = ParagraphStyle("text", fontName="Helvetica", fontSize=11, leading=16, textColor=colors.HexColor("#16203a"))
SMALL = ParagraphStyle("small", parent=TEXT, fontSize=9, leading=13, textColor=colors.HexColor("#4a5672"))
TITLE = ParagraphStyle("title", parent=TEXT, fontName="Helvetica-Bold", fontSize=20, leading=25, textColor=INK)


def printable(text: str) -> bool:
    try:
        str(text).encode("cp1252")
        return True
    except UnicodeEncodeError:
        return False


class Bar(Flowable):
    """The student's mark as a bar, the class average as a line across it."""

    def __init__(self, pct: float, average: float, passing: float):
        super().__init__()
        self.pct, self.average, self.passing, self.width, self.height = pct, average, passing, 58 * mm, 4 * mm

    def draw(self):
        c = self.canv
        c.setFillColor(colors.HexColor("#eef2fa"))
        c.rect(0, 0, self.width, self.height, stroke=0, fill=1)
        c.setFillColor(RED if self.pct < self.passing else INK)
        c.rect(0, 0, self.width * self.pct / 100, self.height, stroke=0, fill=1)
        c.setStrokeColor(colors.black)
        c.setLineWidth(1.2)
        x = self.width * self.average / 100
        c.line(x, -1.2 * mm, x, self.height + 1.2 * mm)


def make(ml: MarkList, students: pd.DataFrame, who: list[int], centre: str, passing: float, note: str = "") -> bytes:
    now, averages = latest(ml), per_subject(ml, passing)["average"]
    story: list = []
    for i in who:
        row, mine = students.loc[i], now[now["student"] == i].set_index("subject")
        story += [Paragraph(escape(centre or "Progress report"), SMALL), Paragraph(escape(row["label"]), TITLE)]
        about = [f"Batch {row['batch']}" if row["batch"] else "", f"No. {row['id']}" if row["id"] else ""]
        story += [Paragraph(escape(", ".join(a for a in about if a)), SMALL), Spacer(1, 7 * mm)]
        body = [["Subject", "Mark", "", "Class average"]]
        for subject in ml.subjects:
            if subject in mine.index:
                m = mine.loc[subject]
                late = "" if m["test"] == ml.marks[ml.marks["subject"] == subject]["test"].max() else f" (test {int(m['test'])})"
                body.append([Paragraph(escape(subject), TEXT), f"{m['mark']:g} / {m['out_of']:g}{late}", Bar(m["pct"], averages[subject], passing), f"{averages[subject]:.0f}%"])
            else:
                body.append([Paragraph(escape(subject), TEXT), "No mark", "", f"{averages[subject]:.0f}%"])
        story.append(Table(body, colWidths=[48 * mm, 36 * mm, 62 * mm, 28 * mm], hAlign="LEFT", repeatRows=1, style=[
            ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 10), ("FONT", (0, 1), (-1, -1), "Helvetica", 11),
            ("LINEBELOW", (0, 0), (-1, -1), 0.6, RULE), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6), ("LEFTPADDING", (0, 0), (0, -1), 0)]))
        story.append(Spacer(1, 6 * mm))
        if row["average"] == row["average"]:
            story.append(Paragraph(f"Average: <b>{row['average']:.0f}%</b>", TEXT))
        if row["change"] == row["change"]:
            size = abs(row["change"])
            said = "about the same" if size < 1 else f"{size:.0f} points {'higher' if row['change'] > 0 else 'lower'}"
            story.append(Paragraph(f"Newest test compared with the first test: {said}.", TEXT))
        if note.strip():
            story += [Spacer(1, 4 * mm), Paragraph(escape(note.strip()).replace("\n", "<br/>"), TEXT)]
        story += [Spacer(1, 6 * mm), Paragraph(f"The bar is the mark of the newest test written. The black line is the class average. A red bar is below {passing:g}%.", SMALL), PageBreak()]
    out = BytesIO()
    SimpleDocTemplate(out, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=18 * mm, bottomMargin=16 * mm, title="Progress report", author=centre).build(story[:-1])
    return out.getvalue()
