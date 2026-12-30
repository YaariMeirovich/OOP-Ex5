"""How far is the photo count from the truth? Runs the real count of the site on photos whose number of people is known.

    python manage.py evaluate-counts FOLDER --limit 50

The folder is one of these:
  a dataset in the Pascal VOC form, such as SCUT-HEAD: Annotations/*.xml with one <object> for each head, and JPEGImages/
  your own photos with a file labels.csv: image,people

It needs GEMINI_API_KEY, and every photo is one paid question to Gemini. The answers are saved after each photo, so a run that
stopped goes on from the same place. Use another --results file after a change of the prompt or the model.
"""
import argparse
import csv
import os
import random
import re
import sys
from pathlib import Path
from statistics import mean, median

ENDINGS = (".jpg", ".jpeg", ".png", ".webp")
SIZES = ((0, 20), (21, 50), (51, 100), (101, 10_000))
HEADER = ["image", "people", "estimate"]
SEED = 5  # the same photos in every run, so two versions can be compared


def read_dataset(folder: Path) -> list[tuple[Path, int]]:
    """(photo, the true number of people)"""
    labels = folder / "labels.csv"
    if labels.is_file():
        with labels.open(encoding="utf-8-sig", newline="") as stream:
            rows = [(folder / row["image"].strip(), int(row["people"])) for row in csv.DictReader(stream)]
    else:
        rows = []
        for note in sorted((folder / "Annotations").glob("*.xml")):
            text = note.read_text(encoding="utf-8", errors="replace")  # only counted, so no XML of a stranger is run through a parser
            photo = next((path for ending in ENDINGS if (path := folder / "JPEGImages" / (note.stem + ending)).is_file()), None)
            if photo:
                rows.append((photo, len(re.findall(r"<object>", text))))
    missing = [str(photo) for photo, _ in rows if not photo.is_file()]
    if missing:
        raise ValueError(f"{len(missing)} photos are missing, the first is {missing[0]}")
    if not rows:
        raise ValueError("No labelled photos here. Expected labels.csv, or Annotations and JPEGImages")
    return rows


def sample(rows: list, limit: int) -> list:
    return rows if len(rows) <= limit else random.Random(SEED).sample(rows, limit)


def read_results(path: Path) -> dict[str, int | None]:
    """photo -> estimate, or None when the count failed."""
    if not path.is_file():
        return {}
    with path.open(encoding="utf-8", newline="") as stream:
        return {row["image"]: int(row["estimate"]) if row["estimate"] else None for row in csv.DictReader(stream)}


def run(rows, results: Path, count) -> list[tuple[int, int | None]]:
    """Counts what is not in the results yet. Returns (truth, estimate) for all the rows."""
    known, new = read_results(results), not results.is_file()
    with results.open("a", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        if new:
            writer.writerow(HEADER)
        for number, (photo, people) in enumerate(rows, 1):
            if known.get(photo.name) is None:  # a photo that failed is tried again
                known[photo.name] = count(photo)
                writer.writerow([photo.name, people, "" if known[photo.name] is None else known[photo.name]])
                stream.flush()
            print(f"{number}/{len(rows)}  {photo.name}: {people} people, estimate {known[photo.name]}", flush=True)
    return [(people, known[photo.name]) for photo, people in rows]


def numbers(pairs) -> dict | None:
    errors = [(estimate - people, people) for people, estimate in pairs if estimate is not None]
    if not errors:
        return None
    shares = [abs(error) / people for error, people in errors if people]
    return {"photos": len(errors), "mae": mean(abs(error) for error, _ in errors), "bias": mean(error for error, _ in errors),
            "mape": mean(shares) if shares else 0, "median": median(abs(error) for error, _ in errors),
            "near": sum(abs(error) <= max(1, people * .1) for error, people in errors) / len(errors)}


def report(pairs) -> str:
    lines = [f"{'People':>10} {'Photos':>7} {'Mean error':>11} {'Median':>7} {'In %':>6} {'Bias':>7} {'Within 10%':>11}"]
    groups = [("all", pairs)] + [(f"{low}-{high}" if high < 10_000 else f"over {low - 1}", [pair for pair in pairs if low <= pair[0] <= high]) for low, high in SIZES]
    for name, group in groups:
        if found := numbers(group):
            lines.append(f"{name:>10} {found['photos']:>7} {found['mae']:>11.1f} {found['median']:>7.1f} {found['mape']:>6.0%} {found['bias']:>+7.1f} {found['near']:>11.0%}")
    failed = sum(estimate is None for _, estimate in pairs)
    lines.append(f"\nNo answer: {failed} of {len(pairs)}. Bias: a minus means that people are missed.")
    return "\n".join(lines)


def count_with_gemini(photo: Path) -> int | None:
    from fastapi import HTTPException

    from backend.classroom import count
    from backend.services import pictures
    try:
        with photo.open("rb") as stream:
            return len(count.ask_gemini(pictures.for_gemini(stream, count.SIDE)))
    except HTTPException:
        return None


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--limit", type=int, default=50, help="how many photos, chosen at random but the same ones each time")
    parser.add_argument("--results", type=Path, default=Path("count-results.csv"))
    options = parser.parse_args()
    try:
        rows = sample(read_dataset(options.folder), options.limit)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))
    os.environ["DEMO"] = ""  # the demo ignores keys, and this is the moment to use one
    from backend.services import ai
    if not ai.ready():
        sys.exit("Set GEMINI_API_KEY first. Every photo is one question to Gemini, and Google may charge for it.")
    print(report(run(rows, options.results, count_with_gemini)))


if __name__ == "__main__":
    main()
