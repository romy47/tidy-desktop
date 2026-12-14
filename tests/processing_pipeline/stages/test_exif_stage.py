from dataclasses import replace
from datetime import datetime
from pathlib import Path

import pytest
from PIL import ExifTags, Image, UnidentifiedImageError

from tidy_desktop.processing_pipeline.core.types import GpsLocation, PhotoMetadata, StageContext
from tidy_desktop.processing_pipeline.stages.exif_stage import ExifStage
from tidy_desktop.processing_queue.types import Job

LISBON_LATITUDE = (38.0, 42.0, 36.0)
LISBON_LONGITUDE = (9.0, 8.0, 24.0)


def make_context(path: Path, file_type: str | None) -> StageContext:
    job = Job(file_id=1, path=str(path), folder=str(path.parent), file_type=file_type, attempts=1)
    return StageContext(job=job, path=path)


def make_exif(
    taken_at: str | None = None,
    modified_at: str | None = None,
    make: str | None = None,
    model: str | None = None,
    latitude: tuple[tuple[float, float, float], str] | None = None,
    longitude: tuple[tuple[float, float, float], str] | None = None,
) -> Image.Exif:
    exif = Image.Exif()
    if modified_at is not None:
        exif[ExifTags.Base.DateTime] = modified_at
    if make is not None:
        exif[ExifTags.Base.Make] = make
    if model is not None:
        exif[ExifTags.Base.Model] = model
    if taken_at is not None:
        exif.get_ifd(ExifTags.IFD.Exif)[ExifTags.Base.DateTimeOriginal] = taken_at
    if latitude is not None:
        gps = exif.get_ifd(ExifTags.IFD.GPSInfo)
        gps[ExifTags.GPS.GPSLatitude], gps[ExifTags.GPS.GPSLatitudeRef] = latitude
    if longitude is not None:
        gps = exif.get_ifd(ExifTags.IFD.GPSInfo)
        gps[ExifTags.GPS.GPSLongitude], gps[ExifTags.GPS.GPSLongitudeRef] = longitude
    return exif


def write_photo(
    path: Path, exif: Image.Exif | None = None, size: tuple[int, int] = (400, 300)
) -> Path:
    image = Image.new("RGB", size, "white")
    if exif is None:
        image.save(path)
    else:
        image.save(path, exif=exif)
    return path


def read_metadata(path: Path, file_type: str = "jpg") -> PhotoMetadata:
    context = make_context(path, file_type)
    ExifStage().run(context)
    assert context.photo_metadata is not None
    return context.photo_metadata


@pytest.mark.parametrize("file_type", ["jpg", "png", "webp", "heic"])
def test_reads_date_camera_and_location(tmp_path: Path, file_type: str) -> None:
    exif = make_exif(
        taken_at="2023:07:14 18:30:05",
        make="Canon",
        model="Canon EOS R6",
        latitude=(LISBON_LATITUDE, "N"),
        longitude=(LISBON_LONGITUDE, "W"),
    )
    path = write_photo(tmp_path / f"beach.{file_type}", exif, size=(400, 300))

    metadata = read_metadata(path, file_type)

    assert replace(metadata, location=None) == PhotoMetadata(
        taken_at=datetime(2023, 7, 14, 18, 30, 5),
        camera_make="Canon",
        camera_model="Canon EOS R6",
        location=None,
        width=400,
        height=300,
    )
    assert metadata.location is not None
    assert metadata.location.latitude == pytest.approx(38.71)
    assert metadata.location.longitude == pytest.approx(-9.14)


def test_falls_back_to_datetime_when_date_taken_is_missing(tmp_path: Path) -> None:
    path = write_photo(tmp_path / "photo.jpg", make_exif(modified_at="2024:01:02 03:04:05"))

    assert read_metadata(path).taken_at == datetime(2024, 1, 2, 3, 4, 5)


def test_prefers_date_taken_over_datetime(tmp_path: Path) -> None:
    exif = make_exif(taken_at="2023:07:14 18:30:05", modified_at="2024:01:02 03:04:05")
    path = write_photo(tmp_path / "photo.jpg", exif)

    assert read_metadata(path).taken_at == datetime(2023, 7, 14, 18, 30, 5)


@pytest.mark.parametrize(
    ("latitude", "longitude", "expected"),
    [
        ((LISBON_LATITUDE, "N"), (LISBON_LONGITUDE, "E"), GpsLocation(38.71, 9.14)),
        ((LISBON_LATITUDE, "S"), (LISBON_LONGITUDE, "W"), GpsLocation(-38.71, -9.14)),
    ],
)
def test_south_and_west_are_negative(
    tmp_path: Path,
    latitude: tuple[tuple[float, float, float], str],
    longitude: tuple[tuple[float, float, float], str],
    expected: GpsLocation,
) -> None:
    path = write_photo(tmp_path / "photo.jpg", make_exif(latitude=latitude, longitude=longitude))

    location = read_metadata(path).location

    assert location is not None
    assert location.latitude == pytest.approx(expected.latitude, abs=0.01)
    assert location.longitude == pytest.approx(expected.longitude, abs=0.01)


def test_strips_padding_from_camera_names(tmp_path: Path) -> None:
    exif = make_exif(make="  Apple\x00", model="iPhone 15 \x00")
    path = write_photo(tmp_path / "photo.jpg", exif)

    metadata = read_metadata(path)

    assert metadata.camera_make == "Apple"
    assert metadata.camera_model == "iPhone 15"


def test_an_unreadable_date_becomes_none(tmp_path: Path) -> None:
    exif = make_exif(taken_at="0000:00:00 00:00:00", make="Canon")
    path = write_photo(tmp_path / "photo.jpg", exif)

    metadata = read_metadata(path)

    assert metadata.taken_at is None
    assert metadata.camera_make == "Canon"


def test_a_location_without_longitude_becomes_none(tmp_path: Path) -> None:
    exif = make_exif(make="Canon", latitude=(LISBON_LATITUDE, "N"))
    path = write_photo(tmp_path / "photo.jpg", exif)

    metadata = read_metadata(path)

    assert metadata.location is None
    assert metadata.camera_make == "Canon"


def test_saves_nothing_for_an_image_without_exif(tmp_path: Path) -> None:
    path = write_photo(tmp_path / "screenshot.png")
    context = make_context(path, "png")

    ExifStage().run(context)

    assert context.photo_metadata is None


@pytest.mark.parametrize("file_type", ["pdf", "txt", None])
def test_skips_files_that_are_not_images(tmp_path: Path, file_type: str | None) -> None:
    path = tmp_path / "notes"
    path.write_bytes(b"not an image")
    context = make_context(path, file_type)

    ExifStage().run(context)

    assert context.photo_metadata is None


def test_raises_for_a_corrupt_image(tmp_path: Path) -> None:
    path = tmp_path / "broken.jpg"
    path.write_bytes(b"not really a jpeg")
    context = make_context(path, "jpg")

    with pytest.raises(UnidentifiedImageError):
        ExifStage().run(context)
