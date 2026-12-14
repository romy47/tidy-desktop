"""Write a Doc to disk in any of the formats. Office formats live in office.py."""

import csv
import random
from datetime import datetime, timedelta
from email.message import EmailMessage
from email.utils import format_datetime
from pathlib import Path

import pypdfium2
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from reportlab.graphics import renderPDF
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.lib.pagesizes import LETTER
from reportlab.pdfgen.canvas import Canvas

from evals.datasets.fake_downloads.content import WATERMARK, Doc
from evals.datasets.fake_downloads.office import render_docx, render_pptx, render_xlsx

# Where each column of a row starts: on a PDF page, and on an image from the text's left edge.
PDF_COLUMNS = [72, 220, 460]
SCAN_DPI = 200
IMAGE_COLUMNS = [0, 200, 520]


def render(doc: Doc, path: Path, fmt: str, when: datetime, rng: random.Random) -> None:
    """Write doc to path in the given format."""
    if fmt == "pdf":
        render_pdf(doc, path)
    elif fmt == "png":
        render_screen(doc, path)
    elif fmt == "jpg":
        render_paper_photo(doc, path, rng)
    elif fmt == "eml":
        render_eml(doc, path, when)
    elif fmt == "csv":
        render_csv(doc, path)
    elif fmt == "ics":
        render_ics(doc, path, when)
    elif fmt == "vcf":
        render_vcf(doc, path)
    elif fmt == "docx":
        render_docx(doc, path)
    elif fmt == "xlsx":
        render_xlsx(doc, path)
    elif fmt == "pptx":
        render_pptx(doc, path)
    else:
        raise ValueError(f"no renderer for format {fmt!r}")


def render_pdf(doc: Doc, path: Path) -> None:
    """A one-page PDF, like one a website lets you download."""
    width, height = LETTER
    pdf = Canvas(str(path), pagesize=LETTER)
    pdf.setTitle(f"{doc.title} - {doc.subtitle}")

    pdf.saveState()
    pdf.setFillGray(0.9)
    pdf.setFont("Helvetica-Bold", 54)
    pdf.translate(width / 2, height / 2)
    pdf.rotate(35)
    pdf.drawCentredString(0, 0, WATERMARK)
    pdf.restoreState()

    y = height - 72
    pdf.setFont("Helvetica-Bold", 24)
    pdf.drawString(72, y, doc.title)
    pdf.setFont("Helvetica", 14)
    pdf.drawString(72, y - 24, doc.subtitle)
    y -= 72
    for row in doc.rows:
        for x, cell in zip(PDF_COLUMNS, row, strict=False):
            pdf.setFont("Helvetica-Bold" if x == PDF_COLUMNS[0] else "Helvetica", 11)
            pdf.drawString(x, y, cell)
        y -= 20
    if doc.code:
        qr = QrCodeWidget(doc.code)
        drawing = Drawing(140, 140)
        drawing.add(qr)
        renderPDF.draw(drawing, pdf, 72, y - 160)
    pdf.setFont("Helvetica-Oblique", 9)
    pdf.drawString(72, 54, doc.footer)
    pdf.save()


def render_scanned_pdf(source: Path, dest: Path, rng: random.Random) -> None:
    """An image-only PDF of source, like a page run through an office scanner.

    Each page is rendered at 200 dpi, turned a little, greyed and given some noise, then saved
    as a picture with no text layer, so only OCR can read it.
    """
    pdf = pypdfium2.PdfDocument(source)
    try:
        pages = [_scan(page.render(scale=SCAN_DPI / 72).to_pil(), rng) for page in pdf]
    finally:
        pdf.close()
    pages[0].save(dest, "PDF", save_all=True, append_images=pages[1:], resolution=SCAN_DPI)


def _scan(page: Image.Image, rng: random.Random) -> Image.Image:
    """A page as a scanner sees it: grey, a little crooked, a little noisy."""
    grey = page.convert("L").rotate(rng.uniform(-1.5, 1.5), expand=True, fillcolor=255)
    noise = Image.effect_noise(grey.size, 24)
    return Image.blend(grey, noise, 0.08).filter(ImageFilter.GaussianBlur(0.6))


def render_screen(doc: Doc, path: Path) -> None:
    """A screenshot of the doc open in an app window."""
    image = Image.new("RGB", (1440, 900), "#e8e8ed")
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((120, 80, 1320, 840), radius=14, fill="white", outline="#c7c7cc")
    draw.rectangle((121, 81, 1319, 130), fill="#f2f2f7")
    for i, color in enumerate(["#ff5f57", "#febc2e", "#28c840"]):  # window buttons
        draw.ellipse((145 + i * 26, 97, 161 + i * 26, 113), fill=color)
    draw.text((720, 105), doc.title, fill="#3a3a3c", font=_font(18), anchor="mm")
    _draw_text(draw, doc, left=170, top=160)
    if doc.code:
        _draw_barcode(draw, doc.code, left=170, top=640)
    draw.text((1300, 820), WATERMARK, fill="#d1d1d6", font=_font(16), anchor="rs")
    image.save(path)


def render_paper_photo(doc: Doc, path: Path, rng: random.Random) -> None:
    """A phone photo of the doc printed on paper and lying on a table."""
    width, height = doc.paper_size
    paper = Image.new("RGB", (width, height), "#faf7f0")
    draw = ImageDraw.Draw(paper)
    _draw_text(draw, doc, left=60, top=60)
    if doc.code:
        _draw_barcode(draw, doc.code, left=60, top=height - 240)
    draw.text((width // 2, height - 30), WATERMARK, fill="#d8d4cc", font=_font(18), anchor="ms")

    table = Image.new("RGB", (1200, 1600), rng.choice(["#5b4636", "#3d3d3d", "#8a7560"]))
    paper = paper.rotate(rng.uniform(-6, 6), expand=True, fillcolor=table.getpixel((0, 0)))
    table.paste(paper, ((1200 - paper.width) // 2, (1600 - paper.height) // 2))
    table = table.filter(ImageFilter.GaussianBlur(1.2))  # phone cameras are never quite sharp
    table.save(path, quality=85)


def render_eml(doc: Doc, path: Path, when: datetime) -> None:
    """An email saved from a mail app, e.g. an order confirmation."""
    message = EmailMessage()
    # example.com is reserved for examples, so these addresses can never reach anyone.
    message["From"] = f"{doc.subtitle} <no-reply@example.com>"
    message["To"] = "you@example.com"
    message["Subject"] = f"Your {doc.title.lower()} from {doc.subtitle}"
    message["Date"] = format_datetime(when)
    lines = [doc.title, doc.subtitle, ""]
    lines += [_plain_row(row) for row in doc.rows]
    lines += ["", doc.footer, "", WATERMARK]
    message.set_content("\n".join(lines))
    path.write_bytes(bytes(message))


def render_csv(doc: Doc, path: Path) -> None:
    """A spreadsheet export of the doc's table rows, e.g. bank transactions."""
    if doc.header is None:
        raise ValueError(f"{doc.stem} has no table header to export")
    with path.open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(doc.header)
        # Only the table rows, and not the header again if the doc also shows it as a row.
        writer.writerows(r for r in doc.rows if len(r) == len(doc.header) and r != doc.header)


def render_ics(doc: Doc, path: Path, when: datetime) -> None:
    """A one-hour calendar event, the file a meeting invite attaches."""
    where = next((row[1] for row in doc.rows if row[0] == "Where"), "")
    notes = [_plain_row(row) for row in doc.rows if row[0] not in ("When", "Where")]
    description = "\n".join([*notes, WATERMARK])
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//tidy-desktop//fake files//EN",
        "BEGIN:VEVENT",
        f"UID:{doc.stem}-{when:%Y%m%dT%H%M%S}@example.com",
        f"DTSTART:{when:%Y%m%dT%H%M%S}",
        f"DTEND:{when + timedelta(hours=1):%Y%m%dT%H%M%S}",
        f"SUMMARY:{doc.title}",
        f"ORGANIZER;CN={doc.subtitle}:mailto:organiser@example.com",
        f"LOCATION:{_ics_text(where)}",
        f"DESCRIPTION:{_ics_text(description)}",
        "END:VEVENT",
        "END:VCALENDAR",
    ]
    path.write_text("\r\n".join(lines) + "\r\n", newline="")  # the format wants CRLF line ends


def render_vcf(doc: Doc, path: Path) -> None:
    """A contact card: the title is the person, the subtitle their company."""
    first, _, last = doc.title.partition(" ")
    fields = {"Phone": "TEL;TYPE=CELL", "Email": "EMAIL", "Address": "ADR;TYPE=HOME"}
    lines = ["BEGIN:VCARD", "VERSION:3.0", f"N:{last};{first};;;", f"FN:{doc.title}"]
    if doc.subtitle:
        lines.append(f"ORG:{doc.subtitle}")
    for label, value in (row for row in doc.rows if row[0] in fields):
        # An address has seven parts; the street goes third.
        lines.append(f"{fields[label]}:{';;' + value + ';;;;' if label == 'Address' else value}")
    lines += [f"NOTE:{WATERMARK}", "END:VCARD"]
    path.write_text("\r\n".join(lines) + "\r\n", newline="")


def _ics_text(text: str) -> str:
    """Escape commas, semicolons and line breaks, as calendar files require."""
    return text.replace("\\", "\\\\").replace(",", "\\,").replace(";", "\\;").replace("\n", "\\n")


def _plain_row(row: tuple[str, ...]) -> str:
    """A row as one line of plain text: "Total: $12.00", or columns spaced apart."""
    if len(row) == 2:
        return f"{row[0]}: {row[1]}" if row[0] else row[1]
    return "    ".join(cell for cell in row if cell)


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Pillow's built-in font, so no font files are needed."""
    return ImageFont.load_default(size=size)


def _draw_text(draw: ImageDraw.ImageDraw, doc: Doc, left: int, top: int) -> None:
    """Title, subtitle, rows and footer, top to bottom."""
    draw.text((left, top), doc.title, fill="#1c1c1e", font=_font(40))
    draw.text((left, top + 52), doc.subtitle, fill="#48484a", font=_font(24))
    y = top + 110
    for row in doc.rows:
        for offset, cell in zip(IMAGE_COLUMNS, row, strict=False):
            draw.text((left + offset, y), cell, fill="#1c1c1e", font=_font(20))
        y += 34
    draw.text((left, y + 20), doc.footer, fill="#8e8e93", font=_font(16))


def _draw_barcode(draw: ImageDraw.ImageDraw, code: str, left: int, top: int) -> None:
    """Bars that look like a boarding pass barcode. They don't scan."""
    rng = random.Random(code)  # same code, same bars
    x = left
    while x < left + 520:
        width = rng.choice([2, 2, 4, 6])
        if rng.random() < 0.5:
            draw.rectangle((x, top, x + width - 1, top + 120), fill="black")
        x += width
