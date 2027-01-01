"""Pictures that people upload: made small and clean in memory before they go to Gemini."""
import base64
from io import BytesIO

from PIL import Image, ImageOps, ImageStat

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


def shrink(image: Image.Image, side: int) -> Image.Image:
    """Few colours or one bit for each pixel: small letters stay smooth only when the picture has all its colours first."""
    if image.mode in ("P", "1") and image.width * image.height <= MAX_PIXELS // 4:
        image = image.convert("RGBA" if image.has_transparency_data else "RGB")
    image.thumbnail((side, side))
    return image


def on_paper(image: Image.Image) -> Image.Image:
    """Drawing programs save a page without a background. JPEG has none, and black ink on it would become a black picture.
    So the page gets white paper, or dark paper when the ink itself is light."""
    if image.mode.startswith("I"):  # 16 bits for each pixel: the upper half is enough
        return image.convert("I").point(lambda value: value / 256).convert("RGB")
    if not image.has_transparency_data:
        return image.convert("RGB")
    drawn = image.convert("RGBA")
    ink = ImageStat.Stat(drawn.convert("L"), drawn.getchannel("A").point(lambda value: 255 if value > 127 else 0))
    page = Image.new("RGBA", drawn.size, "#202020" if ink.count[0] and ink.mean[0] > 170 else "white")
    page.alpha_composite(drawn)
    return page.convert("RGB")


def for_gemini(stream, side: int = SIDE) -> dict:
    """Shrink and re-encode a picture, which drops GPS and all other metadata. Answers a part of a request to Gemini."""
    try:
        with Image.open(stream, formats=FORMATS) as image:
            require(image.width * image.height <= MAX_PIXELS, 422, "Photo resolution is too large")
            pixels = on_paper(ImageOps.exif_transpose(shrink(image, side)))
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
