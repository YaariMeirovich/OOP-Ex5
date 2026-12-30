"""Pictures that people upload: made small and clean in memory before they go to Gemini."""
import base64
from io import BytesIO

from PIL import Image, ImageOps

from backend.core.rules import refuse, require

SIDE = 1600  # pixels of the longer side: enough for a page of a notebook
MAX_BYTES = 12 * 1024 * 1024
MAX_PIXELS = 100_000_000
FORMATS = ["JPEG", "PNG", "WEBP"]
FILE_ENDINGS = {".jpg", ".jpeg", ".png", ".webp"}


def can_open(stream) -> bool:
    """Reads only the start of the file, and leaves the stream at its beginning."""
    try:
        with Image.open(stream, formats=FORMATS) as image:
            return image.width * image.height <= MAX_PIXELS
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        return False
    finally:
        stream.seek(0)


def for_gemini(stream, side: int = SIDE) -> dict:
    """Shrink and re-encode a picture, which drops GPS and all other metadata. Answers a part of a request to Gemini."""
    try:
        with Image.open(stream, formats=FORMATS) as image:
            require(image.width * image.height <= MAX_PIXELS, 422, "Photo resolution is too large")
            image.thumbnail((side, side))
            pixels = ImageOps.exif_transpose(image).convert("RGB")
        pixels.info.clear()
        output = BytesIO()
        pixels.save(output, "JPEG", quality=85)
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        refuse(422, "PHOTO_INVALID", "Use JPEG, PNG or WebP photos")
    return {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(output.getvalue()).decode()}}


def from_upload(file, side: int = SIDE) -> dict:
    """The same for a file that has just arrived."""
    if not file.size or file.size > MAX_BYTES:
        refuse(413, "PHOTO_SIZE", "The photo must be a non-empty file of up to 12 MB")
    return for_gemini(file.file, side)
