"""Fake camera photos: a simple drawn landscape with phone camera EXIF."""

from datetime import datetime
from pathlib import Path

from faker import Faker
from PIL import ExifTags, Image, ImageDraw, ImageFilter

from evals.datasets.fake_downloads.types import Expected, ExpectedLocation, ExpectedPhoto

PHONES = [("Apple", "iPhone 15"), ("Apple", "iPhone 13 mini"), ("Google", "Pixel 8")]

# EXIF tag numbers, from the EXIF standard.
MAKE, MODEL, DATETIME = 0x010F, 0x0110, 0x0132
EXIF_IFD, DATETIME_ORIGINAL = 0x8769, 0x9003


def random_location(fake: Faker) -> ExpectedLocation:
    """Somewhere a holiday photo could be taken, rounded to 6 decimals like a phone does."""
    return ExpectedLocation(
        latitude=round(fake.random.uniform(-60, 70), 6),
        longitude=round(fake.random.uniform(-180, 180), 6),
    )


def gps_ifd(location: ExpectedLocation) -> dict[int, object]:
    """The EXIF GPS tags for location: N/S and E/W refs plus degrees, minutes and seconds."""
    return {
        ExifTags.GPS.GPSVersionID: b"\x02\x02\x00\x00",
        ExifTags.GPS.GPSLatitudeRef: "N" if location.latitude >= 0 else "S",
        ExifTags.GPS.GPSLatitude: _degrees_minutes_seconds(location.latitude),
        ExifTags.GPS.GPSLongitudeRef: "E" if location.longitude >= 0 else "W",
        ExifTags.GPS.GPSLongitude: _degrees_minutes_seconds(location.longitude),
    }


def _degrees_minutes_seconds(decimal_degrees: float) -> tuple[float, float, float]:
    """Turns -38.71 into (38.0, 42.0, 36.0). The sign goes in the ref tag instead."""
    total_seconds = abs(decimal_degrees) * 3600
    degrees, rest = divmod(total_seconds, 3600)
    minutes, seconds = divmod(rest, 60)
    return float(degrees), float(minutes), round(seconds, 4)


def write_photo(fake: Faker, path: Path, fmt: str, when: datetime) -> Expected:
    """A sky, a sun, some hills and blurry trees, saved like a phone would, with GPS."""
    width, height = 1600, 1200
    image = Image.new("RGB", (width, height))
    draw = ImageDraw.Draw(image)

    top = (fake.random_int(40, 120), fake.random_int(100, 180), fake.random_int(200, 255))
    for y in range(height):  # sky fading to pale at the horizon
        t = y / height
        draw.line([(0, y), (width, y)], fill=tuple(int(c + (255 - c) * t * 0.7) for c in top))

    sun_x, sun_y = fake.random_int(200, 1400), fake.random_int(100, 400)
    draw.ellipse((sun_x - 70, sun_y - 70, sun_x + 70, sun_y + 70), fill="#fff3c4")
    horizon = fake.random_int(650, 850)
    draw.rectangle((0, horizon, width, height), fill=fake.random_element(["#4f7942", "#c2b280"]))
    for _ in range(fake.random_int(3, 9)):
        x = fake.random_int(0, width)
        size = fake.random_int(60, 180)
        draw.ellipse((x - size, horizon - size * 2, x + size, horizon), fill="#2e5e3a")
    image = image.filter(ImageFilter.GaussianBlur(2))
    grain = Image.effect_noise((width, height), 40).convert("RGB")
    image = Image.blend(image, grain, 0.06)  # sensor noise, so it reads less like a drawing

    make, model = fake.random_element(PHONES)
    stamp = f"{when:%Y:%m:%d %H:%M:%S}"
    exif = Image.Exif()
    exif[MAKE], exif[MODEL], exif[DATETIME] = make, model, stamp
    exif.get_ifd(EXIF_IFD)[DATETIME_ORIGINAL] = stamp
    location = random_location(fake)
    exif.get_ifd(ExifTags.IFD.GPSInfo).update(gps_ifd(location))
    # TODO: save .heic too (needs pillow-heif), since that is what iPhones really write
    image.save(path, format="JPEG" if fmt == "jpg" else fmt.upper(), quality=88, exif=exif)
    taken_at = when.replace(microsecond=0)  # EXIF keeps whole seconds
    photo = ExpectedPhoto(
        camera_make=make, camera_model=model, taken_at=taken_at, location=location
    )
    return Expected(photo=photo)
