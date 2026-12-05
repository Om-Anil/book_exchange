"""Avatar validation utilities for the accounts app."""

import os

from django.core.exceptions import ValidationError
from PIL import Image, UnidentifiedImageError

ALLOWED_AVATAR_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_AVATAR_FORMATS = {"JPEG", "PNG", "WEBP"}
MAX_AVATAR_SIZE_BYTES = 2 * 1024 * 1024  # 2 MB


def validate_avatar_image(image) -> None:
    """
    Validate uploaded avatar images server-side:
    - Extension must be .jpg, .jpeg, .png, or .webp
    - File size must be <= 2 MB
    - File must be a real JPG, PNG, or WEBP image verified by Pillow
    """
    if not image:
        return

    ext = os.path.splitext(image.name)[1].lower()
    if ext not in ALLOWED_AVATAR_EXTENSIONS:
        raise ValidationError(
            "Unsupported image format. Please upload a JPG, JPEG, PNG, or WEBP file."
        )

    if image.size > MAX_AVATAR_SIZE_BYTES:
        raise ValidationError("Avatar image must be 2 MB or smaller.")

    pos = image.tell() if hasattr(image, "tell") else None
    try:
        if hasattr(image, "seek"):
            image.seek(0)
        with Image.open(image) as img:
            detected_format = img.format
            img.verify()
        if detected_format not in ALLOWED_AVATAR_FORMATS:
            raise ValidationError(
                "Invalid image content. Only real JPG, PNG, or WEBP images are allowed."
            )
    except ValidationError:
        raise
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ValidationError(
            "The uploaded file is not a valid image."
        ) from exc
    finally:
        if hasattr(image, "seek"):
            image.seek(pos if pos is not None else 0)
