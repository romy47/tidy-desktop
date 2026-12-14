"""Reads when, where and with what camera a photo was taken, from its EXIF tags."""

import logging
import math
from datetime import datetime

from PIL import ExifTags
from PIL import Image as PILImage
from PIL.Image import Exif

from tidy_desktop.processing_pipeline.core.types import (
    IMAGE_FILE_TYPES,
    GpsLocation,
    PhotoMetadata,
    Stage,
    StageContext,
)

logger = logging.getLogger(__name__)

EXIF_DATE_FORMAT = "%Y:%m:%d %H:%M:%S"


class ExifStage(Stage):
    """Saves a PhotoMetadata for images that have a date, camera or location tag. Skips the rest.

    A corrupt image raises, so the queue retries it. A single unreadable tag becomes None instead.
    """

    name = "exif"

    def run(self, context: StageContext) -> None:
        if context.job.file_type not in IMAGE_FILE_TYPES:
            return

        with PILImage.open(context.path) as image:
            exif = image.getexif()
            width, height = image.size

        taken_at = _read_taken_at(exif)
        camera_make = _read_camera_text(exif, ExifTags.Base.Make)
        camera_model = _read_camera_text(exif, ExifTags.Base.Model)
        location = _read_location(exif)
        if taken_at is None and camera_make is None and camera_model is None and location is None:
            return

        logger.info("read EXIF from %s", context.path)
        context.photo_metadata = PhotoMetadata(
            taken_at=taken_at,
            camera_make=camera_make,
            camera_model=camera_model,
            location=location,
            width=width,
            height=height,
        )


def _read_taken_at(exif: Exif) -> datetime | None:
    """DateTimeOriginal, or DateTime when that is missing or unreadable."""
    candidates = [
        exif.get_ifd(ExifTags.IFD.Exif).get(ExifTags.Base.DateTimeOriginal),
        exif.get(ExifTags.Base.DateTime),
    ]
    for value in candidates:
        if not isinstance(value, str):
            continue
        try:
            return datetime.strptime(value.strip(" \x00"), EXIF_DATE_FORMAT)
        except ValueError:
            continue
    return None


def _read_camera_text(exif: Exif, tag: int) -> str | None:
    """A Make or Model tag with surrounding spaces and null bytes removed, or None if empty."""
    value = exif.get(tag)
    if not isinstance(value, str):
        return None
    return value.strip(" \x00") or None


def _read_location(exif: Exif) -> GpsLocation | None:
    """The GPS latitude and longitude, or None unless both of them and their refs are readable."""
    gps = exif.get_ifd(ExifTags.IFD.GPSInfo)
    latitude_ref = gps.get(ExifTags.GPS.GPSLatitudeRef)
    longitude_ref = gps.get(ExifTags.GPS.GPSLongitudeRef)
    if latitude_ref not in ("N", "S") or longitude_ref not in ("E", "W"):
        return None

    try:
        latitude = _to_decimal_degrees(gps[ExifTags.GPS.GPSLatitude], latitude_ref)
        longitude = _to_decimal_degrees(gps[ExifTags.GPS.GPSLongitude], longitude_ref)
    except (KeyError, TypeError, ValueError):
        return None

    if not (math.isfinite(latitude) and math.isfinite(longitude)):
        return None
    return GpsLocation(latitude=latitude, longitude=longitude)


def _to_decimal_degrees(degrees_minutes_seconds: tuple[float, float, float], ref: str) -> float:
    """Converts (38, 42, 36) and "N" to 38.71. "S" and "W" make the result negative."""
    degrees, minutes, seconds = (float(part) for part in degrees_minutes_seconds)
    decimal_degrees = degrees + minutes / 60 + seconds / 3600
    if ref in ("S", "W"):
        return -decimal_degrees
    return decimal_degrees
