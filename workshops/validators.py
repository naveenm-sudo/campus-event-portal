"""Reusable validators for profile image uploads."""
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from PIL import Image

ALLOWED_IMAGE_EXTENSIONS = ["jpg", "jpeg", "png", "webp"]
ALLOWED_IMAGE_FORMATS = {"JPEG", "PNG", "WEBP"}
MAX_IMAGE_SIZE_MB = 2
MAX_IMAGE_SIZE_BYTES = MAX_IMAGE_SIZE_MB * 1024 * 1024

validate_image_extension = FileExtensionValidator(
    allowed_extensions=ALLOWED_IMAGE_EXTENSIONS,
    message="Unsupported file type '.%(extension)s'. Allowed types: %(allowed_extensions)s.",
)


def validate_image_size(file):
    """Reject files larger than 2 MB."""
    if file.size > MAX_IMAGE_SIZE_BYTES:
        raise ValidationError(
            "The image is %(size).1f MB. The maximum allowed size is %(max)d MB.",
            code="file_too_large",
            params={"size": file.size / (1024 * 1024), "max": MAX_IMAGE_SIZE_MB},
        )


def validate_image_content(file):
    """
    Open the upload with Pillow to prove it is a real image, and check that the
    actual format is JPEG, PNG or WEBP (a renamed .exe or .gif is rejected).
    """
    image_format = None
    try:
        file.seek(0)
        image = Image.open(file)
        image_format = image.format
        image.verify()
    except Exception:
        raise ValidationError("This file is not a valid image.", code="invalid_image")
    finally:
        try:
            file.seek(0)
        except Exception:
            pass

    if image_format not in ALLOWED_IMAGE_FORMATS:
        raise ValidationError(
            "Only JPG, JPEG, PNG and WEBP images are allowed.",
            code="unsupported_format",
        )


PROFILE_IMAGE_FORM_VALIDATORS = [
    validate_image_extension,
    validate_image_size,
    validate_image_content,
]
