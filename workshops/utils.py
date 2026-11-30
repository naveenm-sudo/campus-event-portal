"""Small helpers that use Pillow for image processing."""
from io import BytesIO

from django.core.files.base import ContentFile
from PIL import Image, ImageOps

MAX_AVATAR_SIDE = 600


def process_profile_image(upload, max_side=MAX_AVATAR_SIDE):
    """
    Return a resized copy of an uploaded image (longest side <= 600 px) in its
    original format, with EXIF rotation applied. If anything goes wrong the
    original upload is returned unchanged, because validation already passed.
    """
    try:
        upload.seek(0)
        image = Image.open(upload)
        image_format = image.format
        image = ImageOps.exif_transpose(image)
        image.thumbnail((max_side, max_side))

        if image_format == "JPEG" and image.mode not in ("RGB", "L"):
            image = image.convert("RGB")

        buffer = BytesIO()
        if image_format in ("JPEG", "WEBP"):
            image.save(buffer, format=image_format, quality=88)
        else:
            image.save(buffer, format=image_format)
        return ContentFile(buffer.getvalue(), name=upload.name)
    except Exception:
        try:
            upload.seek(0)
        except Exception:
            pass
        return upload
