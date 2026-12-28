# Is SmartScan more accurate? How to find out

**Today the answer is: unknown.** Nobody has measured SmartScan in a real classroom. This page is the plan for measuring it, and [tools/evaluate_counts.py](../tools/evaluate_counts.py) does the arithmetic, offline and without any AI.

## What we compare

| Method | What you do | Number that goes in the table |
|---|---|---|
| **A** | One regular photo from the front, sent as one photo | The estimate |
| **B** | Three regular photos (front, left, right), each of the whole class, sent together | The median |
| **C** | [SmartScan](smartscan.md), one to four photos that it took by itself, sent together | The one estimate |

All three use the same server and the same Gemini model. The question is not the same: A and B get a number for each photo, and C gets one number for all its photos. So the comparison is about the whole way, and not only about how the photos are taken.

**Targets, written before measuring:**
- On the same rooms, the average error (MAE) of C is at least 25% lower than that of B. When B makes no error at all, this target has no answer.
- The average error of C is up to 5% of the people in the room (MAPE).
- Capture with C usually takes up to 20 seconds. We read "usually" as the median.
- C never uses more than 4 photos.

A target gets an answer only after **10 pairs of B and C in each size**: 10-20, 25-40, 50-80 and more than 80 people. Before that the tool prints "not enough data". A scan with more than 4 photos breaks the last rule at once. Ten pairs in a size is a small sample, so even "met" describes these rooms and is not a proof for every room.

## Before you start

1. **Permission.** Get permission for the photos from the institution, in the way it requires, and tell the class what is photographed, why, and that the photos go to Google. Whoever does not agree is not in the picture. No minors.
2. **A paid key.** Do not use an unpaid Gemini key for pictures of people. See [What happens at Google](smartscan.md#what-happens-at-google).
3. **Keep numbers, not pictures.** Delete the photos from the phone after each room. In the table use a room number such as `r01`, never a name of a person, a course or a lecturer.
4. **Copy the template** [examples/smartscan-evaluation.example.csv](../examples/smartscan-evaluation.example.csv) to a new name. Git ignores other `*.csv` files, so your table is not published by mistake.

## In each room

1. **Two people count, separately.** Each walks along the rows and writes the number of everybody in the seating area, without telling the other. Neither of them looks at an estimate first. If the numbers differ, both count again once, separately. If they still differ, write both: the tool reports the room as unverified and leaves it out.
2. **Decide who is in the count before the first photo.** Everybody in the seating area counts. The lecturer, the two counters and the person with the phone do not, and they stay out of the picture.
3. **Random order.** For each room draw the order of A, B and C, for example with three slips of paper, and write it in `order`. Otherwise the last method always gets the most practised hand and the most tired class.
4. **Nobody comes in or leaves between the first photo and the last.** If somebody does, count again and take all three again.
5. **One phone, one person** for all three methods of a room.
6. **Use a stopwatch.** `capture_seconds` starts when the camera opens and stops at the last photo. `total_seconds` stops when the estimate is on the screen.
7. **Do not repeat because the number looks wrong.** Repeat only when the app or the photo failed, and write it in `retries`.

Try a few rooms with difficult light, and rooms where people hide each other. **Empty rooms** are useful too: the right answer is 0. The tool shows them separately, because a percentage of zero does not exist.

## Filling in the table

One row for each method in each room, so three rows for a room.

| Column | What to write |
|---|---|
| `room_id` | The same code in all rows of one room and one moment. The same room on another day is a new code |
| `size_band` | `10-20`, `25-40`, `50-80` or `80+`. Exactly 80 people belong to `50-80`. `other` for a size between them, such as 22. Leave empty for an empty room |
| `occupied` | `yes`, or `no` for an empty room |
| `manual_1`, `manual_2` | The two separate counts |
| `order` | 1, 2 or 3: when this method was used in the room |
| `method` | `A`, `B` or `C` |
| `status` | `ok`: there is an estimate. `failed`: the app, the camera or Gemini gave no number. `incomplete`: you stopped, for example because the lecture began |
| `estimate` | The number, only when the status is `ok`. Two regular photos can give a half, such as 18.5 |
| `photos` | How many photos were sent. For a failure: how many were taken |
| `retries` | How many times you had to begin again |
| `capture_seconds`, `total_seconds` | From the stopwatch. For a failure: the time until you gave up |
| `ai_calls` | How many times you pressed the button that sends the photos. The server may repeat a call by itself when Google is busy, and that is not visible here |
| `lighting`, `occlusion` | A word or two: `bright window`, `dark`, `back rows hidden`. No fixed list |
| `notes` | For a failure: what happened, in the words on the screen |

**Write down every failure.** A method that gives up in the difficult rooms looks accurate if only its successes are written. A failed row stays in the table with its status and time, and with an empty estimate. An empty cell means "not written down" and is never read as zero.

```powershell
.venv\Scripts\python manage.py evaluate-counts my-rooms.csv
.venv\Scripts\python manage.py evaluate-counts --paired      # what the report looks like, with invented numbers
```

## Reading the report

- **MAE**: by how many people the estimate is wrong on average. **Bias**: the same with its sign, so a minus means that people are missed. **MAPE**: the average error as a share of the people in the room. **Exact** and **within two**: how often.
- **p90**: nine out of ten attempts took this long or less.
- **Paired comparison** uses only rooms where both methods gave a number, and says how many rooms were left out because one of them failed. Read both numbers.
- **Unverified** rooms and **failures** are listed by name, and never dropped silently.

If you change the guide, the model or the question to Gemini, start a new table. The numbers belong to the version that was measured, so write its commit, the Gemini model and the phone beside the results.

The older format, `manual,front,left,right` with one row for a room, still works with the same command. It compares only the front photo with the median of three.
