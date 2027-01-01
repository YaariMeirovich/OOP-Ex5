"""The photos inside a PDF that also has text, such as pages of a notebook that were pasted into a document.

Only the pictures are cut out. The words of the page go to Gemini as text, without the names. Another process does the
work: a file that somebody built to crash or to run for hours ends there, and the site goes on."""
import logging
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

APP = Path(__file__).resolve().parents[2]
log = logging.getLogger("smartclass.pictures")
SECONDS, PAGES, MOST = 30, 60, 12
SIDE = 2600  # pixels of the longer side of a whole page
SMALLEST = 0.12  # of the width and of the height of the page: a logo or an icon is not a solution
GAP = 4  # points: a scanner may cut one page into strips


def of(data: bytes) -> list[bytes]:
    with TemporaryDirectory() as folder:
        source = Path(folder, "work.pdf")
        source.write_bytes(data)
        try:
            subprocess.run([sys.executable, "-m", "backend.services.pdf_pictures", str(source)], cwd=APP, timeout=SECONDS,
                           check=True, capture_output=True)
        except (OSError, subprocess.SubprocessError) as error:
            log.warning("The pictures of a PDF could not be read: %s", type(error).__name__)
        return [file.read_bytes() for file in sorted(Path(folder).glob("*.jpg"))]  # also those that were ready before an error


def joined(boxes: list[tuple]) -> list[tuple]:
    """Boxes that touch each other are one picture."""
    whole = []
    for box in sorted(boxes, key=lambda box: -box[3]):
        for other in [
            o for o in whole if box[0] <= o[2] + GAP and o[0] <= box[2] + GAP and box[1] <= o[3] + GAP and o[1] <= box[3] + GAP
        ]:
            whole.remove(other)
            box = (min(box[0], other[0]), min(box[1], other[1]), max(box[2], other[2]), max(box[3], other[3]))
        whole.append(box)
    return whole


def main(source: Path):
    import pypdfium2 as pdf
    from pypdfium2.raw import FPDF_PAGEOBJ_FORM, FPDF_PAGEOBJ_IMAGE

    def places(page, form=None, depth=5):
        """Where the pictures are on the page. Some programs pack a part of a page into a form, which has places of its own."""
        for thing in page.get_objects(max_depth=1, form=form):
            if thing.type == FPDF_PAGEOBJ_IMAGE:
                yield thing.get_bounds()
            elif thing.type == FPDF_PAGEOBJ_FORM and depth:
                yield from (thing.get_matrix().on_rect(*box) for box in places(page, thing, depth - 1))

    number = 0
    with pdf.PdfDocument(source) as document:
        for page in list(document)[:PAGES]:
            width, height = page.get_size()
            left, bottom, right, top = page.get_bbox()
            wide, high = right - left, top - bottom
            seen = [(max(b[0], left), max(b[1], bottom), min(b[2], right), min(b[3], top)) for b in joined(list(places(page)))]
            seen = [b for b in seen if b[2] - b[0] >= SMALLEST * wide and b[3] - b[1] >= SMALLEST * high]
            if not seen:
                continue
            turned = page.get_rotation()
            image = page.render(scale=SIDE / max(1, width, height), rotation=(360 - turned) % 360).to_pil().convert("RGB")
            x, y = image.width / wide, image.height / high
            for b in seen:
                cut = image.crop(
                    (round((b[0] - left) * x), round((top - b[3]) * y), round((b[2] - left) * x), round((top - b[1]) * y))
                )
                number += 1
                unfinished = source.with_name("unfinished")
                cut.rotate(-turned, expand=True).save(unfinished, "JPEG", quality=88)
                unfinished.rename(source.with_name(f"{number:02}.jpg"))
                if number == MOST:
                    return


if __name__ == "__main__":
    main(Path(sys.argv[1]))
