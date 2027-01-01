"""The text of a Hebrew PDF, in the order in which a person reads it."""
import pytest

from backend.core import config
from backend.services import uploads
from backend.services.hebrew_lines import page_text, reading_order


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
