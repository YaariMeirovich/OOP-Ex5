# How accurate is the photo count, and can we train it?

**Today we do not know how accurate it is.** This page says how to measure it with a dataset, and what training could and could not do.

## Two models, and what a dataset does for each

| | Gemini | YOLOX-Nano |
|---|---|---|
| What it does here | Marks the heads that are counted | Runs on the phone and sees if somebody is cut off. It never counts |
| Whose is it | Google's. We send a question and get an answer | An open model. Its file is in [our repository](../../frontend/vendor/yolox/README.md) |
| Can we train it | Not through the Gemini API. [Google says](https://ai.google.dev/gemini-api/docs/model-tuning) that it offers no model for tuning there, only in its paid cloud platform | Yes, with a dataset, PyTorch and a graphics card, and then a new file replaces the old one |
| What a dataset is good for | **Measuring** the count, and choosing between two versions of our question | Training it to find small heads, and measuring it |

So the first step with a dataset is to **measure**. Without a number nobody can say that training, or any other change, helped.

**When would training be worth it?** If the measurement shows that Gemini misses many people in the back rows. Then YOLOX-Nano could be trained on heads instead of whole people, and even count on the device without Google. This is a project of its own, with a graphics card and a new measurement at the end.

## Measuring with a dataset

[SCUT-HEAD](https://github.com/HCIILAB/SCUT-HEAD-Dataset-Release) fits well: part A has 2,000 pictures from classrooms of a university, with every head marked. Read its terms before you use it.

1. Download part A and unpack it. The folder has `Annotations` and `JPEGImages`.
2. Set `GEMINI_API_KEY`. Every photo is one question, and Google may charge for it, so start with 50.
3. Run it. The same 50 photos are chosen every time.

```bash
# Windows: .venv\Scripts\python
.venv/bin/python manage.py evaluate-counts path/to/SCUT_HEAD_Part_A --limit 50 --results before.csv
```

The tool uses the same code and the same question as the site. It saves every answer at once, so a run that stopped goes on from there.

**Your own photos** work too: a folder with the photos and a file `labels.csv` with the columns `image,people`. Get permission from the institution and from the class, do not photograph minors, and delete the photos afterwards.

## Reading the report

- **Mean error:** by how many people the count is wrong on average.
- **In %:** the same, as a share of the people in the picture.
- **Bias:** a minus means that people are missed, a plus that too many are counted.
- **Within 10%:** how many photos were almost right.

Look at each size of class apart. A good average can hide large classes that are far off.

## Trying to improve it

1. Measure, and keep the file (`before.csv`).
2. Change **one** thing in [count.py](../../backend/classroom/count.py): the question (`PROMPT`), the size of the picture (`SIDE`), or the model (`GEMINI_MODEL`).
3. Measure again on the same photos, into another file.
4. Keep the change only if the error is smaller. At the end check once on other photos (a larger `--limit`), because it is easy to fit a question to 50 photos.

Pictures of surveillance cameras are not photos of a phone from the front of the room. A good result there is a good sign, and not a proof for our class.
