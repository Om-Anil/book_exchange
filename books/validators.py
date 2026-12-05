"""Custom validators for the books application."""

import os
import re

from django.core.exceptions import ValidationError
from PIL import Image, UnidentifiedImageError

ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_PIL_FORMATS = {"JPEG", "PNG", "WEBP"}
MAX_COVER_IMAGE_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB

ISBN_ALLOWED_CHARS_RE = re.compile(r"^[0-9Xx\-\s]+$")


def normalize_isbn(value: str) -> str:
    """Strip whitespace and hyphens and uppercase any trailing X."""
    return re.sub(r"[\s\-]+", "", value.strip()).upper()


def is_valid_isbn10(cleaned: str) -> bool:
    """Validate an ISBN-10 string (10 characters, last may be 'X')."""
    if len(cleaned) != 10:
        return False
    if not cleaned[:9].isdigit():
        return False
    if not (cleaned[9].isdigit() or cleaned[9] == "X"):
        return False

    total = 0
    for idx, ch in enumerate(cleaned):
        digit = 10 if ch == "X" else int(ch)
        total += (10 - idx) * digit
    return total % 11 == 0


def is_valid_isbn13(cleaned: str) -> bool:
    """Validate an ISBN-13 string (13 digits, 978/979 prefix, EAN-13 checksum)."""
    if len(cleaned) != 13 or not cleaned.isdigit():
        return False
    if not cleaned.startswith(("978", "979")):
        return False

    total = 0
    for idx, ch in enumerate(cleaned):
        weight = 1 if idx % 2 == 0 else 3
        total += weight * int(ch)
    return total % 10 == 0


def validate_isbn(value: str) -> None:
    """Validate ISBN-10 or ISBN-13 format and checksum (hyphens allowed)."""
    if not value or not value.strip():
        raise ValidationError("ISBN is required.")

    raw = value.strip()
    if not ISBN_ALLOWED_CHARS_RE.match(raw):
        raise ValidationError(
            "ISBN may only contain digits, hyphens, spaces, and a trailing 'X' for ISBN-10."
        )
    if raw.startswith("-") or raw.endswith("-") or "--" in raw:
        raise ValidationError("ISBN contains misplaced hyphens.")

    cleaned = normalize_isbn(raw)
    if len(cleaned) == 10:
        if not is_valid_isbn10(cleaned):
            raise ValidationError(
                "Invalid ISBN-10 checksum. Please double-check the digits."
            )
    elif len(cleaned) == 13:
        if not is_valid_isbn13(cleaned):
            raise ValidationError(
                "Invalid ISBN-13 format or checksum. Must start with 978 or 979."
            )
    else:
        raise ValidationError(
            "ISBN must contain 10 digits (ISBN-10) or 13 digits (ISBN-13); hyphens are allowed."
        )


def validate_non_empty_text(value: str) -> None:
    """Ensure a string is non-empty after stripping whitespace."""
    if not value or not value.strip():
        raise ValidationError("This field cannot be blank or whitespace only.")


def validate_cover_image(image) -> None:
    """Validate optional book cover image (extension, max size, Pillow verify)."""
    if not image:
        return

    ext = os.path.splitext(image.name)[1].lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValidationError(
            "Cover image must be a JPG, JPEG, PNG, or WEBP file."
        )

    if image.size > MAX_COVER_IMAGE_SIZE_BYTES:
        raise ValidationError("Cover image must be 5 MB or smaller.")

    try:
        pos = image.tell() if hasattr(image, "tell") else None
        if hasattr(image, "seek"):
            image.seek(0)
        with Image.open(image) as img:
            img_format = img.format
            img.verify()
        if img_format not in ALLOWED_PIL_FORMATS:
            raise ValidationError(
                "Uploaded file is not a valid JPG, PNG, or WEBP image."
            )
    except ValidationError:
        raise
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ValidationError(
            "Uploaded file could not be verified as a valid image."
        ) from exc
    finally:
        if hasattr(image, "seek"):
            image.seek(pos if pos is not None else 0)
