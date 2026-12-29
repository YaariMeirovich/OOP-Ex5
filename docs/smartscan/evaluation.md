# Is SmartScan more accurate? How to find out

**Today we do not know.** Nobody has measured [SmartScan](how-it-works.md) in a real classroom. This page is the plan, and [tools/evaluate_counts.py](../../tools/evaluate_counts.py) does the arithmetic, without AI.

## What we compare

| Method | What you do | Number in the table |
|---|---|---|
| **A** | One regular photo from the front | The estimate |
| **B** | Three regular photos (front, left, right), each of the whole class, sent together | The median |
| **C** | SmartScan, one to four photos | The one estimate |

**Targets, written before measuring:**

- The average error (MAE) of C is at least 25% lower than that of B, on the same rooms.
- The average error of C is at most 5% of the people in the room (MAPE).
- The median capture time of C is at most 20 seconds.
- C never uses more than 4 photos.

The tool answers only after **10 pairs of B and C in each size**: 10-20, 25-40, 50-80 and more than 80 people. This is a small sample, so even "met" is not a proof for every room.

## Before you start

1. **Permission.** Get it from the institution, and tell the class what is photographed, why, and that the photos go to Google. Whoever does not agree is not in the picture. Do not photograph minors.
2. **A paid key.** [Why](how-it-works.md#what-happens-at-google).
3. **Keep numbers, not pictures.** Delete the photos after each room, and write a room number such as `r01`, never a name.
4. **Copy the [template](../../examples/smartscan-evaluation.example.csv)** to a new name. Git ignores your copy.

## In each room

1. **Two people count separately,** before they see an estimate. If the numbers differ, both count again once. If they still differ, write both, and the tool leaves the room out.
2. **Everybody in the seating area counts.** The lecturer, the two counters and the person with the phone stay out of the picture.
3. **Draw the order of A, B and C,** so that no method always comes last.
4. **Nobody comes in or leaves** between the first photo and the last. If somebody does, start the room again.
5. **One person with one phone** takes all the photos of a room.
6. **Use a stopwatch,** from the moment the camera opens.
7. **Do not repeat because the number looks wrong.** Repeat only when the app or the photo failed.

Include rooms with difficult light and rooms where people hide each other. An empty room is useful too: the right answer is 0.

## Filling in the table

Write one row for each method in each room.

| Column | What to write |
|---|---|
| `room_id` | The same code in all rows of one room and one moment |
| `size_band` | `10-20`, `25-40`, `50-80`, `80+`, or `other` for a size between them. Empty for an empty room |
| `occupied` | `yes`, or `no` for an empty room |
| `manual_1`, `manual_2` | The two separate counts |
| `order` | 1, 2 or 3: when this method was used |
| `method` | `A`, `B` or `C` |
| `status` | `ok`, `failed` (no number came), or `incomplete` (you stopped) |
| `estimate` | The number, only when the status is `ok` |
| `photos` | How many photos were sent, or taken before a failure |
| `retries` | How many times you started again |
| `capture_seconds`, `total_seconds` | Until the last photo, and until the estimate or the failure |
| `ai_calls` | How many times you sent the photos |
| `lighting`, `occlusion` | A word or two, such as `dark` or `back rows hidden` |
| `notes` | For a failure: the words on the screen |

**Write down every failure.** Otherwise a method that gives up in difficult rooms looks accurate. An empty cell means "not written down", never zero.

```bash
# Windows: .venv\Scripts\python
.venv/bin/python manage.py evaluate-counts my-rooms.csv
.venv/bin/python manage.py evaluate-counts --paired      # an example report, with invented numbers
```

## Reading the report

- **MAE** is by how many people the estimate is wrong on average. **MAPE** is the same as a share of the people in the room.
- **Bias** shows the direction: a minus means that people are missed.
- **p90** is the time that nine out of ten attempts did not pass.
- **Paired comparison** uses only rooms where both methods gave a number. Read it together with the number of rooms that were left out.

If the guide, the model or the question to Gemini changes, start a new table. Write the commit, the Gemini model and the phone beside the results.
