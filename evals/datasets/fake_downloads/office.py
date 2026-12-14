"""Write a Doc as a Word file, an Excel spreadsheet or a PowerPoint deck."""

from itertools import groupby
from pathlib import Path

from docx import Document
from openpyxl import Workbook
from openpyxl.styles import Font
from pptx import Presentation

from evals.datasets.fake_downloads.content import WATERMARK, Doc


def render_docx(doc: Doc, path: Path) -> None:
    """A Word document: tables become tables, other rows become paragraphs."""
    document = Document()
    document.core_properties.title = doc.title
    document.add_heading(doc.title, level=1)
    if doc.subtitle:
        document.add_paragraph().add_run(doc.subtitle).italic = True

    table_rows = [row for row in doc.rows if doc.header and len(row) == len(doc.header)]
    for row in doc.rows:
        if row in table_rows:
            continue
        paragraph = document.add_paragraph()
        if len(row) == 2 and row[0]:
            paragraph.add_run(f"{row[0]}: ").bold = True
        paragraph.add_run("    ".join(cell for cell in row[1:] if cell) or row[0])

    if doc.header:
        table = document.add_table(rows=1, cols=len(doc.header))
        table.style = "Light Grid Accent 1"
        for cell, text in zip(table.rows[0].cells, doc.header, strict=True):
            cell.text = text
        for row in table_rows:
            if row == doc.header:
                continue
            for cell, text in zip(table.add_row().cells, row, strict=True):
                cell.text = text

    document.add_paragraph(doc.footer)
    document.add_paragraph(WATERMARK)
    document.save(str(path))


def render_xlsx(doc: Doc, path: Path) -> None:
    """A spreadsheet with a bold header row and real numbers, so formulas would work."""
    workbook = Workbook()
    sheet = workbook.active
    assert sheet is not None  # a new workbook always has one sheet
    sheet.title = doc.title[:31]  # Excel's limit for sheet names
    sheet.append([doc.title, doc.subtitle])
    sheet.append([])
    if doc.header:
        sheet.append(list(doc.header))
        for cell in sheet[sheet.max_row]:
            cell.font = Font(bold=True)
    for row in doc.rows:
        if row != doc.header:
            sheet.append([_number_or_text(cell) for cell in row])
    sheet.append([])
    sheet.append([WATERMARK])
    sheet.column_dimensions["A"].width = 24
    workbook.save(path)


def render_pptx(doc: Doc, path: Path) -> None:
    """A slide deck: a title slide, then one slide per heading with its points as bullets."""
    deck = Presentation()
    title_slide = deck.slides.add_slide(deck.slide_layouts[0])
    title_slide.shapes.title.text = doc.title
    title_slide.placeholders[1].text = f"{doc.subtitle}\n{WATERMARK}"

    # Rows that share a label land on the same slide, e.g. three ("Goals", ...) rows.
    for heading, rows in groupby(doc.rows, key=lambda row: row[0]):
        slide = deck.slides.add_slide(deck.slide_layouts[1])
        slide.shapes.title.text = heading
        body = slide.placeholders[1].text_frame
        body.text = "\n".join("    ".join(row[1:]) for row in rows)
    deck.save(str(path))


def _number_or_text(text: str) -> float | str:
    """ "1,234.50" becomes 1234.5; anything that isn't a number stays text."""
    try:
        return float(text.replace(",", "").replace("$", ""))
    except ValueError:
        return text
