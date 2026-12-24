"""Compare two counting rules on matched numeric observations, entirely offline."""
import argparse
import csv
from pathlib import Path
from statistics import mean, median

HEADER = ["manual", "front", "left", "right"]
SYNTHETIC = [(10, 8, 10, 11), (20, 20, 18, 19), (30, 30, 30, 33), (9, 6, 7, 8)]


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


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", nargs="?", type=Path, help="CSV with columns manual,front,left,right")
    args = parser.parse_args()
    try:
        rows = read_rows(args.csv) if args.csv else SYNTHETIC
        result = evaluate(rows)
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))
    if not args.csv:
        print("Synthetic arithmetic example only. No model accuracy was measured.")
    print(f"Matched observations: {len(rows)}")
    for key, name in (("single", "Front view"), ("three", "Three-view median")):
        print(f"{name}: MAE {result[key]['mae']:.2f} people, exact {result[key]['exact']:.1%}")
    print(f"Median error was smaller in {result['better']}, unchanged in {result['equal']}, "
          f"larger in {result['worse']}.")
