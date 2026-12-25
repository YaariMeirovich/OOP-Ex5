"""The demo in Hebrew: the same course as in English, row for row, and no English sentence left in it."""
import re

import pypdfium2 as pdf
import pytest
from conftest import COURSE, LECTURER, STUDENT, STUDENT2

from backend.accounts import auth
from backend.classroom import example, media
from backend.core import config, database, models
from backend.core.example_texts import EN, HE, TEXTS
from backend.homework import example as homework

STUDENTS = [STUDENT, STUDENT2, "student3@example.com"]
# Words that stay in English in a Hebrew sentence, and what the app itself stores in English.
KEPT = re.compile(r"\b(Wi-Fi|QR|push|pop|peek)\b|^Slide \d+: ")
TECHNICAL = {"email", "lecturer_email", "student_email", "author_email", "course_id", "stored_path", "filename", "extracted_text",
             "source_id", "role", "kind", "status", "asker_status", "ai_status"}


@pytest.fixture
def build(monkeypatch):
    def make(language):
        monkeypatch.setenv("DEMO_LANGUAGE", language)
        database.Base.metadata.drop_all(database.engine)
        database.create_tables()
        auth.init()
        example.prepare(database.SessionLocal, COURSE, TEXTS[language])
        homework.add(database.SessionLocal, COURSE, STUDENTS, TEXTS[language])
        with database.SessionLocal() as db:
            return {table.name: [dict(row._mapping) for row in db.execute(table.select())] for table in models.Base.metadata.sorted_tables}
    yield make
    database.Base.metadata.drop_all(database.engine)


def strings(value):
    """Every text inside a row. The homework files are Python code, so the test below passes over them."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key, inner in value.items():
            if key not in TECHNICAL:
                yield from strings(inner)
    elif isinstance(value, (list, tuple)):
        for inner in value:
            yield from strings(inner)


def test_both_languages_build_the_same_course(build):
    english, hebrew = build("en"), build("he")
    assert {name: len(rows) for name, rows in english.items()} == {name: len(rows) for name, rows in hebrew.items()}
    assert len(english["sessions"]) == 2 and len(english["class_parts"]) == 8
    for name in english:
        for first, second in zip(english[name], hebrew[name]):
            same = [key for key, value in first.items() if key in TECHNICAL - {"stored_path", "extracted_text"} or isinstance(value, (int, bool))]
            assert [first[key] for key in same] == [second[key] for key in same], name


def test_the_hebrew_course_has_no_english_sentence(build):
    left = [text for name, rows in build("he").items() for row in rows for text in strings(row)
            if "@" not in text and not text.startswith("class ") and re.search(r"[A-Za-z]{2,}", KEPT.sub("", text))]
    assert left == []
    with database.SessionLocal() as db:
        assert db.query(models.Course).one().title == "מבוא למדעי המחשב"
        assert db.get(models.User, db.query(models.User.id).filter_by(email=LECTURER).scalar()).name == 'ד"ר דנה לביא'


def test_every_text_has_two_languages():
    assert vars(EN).keys() == vars(HE).keys()
    for name, text in vars(EN).items():
        if isinstance(text, (list, tuple)):
            assert len(text) == len(getattr(HE, name)), name


def test_the_hebrew_slides_are_read_in_the_right_order():
    with pdf.PdfDocument(HE.slides) as deck, pdf.PdfDocument(EN.slides) as english:
        assert len(deck) == len(english) == 3
        pages = [page.get_textpage() for page in deck]
        assert [media.slide_title(page) for page in pages] == ["מהי מחסנית?", "איזה פריט יוצא ראשון?", "מה קורה כשהמחסנית ריקה?"]
        assert HE.hard_topic == f"Slide 3: {media.slide_title(pages[2])}"  # the name that the app gives this slide
        assert media.key_sentences(pages[2].get_text_bounded()) == (
            "מה קורה כשהמחסנית ריקה? אין פריט שאפשר להחזיר. הפעולה pop צריכה לדווח על שגיאה.")


@pytest.mark.parametrize("path", ["/", "/projector", "/mobile-photo"])
def test_only_a_hebrew_demo_tells_the_page_to_start_in_hebrew(app, monkeypatch, path):
    assert "data-first-language" not in app.get(path).text
    monkeypatch.setenv("DEMO_LANGUAGE", "he")
    page = app.get(path)
    assert '<html data-first-language="he" lang="en">' in page.text and page.headers["cache-control"] == "no-cache"
    monkeypatch.setenv("DEMO", "0")
    assert config.demo_language() == "en"
