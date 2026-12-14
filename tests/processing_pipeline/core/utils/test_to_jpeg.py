import io

from PIL import Image

from tidy_desktop.processing_pipeline.core.utils.to_jpeg import to_jpeg


def open_jpeg(data: bytes) -> Image.Image:
    image = Image.open(io.BytesIO(data))
    assert image.format == "JPEG"
    return image


def test_scales_the_long_side_down_to_max_edge() -> None:
    assert open_jpeg(to_jpeg(Image.new("RGB", (2000, 1000)), 1000, 85)).size == (1000, 500)


def test_keeps_smaller_images_at_their_size() -> None:
    assert open_jpeg(to_jpeg(Image.new("RGB", (300, 200)), 1000, 85)).size == (300, 200)


def test_converts_transparent_and_grayscale_images() -> None:
    assert open_jpeg(to_jpeg(Image.new("RGBA", (10, 10)), 1000, 85)).mode == "RGB"
    assert open_jpeg(to_jpeg(Image.new("L", (10, 10)), 1000, 85)).mode == "RGB"
