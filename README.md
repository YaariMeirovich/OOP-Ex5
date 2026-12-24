# SmartClass Live

A web app for the whole life of a lecture: prepare, attend, follow, practise, improve, and plan the next class.
The lecturer uses a laptop and a projector. Students only need a phone browser, with no app to install.

Ex5 (final project) – Introduction to Software Engineering
Yair Cohen ([@YairCohen3](https://github.com/YairCohen3)) & Yaari Meirovich ([@YaariMeirovich](https://github.com/YaariMeirovich))

It continues our Ex2 project, [SmartClass](https://github.com/YairCohen3/OOP-Ex2): same screens and same workflow, with a new futuristic look. The Ex2 look is still there, [one command away](#two-looks).

## Screenshots

| Lecturer | Student |
|---|---|
| [![Lecturer screen](docs/screenshots/lecturer.png)](docs/screenshots/lecturer.png) | [![Student screen](docs/screenshots/student.png)](docs/screenshots/student.png) |
| **Projector** | **Student, Hebrew** |
| [![Projector window](docs/screenshots/projector.png)](docs/screenshots/projector.png) | [![Student screen in Hebrew](docs/screenshots/student-he.png)](docs/screenshots/student-he.png) |

## The problem

In a large lecture the lecturer does not know who is lost, and a topic that was hard on Sunday is forgotten by Wednesday. Questions, polls and homework each show a small part of the picture, in different places. Taking attendance costs time and is easy to cheat.

**Our idea:** follow one thing through the semester, a *topic the class finds hard*. Students raise it, the lecturer chooses it, it comes back in the next class, and the lecturer ticks it off when it was taught.

## The story: one topic, six steps

1. **Prepare** – the lecturer shares a goal, a link and up to 4 topics. Students tick where they need help. The lecturer sees totals, not names.
2. **Attend** – students scan a QR code that changes every 10 seconds, or type its 8 digits. The lecturer counts the room, compares, approves, and downloads Excel or CSV.
3. **Follow** – every phone shows the lecturer's slide. A student can look back at earlier slides and return to live, write a private note, ask about a slide, add "Me too", or press "I'm lost".
4. **Practise** – in class: vote, discuss with a classmate, vote again. After class: the questions the lecturer approved, with an explanation. A missed question becomes a private next step that opens its slide, and disappears once solved.
5. **Improve** – Gemini can suggest homework feedback, and the lecturer decides. The lecturer can ask for a revision with a short checklist and compare the old and new versions.
6. **Plan the next class** – open questions, hard poll questions, lost slides and preparation needs are offered as topics. The lecturer picks a few, and they come back in the next preparation and lecture.

Everything works in **English and Hebrew** (right to left), on desktop and phone.

## What is new compared with Ex2

| Ex2 | SmartClass Live |
|---|---|
| Login code shown on screen, identity sent as an email in the URL | One-time code by email, signed session cookie, identity checked by the server on every request |
| Users written in the code | Users and courses from a CSV roster |
| A Course ID was enough to join a course | The ID only sends a request. The lecturer approves it |
| Anybody could read the current QR code from the server | Only the lecturer's screen receives it |
| Screens refresh every 5 seconds | A WebSocket moves the lecture: slides, polls, questions, "I'm lost". It reconnects by itself. The other pages still refresh every 5 seconds |
| No slides | PDF / PowerPoint slides that every phone follows |
| Questions in one list | Questions belong to a slide, can get "Me too", and the asker says if the answer helped |
| Ordinary polls | Also "vote, discuss, vote again", and practice after class |
| One photo decides the count | The lecturer's own headcount decides. 1–3 photos are optional advice |
| Homework ends with a grade | The lecturer can ask for a focused revision and compare versions |
| Each lecture stands alone | Hard topics move from one lecture to the next |

The full comparison, with the reason, the evidence and the limit of every addition, is in [Ideas](docs/ideas.md).

**Not included:** Moodle, sign-up, ID numbers, face recognition, student rankings, a Zoom window inside the app.

## Run it

We tested with Python 3.14. The demo needs no key and no account.

**Windows (PowerShell)**
```powershell
git clone https://github.com/YaariMeirovich/OOP-Ex5.git
cd OOP-Ex5
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
$env:DEMO = "1"
.venv\Scripts\python -m uvicorn main:app
```

**macOS / Linux**
```bash
git clone https://github.com/YaariMeirovich/OOP-Ex5.git
cd OOP-Ex5
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
DEMO=1 .venv/bin/python -m uvicorn main:app
```

Open <http://localhost:8000>. Use a second browser profile or a private window for the student.

### See it in one minute

After the installation above, one command opens a ready-made course: a finished lecture, a hard topic already in the plan, and a practice question.

```powershell
.venv\Scripts\python manage.py demo
```

It uses a new temporary folder and deletes it when you press Ctrl+C, so **your own data is never opened**. `--classic` starts in the Ex2 look, `--port 8080` uses another port.

### Demo accounts

| Role | Email |
|---|---|
| Lecturer | `lecturer@example.com` |
| Students | `student@example.com`, `student2@example.com`, `student3@example.com` |

In demo mode the code appears on the login page. The same email can ask for a new code once a minute. All the accounts are in the course `CRS-101`. Restarting the demo signs everybody out, unless `JWT_SECRET` is set. [examples/demo.pdf](examples/demo.pdf) is a small deck to upload.

### Use real phones

`localhost` on a phone is the phone itself, so start the server on the network and tell it its address:

```powershell
$env:DEMO = "1"; $env:PUBLIC_URL = "http://192.168.1.20:8000"   # the laptop's own address
.venv\Scripts\python -m uvicorn main:app --host 0.0.0.0
```

- `PUBLIC_URL` is the address inside the QR. Without it the QR uses the address the lecturer opened.
- Over plain HTTP the **in-page camera does not open**, because browsers allow it only on HTTPS. The **phone's own camera app** works without HTTPS: it opens the link in the QR. Typing the code works too.
- With HTTPS (a hosting service or a reverse proxy) set `PUBLIC_URL=https://your-address`. The proxy must also pass WebSockets.
- In demo mode anybody who can open the page can sign in as anybody. Use it only with invented accounts on a network you trust.

### Two looks

The app opens in the futuristic look. To go back to the classic Ex2 look, and to return:

```powershell
.venv\Scripts\python manage.py theme classic
```
```powershell
.venv\Scripts\python manage.py theme future
```

- Works while the server runs. Reload the page to see it. Running the same command twice changes nothing.
- Only one word is saved, in `theme.txt` in the data folder. If you changed `SMARTCLASS_DATA_DIR`, set the same value first. In Docker: `docker exec <container> python manage.py theme classic`.
- The futuristic look is one extra stylesheet, [frontend/css/themes/future.css](frontend/css/themes/future.css), loaded after the classic ones. Features, code and data are the same in both, and the browser tests run on both. The classic look keeps the Ex2 style, but it also has the new features.

### Updating an older copy

There is no database migration, because no version was released before. If the server stops with "This database is from an older version", your data was not changed. Start with a new folder:

```powershell
$env:SMARTCLASS_DATA_DIR = "data-new"
```

The very first version kept its database directly in `data/smartclass.db`. That file is not used any more and stays as it is.

## Demo mode and real services

| Service | In the demo | For real use | Tested for real? |
|---|---|---|---|
| Email codes | Shown on the login page | `JWT_SECRET`, `BREVO_API_KEY` or `RESEND_API_KEY` with `EMAIL_FROM`, or `SMTP_*`; HTTPS, and no `DEMO` | **No.** Tests replace all three |
| Gemini (photo estimate, video summary, homework review) | Off. The app says so and offers the manual way | `GEMINI_API_KEY` | **Not in this project.** Tests use prepared answers. Ex2 used it with real files |
| Zoom link and transcript | Off. The button is hidden | Server-to-server app, `ZOOM_*`, a public HTTPS address | **No.** Tests use a simulated Zoom |
| PowerPoint slides | PDF always works. PPTX needs LibreOffice | LibreOffice (included in the Docker image) | **No.** The test with a real file needs LibreOffice, which our computers do not have |

A demo **ignores** Gemini, Google and Zoom keys that are already set on the computer, so it cannot cost money or send files away by accident. `DEMO_USE_SERVICES=1` turns them on. Demo and real data are kept in separate folders (`data/demo`, `data/real`).

Nothing is faked on screen: without a key the app shows an error and never an invented count, grade or summary.

## Roster CSV

```csv
email,name,course_id,course_title,role
lecturer@example.com,Dana Lecturer,CRS-101,Introduction to Computer Science,lecturer
student@example.com,Noa Student,CRS-101,Introduction to Computer Science,student
```

`.venv\Scripts\python manage.py roster roster.csv` (with the same `DEMO` and `SMARTCLASS_DATA_DIR` as the server; it prints which database it filled)

- One row for each person in each course. UTF-8, exactly this header.
- One bad row cancels the whole import. Importing again merges and does not remove anybody.
- A person has one role, and a course has one lecturer.
- Git ignores every `*.csv` except `examples/demo.csv`, so a real roster is not committed by mistake.

## Environment variables

| Variable | Meaning |
|---|---|
| `DEMO` | `1` = local demo. Codes on screen, cookies over HTTP, `examples/demo.csv` loaded into an empty database |
| `DEMO_USE_SERVICES` | `1` = let a demo use the Gemini and Zoom keys below. Off by default |
| `JWT_SECRET` | At least 32 random characters. Required without `DEMO`. On Railway it can stay empty: see [Railway](#railway) |
| `PUBLIC_URL` | Address that students open, used in the QR. On Railway the public domain is used when this is empty |
| `PORT` | Port inside the container. Default 8000. Hosting services set it |
| `INSTRUCTOR_INVITE_CODE`, `LEARNER_INVITE_CODE` | Private codes that open fictional test accounts. At least 20 characters, and different |
| `PUBLIC_TEST_LEARNERS`, `PUBLIC_TEST_INSTRUCTOR` | `1` = every visitor can open the fictional test students, or the test lecturer, without a code. Off by default |
| `BREVO_API_KEY` or `RESEND_API_KEY`, with `EMAIL_FROM` | Email codes over HTTPS with [Brevo](https://www.brevo.com) or [Resend](https://resend.com). Brevo is used first, then Resend, then SMTP |
| `OPEN_STUDENT_SIGNUP` | `1` = an unknown email becomes a student after the correct code. Off by default: only people in the roster can sign in |
| `EMAIL_DAILY_LIMIT` | Sign-in emails in one day (UTC). Default 200. New addresses can use at most half |
| `SMARTCLASS_DATA_DIR` | Folder for the database, slides and homework files, with a `demo` and a `real` subfolder. Default `data` |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` | Email with STARTTLS. Port 587 by default |
| `GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_FALLBACK_MODEL` | Optional AI. Google may charge for it |
| `ZOOM_ACCOUNT_ID`, `ZOOM_CLIENT_ID`, `ZOOM_CLIENT_SECRET`, `ZOOM_HOST`, `ZOOM_WEBHOOK_SECRET` | Optional Zoom. Webhook address: `<PUBLIC_URL>/api/zoom/webhook` |
| `SOFFICE` | Path to LibreOffice if it is not on the PATH |

[.env.example](.env.example) lists them all. Uvicorn can read a file with `--env-file .env`. Never commit `.env`.

## Docker

```bash
docker build -t smartclass-live .
docker run --rm -p 8000:8000 -e DEMO=1 -v smartclass-data:/data smartclass-live
```

The image includes LibreOffice for PPTX. Data stays in the `smartclass-data` volume.

## Railway

The repository deploys from its `Dockerfile`. In the service settings:

1. Attach a **volume** with the mount path `/data`. Without it the server refuses to start, because every deployment would delete the data.
2. Generate a **public domain**. The QR uses it by itself, over HTTPS.
3. Set the health check path to `/api/health`. Keep one replica and leave the start command empty.
4. Add the variables:

| Variable | Value |
|---|---|
| `PUBLIC_TEST_INSTRUCTOR` | `1`: visitors can also choose "Test Instructor" and run a demo lecture with the sample slides |
| `INSTRUCTOR_INVITE_CODE` | Only without `PUBLIC_TEST_INSTRUCTOR`: a private random code for the full test lecturer, who can also upload |
| `PUBLIC_TEST_LEARNERS` | `1`: visitors choose "Test Learner 1" to "Test Learner 5" and press Enter, without a code |
| `LEARNER_INVITE_CODE` | Only without `PUBLIC_TEST_LEARNERS`: a different private code for the test students |
| `BREVO_API_KEY`, `EMAIL_FROM` | For real email codes. `EMAIL_FROM` is the sender that Brevo verified, for example `SmartClass <you@example.com>` |
| `OPEN_STUDENT_SIGNUP` | `1`: students can create their own account with a real email |

Create each code on your own computer: `python -c "import secrets; print(secrets.token_urlsafe(24))"`

- **Do not set `DEMO`.** It shows sign-in codes to everyone, so the server refuses it on Railway.
- `JWT_SECRET` can stay empty. A random secret is created once in `/data/jwt_secret` and is used again after every restart. A backup of the volume contains it, so keep backups private.
- **Test accounts are shared** by all visitors, so use invented information only. Changing or removing a setting signs its users out.
- **The test accounts are a sandbox.** They can only be in courses of the test lecturer, and real people cannot be in those. They cannot use AI or Zoom.
- **A public account can only do what [backend/accounts/sandbox.py](backend/accounts/sandbox.py) lists:** lectures, attendance, questions, polls, topics and notes. It cannot upload files, share links, or create, rename or delete a course or a lecture. Changes, texts and open screens are limited. When a public lecture starts, a lecture that was left open for 3 hours ends, and only the newest 20 lectures of the test course are kept.
- Ten wrong invite codes from one address in ten minutes stop that address for a few minutes.
- Railway blocks SMTP on its Hobby plan, so use Brevo or Resend there. In Brevo, verify one sender address and check **Security > Authorized IPs**: if unknown addresses are blocked, Railway's requests are refused. Without your own domain, Resend delivers only to the address of your own Resend account.
- **Real lecturers always come from a [roster](#roster-csv):** open a shell in the service (`railway ssh`), put the CSV in `/tmp` and run `python manage.py roster /tmp/roster.csv`. Import a lecturer before that person signs up as a student, because an account keeps its role.
- **Real students** come from the roster too, or from `OPEN_STUDENT_SIGNUP=1`. A new student is in no course: the student asks with the course ID, and the lecturer approves.
- One email gets at most 10 codes a day. If an email does not arrive, the service log says "Sign-in email failed" with the provider's status, and never the address or the code.
- Every deployment stops the old server first, so do not deploy in the middle of a lecture.

## Tests

No activation is needed. On macOS and Linux write `.venv/bin/python` instead.

```powershell
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m playwright install chromium
.venv\Scripts\python -m pytest -q --ignore=tests/browser    # unit and API
.venv\Scripts\python -m pytest -q tests/browser             # English, Hebrew, desktop, phone, QR (classic look: $env:TEST_THEME = "classic")
.venv\Scripts\python manage.py load-test                           # 100 students in one lecture
.venv\Scripts\python manage.py evaluate-counts                     # arithmetic example for photo counts, no AI
```

[GitHub Actions](.github/workflows/tests.yml) is configured to run the API tests, the browser tests in both looks and the load test, and to build the Docker image, on every push to `main`. We have not seen a run yet. Tests never call email, Gemini or Zoom.

## Results

| Check | Result |
|---|---|
| Unit and API tests | 492 passed, 1 skipped (real PPTX conversion, needs LibreOffice) |
| Browser tests | 55 passed in the futuristic look and 55 in the classic look |
| 100 students, one lecture | Pass: nothing lost. A slide change reached every phone in 106 ms (median) and 107 ms (p95), with everything on one computer |
| GitHub Actions | Configured, but **no run seen yet** ([Actions](https://github.com/YaariMeirovich/OOP-Ex5/actions)). All results above are from our own computer |

Details, bugs we found and the demo script are in the [Testing Strategy](docs/testing-strategy.md).

## Known limits

- **One worker and SQLite.** Live rooms, the "I'm lost" signals and login limits are in the memory of one process. Do not start it with several workers. Enough for a class, not for a whole university.
- **The QR does not prove presence.** A code works for up to 20 seconds, so it limits sharing. A student in the room can still send it to a friend quickly. That is why the lecturer counts the room.
- **Photo counts are an estimate.** We never measured Gemini's accuracy here, and that several angles help is only a hypothesis. `tools/evaluate_counts.py` can check it later on real paired counts.
- **Totals from 3 answers can still hint at one person**, for example if two of the three compare their answers.
- **Somebody who knows your email can block your sign-in for a few minutes** by typing wrong codes. The code itself has 8 digits and stops after 5 tries.
- **Homework:** late versions are accepted and marked late, and of the older versions only the last approved one is kept.
- **"Names are not shown" is not full anonymity.** The [SRS](docs/srs.md#4-privacy-what-is-kept) explains what the server keeps.
- **The app does not measure learning.** "Before" and "after" numbers describe answers, not knowledge.
- **Invite codes are for a test site.** They prove that somebody has the code, not who the person is.
- Email, Gemini, Zoom and PowerPoint conversion were not tested with the real services in this project.
- Fonts load from Google Fonts. Without internet the page works with system fonts.

## Documents

| | |
|---|---|
| [SoW](docs/statement-of-work.md) | Goal, scope and milestones |
| [Technical Tools Report](docs/technical-tools-report.md) | Tools we tried and what we chose |
| [SRS](docs/srs.md) | Requirements and how each one is checked |
| [Use Cases & Components](docs/use-cases-and-components.md) | Client stories, use cases, main components |
| [Class & Sequence Diagrams](docs/class-and-sequence-diagrams.md) | Low-level design |
| [Testing Strategy](docs/testing-strategy.md) | How we test, results, demo script |
| [Ideas](docs/ideas.md) | Every addition to Ex2, ideas we considered and why we rejected some |
