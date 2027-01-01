# Running SmartClass Live

Install as in the [README](../../README.md#run-it). In this page `python` means the Python of the project: `.venv/bin/python`, and on Windows `.venv\Scripts\python`.

## Commands

| Command | What it does |
|---|---|
| `python manage.py demo` | A ready-made course in a temporary folder |
| `python manage.py theme future` | Switches the look |
| `python manage.py members preview` | Compares the accounts with the [lists of people](../../institution/README.md). `init` creates the lists, `apply` updates the accounts |
| `python manage.py roster FILE.csv` | Adds people, courses and enrollments from [one file](#roster-csv) |
| `python manage.py load-test` | 100 students in one lecture |
| `python manage.py evaluate-counts` | Measures the photo count on [photos with a known number of people](../smartscan/evaluation.md). Needs a Gemini key |
| `python manage.py serve` | Starts the server as in the container |

## The demo

| Option | What it does |
|---|---|
| `--with-students` | Three invented students check in, press **I'm lost** on slide 2 and vote. Their answers are written in the program and say nothing about real students |
| `--admin` | Opens the [admin portal](admin-portal.md) too |
| `--language he` | The same course in Hebrew. For the live lecture use `examples/demo-he.pdf` |
| `--theme classic` | Another [look](#three-looks) |
| `--port 8080` | Another port. The default is 8000 |

| Account | Email |
|---|---|
| Lecturer | `lecturer@example.com` |
| Students | `student@example.com`, `student2@example.com`, `student3@example.com` |
| Administrator, with `--admin` | `admin@example.com` |

The sign-in code appears on the page. **Ctrl+C** stops the demo and deletes its data. The demo ignores Gemini and Zoom keys, so it costs nothing and sends no files away.

## Use real phones

On a phone, `localhost` is the phone itself. Start the server on the network, with the address of the laptop:

```bash
DEMO=1 PUBLIC_URL=http://192.168.1.20:8000 python -m uvicorn main:app --host 0.0.0.0
```

On Windows (PowerShell):

```powershell
$env:DEMO = "1"; $env:PUBLIC_URL = "http://192.168.1.20:8000"
.venv\Scripts\python -m uvicorn main:app --host 0.0.0.0
```

- The phone's own camera app opens the link in the QR. Typing the code works too.
- The camera **inside the page** opens only over HTTPS. This matters for the [guided photo on a phone](../smartscan/how-it-works.md#trying-it-on-your-own-computer).
- A reverse proxy must also pass WebSockets.
- **With `DEMO=1`, anybody who can open the page can sign in as any demo person.** Use it only on a network you trust.

## Three looks

`light` is the default, `future` is dark, and `classic` is the look of our Ex2 project. Features and data are the same in all three. `python manage.py theme classic` works while the server runs: reload the page to see it. If the server uses `SMARTCLASS_DATA_DIR`, set the same value for this command.

## What was tested for real

Without its key or program, each service is off and the app says so. It never shows an invented result.

| Service | What it needs | Tested for real? |
|---|---|---|
| Email codes and updates | One mail service, HTTPS and no `DEMO` | **No.** Tests replace the mail services |
| Gemini | `GEMINI_API_KEY` | **[One small trial](../project/testing-strategy.md#one-trial-with-the-real-gemini):** syllabus, practice and topics. Homework review and summary: [measured](../project/testing-strategy.md#accuracy-of-the-review-and-the-summary) with our own examples. Photo estimate as it is now and notebook photos: **not in this project**. The free plan of Google allows few requests a day, so the weaker backup model often answers |
| Guided photo | `GEMINI_API_KEY` of a [paid project](../smartscan/how-it-works.md#what-happens-at-google), and HTTPS on a phone | **No.** Tests use a drawn classroom |
| Import from GitHub | Nothing. The repositories must be public | **One real repository** |
| Zoom | `ZOOM_*` and a public HTTPS address | **No.** Tests use a simulated Zoom |
| PowerPoint slides | LibreOffice. PDF needs nothing | **One real file**, on Linux. Not inside the Docker image |

## Roster CSV

An older way to add people together with their courses:

```csv
email,name,course_id,course_title,role
lecturer@example.com,Dana Lecturer,CRS-101,Introduction to Computer Science,lecturer
student@example.com,Noa Student,CRS-101,Introduction to Computer Science,student
```

- Save it as UTF-8, with exactly this header and one row for each person in each course.
- A person has one role, and a course has one lecturer.
- One bad row cancels the whole import. Importing again removes nobody.
- Use the same `DEMO` and `SMARTCLASS_DATA_DIR` as the server.

## Environment variables

Copy [.env.example](../../.env.example) to `.env`, and add `--env-file .env` to the `uvicorn` command. Never commit `.env`.

| Variable | Meaning |
|---|---|
| `DEMO` | `1` = local demo, with sign-in codes on the page |
| `DEMO_LANGUAGE` | `he` = the demo is in Hebrew |
| `DEMO_USE_SERVICES` | `1` = a server with `DEMO=1` uses the Gemini and Zoom keys |
| `JWT_SECRET` | At least 32 random characters. Required without `DEMO`, except on Railway |
| `PUBLIC_URL` | The address in the QR. Empty = the address that the lecturer opened, or the public domain on Railway |
| `PORT` | The port of `manage.py serve`. Default 8000 |
| `SMARTCLASS_DATA_DIR` | The folder of the database and files, with separate `demo` and `real` subfolders. Default `data` |
| `BREVO_API_KEY` or `RESEND_API_KEY`, with `EMAIL_FROM` | Email codes with [Brevo](https://www.brevo.com) or [Resend](https://resend.com) |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` | Email codes with SMTP, when there is no Brevo or Resend. Default port 587 |
| `EMAIL_DAILY_LIMIT` | The most emails in a day. Default 200. Updates to students stop at half of it, so sign-in codes always have room |
| `OPEN_STUDENT_SIGNUP` | `1` = anybody with a real email address can become a student. Off by default |
| `SUPER_ADMIN_EMAIL`, `SUPER_ADMIN_NAME`, `ADMIN_MANAGED_ACCESS` | The [admin portal](admin-portal.md#settings) |
| `MEMBERS_SYNC_KEY` | Allows `members --site` to [update this server](../../institution/README.md#the-same-for-a-server). At least 32 characters |
| `PUBLIC_TEST_LEARNERS` | `1` = visitors can open the test students and the test lecturer without a code |
| `PUBLIC_TEST_INSTRUCTOR` | `0` = the test lecturer stays closed. `1` = it is open even without `PUBLIC_TEST_LEARNERS` |
| `INSTRUCTOR_INVITE_CODE`, `LEARNER_INVITE_CODE` | Private codes for the test accounts, instead of opening them to everybody. At least 20 characters, and different |
| `GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_FALLBACK_MODEL` | Optional AI. Google may charge for it |
| `SMARTSCAN` | `0` = hide the [guided camera](../smartscan/how-it-works.md) |
| `ZOOM_ACCOUNT_ID`, `ZOOM_CLIENT_ID`, `ZOOM_CLIENT_SECRET`, `ZOOM_HOST`, `ZOOM_WEBHOOK_SECRET` | Optional Zoom. Webhook address: `<PUBLIC_URL>/api/zoom/webhook` |
| `SOFFICE` | The path to LibreOffice, if it is not on the `PATH` |

## Docker

```bash
docker build -t smartclass-live .
docker run --rm -p 8000:8000 -e DEMO=1 -v smartclass-data:/data smartclass-live
```

The image includes LibreOffice, and the data stays in the volume.

## Railway

The repository runs from its `Dockerfile`. In the settings of the service:

1. Attach a **volume** at `/data`. Without it the server refuses to start, because every deployment would delete the data.
2. Generate a **public domain**.
3. Set the health check path to `/api/health`. Keep one replica, and leave the start command empty.
4. Add the variables you need from the table above:
   - `PUBLIC_TEST_LEARNERS=1` for a public test site
   - `BREVO_API_KEY` and `EMAIL_FROM` for real email codes
   - `SUPER_ADMIN_EMAIL` for the [admin portal](admin-portal.md#turning-it-on-safely-railway)

**Security**
- `DEMO` shows sign-in codes to everyone, so the server refuses it on Railway.
- `JWT_SECRET` can stay empty. The server saves a random one on the volume, so keep backups private.
- Create invite codes with `python -c "import secrets; print(secrets.token_urlsafe(24))"`.

**Copies of the database**
- The server copies the database once a day to the folder `backups` inside its data folder, and keeps the last 7 copies. The demo is not copied.
- To go back to a copy: stop the server, delete `smartclass.db-wal` and `smartclass.db-shm`, put the copy in place of `smartclass.db`, and start it.
- The copies are on the same disk, without the uploaded files. Against the loss of the whole disk only a backup of the volume helps.
- When the volume is full, people can still read, and everything they try to save answers that the server has no space (`NO_SPACE`). Make the volume larger.

**Test accounts**
- All visitors share them, so use only invented information.
- They can do everything that a real account can, but they never meet real people in a course.
- [sandbox.py](../../backend/accounts/sandbox.py) limits the amounts, for example 150 AI calls in a day for all of them together.
- If visitors delete the sample course, the next start of the server brings it back.

**Email**
- Railway blocks SMTP on its Hobby plan, so use Brevo or Resend.
- In Brevo, verify the sender address. If **Security > Authorized IPs** blocks unknown addresses, Railway's requests are refused.
- Without your own domain, Resend delivers only to the address of your own Resend account.
- Students get updates about homework. With the default limit that is 100 a day, and the rest waits for the next day. For large courses raise `EMAIL_DAILY_LIMIT`, up to what your mail service allows.
- One email address gets at most 10 codes a day from one internet address, and 30 in all.

**Deployments** stop the server for a moment, so do not deploy during a lecture.

## Updating an older copy

The app does not convert old databases. If it stops with "This database is from an older version", the old data is not changed. Set `SMARTCLASS_DATA_DIR` to a new folder, such as `data/new`.
