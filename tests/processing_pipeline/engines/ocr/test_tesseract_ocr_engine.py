import shutil

import pytest
from PIL import Image, ImageDraw, ImageFont

from tidy_desktop.processing_pipeline.engines.ocr.tesseract_ocr_engine import TesseractOcrEngine

pytestmark = pytest.mark.skipif(
    shutil.which("tesseract") is None, reason="tesseract is not installed"
)


def make_image(text: str) -> Image.Image:
    image = Image.new("RGB", (1200, 200), "white")
    font = ImageFont.load_default(size=48)
    ImageDraw.Draw(image).text((40, 70), text, fill="black", font=font)
    return image


def test_reads_printed_text() -> None:
    text = TesseractOcrEngine().read_text(make_image("Invoice 4417 from Acme"))

    assert "Invoice 4417 from Acme" in text


def test_blank_image_gives_empty_text() -> None:
    blank = Image.new("RGB", (800, 600), "white")

    assert TesseractOcrEngine().read_text(blank) == ""
