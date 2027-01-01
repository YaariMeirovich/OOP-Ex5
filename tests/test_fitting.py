"""What goes to Gemini from a whole semester of slides."""
import random

from backend.learning.fitting import a_part_of_each, about, size

COURSE = [{"lecture": f"Lecture {week}", "slides": [{"slide": number, "text": f"Week {week}, slide {number}. " + "class object method " * 20}
                                                     for number in range(1, 31)]} for week in range(12, 0, -1)]


def test_a_short_course_is_sent_whole():
    assert a_part_of_each(COURSE[:1], 30_000) == about("x", COURSE[:1], 30_000) == COURSE[:1]


def test_questions_on_the_whole_course_come_from_every_lecture():
    random.seed(1)
    texts = [*COURSE, {"assignment": "Write a stack. " * 400}, {"assignment": "Short"}]
    first, second = a_part_of_each(texts, 30_000), a_part_of_each(texts, 30_000)
    for kept in (first, second):
        assert 24_000 < sum(map(size, kept)) <= 30_000
        assert [item.get("lecture") for item in kept] == [item.get("lecture") for item in texts] and all(item["slides"] for item in kept[:12])
        assert kept[-1] == {"assignment": "Short"} and kept[-2]["assignment"].startswith("Write a stack.")
    assert first != second  # another round, other slides


def test_one_huge_slide_is_cut():
    texts = [{"lecture": 1, "slides": [{"slide": 1, "text": "a" * 50_000}]}, *COURSE]
    kept = a_part_of_each(texts, 20_000)
    assert sum(map(size, kept)) <= 20_000 and kept[0]["slides"][0]["text"].startswith("aaa")


def test_a_question_brings_the_slides_of_an_old_lecture():
    wanted = {"slide": 2, "text": "ירושה ופולימורפיזם. " * 20}
    texts = [*COURSE, {"lecture": "Lecture 0", "slides": [{"slide": 1, "text": "פתיחה ותיאום ציפיות. " * 20}, wanted]}]
    kept = about("לא הבנתי למה בירושה צריך את זה", texts, 30_000)
    assert kept[0]["lecture"] == "Lecture 12" and kept[-1] == {"lecture": "Lecture 0", "slides": [wanted]}
    assert sum(map(size, kept)) <= 30_000


def test_a_question_without_a_word_of_the_slides_gets_the_newest_lectures():
    kept = about("??", COURSE, 30_000)
    assert [item["lecture"] for item in kept][:2] == ["Lecture 12", "Lecture 11"] and len(kept) < 5
