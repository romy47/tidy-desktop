from pathlib import Path

import pytest
from PIL import Image, UnidentifiedImageError
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen.canvas import Canvas

from tidy_desktop.processing_pipeline.core.utils.load_page_images import load_page_images


def write_pdf(path: Path, page_count: int) -> Path:
    canvas = Canvas(str(path), pagesize=letter)
    for _ in range(page_count):
        canvas.rect(72, 600, 200, 100, fill=1)
        canvas.showPage()
    canvas.save()
    return path


def test_loads_an_image_as_one_page(tmp_path: Path) -> None:
    path = tmp_path / "photo.png"
    Image.new("RGB", (400, 300), "white").save(path)

    pages = load_page_images(path, "png", pdf_dpi=100)

    assert [page.size for page in pages] == [(400, 300)]


def test_turns_an_image_upright_from_its_exif_orientation(tmp_path: Path) -> None:
    path = tmp_path / "photo.jpg"
    exif = Image.Exif()
    exif[0x0112] = 6  # Orientation: rotate 90 degrees clockwise to display
    Image.new("RGB", (400, 300), "white").save(path, exif=exif)

    pages = load_page_images(path, "jpg", pdf_dpi=100)

    assert pages[0].size == (300, 400)


def test_renders_every_pdf_page_at_the_given_dpi(tmp_path: Path) -> None:
    path = write_pdf(tmp_path / "scan.pdf", page_count=3)

    pages = load_page_images(path, "pdf", pdf_dpi=144)

    assert len(pages) == 3
    # a letter page is 8.5 inches wide
    assert pages[0].width == pytest.approx(8.5 * 144, abs=2)


def test_stops_after_max_pages(tmp_path: Path) -> None:
    path = write_pdf(tmp_path / "scan.pdf", page_count=5)

    pages = load_page_images(path, "pdf", pdf_dpi=72, max_pages=2)

    assert len(pages) == 2


@pytest.mark.parametrize(("mode", "expected_mode"), [("L", "L"), ("CMYK", "RGB"), ("P", "RGB")])
def test_pages_are_rgb_or_grayscale(tmp_path: Path, mode: str, expected_mode: str) -> None:
    path = tmp_path / "scan.tiff"
    Image.new(mode, (40, 30)).save(path)

    pages = load_page_images(path, "tiff", pdf_dpi=100)

    assert pages[0].mode == expected_mode


def test_transparent_areas_become_white(tmp_path: Path) -> None:
    path = tmp_path / "screenshot.png"
    Image.new("RGBA", (40, 30), (0, 0, 0, 0)).save(path)

    pages = load_page_images(path, "png", pdf_dpi=100)

    assert pages[0].mode == "RGB"
    assert pages[0].getpixel((0, 0)) == (255, 255, 255)


def test_corrupt_image_raises(tmp_path: Path) -> None:
    path = tmp_path / "broken.png"
    path.write_bytes(b"\x89PNG\r\n\x1a\nthis file was cut off halfway")

    with pytest.raises(UnidentifiedImageError):
        load_page_images(path, "png", pdf_dpi=100)
