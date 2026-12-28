import csv

import pytest

from conftest import ROOT
from tools.evaluate_counts import ATTEMPT_HEADER, SYNTHETIC, evaluate, evaluate_attempts, main, read_attempts, read_rows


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


# ---- The paired format: one row for each attempt ----
def attempt(room="r1", method="C", **changes):
    row = {"room_id": room, "size_band": "10-20", "occupied": "yes", "manual_1": 20, "manual_2": 20, "order": 1, "method": method,
           "status": "ok", "estimate": 20, "photos": 3, "retries": 0, "capture_seconds": 12, "total_seconds": 30, "ai_calls": 1,
           "lighting": "", "occlusion": "", "notes": ""}
    assert set(changes) <= set(row)
    return {**row, **changes}


@pytest.fixture
def report(tmp_path):
    def make(*rows):
        file = tmp_path / "attempts.csv"
        with file.open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, ATTEMPT_HEADER)
            writer.writeheader()
            writer.writerows(rows)
        return evaluate_attempts(read_attempts(file))
    return make


def enough_rooms(b_error, c_error, **changes):
    """Ten rooms in every band, each counted with B and with C."""
    for band, people in {"10-20": 20, "25-40": 40, "50-80": 60, "80+": 100}.items():
        for number in range(10):
            room = {"room": f"{band}/{number}", "size_band": band, "manual_1": people, "manual_2": people}
            yield attempt(method="B", estimate=people - b_error, **room)
            yield attempt(method="C", estimate=people - c_error, **{**room, **changes})


def test_accuracy_of_one_method(report):
    result = report(attempt("a", estimate=18), attempt("b", estimate=23), attempt("c", estimate=20),
                    attempt("d", manual_1=10, manual_2=10, estimate=11.5))["methods"]["C"]["accuracy"]
    assert result == {"rooms": 4, "mae": 1.625, "bias": 0.625, "mape": pytest.approx(0.1), "exact": 0.25, "within_two": 0.75}


def test_a_room_without_two_equal_counts_is_reported_and_not_used(report):
    result = report(attempt("good"), attempt("disagree", manual_2=19, estimate=5), attempt("once", manual_2="", estimate=5),
                    attempt("band", size_band="80+", estimate=5), attempt("empty?", occupied="no", estimate=5))
    assert set(result["unverified"]) == {"disagree", "once", "band", "empty?"} and result["unverified_rows"] == 4
    assert result["methods"]["C"]["accuracy"]["rooms"] == 1 and result["methods"]["C"]["accuracy"]["mae"] == 0


def test_a_room_between_the_bands_counts_only_in_general(report):
    result = report(attempt(size_band="other", manual_1=22, manual_2=22, estimate=21))
    assert not result["unverified"] and result["methods"]["C"]["accuracy"]["mae"] == 1
    assert not any(accuracy for methods in result["bands"].values() for accuracy in methods.values())


def test_failures_are_shown_and_cost_time(report):
    result = report(attempt("a"), attempt("b", status="failed", estimate="", retries=2, capture_seconds=40, ai_calls=2, notes="blocked"),
                    attempt("c", status="incomplete", estimate="", capture_seconds="", total_seconds="", ai_calls=0))
    scan = result["methods"]["C"]
    assert scan["status"] == {"ok": 1, "failed": 1, "incomplete": 1} and scan["retry_rate"] == pytest.approx(1 / 3)
    assert scan["capture"] == {"known": 2, "median": 26, "p90": 40} and scan["ai_calls"]["sum"] == 3
    assert [(row["room_id"], row["status"]) for row in result["failures"]] == [("b", "failed"), ("c", "incomplete")]


def test_pairs_are_only_rooms_where_both_finished(report):
    result = report(attempt("a", "B", estimate=16), attempt("a", "C", estimate=19),
                    attempt("b", "B", estimate=0), attempt("b", "C", status="failed", estimate=""),
                    attempt("c", "B", estimate=0))["pairs"]["C against B"]
    assert result == {"rooms": 1, "one_failed": 1, "one_missing": 1, "bands": {"10-20": 1},
                      "first_mae": 4, "second_mae": 1, "better": 1, "equal": 0, "worse": 0}


def test_empty_rooms_stand_apart(report):
    empty = {"occupied": "no", "size_band": "", "manual_1": 0, "manual_2": 0}
    result = report(attempt("a", estimate=19), attempt("e1", estimate=0, **empty), attempt("e2", estimate=3, **empty))
    assert result["empty"] == {"C": {"attempts": 2, "said_zero": 1, "said_people": 1, "no_number": 0}}
    assert result["methods"]["C"]["accuracy"]["rooms"] == 1 and result["rooms"] == 1


@pytest.mark.parametrize("b_error,c_error,changes,verdicts", [
    (4, 1, {}, ["met", "met", "met", "met"]), (4, 3, {}, ["met", "not met", "met", "met"]),
    (4, 3.5, {}, ["not met", "not met", "met", "met"]),
    (4, 1, {"capture_seconds": 21, "photos": 4}, ["met", "met", "not met", "not met"]),
    (4, 1, {"capture_seconds": "", "photos": ""}, ["met", "met", "not enough data", "not enough data"]),
    (0, 0, {}, ["not applicable (B made no error)", "met", "met", "met"])])
def test_targets(report, b_error, c_error, changes, verdicts):
    targets = report(*enough_rooms(b_error, c_error, **changes))["targets"]
    assert targets["missing_pairs"] == {} and list(targets["results"].values()) == verdicts


def test_one_missing_pair_decides_nothing(report):
    rows = list(enough_rooms(4, 0))
    rows[-1].update(status="failed", estimate="")
    targets = report(*rows)["targets"]
    assert targets["missing_pairs"] == {"80+": 1} and set(targets["results"].values()) == {"not enough data"}


def test_a_fourth_photo_breaks_the_rule_at_once(report):
    assert report(attempt(photos=4))["targets"]["results"]["Never more than 3 photos"] == "not met"


@pytest.mark.parametrize("changes", [
    {"method": "D"}, {"status": "good"}, {"occupied": "maybe"}, {"manual_1": -1}, {"manual_1": "2.5"}, {"photos": "two"},
    {"estimate": ""}, {"status": "failed"}, {"capture_seconds": "nan"}, {"total_seconds": "inf"}, {"room_id": " "}])
def test_a_wrong_cell_stops_with_its_line(report, changes):
    with pytest.raises(ValueError, match="Line 2"):
        report({**attempt(), **changes})


def test_rows_of_one_room_must_agree(report):
    with pytest.raises(ValueError, match="already has a row"):
        report(attempt(), attempt())
    with pytest.raises(ValueError, match="must be the same"):
        report(attempt(method="B"), attempt(method="C", manual_1=19))


def test_the_template_is_ready_to_fill_in(capsys):
    template = ROOT / "examples" / "smartscan-evaluation.example.csv"
    assert template.read_text(encoding="utf-8") == ",".join(ATTEMPT_HEADER) + "\n"
    with pytest.raises(SystemExit):
        main([str(template)])
    assert "at least one attempt" in capsys.readouterr().err


def test_the_command_reads_both_formats_and_marks_invented_numbers(tmp_path, capsys):
    main([])
    assert "Synthetic arithmetic example only" in capsys.readouterr().out
    main(["--paired"])
    printed = capsys.readouterr().out
    assert printed.startswith("*** SYNTHETIC") and "The real accuracy is unknown" in printed.splitlines()[-1]
    old, new = tmp_path / "old.csv", tmp_path / "new.csv"
    old.write_text("manual,front,left,right\n10,9,10,11\n", encoding="utf-8")
    new.write_text(",".join(ATTEMPT_HEADER) + "\nr1,10-20,yes,20,21,1,C,failed,,,,,,,,,dark\n", encoding="utf-8")
    main([str(old)])
    assert "Matched observations: 1" in capsys.readouterr().out
    main([str(new)])
    printed = capsys.readouterr().out
    assert "UNVERIFIED" in printed and "r1 C: failed, dark" in printed and "SYNTHETIC" not in printed
