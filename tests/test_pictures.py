"""What Gemini sees of a picture that a student hands in. JPEG has no transparent parts, so each of these could turn black."""
import base64
from io import BytesIO

import pytest
from PIL import Image, ImageDraw

from backend.services import pictures

TURNED = Image.Exif()
TURNED[274] = 6  # the phone was held on its side


def drawing(ink):
    """A line on a page without a background, as a drawing program on a tablet saves it."""
    page = Image.new("RGBA", (200, 100), (0, 0, 0, 0))
    ImageDraw.Draw(page).rectangle((50, 40, 150, 60), fill=ink)
    return page


def sent(image, **options):
    file = BytesIO()
    image.save(file, "PNG", **options)
    file.seek(0)
    part = pictures.for_gemini(file)["inline_data"]
    assert part["mime_type"] == "image/jpeg"
    return Image.open(BytesIO(base64.b64decode(part["data"])))


def paper_and_ink(image):
    return [image.convert("L").getpixel(place) for place in ((5, 5), (image.width // 2, image.height // 2))]


@pytest.mark.parametrize("mode", ["RGBA", "LA", "P"])
def test_black_ink_without_a_background_is_on_white_paper(mode):
    page = drawing("black").quantize(8) if mode == "P" else drawing("black").convert(mode)
    picture = sent(page, exif=TURNED)
    assert picture.size == (100, 200)
    paper, ink = paper_and_ink(picture)
    assert paper > 245 and ink < 10


def test_white_ink_without_a_background_is_on_dark_paper():
    paper, ink = paper_and_ink(sent(drawing("white")))
    assert paper < 60 and ink > 245


@pytest.mark.parametrize("value", [9000, 30000, 60000])
def test_a_grey_picture_of_16_bits_keeps_its_light(value):
    """A scanner can save one. Without care every pixel above 255 is white."""
    assert abs(paper_and_ink(sent(Image.new("I;16", (60, 40), value)))[0] - value // 256) <= 2


def test_an_empty_page_is_white():
    assert paper_and_ink(sent(Image.new("RGBA", (60, 40), (0, 0, 0, 0)))) == [255, 255]


def sizes(parts):
    return [Image.open(BytesIO(base64.b64decode(part["inline_data"]["data"]))).size for part in parts]


def test_a_long_screenshot_becomes_pages_that_can_be_read():
    def file(size, **more):
        content = BytesIO()
        Image.new("RGB", size, "white").save(content, "JPEG", **more)
        content.seek(0)
        return content
    assert sizes(pictures.pages_for_gemini(file((1080, 5000)))) == [(1080, 1512), (1080, 1566), (1080, 1566), (1080, 518)]
    lying = Image.Exif()
    lying[0x0112] = 6
    assert sizes(pictures.pages_for_gemini(file((5000, 1080), exif=lying))) == [(1080, 1512), (1080, 1566), (1080, 1566), (1080, 518)]
    assert len(pictures.pages_for_gemini(file((600, 30_000)))) == pictures.MOST_PAGES  # never more
    assert sizes(pictures.pages_for_gemini(file((3000, 4000)))) == [(1200, 1600)]  # an ordinary photo
    assert sizes([pictures.for_gemini(file((1000, 5000)))]) == [(320, 1600)]
