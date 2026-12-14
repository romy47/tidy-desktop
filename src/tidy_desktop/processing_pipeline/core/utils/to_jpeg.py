"""Encodes an image as a JPEG for a vision model."""

import io

from PIL.Image import Image


def to_jpeg(image: Image, max_edge: int, quality: int) -> bytes:
    """A JPEG of the image, scaled down so its long side is at most max_edge pixels."""
    resized = image.copy()
    resized.thumbnail((max_edge, max_edge))
    buffer = io.BytesIO()
    resized.convert("RGB").save(buffer, format="JPEG", quality=quality)
    return buffer.getvalue()
