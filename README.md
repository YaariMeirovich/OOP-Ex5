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

**The idea in two minutes, alone.** After the [installation](#run-it), one command opens the demo with three invented students who react to you:

```powershell
.venv\Scripts\python manage.py demo --with-students
```

On macOS and Linux: `.venv/bin/python manage.py demo --with-students`.

1. Press **Enter as a lecturer**, open the course and press **Start new lecture**. The three students check in.
2. Upload [examples/demo.pdf](examples/demo.pdf), a short lesson about a stack ([in Hebrew](examples/demo-he.pdf)), and move to slide 2. "I'm lost" grows to 3.
3. Press **Check this slide**. Write a question, for example "push A, push B, pop. What is on top now?" with the answers "B" and "A", mark "A" as correct and press **Open voting**. One of three is right.
4. Press **Close voting** and explain the answer. Press **Vote again**, wait for three votes, and press **Close voting**. The two votes stand side by side.
5. Choose **Clear now**. Press **End lecture** and confirm: the parts that were not reached move to the next class. Then press **Plan the next class**. The students still want to go over the slide, so the page says "3 students asked to go over it again". **See the topics** leads to it.
6. In a private window press **Enter as a student** and open the course. Open the panel **Worth another look**: the newest lecture is first, with slide 2 and the request that was sent. Only this student sees the list.

The invented students always vote better the second time. They show how the page works and prove nothing about learning. With real people, everyone needs a separate browser or a [real phone](docs/running.md#use-real-phones), because the private windows of one browser share one account. The online site has its slides already, and uploads are closed there.

The course also holds two finished lectures, and **Next class** shows a topic that three students found hard, how it came back, and the result.

These are test accounts with invented names. Online they are shared by all visitors.

## Screenshots

[![Opening page: sign in, and an example of a topic that came back](docs/screenshots/opening.png)](docs/screenshots/opening.png)

| Lecturer | Student |
|---|---|
| [![Lecturer screen](docs/screenshots/lecturer.png)](docs/screenshots/lecturer.png) | [![Student screen](docs/screenshots/student.png)](docs/screenshots/student.png) |
| **Projector** | **Student, Hebrew** |
| [![Projector window](docs/screenshots/projector.png)](docs/screenshots/projector.png) | [![Student screen in Hebrew](docs/screenshots/student-he.png)](docs/screenshots/student-he.png) |

A slide that three students did not understand, after the second vote:

[![Check this slide: the first and the second vote side by side](docs/screenshots/slide-check.png)](docs/screenshots/slide-check.png)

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
9. **Plan the next class** – open questions, hard poll questions, lost slides, requests of students and preparation needs are offered as topics. The lecturer picks a few, and they come back in the next preparation and lecture. A slide that had a question brings it along, so the class can answer it again and the lecturer compares last time with now.

Everything works in **English and Hebrew** (right to left), on desktop and phone.

## What is new compared with Ex2

| Ex2 | SmartClass Live |
|---|---|
| Identity sent as an email in the URL | One-time code, signed session cookie, checked by the server on every request |
| Anybody could read the current QR code from the server | Only the lecturer's screen receives it |
| Screens refresh every 5 seconds | A WebSocket moves slides, polls, questions and "I'm lost", and reconnects by itself |
| No slides | PDF / PowerPoint slides that every phone follows |
| A confusing slide stays confusing | A short question about that slide, an explanation and a second vote |
| One photo decides the count | The lecturer's own headcount decides. Photos are optional advice |
| A student who could not scan was simply absent | At home, late or without a phone: the lecturer decides, and the report says which |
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

The last command opens a ready-made course: two finished lectures, one hard topic that came back and was covered, one that still waits, and a practice question. It uses a new temporary folder and deletes it when you press Ctrl+C, so **your own data is never opened**. `--with-students` adds three invented students who check in, get lost on slide 2, vote and ask. `--language he` opens the same course in Hebrew, with Hebrew names, texts and slides. `--theme classic` starts in the Ex2 look, `--port 8080` uses another port. To keep your data between runs, see [Running it](docs/running.md).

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

The results, the bugs we found and the demo script are in the [Testing Strategy](docs/testing-strategy.md#results). In short: all tests pass on our computer. **On GitHub the last published version (24 December) did not pass:** one browser test, a picture of the QR code, ran out of time, and the runs before it stopped at two other browser tests. The Docker image was built and started there without a problem. The changes since then were not published yet, so GitHub has not checked them.

## Known limits

- **One worker and SQLite.** Live rooms and the "I'm lost" signals are in the memory of one process. Enough for a class, not for a whole university.
- **The QR does not prove presence.** A code works for up to 20 seconds, so it limits sharing. That is why the lecturer counts the room.
- **Totals from 3 answers can still hint at one person**, for example if two of the three compare their answers.
- **The app does not measure learning.** "Before" and "after" numbers describe answers, not knowledge.
- **Photo counts are an estimate**, and we never measured how accurate Gemini is.
- Email, Gemini and Zoom were not tested with the real services, and no real class has used the app yet.

[All known limits](docs/testing-strategy.md#known-limits)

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
