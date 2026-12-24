import pytest

from tools.evaluate_counts import SYNTHETIC, evaluate, read_rows


def test_paired_results():
    assert evaluate(SYNTHETIC) == {
        "single": {"mae": 1.25, "exact": 0.5},
        "three": {"mae": 0.75, "exact": 0.5},
        "better": 2, "equal": 1, "worse": 1,
    }


def test_zero_is_a_valid_count(tmp_path):
    file = tmp_path / "counts.csv"
    file.write_text("manual,front,left,right\n0,0,0,3\n", encoding="utf-8-sig")
    assert evaluate(read_rows(file))["three"] == {"mae": 0, "exact": 1}


@pytest.mark.parametrize("row", ["", "2,3,1", "2,-1,3,4", "2,3,4,unknown", "2,3,4,4,1"])
def test_incomplete_or_invalid_dataset(tmp_path, row):
    file = tmp_path / "counts.csv"
    file.write_text("manual,front,left,right\n" + row, encoding="utf-8")
    with pytest.raises(ValueError):
        evaluate(read_rows(file))
