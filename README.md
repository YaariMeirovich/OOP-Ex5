# SmartClass Live

A web app for one whole lecture: check in, follow the slides, ask, vote, say what was not clear, and practice after class.
The lecturer uses a laptop and a projector, and students only need their phone (no app to install).

**Live site:** https://oop-ex5-production.up.railway.app

Ex5 (final project) – Introduction to Software Engineering
Yair Cohen ([@YairCohen3](https://github.com/YairCohen3)) & Yaari Meirovich ([@YaariMeirovich](https://github.com/YaariMeirovich))

[![The opening page](docs/screenshots/opening.png)](docs/screenshots/opening.png)

## The problem

In a large lecture the lecturer does not know who is lost. Students leave without a way to practice what they did not understand. Taking attendance wastes time and is easy to cheat, and slides, questions, polls and homework are in different places.

## Goals

1. **Show the lecturer what was not understood**, slide by slide, during the lecture and after it.
2. **Help the student close the gap**, with practice on the same slides.
3. **Take attendance quickly**, in a way that is harder to cheat.
4. **Keep it simple:** one place for the course, one thing at a time on the screen.

It continues our Ex2 project, [SmartClass](https://github.com/YairCohen3/OOP-Ex2). [What changed since Ex2](docs/history/changes-from-ex2.md).

## Features

1. **"I'm lost" (main idea)** – one press marks the slide, and a short note can say why. The lecturer sees how many students are lost, without names. After class, the slides are listed with the hardest first.
2. **Live slides** – every phone follows the lecturer's slide. After class the slides stay in the course.
3. **Attendance** – students scan a QR code that changes every 10 seconds. The lecturer counts the room, compares, approves and downloads an Excel file. Optionally, [one guided photo](docs/smartscan/how-it-works.md) gives an estimate: the frame is red with a reason until the picture is good, and Gemini marks everyone it counted.
4. **Questions and polls** – questions belong to a slide, and "Me too" replaces asking again. A poll can run twice, before and after a discussion.
5. **Practice** – Gemini writes questions from the slides and assignments. Students answer with a choice, code, text or a photo of the notebook, and can ask for a hint or chat with the AI.
6. **Homework** – students submit files or photos, or the lecturer imports an Excel file with links to their GitHub repositories. Gemini suggests feedback with quotes from the work, and the student sees it only after the lecturer approves and the due date passes. Students get updates by email.
7. **Course page and summary** – Gemini builds the course page from the syllabus and turns a lecture recording into a transcript and a summary that is checked against it. The lecturer can edit both.
8. **Admin portal** – one administrator manages institutions, lecturers and students. [Guide](docs/guides/admin-portal.md).

Everything works in English and Hebrew. Without a Gemini key everything except the AI works.

**Not included:** Moodle integration, ID numbers, face recognition and student rankings.

| Lecturer | Student |
|---|---|
| [![The lecturer's screen](docs/screenshots/lecturer.png)](docs/screenshots/lecturer.png) | <a href="docs/screenshots/student.png"><img src="docs/screenshots/student.png" alt="The student's phone" width="200"></a> |
| **After class: what was not understood** | **Practice** |
| [![Slides that were not understood](docs/screenshots/unclear.png)](docs/screenshots/unclear.png) | [![Practice questions](docs/screenshots/practice.png)](docs/screenshots/practice.png) |

## Try it

On the [live site](https://oop-ex5-production.up.railway.app), with test accounts and no password:

1. Press **Enter as a lecturer**, open the course and press **New lecture**.
2. Upload [examples/demo.pdf](examples/demo.pdf) and press **Start the lecture**.
3. On a phone or in a private window, open the same site and press **Enter as a student**.
4. Scan the QR or type the 8 digits under it. Then press **I'm lost** on a slide and look at the lecturer's screen.

All visitors share the test accounts, so please do not upload private files.

## Run it

You need Python 3.13 or 3.14. The demo needs no key and no account, and it does not touch your data.

```bash
git clone https://github.com/YaariMeirovich/OOP-Ex5.git
cd OOP-Ex5
python3 -m venv .venv                                     # Windows: py -m venv .venv
.venv/bin/python -m pip install -r requirements.txt       # Windows: .venv\Scripts\python
.venv/bin/python manage.py demo --with-students           # open http://localhost:8000
```

`--with-students` adds three invented students who check in, mark a slide and vote, so you can try it alone.
Settings, real phones, Docker and Railway are in [Running it](docs/guides/running.md).

**Tests**

```bash
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m playwright install chromium
.venv/bin/python -m pytest -q --ignore=tests/browser      # unit and API
.venv/bin/python -m pytest -q tests/browser               # browser
```

## Documents

| | |
|---|---|
| [SoW](docs/project/statement-of-work.md) | Goal, scope and milestones |
| [Technical Tools Report](docs/project/technical-tools-report.md) | Tools we tried and what we chose |
| [SRS](docs/project/srs.md) | Requirements |
| [Use Cases, Components & Architecture](docs/project/use-cases-and-components.md) | Client stories, use cases, how it is built and why |
| [Class & Sequence Diagrams](docs/project/class-and-sequence-diagrams.md) | Low-level design |
| [Traceability](docs/project/traceability.md) | From each requirement to its code and tests |
| [Testing Strategy](docs/project/testing-strategy.md) | How we test, results, known limits |
| [Demo script](docs/guides/demo-script.md) | The 10-minute demo |

The guides, the guided photo and the history of our decisions are in the [full list of documents](docs/README.md).

## Folders

| Folder | Content |
|---|---|
| `backend/` | The server: FastAPI and SQLite, one package for each area |
| `frontend/` | The pages: HTML, CSS and plain JavaScript |
| `tests/` | Unit and API tests, and browser tests in `tests/browser/` |
| `tools/` | The demo, the load test and other commands of `manage.py` |
| `docs/` | The project documents |
| `examples/`, `institution/` | Example slides and courses, and lists of people |

## Results

All 938 unit and API tests pass (31 December 2026), and a load test with 100 students in one lecture lost no message. [All results](docs/project/testing-strategy.md#results).

Main things we learned:
- Fewer features are better. We built many, saw that a new user got lost, and took the less important ones out.
- The AI can be wrong or busy, so the lecturer always has the final word and the app never makes up a result.
- The live lecture needs a WebSocket. In Ex2 a screen could be up to 5 seconds late.

**Known limits:** the QR makes cheating harder but does not prove presence. We did not measure how accurate the photo count is. Real phones on a class network and a real class were not tested yet. The server is built for a class, not for a whole university. [All known limits](docs/project/testing-strategy.md#known-limits).

We used AI coding agents (Claude) for proposals, code, tests, reviews and documents.
