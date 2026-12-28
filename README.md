# SmartClass Live

One place for a whole lecture: check in, follow the slides, ask, vote, say what was not clear, and practise after class.
The lecturer uses a laptop and a projector. Students only need a phone browser, with no app to install.

Ex5 (final project) – Introduction to Software Engineering
Yair Cohen ([@YairCohen3](https://github.com/YairCohen3)) & Yaari Meirovich ([@YaariMeirovich](https://github.com/YaariMeirovich))

It continues our Ex2 project, [SmartClass](https://github.com/YairCohen3/OOP-Ex2): same workflow, with a new light look that shows one thing at a time. The Ex2 look is still there, [one command away](docs/running.md#three-looks).

## Try it now

**On your own computer:** [three commands](#run-it), no key and no account.

**Online:** <https://oop-ex5-production.up.railway.app>. It runs the newest version of `main`.

1. Press **Enter as a lecturer**, open the course and press **Start new lecture**.
2. On a phone, or in a private window, open the same site and press **Enter as a student**.
3. The student opens the live lecture and checks in with the QR or its 8 digits.

**The idea in two minutes, alone.** After the [installation](#run-it), one command opens the demo with three invented students who react to you:

```powershell
.venv\Scripts\python manage.py demo --with-students
```

On macOS and Linux: `.venv/bin/python manage.py demo --with-students`.

1. Press **Enter as a lecturer**, open the course and press **Start new lecture**. The three students check in.
2. Upload [examples/demo.pdf](examples/demo.pdf), a short lesson about a stack ([in Hebrew](examples/demo-he.pdf)), and move to slide 2. The page says how many students did not understand the slide.
3. Open **Polls** and ask a question. The students vote.
4. Press **End lecture**. **Not understood** shows the slides that students marked, with their notes and without names.
5. In a private window press **Enter as a student** and open the course: the slides are still there, and **Practice** has questions to answer.

The invented students show how the page works and prove nothing about learning. With real people, everyone needs a separate browser or a [real phone](docs/running.md#use-real-phones), because the private windows of one browser share one account.

The course also holds two finished lectures, four practice questions and a course page.

These are test accounts with invented names. Online they are shared by all visitors, and they can do everything that a real account can. They need no code, the amounts have a [high limit](docs/running.md#railway), and real people cannot be added to their courses.

## Screenshots

[![Opening page: enter as a lecturer or as a student](docs/screenshots/opening.png)](docs/screenshots/opening.png)

| Lecturer | Student |
|---|---|
| [![Lecturer screen](docs/screenshots/lecturer.png)](docs/screenshots/lecturer.png) | [![Student screen](docs/screenshots/student.png)](docs/screenshots/student.png) |
| **Projector** | **Student, Hebrew** |
| [![Projector window](docs/screenshots/projector.png)](docs/screenshots/projector.png) | [![Student screen in Hebrew](docs/screenshots/student-he.png)](docs/screenshots/student-he.png) |
| **After class: what was not understood** | **Practice** |
| [![What was not understood, by slide](docs/screenshots/unclear.png)](docs/screenshots/unclear.png) | [![Practice questions](docs/screenshots/practice.png)](docs/screenshots/practice.png) |
| **Admin portal** | **Admin portal, Hebrew** |
| [![Admin portal](docs/screenshots/admin.png)](docs/screenshots/admin.png) | [![Admin portal in Hebrew](docs/screenshots/admin-he.png)](docs/screenshots/admin-he.png) |

## The problem

In a large lecture the lecturer does not know who is lost, and students leave without the slides and without a way to practise. Attendance costs time and is easy to cheat. Questions, polls, slides and homework live in different places.

**Our idea:** one simple place for the lecture. A student needs one press to say "I'm lost" and a few words to say why. After class the lecturer sees which slides were not understood, and the student practises on the same slides.

## What it does

1. **Attendance** – students scan a QR code that changes every 10 seconds, or type its 8 digits. The lecturer counts the room, or takes up to three photos from different sides and gets an estimate of **how many** people are there. [SmartScan](docs/smartscan.md) is a guided camera that helps to take these photos. Then the lecturer approves and downloads Excel or CSV. A student at home, late or without a phone is a decision of the lecturer.
2. **Slides on every screen** – phones follow the lecturer's slide, and only the lecturer moves the slides during class. A student can open the slide on the whole screen, and the lecturer can replace the file. After class the slides stay in the course and everybody moves freely. **New lecture** always opens in preparation, with its slides and polls, and only the lecturer sees it. When the lecturer starts it, it opens by itself on the screens of the students who are in the app.
3. **"I'm lost"** – one press marks the slide, and a note can say what was not clear. The lecturer sees the number and the notes, without names. After class the student finds the marked slides again, and the practice starts from them.
4. **Questions and polls** – questions belong to a slide, and "Me too" replaces asking again. A question can be voted on twice, before and after a talk with a classmate. A student sees the results only after voting. A poll that was prepared before class opens with one press.
5. **After class** – "What was not understood" opens by itself. It shows the slides that students marked, with the percentage of the class, the hardest first. Every tab says its result before it is opened: not understood, summary, questions, polls and attendance. With a Gemini key the notes and questions are also grouped into topics. The lecture has a summary that the lecturer can write or edit.
6. **Practice** – Gemini writes questions from the slides and the assignments. It is for students only. Practice and assignments are in the page of the course. The topics that the student marked wait there: practise one, or mark it as understood. Whoever is stuck on a question asks for a hint. The way to answer fits the question: choose, a code window, or a text field that also takes a photo of the notebook or a screenshot. Math questions add buttons for signs. Beside the questions there is a **chat with the AI**: the student asks anything that is not clear, and gets an answer from the slides of the course.
7. **Assignments** – students submit files or photos of the notebook, Gemini can suggest feedback, and the lecturer decides. The lecturer can ask for a revision with a short checklist. The home page lists what is still open and until when. Only the lecturer sees who submitted, who did not and what waits for a grade, and downloads the grades to Excel.
8. **Course page** – the lecturer chooses the syllabus file, and the app takes out only what is about the course: schedule, grades, books, contact. Students see it after the lecturer reads and publishes it.
9. **Joining** – the lecturer sends one invitation link to the class, and a student who opens it and signs in is in the course. The link can be replaced or turned off. The lecturer can also paste email addresses. Whoever has no account yet joins at the first sign-in. An email that could not be added stays on the screen with the reason.

10. **Admin portal** – one administrator adds institutions, lecturers and students in the browser, one by one or from a CSV file, and disables or brings back a person. Everybody else is refused. [The guide](docs/admin-guide.md), with a short part in Hebrew.

A new student or lecturer is offered a **quick tour** of about a minute, each about their own side. It shows the real screens with a sample course that exists only in the page, and it is always under **Help**.

Beside the title of every area stands a **?**. It says in a few lines what the place is and what can be done there, with a made-up example to try, such as an assignment that is handed in and graded. Students and lecturers each read about their own side.

Everything works in **English and Hebrew** (right to left), on desktop and phone. Without a Gemini key everything except the AI parts works, and the page says what is missing.

## What is new compared with Ex2

| Ex2 | SmartClass Live |
|---|---|
| Identity sent as an email in the URL | One-time code, signed session cookie, checked by the server on every request |
| Anybody could read the current QR code from the server | Only the lecturer's screen receives it |
| Screens refresh every 5 seconds | A WebSocket moves slides, polls, questions and "I'm lost", and reconnects by itself |
| No slides | PDF / PowerPoint slides that every phone follows |
| A confusing slide stays confusing | One press and a short note. After class the lecturer sees the slides that were not understood |
| One photo decides the count | The lecturer's own headcount decides. Photos are optional advice |
| A student who could not scan was simply absent | At home, late or without a phone: the lecturer decides, and the report says which |
| Nothing to practise with | Practice questions from the slides and the assignments |
| No page about the course | A course page made from the syllabus |

The full comparison, with the reason and the limit of every addition, is in [Ideas](docs/ideas.md).

**Not included:** Moodle, ID numbers, face recognition, student rankings, a Zoom window inside the app.

## Run it

We tested with Python 3.14. The demo needs no key and no account.

**Windows (PowerShell)**
```powershell
git clone https://github.com/YaariMeirovich/OOP-Ex5.git
cd OOP-Ex5
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python manage.py demo
```

**macOS / Linux**
```bash
git clone https://github.com/YaariMeirovich/OOP-Ex5.git
cd OOP-Ex5
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python manage.py demo
```

Open <http://localhost:8000> and press **Enter as a lecturer** or **Enter as a student**. Use a private window for the second role.

The last command opens a ready-made course: two finished lectures with slides that students marked as not clear, practice questions of every kind, homework and a course page. It uses a new temporary folder and deletes it when you press Ctrl+C, so **your own data is never opened**. `--with-students` adds three invented students who check in, mark slide 2 as not clear, vote and ask. `--language he` opens the same course in Hebrew, with Hebrew names, texts and slides. `--admin` also opens the admin portal, for `admin@example.com`. `--theme classic` starts in the Ex2 look, `--port 8080` uses another port. To keep your data between runs, see [Running it](docs/running.md).

### Demo accounts

| Role | Email |
|---|---|
| Lecturer | `lecturer@example.com` |
| Students | `student@example.com`, `student2@example.com`, `student3@example.com` |

In demo mode the code appears on the login page. All the accounts are in the course `CRS-101`. [examples/demo.pdf](examples/demo.pdf) is a small deck about a stack to upload, and [examples/demo-he.pdf](examples/demo-he.pdf) is the same deck in Hebrew.

### More commands

| Command | What it does |
|---|---|
| `python manage.py theme future` | Switches the look: `light` (default), `future` or `classic` |
| `python manage.py members init` | Creates two empty lists, for lecturers and for students |
| `python manage.py members preview` | Compares the accounts with your lists. Then `members apply` |
| `python manage.py roster FILE.csv` | Fills people, courses and enrollments from one file |
| `python manage.py load-test` | Runs 100 students in one lecture |

On Windows write `.venv\Scripts\python` instead of `python`. `python manage.py` shows the whole list.

## Who can sign in

By default, only people you listed. The easy way is the [admin portal](docs/admin-guide.md): the administrator adds people in the browser. The other way is files: `members init` creates `institution/lecturers.csv` and `institution/students.csv`. Write the people there, look with `members preview`, and change with `members apply`, here or on a server. A person you remove cannot sign in, and all history stays. Two optional settings open more: students with a real email can create an account, and visitors can use fictional test accounts. The [guide](institution/README.md) has the details.

## Put it online

The repository runs on Railway from its `Dockerfile`, with a volume at `/data`. Follow [Railway](docs/running.md#railway). Visitors can try fictional test accounts without a code when you allow it.

## Where things are

| Folder | Content |
|---|---|
| `backend/` | The server, one package for each area: `core`, `accounts`, `admin`, `courses`, `classroom`, `homework`, `learning`, `services` |
| `frontend/` | The pages, `css/`, `js/` with the Hebrew texts in `js/i18n/`, and the libraries in `vendor/` |
| `institution/` | Your lists of people, with examples |
| `examples/` | The demo course and a small deck to upload, in English and in Hebrew |
| `tools/` | The demo, the load test and the start of the container |
| `tests/` | API tests, and browser tests in `tests/browser/` |
| `docs/` | The project documents |

## Tests

No activation is needed. On macOS and Linux write `.venv/bin/python` instead.

```powershell
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m playwright install chromium
.venv\Scripts\python -m pytest -q --ignore=tests/browser    # unit and API
.venv\Scripts\python -m pytest -q tests/browser             # English, Hebrew, desktop, phone, QR (other looks: $env:TEST_THEME = "future" or "classic")
.venv\Scripts\python manage.py load-test                           # 100 students in one lecture
.venv\Scripts\python manage.py evaluate-counts                     # arithmetic example for photo counts, no AI
```

[GitHub Actions](.github/workflows/tests.yml) is configured to run the API tests, the browser tests in all three looks and the load test, and to build the Docker image, on every push to `main`. Tests never call email, Gemini or Zoom.

The results, the bugs we found and the demo script are in the [Testing Strategy](docs/testing-strategy.md#results). In short: they pass in all three looks, except one browser test that sometimes fails and is described there.

## Known limits

- **One worker and SQLite.** Live rooms are in the memory of one process. Enough for a class, not for a whole university.
- **The QR does not prove presence.** A code works for up to 20 seconds, so it limits sharing. That is why the lecturer counts the room.
- **"Names are not shown" is not full anonymity.** In a very small class the lecturer can guess who marked a slide.
- **The app does not measure learning.** Numbers describe answers, not knowledge.
- **Photo counts are an estimate**, and we never measured how accurate Gemini is, with or without SmartScan. SmartScan was not tried on a real phone or in a real class yet.
- Gemini was tried once on the live site ([what we saw](docs/testing-strategy.md#one-trial-with-the-real-gemini)). That is not a measure of accuracy. Email and Zoom were not tested with the real services, and no real class has used the app yet.

[All known limits](docs/testing-strategy.md#known-limits)

## Documents

| | |
|---|---|
| [Running it](docs/running.md) | Phones, looks, settings, Docker, Railway |
| [SmartScan](docs/smartscan.md) | The guided camera for the photo estimate: how it works, privacy, short guide in Hebrew, turning it off. [The model](docs/smartscan-model.md), [how to measure it](docs/smartscan-evaluation.md) |
| [Admin portal guide](docs/admin-guide.md) | Short guide in Hebrew, settings, who can sign in, turning it on safely |
| [SoW](docs/statement-of-work.md) | Goal, scope and milestones |
| [Technical Tools Report](docs/technical-tools-report.md) | Tools we tried and what we chose |
| [SRS](docs/srs.md) | Requirements and how each one is checked |
| [Use Cases & Components](docs/use-cases-and-components.md) | Client stories, use cases, main components |
| [Class & Sequence Diagrams](docs/class-and-sequence-diagrams.md) | Low-level design |
| [Testing Strategy](docs/testing-strategy.md) | How we test, results, demo script |
| [How the features were chosen](docs/selection.md) | 21 ideas, the scores of simulated judges, and what was built |
| [Ideas](docs/ideas.md) | Every addition to Ex2, ideas we considered and why we rejected some |
