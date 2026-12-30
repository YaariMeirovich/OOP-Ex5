"""The arithmetic of the comparison with a labelled dataset. Gemini is never asked, and these numbers say nothing about it."""
import pytest
from PIL import Image

from backend.classroom import count
from tools import evaluate_counts as tool


@pytest.fixture
def voc(tmp_path):
    """The form of SCUT-HEAD: one <object> for each head."""
    for folder in ("Annotations", "JPEGImages"):
        (tmp_path / folder).mkdir()
    for name, heads in (("a", 2), ("b", 40), ("no_photo", 9)):
        (tmp_path / "Annotations" / f"{name}.xml").write_text("<annotation>" + "<object><name>person</name></object>" * heads + "</annotation>")
        if name != "no_photo":
            Image.new("RGB", (40, 30)).save(tmp_path / "JPEGImages" / f"{name}.jpg")
    return tmp_path


def test_both_forms_of_a_dataset(voc):
    assert [(photo.name, people) for photo, people in tool.read_dataset(voc)] == [("a.jpg", 2), ("b.jpg", 40)]
    (voc / "labels.csv").write_text("image,people\nJPEGImages/a.jpg,3\n")
    assert [people for _, people in tool.read_dataset(voc)] == [3]
    (voc / "labels.csv").write_text("image,people\ngone.jpg,3\n")
    with pytest.raises(ValueError, match="missing"):
        tool.read_dataset(voc)


def test_an_empty_folder(tmp_path):
    with pytest.raises(ValueError, match="No labelled photos"):
        tool.read_dataset(tmp_path)


def test_the_same_photos_are_chosen_every_time():
    rows = list(range(1000))
    assert tool.sample(rows, 20) == tool.sample(rows, 20) and len(set(tool.sample(rows, 20))) == 20 and tool.sample([1, 2], 20) == [1, 2]


def test_a_run_goes_on_from_where_it_stopped(voc, tmp_path):
    asked, answers, results = [], {"a.jpg": 2, "b.jpg": None}, tmp_path / "out.csv"

    def answer(photo):
        asked.append(photo.name)
        return answers[photo.name]
    rows = tool.read_dataset(voc)
    assert tool.run(rows, results, answer) == [(2, 2), (40, None)]
    answers["b.jpg"] = 36
    assert tool.run(rows, results, answer) == [(2, 2), (40, 36)]
    assert tool.run(rows, results, answer) == [(2, 2), (40, 36)]
    assert asked == ["a.jpg", "b.jpg", "b.jpg"]  # only the one that failed is asked again


def test_the_numbers():
    found = tool.numbers([(10, 8), (20, 20), (100, 92), (30, None), (0, 1)])
    assert found == {"photos": 4, "mae": pytest.approx(2.75), "bias": pytest.approx(-2.25), "mape": pytest.approx((.2 + 0 + .08) / 3), "median": 1.5, "near": .75}
    assert tool.numbers([(5, None)]) is None
    text = tool.report([(10, 8), (100, 92), (30, None)])
    assert "No answer: 1 of 3" in text and "51-100" in text and "21-50" not in text


def test_it_uses_the_count_of_the_site(voc, monkeypatch):
    monkeypatch.setattr(count, "ask_gemini", lambda photo: [[1, 1], [9, 9]] if photo["inline_data"] else [])
    assert tool.count_with_gemini(voc / "JPEGImages" / "a.jpg") == 2
    monkeypatch.setattr(count, "ask_gemini", lambda photo: count.refuse(503, "AI_FAILED", "x"))
    assert tool.count_with_gemini(voc / "JPEGImages" / "a.jpg") is None
