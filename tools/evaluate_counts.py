"""Compare ways of counting a room, entirely offline. No AI is asked and nothing is measured by this file itself.

Two kinds of CSV, recognised by the header:
  manual,front,left,right     one row per room: the front photo against the median of three photos
  room_id,size_band,...       one row per attempt: A one photo, B three photos, C SmartScan (docs/smartscan/evaluation.md)
"""
import argparse
import csv
import math
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean, median

HEADER = ["manual", "front", "left", "right"]
SYNTHETIC = [(10, 8, 10, 11), (20, 20, 18, 19), (30, 30, 30, 33), (9, 6, 7, 8)]

ATTEMPT_HEADER = ["room_id", "size_band", "occupied", "manual_1", "manual_2", "order", "method", "status", "estimate", "photos",
                  "retries", "capture_seconds", "total_seconds", "ai_calls", "lighting", "occlusion", "notes"]
METHODS = {"A": "one regular photo", "B": "median of three photos", "C": "SmartScan"}
STATUSES = ("ok", "failed", "incomplete")
BANDS = {"10-20": (10, 20), "25-40": (25, 40), "50-80": (50, 80), "80+": (81, math.inf)}  # 80 itself belongs to 50-80
OTHER = "other"  # a room between the bands, such as 22 or 45 people: in the general numbers, and in no band
PAIRS_IN_EACH_BAND = 10
LOWER_MAE, MAX_MAPE, MAX_CAPTURE_SECONDS, MAX_PHOTOS = 0.25, 0.05, 20, 4


# ---- One row per room: the front photo against the median of three ----
def read_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.reader(stream)
        if next(rows, None) != HEADER:
            raise ValueError("Expected header " + ",".join(HEADER))
        observations = []
        for row in rows:
            if len(row) != 4 or not all(cell.strip().isdecimal() for cell in row):
                raise ValueError(f"Expected four nonnegative integers at line {rows.line_num}")
            observations.append(tuple(map(int, row)))
        return observations


def evaluate(rows):
    if not rows:
        raise ValueError("Provide at least one complete observation")
    single = []
    three = []
    for manual, front, left, right in rows:
        single.append(abs(front - manual))
        three.append(abs(median((front, left, right)) - manual))

    def metrics(errors):
        return {"mae": mean(errors), "exact": errors.count(0) / len(errors)}

    return {"single": metrics(single), "three": metrics(three),
            "better": sum(t < s for s, t in zip(single, three)),
            "equal": sum(t == s for s, t in zip(single, three)),
            "worse": sum(t > s for s, t in zip(single, three))}


# ---- One row per attempt: A, B and C in the same room ----
def _number(row, name, line, whole=True):
    """None for an empty cell: not written down is never the same as zero."""
    text = (row[name] or "").strip()
    if not text:
        return None
    try:
        value = int(text) if whole else float(text)
    except ValueError:
        value = -1
    if not 0 <= value < math.inf:
        raise ValueError(f"Line {line}: {name} must be a {'whole ' if whole else ''}number of 0 or more, or empty")
    return value


def read_attempts(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != ATTEMPT_HEADER:
            raise ValueError("Expected header " + ",".join(ATTEMPT_HEADER))
        attempts = []
        for row in reader:
            line = reader.line_num
            if None in row or None in row.values():
                raise ValueError(f"Line {line}: expected {len(ATTEMPT_HEADER)} cells")
            if not any(cell.strip() for cell in row.values()):
                continue  # an empty line at the end of a spreadsheet
            attempts.append(_attempt(row, line))
    _check_rooms(attempts)
    return attempts


def _attempt(row, line):
    text = {name: row[name].strip() for name in ("room_id", "size_band", "lighting", "occlusion", "notes")}
    method, status, occupied = row["method"].strip().upper(), row["status"].strip().lower(), row["occupied"].strip().lower()
    if not text["room_id"]:
        raise ValueError(f"Line {line}: room_id is empty")
    if method not in METHODS:
        raise ValueError(f"Line {line}: method must be A, B or C")
    if status not in STATUSES:
        raise ValueError(f"Line {line}: status must be ok, failed or incomplete")
    if occupied not in ("yes", "no"):
        raise ValueError(f"Line {line}: occupied must be yes or no")
    attempt = {**text, "line": line, "method": method, "status": status, "occupied": occupied == "yes"}
    for name in ("manual_1", "manual_2", "order", "photos", "retries", "ai_calls"):
        attempt[name] = _number(row, name, line)
    for name in ("estimate", "capture_seconds", "total_seconds"):  # the median of two photos can be 18.5
        attempt[name] = _number(row, name, line, whole=False)
    if (attempt["estimate"] is None) == (status == "ok"):
        raise ValueError(f"Line {line}: write an estimate when the status is ok, and leave it empty otherwise")
    return attempt


def _check_rooms(attempts):
    """The rows of one room describe the same people at the same moment."""
    seen, rooms = set(), {}
    for row in attempts:
        room, line = row["room_id"], row["line"]
        if (room, row["method"]) in seen:
            raise ValueError(f"Line {line}: {room} already has a row for method {row['method']}. Put repeated tries in retries")
        seen.add((room, row["method"]))
        facts = {name: row[name] for name in ("size_band", "occupied", "manual_1", "manual_2")}
        if rooms.setdefault(room, facts) != facts:
            raise ValueError(f"Line {line}: size_band, occupied and the manual counts must be the same in all rows of {room}")


def problem_of(row):
    """Why the true number of this room is not known well enough, or None."""
    first, second = row["manual_1"], row["manual_2"]
    if first is None or second is None:
        return "two manual counts are needed"
    if first != second:
        return f"the manual counts disagree ({first} and {second})"
    if row["occupied"] != (first > 0):
        return "occupied does not match the manual count"
    band = next((name for name, (low, high) in BANDS.items() if low <= first <= high), OTHER)
    if row["occupied"] and row["size_band"] != band:
        return f"size_band should be {band} for {first} people"
    return None


def percentile(values, share):
    """Nearest rank: always a value that was really measured."""
    ordered = sorted(values)
    return ordered[max(0, math.ceil(share * len(ordered)) - 1)]


def _times(rows, name):
    values = [row[name] for row in rows if row[name] is not None]
    return {"known": len(values), "median": median(values), "p90": percentile(values, 0.9)} if values else None


def _errors(rows):
    """[(error, true number)] of the attempts that gave a number."""
    return [(row["estimate"] - row["manual_1"], row["manual_1"]) for row in rows if row["status"] == "ok"]


def _accuracy(rows):
    errors = _errors(rows)
    if not errors:
        return None
    sizes = [abs(error) for error, _ in errors]
    shares = [abs(error) / people for error, people in errors if people]
    return {"rooms": len(errors), "mae": mean(sizes), "bias": mean(error for error, _ in errors),
            "mape": mean(shares) if shares else None,
            "exact": sizes.count(0) / len(sizes), "within_two": sum(size <= 2 for size in sizes) / len(sizes)}


def _method_report(rows):
    """Time, retries, photos and calls include the failed attempts: they cost the lecturer the same."""
    retries = [row["retries"] for row in rows if row["retries"] is not None]
    photos = [row["photos"] for row in rows if row["photos"] is not None]
    calls = [row["ai_calls"] for row in rows if row["ai_calls"] is not None]
    return {"attempts": len(rows), "status": {status: sum(row["status"] == status for row in rows) for status in STATUSES},
            "accuracy": _accuracy(rows),
            "retry_rate": sum(value > 0 for value in retries) / len(retries) if retries else None,
            "capture": _times(rows, "capture_seconds"), "total": _times(rows, "total_seconds"),
            "photos": {"mean": mean(photos), "max": max(photos), "known": len(photos)} if photos else None,
            "ai_calls": {"mean": mean(calls), "sum": sum(calls), "known": len(calls)} if calls else None}


def _pair(rooms, first, second):
    """Only rooms where both methods gave a number. The others are counted, so that a method cannot win by failing."""
    both = [(methods[first], methods[second]) for methods in rooms.values() if first in methods and second in methods]
    done = [(a, b) for a, b in both if a["status"] == b["status"] == "ok"]
    errors = [(abs(a["estimate"] - a["manual_1"]), abs(b["estimate"] - b["manual_1"])) for a, b in done]
    result = {"rooms": len(done), "one_failed": len(both) - len(done), "one_missing": len(rooms) - len(both),
              "bands": dict(Counter(a["size_band"] for a, _ in done))}
    if errors:
        result.update(first_mae=mean(a for a, _ in errors), second_mae=mean(b for _, b in errors),
                      better=sum(b < a for a, b in errors), equal=sum(b == a for a, b in errors), worse=sum(b > a for a, b in errors))
    return result


def _targets(rooms, scans, pair):
    """Each target is met, not met or not enough data. Nothing is decided before every size of room has enough pairs."""
    missing = {band: PAIRS_IN_EACH_BAND - pair["bands"].get(band, 0) for band in BANDS
               if pair["bands"].get(band, 0) < PAIRS_IN_EACH_BAND}
    accuracy, capture = _accuracy(scans), [row["capture_seconds"] for row in scans]
    photos = [row["photos"] for row in scans]

    def verdict(known, reached):
        return "not enough data" if missing or not known else "met" if reached() else "not met"

    # B without any error cannot be improved by a quarter, so that target has no answer.
    improved = verdict(pair.get("first_mae"), lambda: pair["second_mae"] <= (1 - LOWER_MAE) * pair["first_mae"])
    if not missing and pair.get("first_mae") == 0:
        improved = "not applicable (B made no error)"
    known_capture = bool(capture) and None not in capture
    known_photos = bool(photos) and None not in photos
    too_many = any((number or 0) > MAX_PHOTOS for number in photos)  # one such scan already breaks the rule
    return {"missing_pairs": missing, "results": {
        "MAE at least 25% lower than B, same rooms": improved,
        "MAPE up to 5%": verdict(accuracy, lambda: accuracy["mape"] <= MAX_MAPE),
        "Capture usually up to 20 seconds (median)": verdict(known_capture, lambda: median(capture) <= MAX_CAPTURE_SECONDS),
        f"Never more than {MAX_PHOTOS} photos": "not met" if too_many else verdict(known_photos, lambda: max(photos) <= MAX_PHOTOS)}}


def evaluate_attempts(attempts):
    if not attempts:
        raise ValueError("Provide at least one attempt")
    unverified = {row["room_id"]: problem_of(row) for row in attempts if problem_of(row)}
    known = [row for row in attempts if row["room_id"] not in unverified]
    people, empty = [row for row in known if row["occupied"]], [row for row in known if not row["occupied"]]
    rooms = defaultdict(dict)
    for row in people:
        rooms[row["room_id"]][row["method"]] = row
    by_method = {method: [row for row in people if row["method"] == method] for method in METHODS}
    pairs = {f"{second} against {first}": _pair(rooms, first, second) for first, second in (("A", "B"), ("A", "C"), ("B", "C"))}
    return {"attempts": len(attempts), "rooms": len(rooms), "unverified": unverified,
            "unverified_rows": len(attempts) - len(known),
            "methods": {method: _method_report(rows) for method, rows in by_method.items() if rows},
            "bands": {band: {method: _accuracy([row for row in rows if row["size_band"] == band]) for method, rows in by_method.items()}
                      for band in BANDS},
            "empty": {method: {"attempts": len(rows), "said_zero": sum(row["estimate"] == 0 for row in rows),
                               "said_people": sum(bool(row["estimate"]) for row in rows),
                               "no_number": sum(row["status"] != "ok" for row in rows)}
                      for method in METHODS if (rows := [row for row in empty if row["method"] == method])},
            "failures": [row for row in attempts if row["status"] != "ok"],
            "pairs": pairs, "targets": _targets(rooms, by_method["C"], pairs["C against B"])}


def synthetic_attempts():
    """Invented numbers that show the shape of the report. They say nothing about any way of counting."""
    invented = [("example-1", "10-20", 14, 13, 15, 14), ("example-2", "25-40", 32, 34, 31, 29), ("example-3", "50-80", 61, 58, 63, None),
                ("example-4", "80+", 95, 95, 90, 100), ("example-5", "", 0, 0, 1, 0)]  # on purpose no method wins
    rows = []
    for room, band, people, *estimates in invented:
        for order, (method, estimate) in enumerate(zip(METHODS, estimates), 1):
            photos = {"A": 1, "B": 3, "C": 2}[method]
            rows.append({"room_id": room, "size_band": band, "occupied": people > 0, "manual_1": people, "manual_2": people, "order": order,
                         "method": method, "status": "incomplete" if estimate is None else "ok", "estimate": estimate,
                         "photos": photos, "retries": int(estimate is None), "capture_seconds": 6.0 * photos,
                         "total_seconds": 6.0 * photos + 10, "ai_calls": int(estimate is not None),
                         "lighting": "invented", "occlusion": "invented", "notes": "invented", "line": 0})
    return rows


# ---- The report on the screen ----
def _share(value):
    return "unknown" if value is None else f"{value:.1%}"


def _seconds(times, attempts):
    if not times:
        return "unknown"
    return f"median {times['median']:.1f} s, p90 {times['p90']:.1f} s" + _known(times, attempts)


def _known(values, attempts):
    return "" if values["known"] == attempts else f" (written in {values['known']} of {attempts} rows)"


def _print_accuracy(name, accuracy):
    if not accuracy:
        print(f"{name}: no finished estimate")
        return
    print(f"{name}: {accuracy['rooms']} room{'' if accuracy['rooms'] == 1 else 's'}, MAE {accuracy['mae']:.2f} people, bias {accuracy['bias']:+.2f}, "
          f"MAPE {_share(accuracy['mape'])}, exact {_share(accuracy['exact'])}, within two {_share(accuracy['within_two'])}")


def print_attempts(result):
    print(f"Attempts: {result['attempts']}. Rooms with people and two equal manual counts: {result['rooms']}")
    if result["unverified"]:
        print(f"\nUNVERIFIED, left out of every number below ({result['unverified_rows']} rows):")
        for room, problem in result["unverified"].items():
            print(f"  {room}: {problem}")
    for method, report in result["methods"].items():
        attempts, status = report["attempts"], report["status"]
        print()
        _print_accuracy(f"{method} ({METHODS[method]})", report["accuracy"])
        print(f"  Attempts {attempts}: {status['ok']} ok, {status['failed']} failed, {status['incomplete']} incomplete. "
              f"With a retry: {_share(report['retry_rate'])}")
        print(f"  Capture: {_seconds(report['capture'], attempts)}. Total: {_seconds(report['total'], attempts)}")
        photos, calls = report["photos"], report["ai_calls"]
        print("  Photos: " + (f"mean {photos['mean']:.1f}, most {photos['max']}{_known(photos, attempts)}" if photos else "unknown")
              + ". AI calls: " + (f"{calls['sum']} in all, mean {calls['mean']:.1f}{_known(calls, attempts)}" if calls else "unknown"))
    print("\nBy size of the room:")
    for band, methods in result["bands"].items():
        for method, accuracy in methods.items():
            if accuracy:
                _print_accuracy(f"  {band} {method}", accuracy)
    print("\nPaired comparison, only rooms where both methods gave a number:")
    for name, pair in result["pairs"].items():
        left_out = f"left out: {pair['one_failed']} where one failed, {pair['one_missing']} where one was not tried"
        if not pair["rooms"]:
            print(f"  {name}: no such room ({left_out})")
            continue
        print(f"  {name}: {pair['rooms']} rooms, MAE {pair['second_mae']:.2f} against {pair['first_mae']:.2f}, closer in {pair['better']}, "
              f"the same in {pair['equal']}, further in {pair['worse']} ({left_out})")
    if result["empty"]:
        print("\nEmpty rooms (in no other number):")
        for method, empty in result["empty"].items():
            print(f"  {method}: {empty['attempts']} attempts, said 0 in {empty['said_zero']}, said people in {empty['said_people']}, "
                  f"no number in {empty['no_number']}")
    print(f"\nFailed and incomplete attempts, in all rooms: {len(result['failures'])}")
    for row in result["failures"]:
        print(f"  {row['room_id']} {row['method']}: {row['status']}" + (f", {row['notes']}" if row["notes"] else ""))
    print("\nTargets of SmartScan (C):")
    for target, verdict in result["targets"]["results"].items():
        print(f"  {target}: {verdict}")
    lost = result["methods"].get("C", {"attempts": 0, "status": {"ok": 0}})
    print(f"  Read them together with the {lost['attempts'] - lost['status']['ok']} of {lost['attempts']} attempts of C that gave no number")
    missing = result["targets"]["missing_pairs"]
    if missing:
        print("  Pairs of B and C still needed: " + ", ".join(f"{number} in {band}" for band, number in missing.items()))


def print_rooms(rows, result):
    print(f"Matched observations: {len(rows)}")
    for key, name in (("single", "Front view"), ("three", "Three-view median")):
        print(f"{name}: MAE {result[key]['mae']:.2f} people, exact {result[key]['exact']:.1%}")
    print(f"Median error was smaller in {result['better']}, unchanged in {result['equal']}, "
          f"larger in {result['worse']}.")


def is_paired(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return next(csv.reader(stream), [])[:1] == ATTEMPT_HEADER[:1]


def main(arguments=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("csv", nargs="?", type=Path, help="CSV in one of the two formats. Without it: an invented example")
    parser.add_argument("--paired", action="store_true", help="without a file: show the invented example of A, B and C")
    args = parser.parse_args(arguments)
    try:
        if args.csv and is_paired(args.csv):
            print_attempts(evaluate_attempts(read_attempts(args.csv)))
        elif args.paired and not args.csv:
            print("*** SYNTHETIC EXAMPLE. EVERY NUMBER BELOW IS INVENTED. No model accuracy was measured. ***\n")
            print_attempts(evaluate_attempts(synthetic_attempts()))
            print("\n*** END OF THE SYNTHETIC EXAMPLE. Do not quote these numbers. The real accuracy is unknown. ***")
        else:
            rows = read_rows(args.csv) if args.csv else SYNTHETIC
            result = evaluate(rows)
            if not args.csv:
                print("Synthetic arithmetic example only. No model accuracy was measured.")
            print_rooms(rows, result)
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
