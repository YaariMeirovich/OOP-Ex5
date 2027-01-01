"""Homework in a Word file, a PDF or a notebook: the formulas and the photos that were pasted into it reach the reviewer."""
import io
import json
import re
import zipfile

import pytest
from PIL import Image

from backend.core import models
from backend.core.database import SessionLocal
from backend.courses import page
from backend.homework import same_work
from backend.homework.assessment import Assessment
from backend.services import pdf_pictures, uploads, word_lists, word_text
from test_assignments import assignment, create, gemini, sent_pictures, submit  # noqa: F401  (two of them are fixtures)

YELLOW, CYAN = (255, 255, 0), (0, 255, 255)


def photo(color, size=(600, 400), kind="JPEG"):
    file = io.BytesIO()
    Image.new("RGB", size, color).save(file, kind, quality=95)
    return file.getvalue()


def word(text, *photos):
    file = io.BytesIO()
    with zipfile.ZipFile(file, "w") as archive:
        archive.writestr("word/document.xml", f"<w:p><w:r><w:t>{text}</w:t></w:r></w:p>")
        for number, content in enumerate(photos, 1):
            archive.writestr(f"word/media/image{number}.png", content)
    return file.getvalue()


def pdf(*images, turn=0, in_form=False):
    """One page with words, and images = [(color, x, y, width, height)] in points, from the bottom left corner."""
    def stream(content, extra=b""):
        return b"<< /Length %d %s >>\nstream\n%s\nendstream" % (len(content), extra, content)
    drawn = b" ".join(b"q %d 0 0 %d %d %d cm /I%d Do Q" % (w, h, x, y, n) for n, (_, x, y, w, h) in enumerate(images))
    names = b"/XObject << %s >>" % b" ".join(b"/I%d %d 0 R" % (n, n + 7) for n in range(len(images)))
    words = b"BT /F 12 Tf 60 740 Td (Solution of exercise 3) Tj ET "
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
               b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 600 800] /Rotate %d /Contents 4 0 R /Resources << /Font << /F 5 0 R >> %s >> >>"
               % (turn, b"/XObject << /Form 6 0 R >>" if in_form else names),
               stream(words + (b"/Form Do" if in_form else drawn)), b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
               stream(drawn, b"/Type /XObject /Subtype /Form /BBox [0 0 600 800] /Resources << %s >>" % names),
               *(stream(photo(color), b"/Type /XObject /Subtype /Image /Width 600 /Height 400 /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode")
                 for color, *_ in images)]
    file, places = b"%PDF-1.4\n", []
    for number, content in enumerate(objects, 1):
        places.append(len(file))
        file += b"%d 0 obj\n%s\nendobj\n" % (number, content)
    table = b"".join(b"%010d 00000 n \n" % place for place in places)
    return file + b"xref\n0 %d\n0000000000 65535 f \n%strailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF" % (
        len(objects) + 1, table, len(objects) + 1, len(file))


def colors(files):
    found = []
    for content in files:
        with Image.open(io.BytesIO(content)) as image:
            found.append((image.width > image.height, [round(value / 255) * 255 for value in image.convert("RGB").getpixel((image.width // 2, image.height // 2))]))
    return found


def inside(tag, *parts):
    return f"<m:{tag}>{''.join(parts)}</m:{tag}>"


def run(text):
    return inside("r", inside("t", text))


@pytest.mark.parametrize("formula, text", [
    (inside("f", inside("num", run("1")), inside("den", run("2"))), "(1)/(2)"),
    (inside("sSup", inside("e", run("x")), inside("sup", run("2"))), "x^(2)"),
    (inside("rad", '<m:deg/>', inside("e", run("x+1"))), "√(x+1)"),
    (inside("rad", inside("deg"), inside("e", run("x"))), "√(x)"),
    (inside("rad", inside("deg", run("3")), inside("e", run("8"))), "√[3](8)"),
    (inside("nary", '<m:naryPr><m:chr m:val="∑"/></m:naryPr>', inside("sub", run("i=1")), inside("sup", run("n")), inside("e", run("i"))), "∑_(i=1)^(n)i"),
    (inside("nary", inside("sub", run("0")), inside("sup", run("1")), inside("e", run("x"))), "∫_(0)^(1)x"),
    (inside("d", '<m:dPr><m:begChr m:val="|"/><m:endChr m:val="|"/></m:dPr>', inside("e", run("x"))), "|x|"),
    (inside("m", inside("mr", inside("e", run("1")), inside("e", run("2"))), inside("mr", inside("e", run("3")), inside("e", run("4")))), "1 2 ; 3 4 ; "),
])
def test_a_formula_of_word_is_read_in_one_line(formula, text):
    """Only the letters of a formula used to be left out of the work, or joined: a half was nothing at all."""
    assert word_text.read(f"<w:p><w:t>f = </w:t><m:oMath>{formula}</m:oMath></w:p>", 1000) == f"f = {text}\n"


def test_a_text_box_of_word_is_read_once():
    xml = "<mc:AlternateContent><mc:Choice><w:t>box</w:t></mc:Choice><mc:Fallback><w:t>box</w:t></mc:Fallback></mc:AlternateContent><w:t>!</w:t>"
    assert word_text.read(xml, 1000) == "box!"


@pytest.mark.parametrize("turn", [0, 90, 180, 270])
@pytest.mark.parametrize("in_form", [False, True])
def test_the_photos_of_a_pdf_are_cut_out_as_the_reader_sees_them(turn, in_form):
    page = pdf((YELLOW, 60, 400, 480, 300), (CYAN, 20, 20, 30, 20), turn=turn, in_form=in_form)  # the small one is a logo
    [(wide, color)] = colors(pdf_pictures.of(page))
    assert color == list(YELLOW) and wide == (turn % 180 == 0)


def test_a_page_that_was_scanned_in_strips_is_one_picture():
    strips = pdf(*((YELLOW, 60, 100 + 100 * number, 480, 100) for number in range(5)))
    assert colors(pdf_pictures.of(strips)) == [(False, list(YELLOW))]


def test_a_broken_pdf_has_no_pictures():
    assert pdf_pictures.of(b"%PDF-1.4 words") == [] == pdf_pictures.of(b"")


def packed(**files):
    file = io.BytesIO()
    with zipfile.ZipFile(file, "w") as archive:
        for name, content in files.items():
            archive.writestr(name.replace("_", "."), content)
    return file.getvalue()


@pytest.mark.parametrize("name, content, count", [
    ("work.docx", word("Exercise 3", *[photo(YELLOW)] * 2), 2),
    ("work.docx", word("", photo(YELLOW)), 1),  # only a photo, and no word at all
    ("work.docx", word("Exercise 3"), 0),
    ("work.pdf", pdf((YELLOW, 60, 400, 480, 300)), 1),
    ("work.zip", packed(a_docx=word("Part 1", photo(YELLOW)), b_pdf=pdf((CYAN, 60, 400, 480, 300)), c_png=photo(CYAN)), 3),
    ("work.docx", word("Exercise 3", *[photo(YELLOW)] * 14), 12),
])
def test_photos_inside_a_document_reach_the_reviewer(student, lecturer, assignment, gemini, name, content, count):  # noqa: F811
    assert submit(student, assignment, content, name).json()["ai_status"] == "pending"
    gemini.run()
    assert sent_pictures(gemini) == ["image/jpeg"] * count
    [card] = lecturer.get(f"/api/assignments/{assignment}/submissions").json()
    assert card["ai_status"] == "reviewed" and card["extraction_note"] is None


def test_pictures_of_a_word_file_keep_their_order(tmp_path, monkeypatch):
    monkeypatch.setattr(uploads, "ROOT", tmp_path)
    (tmp_path / "a.docx").write_bytes(word("", *(bytes([number]) for number in range(1, 12))))
    assert uploads.pictures_in("a.docx", limit=11) == [bytes([number]) for number in range(1, 12)]


NOTEBOOK = json.dumps({"cells": [
    {"cell_type": "markdown", "source": ["# שאלה 1\n", "The mean"]},
    {"cell_type": "code", "source": "print(mean([1, 2]))", "outputs": [
        {"output_type": "stream", "text": ["1.5\n"]},
        {"output_type": "display_data", "data": {"image/png": "iVBORw0KGgo" * 60_000, "text/plain": ["<Figure size 640x480>"]}},
        {"output_type": "error", "ename": "ValueError", "evalue": "empty", "traceback": ["..."]}]},
    {"cell_type": "code", "source": ["def last():\n", "    return 3"], "outputs": []}]}).encode()


def test_a_notebook_is_read_without_its_plots(tmp_path):
    """One plot used to push the code after it out of the text, and a notebook with plots was left out of a ZIP."""
    for name, content in (("a.ipynb", NOTEBOOK), ("a.zip", packed(**{"hw_ipynb": NOTEBOOK}))):
        (tmp_path / name).write_bytes(content)
        text, note = uploads.extract_text(tmp_path / name)
        assert note is None and "iVBOR" not in text and len(text) < 400
        for words in ("שאלה 1", "print(mean([1, 2]))", "1.5", "ValueError empty", "def last():\n    return 3"):
            assert words in text


@pytest.mark.parametrize("content", [b"{}", b"print(1)", b'{"cells": [1]}', b'{"cells": {"a": 1}}', b'{"cells": [{"source": 5, "outputs": [{"data": [1]}]}]}'])
def test_a_strange_notebook_is_read_as_it_is(tmp_path, content):
    (tmp_path / "a.ipynb").write_bytes(content)
    assert uploads.extract_text(tmp_path / "a.ipynb")[0] == content.decode()


@pytest.mark.parametrize("name, content, kinds", [
    ("brief.docx", word("Draw this tree", photo(YELLOW)), ["image/jpeg"]),
    ("brief.png", photo(YELLOW, kind="PNG"), ["image/jpeg"]),
    ("brief.pdf", pdf((YELLOW, 60, 400, 480, 300)), ["application/pdf"]),
])
def test_the_drawings_of_the_assignment_reach_the_reviewer_and_the_solution(lecturer, student, gemini, name, content, kinds):  # noqa: F811
    created = create(lecturer, files={"file": (name, content)})
    assert created.status_code == 200, created.text
    submit(student, created.json()["assignment_id"])
    gemini.run()
    asked = [part["inline_data"]["mime_type"] for part in gemini.solved[-1] if "inline_data" in part]
    assert asked == sent_pictures(gemini) == kinds


def test_an_assignment_from_an_older_version_is_read_again(lecturer, student, gemini):  # noqa: F811
    formula = f'<w:p>{run("1+1")}</w:p>'
    file = io.BytesIO()
    with zipfile.ZipFile(file, "w") as archive:
        archive.writestr("word/document.xml", f"<w:body>{formula}</w:body>")
    number = create(lecturer, files={"file": ("brief.docx", file.getvalue())}).json()["assignment_id"]
    with SessionLocal.begin() as db:
        db.get(models.Assignment, number).reference_text = "Calculate:"  # what that version kept
    submit(student, number)
    gemini.run()
    assert "1+1" in gemini.prompts[-1][0]["text"]


def table(*rows):
    cells = [["".join(f"<w:p><w:r><w:t>{line}</w:t></w:r></w:p>" for line in cell.split("\n")) for cell in row] for row in rows]
    return "<w:tbl>" + "".join("<w:tr>" + "".join(f"<w:tc><w:tcPr/>{cell}</w:tc>" for cell in row) + "</w:tr>" for row in cells) + "</w:tbl>"


def test_a_row_of_a_word_table_is_one_line():
    before = "<w:p><w:r><w:t>Rubric</w:t></w:r></w:p>"
    assert word_text.read(before + table(["", "Points"], ["Tests", "40"]) + before, 999) == "Rubric\n | Points\nTests | 40\nRubric\n"
    assert word_text.read(table(["def f():\n  return 1"]), 999) == "def f():\n  return 1\n"  # code that was pasted into a frame
    assert word_text.read(table(["x"]).replace("<w:p><w:r><w:t>x</w:t></w:r></w:p>", table(["in", "ner"]) + "<w:p/>"), 999) == "in | ner\n"


@pytest.mark.parametrize("style", ["Heading1", "1"])  # the second one is from Word in Hebrew
def test_a_syllabus_in_word_becomes_sections(style):
    def title(text):
        return f'<w:p><w:pPr><w:pStyle w:val="{style}"/></w:pPr><w:r><w:t>{text}</w:t></w:r></w:p>'
    text = word_text.read(title("Weekly plan") + table(["Week", "Topic"], ["Week 1", "Stacks"], ["Week 2", "Queues"])
                          + title("Grade") + table(["Exam", "60%"], ["Homework", "40%"]), 999)
    plan, grade = page.by_rules(text)
    assert plan["kind"] == "schedule" and {"name": "Week 2", "detail": "Queues"} in plan["items"]
    assert grade["kind"] == "grades" and grade["items"][0] == {"name": "Exam", "detail": "60%"}


def test_the_numbers_of_a_word_list_are_read():
    def level(number, kind, pattern):
        return f'<w:lvl w:ilvl="{number}"><w:start w:val="1"/><w:numFmt w:val="{kind}"/><w:lvlText w:val="{pattern}"/></w:lvl>'

    def item(text, number, depth=0):
        return f'<w:p><w:pPr><w:numPr><w:ilvl w:val="{depth}"/><w:numId w:val="{number}"/></w:numPr></w:pPr><w:r><w:t>{text}</w:t></w:r></w:p>'
    rules = ('<w:abstractNum w:abstractNumId="7">' + level(0, "decimal", "%1.") + level(1, "hebrew1", "%2.") + level(2, "lowerRoman", "%1.%3)") + "</w:abstractNum>"
             '<w:abstractNum w:abstractNumId="8">' + level(0, "bullet", "") + "</w:abstractNum>"
             '<w:num w:numId="1"><w:abstractNumId w:val="7"/></w:num><w:num w:numId="3"><w:abstractNumId w:val="8"/></w:num>'
             '<w:num w:numId="2"><w:abstractNumId w:val="7"/><w:lvlOverride w:ilvl="0"><w:startOverride w:val="1"/></w:lvlOverride></w:num>')
    body = item("one", 1) + item("a", 1, 1) + item("b", 1, 1) + item("two", 1) + item("c", 1, 1) + item("deep", 1, 2) + item("again", 2) + item("dot", 3) + item("no list", 0)
    file = io.BytesIO()
    with zipfile.ZipFile(file, "w") as archive:
        archive.writestr("word/document.xml", body)
        archive.writestr("word/numbering.xml", rules)
    assert uploads._docx(file).splitlines() == ["1. one", "א. a", "ב. b", "2. two", "א. c", "2.i) deep", "1. again", "- dot", "no list"]


@pytest.mark.parametrize("number, kind, text", [(28, "upperLetter", "BB"), (15, "hebrew1", "טו"), (116, "hebrew1", "קטז"), (1994, "upperRoman", "MCMXCIV"), (0, "lowerRoman", "0")])
def test_the_signs_of_a_list(number, kind, text):
    assert word_lists.written(number, kind) == text


def test_ten_photos_are_all_seen_and_the_reviewer_knows_what_is_left_out(student, assignment, gemini):  # noqa: F811
    names = [f"page{number}.png" for number in range(1, 15)]
    content = io.BytesIO()
    with zipfile.ZipFile(content, "w") as archive:
        for name in names:
            archive.writestr(name, photo(YELLOW, (60, 40), "PNG"))
    submit(student, assignment, content.getvalue(), "pages.zip")
    gemini.run()
    asked = gemini.prompts[-1][0]["text"]
    assert len(sent_pictures(gemini)) == 12
    assert "page12.png (picture)\npage13.png (NOT INCLUDED)\npage14.png (NOT INCLUDED)" in asked


def test_a_tab_in_word_is_a_step_and_not_a_new_line():
    text = ('<w:p><w:pPr><w:tabs><w:tab w:val="left" w:pos="720"/></w:tabs></w:pPr><w:r><w:t>def f():</w:t><w:br/><w:tab/><w:t>return x</w:t>'
            '<w:noBreakHyphen/><w:t>1</w:t></w:r></w:p>')
    assert word_text.read(text, 999) == "def f():\n\treturn x-1\n"


def test_hebrew_names_in_a_zip_of_an_older_windows(tmp_path, monkeypatch):
    monkeypatch.setattr(uploads, "ROOT", tmp_path)
    placeholder, old = "abcdef.py", "תרגיל.py".encode("cp862")
    file = io.BytesIO()
    with zipfile.ZipFile(file, "w") as archive:
        archive.writestr(placeholder[:len(old)].rjust(len(old), "x"), "print(1)")
        archive.writestr("café.py", "print(2)")
    name = placeholder[:len(old)].rjust(len(old), "x").encode()
    (tmp_path / "work.zip").write_bytes(file.getvalue().replace(name, old))
    assert uploads.files_in("work.zip") == ["תרגיל.py", "café.py"]
    assert "### תרגיל.py\nprint(1)" in uploads.extract_text(tmp_path / "work.zip")[0]


def test_code_in_a_zip_beside_a_report_is_read(tmp_path, monkeypatch):
    monkeypatch.setattr(uploads, "ROOT", tmp_path)
    deep = packed(deep_py=b"print('deep')")
    code = packed(main_py=b"print('code')", page_png=photo(YELLOW), more_zip=deep)
    (tmp_path / "work.zip").write_bytes(packed(report_txt=b"My report", code_zip=code, broken_zip=b"PK no"))
    assert uploads.files_in("work.zip") == ["report.txt", "code.zip/main.py", "code.zip/page.png", "code.zip/more.zip", "broken.zip"]
    text, _ = uploads.extract_text(tmp_path / "work.zip")
    assert "### code.zip/main.py\nprint('code')" in text and "My report" in text and "deep" not in text
    assert uploads.has_code("work.zip") and len(uploads.pictures_in("work.zip")) == 1


def test_only_a_few_zips_inside_are_opened(tmp_path, monkeypatch):
    monkeypatch.setattr(uploads, "ROOT", tmp_path)
    (tmp_path / "work.zip").write_bytes(packed(**{f"z{number}_zip": packed(a_py=b"1") for number in range(5)}))
    assert uploads.files_in("work.zip") == ["z0.zip/a.py", "z1.zip/a.py", "z2.zip/a.py", "z3.zip", "z4.zip"]


def test_a_quote_from_a_photo_is_not_called_invented():
    def reviewed(pictures):
        criteria = [{"name": "Proof", "notes": "", "evidence": ["the sum is n(n+1)/2"], "max_score": 100, "score": 90}]
        return Assessment.read(json.dumps({"score": 90, "review": "Good", "criteria": criteria}), "See the photo below", pictures).view()["criteria"][0]
    assert reviewed(False)["unproved"] and not reviewed(True)["unproved"]
    assert reviewed(True)["evidence"] == []  # nobody checked it, so it is not shown as a quote


def test_a_zip_is_read_from_the_readme_to_the_data(tmp_path):
    """The text that goes to the AI is cut at its end, so what matters least stands there."""
    path = tmp_path / "work.zip"
    with zipfile.ZipFile(path, "w") as archive:
        for name in ("data.json", "main.py", "README.md", "table.csv", "stack.py"):
            archive.writestr(name, "x = 1")
    names = re.findall(r"### (\S+)", uploads.extract_text(path)[0])
    assert names[0] == "README.md" and set(names[1:3]) == {"main.py", "stack.py"} and set(names[3:]) == {"data.json", "table.csv"}


@pytest.mark.parametrize("packing", [zipfile.ZIP_DEFLATED, zipfile.ZIP_BZIP2, zipfile.ZIP_LZMA])
def test_a_damaged_zip_inside_a_zip_is_named_and_stops_nothing(tmp_path, monkeypatch, packing):
    """Each kind of packing fails with an error of its own, and the page of the lecturer must open in every case."""
    monkeypatch.setattr(uploads, "ROOT", tmp_path)
    file, noise = io.BytesIO(), bytes(number * number % 251 for number in range(3000))
    with zipfile.ZipFile(file, "w", packing) as archive:
        archive.writestr("main.py", "print('hello')", zipfile.ZIP_STORED)
        archive.writestr("more.zip", noise)
        archive.writestr("photo.png", noise)
        places = [archive.getinfo(name).header_offset for name in ("more.zip", "photo.png")]
    content = bytearray(file.getvalue())
    for place in places:
        content[place + 60:place + 90] = b"\xff" * 30
    (tmp_path / "work.zip").write_bytes(content)
    same_work.fingerprint.cache_clear()
    assert uploads.files_in("work.zip") == ["main.py", "more.zip", "photo.png"]
    assert uploads.has_code("work.zip")
    assert "print('hello')" in uploads.extract_text(tmp_path / "work.zip")[0]
    assert uploads.pictures_in("work.zip") == []
    assert same_work.fingerprint("work.zip") is None
