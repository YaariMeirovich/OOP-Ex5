"""The text of a Hebrew PDF, in the order in which a person reads it."""
import pytest

from backend.classroom import media
from backend.core import config
from backend.services import uploads
from backend.services.pdf_lines import page_text, reading_order


@pytest.mark.parametrize("seen, text, mirrored", [
    (".O(n) ןמזב ()pop הלועפה", "הפעולה pop() בזמן O(n).", True),
    (".O(n) ןמזב )(pop הלועפה", "הפעולה pop() בזמן O(n).", False),
    (".f(x) = x + 1 יכ ,(א)", "(א), כי f(x) = x + 1.", True),
    ("2.5 :1 הלאש", "שאלה 1: 2.5", True),
    ("םולש", "שלום", True),
])
def test_a_line_is_read_as_it_was_written(seen, text, mirrored):
    assert reading_order(seen, mirrored) == text


def test_the_example_slides_keep_the_order_of_the_words():
    """This file came out as "צלחות ערימת כמו עובדת": every line with its words from the end to the beginning."""
    with (config.EXAMPLES / "demo-he.pdf").open("rb") as file:
        text = uploads._pdf(file)
    for line in ("מהי מחסנית?", "עובדת כמו ערימת צלחות", "הפעולה push מניחה פריט למעלה", "הפעולה pop מוציאה את הפריט העליון"):
        assert line in text


def test_code_keeps_its_steps_and_its_hebrew_words():
    seen = "הרעה\n\n\ndef pop(self):\n    return 3  # ןושאר רביא\nprint(\"םכל םולש\")"
    plain = "הערה\ndef pop(self):\nreturn 3 # איבר ראשון\nprint(\"שלום לכם\")"
    assert page_text(plain, lambda: seen) == "הערה\n\ndef pop(self):\n    return 3  # איבר ראשון\nprint(\"שלום לכם\")"


def test_a_word_that_was_cut_is_joined():
    assert page_text("ראו למעלה את הקוד", lambda: "דוקה תא ה לעמל ואר") == "ראו למעלה את הקוד"


def test_the_plain_text_stays_when_the_lines_look_wrong():
    def broken():
        raise KeyError("font")
    plain = "שלום לכולם"
    for layout in (broken, lambda: "", lambda: "שלום לכולם"):  # the last one would come out with every word backwards
        assert page_text(plain, layout) == plain
    assert page_text("no Hebrew", broken) == "no Hebrew"


def test_the_empty_brackets_of_a_function_stay_beside_its_name():
    assert reading_order("תינסחמ לש ()  pop הלועפה", True) == "הפעולה pop() של מחסנית"


def test_a_slide_gets_its_title_and_text_in_reading_order(monkeypatch):
    class Page:
        def extract_text(self, extraction_mode="plain"):
            return "(Stack) תינסחמ\nO(1) הריזחמ pop" if extraction_mode == "layout" else ")Stack( מחסנית\n.O(1) מחזירה pop"
    monkeypatch.setattr(media, "PdfReader", lambda data: type("Deck", (), {"pages": [Page(), Page(), Page()]}))
    texts, titles = [")Stack( מחסנית O(1) מחזירה pop", "Only English", "מחסנית ועוד מילים"], [")Stack( מחסנית", "Only English", "מחסנית"]
    media.in_reading_order(b"", texts, titles)
    assert titles == ["מחסנית (Stack)", "Only English", "מחסנית"]
    assert texts == ["מחסנית (Stack) pop מחזירה O(1)", "Only English", "מחסנית ועוד מילים"]  # the third slide has other words in the two readings


def test_slides_stay_when_their_lines_cannot_be_read():
    texts, titles = ["מחסנית"], ["מחסנית"]
    media.in_reading_order(b"not a PDF", texts, titles)
    assert (texts, titles) == (["מחסנית"], ["מחסנית"])


def test_code_without_spaces_gets_its_steps_from_the_page():
    plain = "Question 1\ndef f(n):\nfor i in range(n):\nif i % 2 == 0:\nprint(i)\n\nprint(i)\nreturn n"
    seen = "  Question 1\n  def f(n):\n      for i in range(n):\n           if i  % 2 == 0:\n                print(i)\n\n           print(i)\n      return n"
    steps = "Question 1\ndef f(n):\n    for i in range(n):\n        if i % 2 == 0:\n            print(i)\n\n        print(i)\n    return n"
    assert page_text(plain, lambda: seen) == steps
    assert page_text(steps, lambda: 1 / 0) == steps  # it has its steps already, so the page is not even asked
    assert page_text("Two words: here\nand no code", lambda: 1 / 0) == "Two words: here\nand no code"
    assert page_text(plain, lambda: 1 / 0) == plain
