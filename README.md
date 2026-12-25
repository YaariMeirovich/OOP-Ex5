# SmartClass Live

A web app for the whole life of a lecture: prepare, attend, follow, practise, improve, and plan the next class.
The lecturer uses a laptop and a projector. Students only need a phone browser, with no app to install.

Ex5 (final project) – Introduction to Software Engineering
Yair Cohen ([@YairCohen3](https://github.com/YairCohen3)) & Yaari Meirovich ([@YaariMeirovich](https://github.com/YaariMeirovich))

It continues our Ex2 project, [SmartClass](https://github.com/YairCohen3/OOP-Ex2): same workflow, with a new light look that shows the next step on every page. The Ex2 look is still there, [one command away](docs/running.md#three-looks).

## Try it now

**On your own computer:** [three commands](#run-it), no key and no account. It opens the version described here.

**Online:** <https://oop-ex5-production.up.railway.app>. It runs the version that was last published, so a feature described here can be missing there until the next release.

1. Press **Enter as a lecturer**, open the course and press **Start new lecture**.
2. On a phone, or in a private window, open the same site and press **Enter as a student**.
3. The student opens the live lecture and checks in with the QR or its 8 digits.

The course already holds two finished lectures. **Next class** on the lecturer's page shows the main idea: a topic that three students found hard, how it came back, and the result.

These are test accounts with invented names. Online they are shared by all visitors.

## Screenshots

[![Opening page: sign in, and an example of a topic that came back](docs/screenshots/opening.png)](docs/screenshots/opening.png)

| Lecturer | Student |
|---|---|
| [![Lecturer screen](docs/screenshots/lecturer.png)](docs/screenshots/lecturer.png) | [![Student screen](docs/screenshots/student.png)](docs/screenshots/student.png) |
| **Projector** | **Student, Hebrew** |
| [![Projector window](docs/screenshots/projector.png)](docs/screenshots/projector.png) | [![Student screen in Hebrew](docs/screenshots/student-he.png)](docs/screenshots/student-he.png) |

## The problem

In a large lecture the lecturer does not know who is lost, and a topic that was hard on Sunday is forgotten by Wednesday. Questions, polls and homework each show a small part of the picture, in different places. Taking attendance costs time and is easy to cheat.

**Our idea:** follow one thing through the semester, a *topic the class finds hard*. Students raise it, the lecturer chooses it, it comes back in the next class, and the lecturer ticks it off when it was taught.

## The main idea: a topic that comes back

1. **Students show what is hard**: before class, with a question, with a poll, or with "I'm lost".
2. **The lecturer chooses** which topics return, from a short list with the reasons.
3. **The topic comes back** in the next preparation and the next lecture. A student who is still unsure after class can ask for that, and the lecturer sees only a number, from 3 students up.
4. **The class checks it again**, the lecturer ticks it off, and the students see that it was taught.

[![The next class: one topic that came back, with its results, and one that still waits](docs/screenshots/next-class.png)](docs/screenshots/next-class.png)

## What it does during the semester

1. **Prepare** – the lecturer shares a goal, a link and up to 4 topics. Students tick where they need help. The lecturer sees totals, not names.
2. **Attend** – students scan a QR code that changes every 10 seconds, or type its 8 digits. The lecturer counts the room, compares, approves, and downloads Excel or CSV. A student at home, late or without a phone is a separate decision of the lecturer, and the report says so.
3. **Run the class** – the lecturer writes the parts the evening before: talk, task, question, break. In class one button starts the next one. A task shows one instruction and one clock on every screen, and what was not reached moves to the next class.
4. **Follow** – every phone shows the lecturer's slide. A student can look back at earlier slides and return to live, write a private note, ask about a slide, add "Me too", or press "I'm lost". When 3 are lost, **Check this slide** asks a short question, waits for the explanation, and shows what a second vote changed.
5. **Ask** – **Save for follow-up** keeps a question open until everybody can read the answer, also after the lecture.
6. **Practise** – in class: vote, discuss with a classmate, vote again. After class: the questions the lecturer approved, with an explanation. A missed question becomes a private next step that opens its slide, and disappears once solved.
7. **Continue** – each student sees which slides are not opened yet and what was answered since the last visit, also after a missed lecture. "Worth another look" lists the slides that were not clear, with their question to try again. The list is private, and a slide on it can be sent as a request for the next class.
8. **Improve** – Gemini can suggest homework feedback, and the lecturer decides. The lecturer can ask for a revision with a short checklist and compare the old and new versions.
9. **Plan the next class** – open questions, hard poll questions, lost slides, requests of students and preparation needs are offered as topics. The lecturer picks a few, and they come back in the next preparation and lecture.

Everything works in **English and Hebrew** (right to left), on desktop and phone.

## What is new compared with Ex2

| Ex2 | SmartClass Live |
|---|---|
| Login code shown on screen, identity sent as an email in the URL | One-time code by email, signed session cookie, identity checked by the server on every request |
| Users written in the code | Users and courses from a CSV roster |
| A course code was enough to join a course | The code only sends a request. The lecturer approves it |
| Anybody could read the current QR code from the server | Only the lecturer's screen receives it |
| Screens refresh every 5 seconds | A WebSocket moves the lecture: slides, polls, questions, "I'm lost". It reconnects by itself. The other pages still refresh every 5 seconds |
| No slides | PDF / PowerPoint slides that every phone follows |
| Questions in one list | Questions belong to a slide, can get "Me too", and the asker says if the answer helped |
| Ordinary polls | Also "vote, discuss, vote again", and practice after class |
| One photo decides the count | The lecturer's own headcount decides. 1–3 photos are optional advice |
| Homework ends with a grade | The lecturer can ask for a focused revision and compare versions |
| A student who could not scan was simply absent | At home, late or without a phone: the lecturer decides, and the report says which |
| A question without an answer was forgotten | A follow-up question comes back until its answer is written |
| A confusing slide stays confusing | A short question about that slide, an explanation and a second vote, with the result beside the slide |
| Each lecture stands alone | Hard topics move from one lecture to the next |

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

The last command opens a ready-made course: two finished lectures, one hard topic that came back and was covered, one that still waits, and a practice question. It uses a new temporary folder and deletes it when you press Ctrl+C, so **your own data is never opened**. `--language he` opens the same course in Hebrew, with Hebrew names, texts and slides. `--theme classic` starts in the Ex2 look, `--port 8080` uses another port. To keep your data between runs, see [Running it](docs/running.md).

### Demo accounts

| Role | Email |
|---|---|
| Lecturer | `lecturer@example.com` |
| Students | `student@example.com`, `student2@example.com`, `student3@example.com` |

In demo mode the code appears on the login page. All the accounts are in the course `CRS-101`. [examples/demo.pdf](examples/demo.pdf) is a small deck to upload, and [examples/demo-he.pdf](examples/demo-he.pdf) is the same deck in Hebrew.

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

By default, only people you listed. `members init` creates `institution/lecturers.csv` and `institution/students.csv`. Write the people there, look with `members preview`, and change with `members apply`, here or on a server. A person you remove cannot sign in, and all history stays. Two optional settings open more: students with a real email can create an account, and visitors can use fictional test accounts. The [guide](institution/README.md) has the details.

## Put it online

The repository runs on Railway from its `Dockerfile`, with a volume at `/data`. Follow [Railway](docs/running.md#railway). Visitors can try fictional test accounts without a code when you allow it.

## Where things are

| Folder | Content |
|---|---|
| `backend/` | The server, one package for each area: `core`, `accounts`, `courses`, `classroom`, `homework`, `learning`, `services` |
| `frontend/` | The pages, `css/`, `js/` with the Hebrew texts in `js/i18n/`, and two small libraries in `vendor/` |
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

The results, the bugs we found and the demo script are in the [Testing Strategy](docs/testing-strategy.md). In short: all tests pass on our computer, including 100 students in one lecture. GitHub Actions is configured, but **we have not seen a run yet**.

## Known limits

- **One worker and SQLite.** Live rooms, the "I'm lost" signals and login limits are in the memory of one process. Do not start it with several workers. Enough for a class, not for a whole university.
- **The QR does not prove presence.** A code works for up to 20 seconds, so it limits sharing. A student in the room can still send it to a friend quickly. That is why the lecturer counts the room.
- **The comparison is about numbers, not names.** One check-in for an absent friend and one present student who did not scan cancel each other. The app says so and suggests calling a few names.
- **Attendance from home is declared, not verified.** The number that the lecturer says in the call can be forwarded.
- **"Opened" does not mean "read".** The app knows which slides were on the screen of a student.
- **Photo counts are an estimate.** We never measured Gemini's accuracy here, and that several angles help is only a hypothesis. `tools/evaluate_counts.py` can check it later on real paired counts.
- **Totals from 3 answers can still hint at one person**, for example if two of the three compare their answers.
- **Somebody who knows your email can block your sign-in for a few minutes** by asking for codes and typing wrong ones. The code itself has 8 digits and stops after 5 tries. People who are already signed in are not affected.
- **Homework:** late versions are accepted and marked late, and of the older versions only the last approved one is kept.
- **"Names are not shown" is not full anonymity.** The [SRS](docs/srs.md#4-privacy-what-is-kept) explains what the server keeps.
- **The app does not measure learning.** "Before" and "after" numbers describe answers, not knowledge.
- **Invite codes are for a test site.** They prove that somebody has the code, not who the person is.
- **One browser holds one account.** Open the second role in a private window or on a phone.
- Email, Gemini, Zoom and PowerPoint conversion were not tested with the real services in this project.
- The light look has its fonts in the project. The other two looks load fonts from Google, and without internet they use system fonts.

## Documents

| | |
|---|---|
| [Running it](docs/running.md) | Phones, looks, settings, Docker, Railway |
| [SoW](docs/statement-of-work.md) | Goal, scope and milestones |
| [Technical Tools Report](docs/technical-tools-report.md) | Tools we tried and what we chose |
| [SRS](docs/srs.md) | Requirements and how each one is checked |
| [Use Cases & Components](docs/use-cases-and-components.md) | Client stories, use cases, main components |
| [Class & Sequence Diagrams](docs/class-and-sequence-diagrams.md) | Low-level design |
| [Testing Strategy](docs/testing-strategy.md) | How we test, results, demo script |
| [How the features were chosen](docs/selection.md) | 21 ideas, the scores of simulated judges, and what was built |
| [Ideas](docs/ideas.md) | Every addition to Ex2, ideas we considered and why we rejected some |
