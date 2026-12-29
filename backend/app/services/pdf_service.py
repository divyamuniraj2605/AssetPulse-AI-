"""Turn a stored report (the small Markdown subset written by report_service) into an A4 PDF."""
from __future__ import annotations

import io
import re
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import BaseDocTemplate, CondPageBreak, Frame, PageTemplate, Paragraph, Spacer, Table, TableStyle

BRAND, INK, MUTED = colors.HexColor("#0f766e"), colors.HexColor("#12212f"), colors.HexColor("#5b6b7a")
LINE, STRIPE = colors.HexColor("#d9e1e8"), colors.HexColor("#f4f7f9")
STATUS = {"Healthy": "#15803d", "Warning": "#b45309", "Critical": "#b91c1c",
          "critical": "#b91c1c", "high": "#b45309"}
WIDTH = A4[0] - 36 * mm


def _style(name: str, size: float, **kw) -> ParagraphStyle:
    return ParagraphStyle(name, fontName=kw.pop("font", "Helvetica"), fontSize=size, leading=size * 1.4,
                          textColor=kw.pop("color", INK), **kw)


BODY = _style("body", 10, spaceAfter=6)
BULLET = _style("bullet", 10, leftIndent=12, bulletIndent=2, spaceAfter=3)
NOTE = _style("note", 8.5, color=MUTED)
FOOT = _style("foot", 7, color=MUTED)
H2 = _style("h2", 13, font="Helvetica-Bold", color=BRAND, spaceBefore=12, spaceAfter=5, keepWithNext=1)
H3 = _style("h3", 10.5, font="Helvetica-Bold", spaceBefore=8, spaceAfter=4, keepWithNext=1)
CELL, CELL_R = _style("cell", 9), _style("cell_r", 9, alignment=TA_RIGHT)
HEAD = _style("head", 9, font="Helvetica-Bold", color=colors.white)
HEAD_R = _style("head_r", 9, font="Helvetica-Bold", color=colors.white, alignment=TA_RIGHT)

_REPLACE = str.maketrans({"\u2011": "-", "\u2212": "-", "\u202f": " ", "\u2009": " ", "\u2265": ">=", "\u2264": "<=", "\u2192": "->"})


def _text(s: str) -> str:
    """Escape for ReportLab and keep to the characters that the built-in PDF fonts contain."""
    return escape(s.translate(_REPLACE).encode("cp1252", "replace").decode("cp1252"))


def _is_number(s: str) -> bool:
    return bool(re.fullmatch(r"-?[\d,]+(\.\d+)?", s.strip()))


def _table(lines: list[str]) -> Table:
    rows = [[c.strip() for c in ln.strip().strip("|").split("|")] for ln in lines]
    head, body = rows[0], [r for r in rows[2:]]
    n = len(head)
    body = [(r + [""] * n)[:n] for r in body]
    right = [i > 0 and bool(body) and all(_is_number(r[i]) for r in body) for i in range(n)]

    def cell(value: str, i: int) -> Paragraph:
        text = _text(value)
        if value in STATUS:
            text = f'<font color="{STATUS[value]}"><b>{text}</b></font>'
        return Paragraph(text, CELL_R if right[i] else CELL)
    data = [[Paragraph(_text(h), HEAD_R if right[i] else HEAD) for i, h in enumerate(head)]]
    data += [[cell(v, i) for i, v in enumerate(r)] for r in body]
    first = 0.6 if n == 2 else 0.4
    widths = [WIDTH * first] + [WIDTH * (1 - first) / (n - 1)] * (n - 1) if n > 1 else [WIDTH]
    t = Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), INK), ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, STRIPE]),
        ("LINEBELOW", (0, 1), (-1, -1), 0.4, LINE), ("BOX", (0, 0), (-1, -1), 0.6, LINE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 3.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5)]))
    return t


def _story(md: str) -> list:
    story, lines, i = [], md.splitlines(), 0
    while i < len(lines):
        ln = lines[i].strip()
        if ln.startswith("|"):
            j = i
            while j < len(lines) and lines[j].strip().startswith("|"):
                j += 1
            story += [_table(lines[i:j]), Spacer(1, 6)]
            i = j
            continue
        if ln.startswith("# "):
            pass                                     # the title is drawn in the page header
        elif ln.startswith("### "):
            story += [CondPageBreak(28 * mm), Paragraph(_text(ln[4:]), H3)]
        elif ln.startswith("## "):
            story += [CondPageBreak(38 * mm), Paragraph(_text(ln[3:]), H2)]
        elif re.match(r"[-*] ", ln):
            story.append(Paragraph(_text(ln[2:]), BULLET, bulletText="\u2022"))
        elif len(ln) > 2 and ln.startswith("_") and ln.endswith("_"):
            story.append(Paragraph(_text(ln[1:-1]), NOTE))
        elif ln:
            story.append(Paragraph(_text(ln), BODY))
        i += 1
    return story


def report_pdf(report: dict) -> bytes:
    title = report["title"].encode("cp1252", "replace").decode("cp1252")
    body, _, disclaimer = report["content_md"].partition("\n---\n")      # shown at the bottom of every page
    note = Paragraph(_text(disclaimer.strip().strip("_")), FOOT)

    def first_page(c, doc):
        c.setTitle(title)
        c.setAuthor("AssetPulse AI")
        c.setFillColor(INK)
        c.rect(0, A4[1] - 30 * mm, A4[0], 30 * mm, stroke=0, fill=1)
        c.setFillColor(BRAND)
        c.rect(0, A4[1] - 31.2 * mm, A4[0], 1.2 * mm, stroke=0, fill=1)
        c.setFillColor(colors.HexColor("#9fd8d2"))
        c.setFont("Helvetica-Bold", 9)
        c.drawString(18 * mm, A4[1] - 12 * mm, "ASSETPULSE AI")
        c.setFillColor(colors.white)
        c.setFont("Helvetica-Bold", 18)
        c.drawString(18 * mm, A4[1] - 21 * mm, title)
        footer(c, doc)

    def footer(c, doc):
        c.setStrokeColor(LINE)
        c.line(18 * mm, 21 * mm, A4[0] - 18 * mm, 21 * mm)
        _, h = note.wrap(WIDTH, 20 * mm)
        note.drawOn(c, 18 * mm, 20 * mm - h)
        c.setFillColor(MUTED)
        c.setFont("Helvetica", 8)
        c.drawString(18 * mm, 8 * mm, f"{title}  |  {report['report_id']}")
        c.drawRightString(A4[0] - 18 * mm, 8 * mm, f"Page {doc.page}")

    def template(name: str, top: float, draw) -> PageTemplate:
        frame = Frame(18 * mm, 24 * mm, WIDTH, A4[1] - top - 24 * mm, leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
        return PageTemplate(id=name, frames=[frame], onPage=draw, autoNextPageTemplate="later")

    buf = io.BytesIO()
    doc = BaseDocTemplate(buf, pagesize=A4, pageTemplates=[template("first", 36 * mm, first_page), template("later", 16 * mm, footer)])
    doc.build(_story(body))
    return buf.getvalue()
