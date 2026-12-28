# Running SmartClass Live

The details behind the [quick guide](../README.md): phones, looks, settings, Docker and Railway.

## Use real phones

`localhost` on a phone is the phone itself, so start the server on the network and tell it its address:

```powershell
$env:DEMO = "1"; $env:PUBLIC_URL = "http://192.168.1.20:8000"   # the laptop's own address
.venv\Scripts\python -m uvicorn main:app --host 0.0.0.0
```

- `PUBLIC_URL` is the address inside the QR. Without it the QR uses the address the lecturer opened.
- Over plain HTTP the **in-page camera does not open**, because browsers allow it only on HTTPS. The **phone's own camera app** works without HTTPS: it opens the link in the QR. Typing the code works too.
- [SmartScan](smartscan.md) needs the camera inside the page, so on a phone it needs **HTTPS**. Without it, choosing photo files still works. [Three ways to try it on a phone](smartscan.md#trying-it-on-your-own-computer).
- With HTTPS (a hosting service or a reverse proxy) set `PUBLIC_URL=https://your-address`. The proxy must also pass WebSockets.
- In demo mode anybody who can open the page can sign in as anybody. Use it only with invented accounts on a network you trust.

## Three looks

| Look | What it is |
|---|---|
| `light` | The default, called "The Lit Room": light pages with dark text. Strong blue marks the main action and the area around the slide. Light green and orange show states. Its drawings and fonts are stored in the project |
| `future` | A dark, futuristic look |
| `classic` | The Ex2 style |

One command switches, and the same command with another name switches back:

```powershell
.venv\Scripts\python manage.py theme future
```

- Works while the server runs. Reload the page to see it.
- Only one word is saved, in `theme.txt` in the data folder. If you changed `SMARTCLASS_DATA_DIR`, set the same value first. In Docker: `docker exec <container> python manage.py theme classic`.
- `future` is one stylesheet in [frontend/css/themes](../frontend/css/themes), loaded after the classic ones. `light` replaces them with its own files in [frontend/css/studio](../frontend/css/studio) and arranges the same page with [studio.js](../frontend/js/studio.js). Features, code and data are the same in all three, and the browser tests run on all of them.

## The demo in Hebrew

```powershell
.venv\Scripts\python manage.py demo --language he
```

The same example course, with Hebrew names, texts and slides. The page opens in Hebrew. When a visitor presses the language button, that choice is remembered in the browser. For a live lecture, upload `examples/demo-he.pdf`. All the texts are in [backend/core/example_texts.py](../backend/core/example_texts.py), in both languages.

## The demo with three invented students

```powershell
.venv\Scripts\python manage.py demo --with-students
```

For whoever tries the demo alone. [tools/demo_students.py](../tools/demo_students.py) signs in as the three students and uses the same requests and WebSocket as a phone. In every live lecture they check in, press "I'm lost" on slide 2, vote, finish tasks, and after class ask to go over slide 2. When a question has a correct answer, one of three is right in the first vote and all of them in the second. This is written in the program, so the numbers say nothing about real students. It works only inside the temporary demo and can be combined with `--language he`.

## The demo with the admin portal

```powershell
.venv\Scripts\python manage.py demo --admin
```

Sign in as `admin@example.com` on the ordinary sign-in page. The people are the invented people of the demo.

## Demo mode and real services

| Service | In the demo | For real use | Tested for real? |
|---|---|---|---|
| Email codes | Shown on the login page | `JWT_SECRET`, `BREVO_API_KEY` or `RESEND_API_KEY` with `EMAIL_FROM`, or `SMTP_*`; HTTPS, and no `DEMO` | **No.** Tests replace all three |
| Gemini (photo estimate, video summary, homework review) | Off. The app says so and offers the manual way | `GEMINI_API_KEY` | Photo estimate: [one small trial](testing-strategy.md#one-trial-with-the-real-gemini). Homework and video: **not in this project**, Ex2 used them with real files. Tests use prepared answers |
| SmartScan | Off, because it needs Gemini | `GEMINI_API_KEY` of a [paid project](smartscan.md#what-happens-at-google), HTTPS on a phone | **No.** Not on a real phone and not in a real class. Tests use a drawn classroom |
| Zoom link and transcript | Off. The button is hidden | Server-to-server app, `ZOOM_*`, a public HTTPS address | **No.** Tests use a simulated Zoom |
| PowerPoint slides | PDF always works. PPTX needs LibreOffice | LibreOffice (included in the Docker image) | **Yes, one real file**, in a test on Linux with LibreOffice. We did not try a conversion inside the Docker image |

A demo **ignores** Gemini, Google and Zoom keys that are already set on the computer, so it cannot cost money or send files away by accident. `DEMO_USE_SERVICES=1` turns them on. Demo and real data are kept in separate folders (`data/demo`, `data/real`).

Nothing is faked on screen: without a key the app shows an error and never an invented count, grade or summary.

## Roster CSV

This older command fills people, courses and enrollments from one file. To keep a list of people without courses, use the [membership files](../institution/README.md).

```csv
email,name,course_id,course_title,role
lecturer@example.com,Dana Lecturer,CRS-101,Introduction to Computer Science,lecturer
student@example.com,Noa Student,CRS-101,Introduction to Computer Science,student
```

`.venv\Scripts\python manage.py roster roster.csv` (with the same `DEMO` and `SMARTCLASS_DATA_DIR` as the server; it prints which database it filled)

- One row for each person in each course. UTF-8, exactly this header.
- One bad row cancels the whole import. Importing again merges and does not remove anybody.
- A person has one role, and a course has one lecturer.
- Git ignores every `*.csv` except the two demo files and the empty `*.example.csv` templates in `examples/`, so a real roster is not committed by mistake.

## Environment variables

| Variable | Meaning |
|---|---|
| `DEMO` | `1` = local demo. Codes on screen, cookies over HTTP, `examples/demo.csv` loaded into an empty database |
| `DEMO_LANGUAGE` | `he` = with `DEMO=1`, the demo people and course are Hebrew, and a new visitor sees the page in Hebrew |
| `DEMO_USE_SERVICES` | `1` = let a demo use the Gemini and Zoom keys below. Off by default |
| `JWT_SECRET` | At least 32 random characters. Required without `DEMO`. On Railway it can stay empty: see [Railway](#railway) |
| `PUBLIC_URL` | Address that students open, used in the QR. On Railway the public domain is used when this is empty |
| `PORT` | Port inside the container. Default 8000. Hosting services set it |
| `INSTRUCTOR_INVITE_CODE`, `LEARNER_INVITE_CODE` | Private codes that open fictional test accounts. At least 20 characters, and different |
| `PUBLIC_TEST_LEARNERS`, `PUBLIC_TEST_INSTRUCTOR` | `PUBLIC_TEST_LEARNERS=1` = every visitor can open the fictional test students and the test lecturer without a code. Off by default. `PUBLIC_TEST_INSTRUCTOR=0` keeps the lecturer closed, `1` opens it alone |
| `BREVO_API_KEY` or `RESEND_API_KEY`, with `EMAIL_FROM` | Email codes over HTTPS with [Brevo](https://www.brevo.com) or [Resend](https://resend.com). Brevo is used first, then Resend, then SMTP |
| `OPEN_STUDENT_SIGNUP` | `1` = an unknown email becomes a student after the correct code. Off by default: only people in the roster can sign in |
| `EMAIL_DAILY_LIMIT` | Sign-in emails in one day (UTC). Default 200. New addresses can use at most half |
| `SUPER_ADMIN_EMAIL`, `SUPER_ADMIN_NAME` | The address of the one administrator, who signs in with an email code and opens the [admin portal](admin-guide.md). The name is optional and only for the greeting. Empty = the portal is closed |
| `ADMIN_MANAGED_ACCESS` | `1` = only people with an active institution in the portal can sign in. It is stronger than `OPEN_STUDENT_SIGNUP`, invitations and the membership files, and does not change the test accounts. [Assign everybody first](admin-guide.md#turning-it-on-safely-railway) |
| `MEMBERS_SYNC_KEY` | Lets `manage.py members --site` update the people of this server. At least 32 random characters. Empty = off |
| `SMARTCLASS_DATA_DIR` | Folder for the database, slides and homework files, with a `demo` and a `real` subfolder. Default `data` |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` | Email with STARTTLS. Port 587 by default |
| `GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_FALLBACK_MODEL` | Optional AI. Google may charge for it |
| `SMARTSCAN` | `0` = hide [SmartScan](smartscan.md), the guided camera for the photo estimate. The ordinary photo steps stay. Empty = on. SmartScan also needs `GEMINI_API_KEY` |
| `ZOOM_ACCOUNT_ID`, `ZOOM_CLIENT_ID`, `ZOOM_CLIENT_SECRET`, `ZOOM_HOST`, `ZOOM_WEBHOOK_SECRET` | Optional Zoom. Webhook address: `<PUBLIC_URL>/api/zoom/webhook` |
| `SOFFICE` | Path to LibreOffice if it is not on the PATH |

[.env.example](../.env.example) lists them all, except `PORT`. Uvicorn can read a file with `--env-file .env`. Never commit `.env`.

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
| `PUBLIC_TEST_INSTRUCTOR` | Not needed when `PUBLIC_TEST_LEARNERS=1`: visitors can then also enter as "Test Instructor", and do everything that a real lecturer account does. `0` keeps it closed |
| `INSTRUCTOR_INVITE_CODE` | Only when the test lecturer is not open to all: a private random code for the full test lecturer, who can also upload |
| `PUBLIC_TEST_LEARNERS` | `1`: visitors choose "Test Learner 1" to "Test Learner 5" and press Enter, without a code |
| `LEARNER_INVITE_CODE` | Only without `PUBLIC_TEST_LEARNERS`: a different private code for the test students |
| `BREVO_API_KEY`, `EMAIL_FROM` | For real email codes. `EMAIL_FROM` is the sender that Brevo verified, for example `SmartClass <you@example.com>` |
| `OPEN_STUDENT_SIGNUP` | `1`: students can create their own account with a real email |
| `SUPER_ADMIN_EMAIL` | The administrator's own email address. Needs the two mail variables |
| `ADMIN_MANAGED_ACCESS` | Leave it out at first. `1` only after everybody has an institution: [the six steps](admin-guide.md#turning-it-on-safely-railway) |

Create each code on your own computer: `python -c "import secrets; print(secrets.token_urlsafe(24))"`

- **Do not set `DEMO`.** It shows sign-in codes to everyone, so the server refuses it on Railway.
- `JWT_SECRET` can stay empty. A random secret is created once in `/data/jwt_secret` and is used again after every restart. A backup of the volume contains it, so keep backups private.
- **Test accounts are shared** by all visitors, so use invented information only. Changing or removing a setting signs its users out.
- **The test accounts are a sandbox.** They can only be in courses of the test lecturer, and real people cannot be in those.
- **A public account does everything a real account does,** also with files, AI and Zoom when the server has the keys. The way in is the only difference. Because anybody can open it, [backend/accounts/sandbox.py](../backend/accounts/sandbox.py) limits the amounts: 100 files in an hour from one address, 150 AI calls and 5 video summaries in a day for all test accounts together, 100 courses, and 200 lectures in a course. When something is full, the page says so and nothing is deleted. The sample course can be changed and deleted too. When it is missing or empty, the next start of the server brings it back.
- Ten wrong invite codes from one address in ten minutes stop that address for a few minutes.
- **The email form is always on the sign-in page.** Until a mail service is connected, its button answers that email codes are not connected yet. After you add `BREVO_API_KEY` and `EMAIL_FROM` and the server starts again, it sends codes by itself.
- Railway blocks SMTP on its Hobby plan, so use Brevo or Resend there. In Brevo, verify one sender address and check **Security > Authorized IPs**: if unknown addresses are blocked, Railway's requests are refused. Without your own domain, Resend delivers only to the address of your own Resend account.
- **Real lecturers and students are added in the [admin portal](admin-guide.md).** Without it they come from the [membership files](../institution/README.md): set `MEMBERS_SYNC_KEY` and run `python manage.py members apply --site https://your-app.up.railway.app` on your computer. Lecturers can only be added in the portal, this way or with a roster.
- **With `OPEN_STUDENT_SIGNUP=1`** an unknown email can also become a student. A new student is in no course: the student asks with the course ID, and the lecturer approves. Add lecturers to the file first, because an account keeps its role.
- One email gets at most 10 codes a day from one address on the internet, and 30 in all. If an email does not arrive, the service log says "Sign-in email failed" with the provider's status, and never the address or the code.
- Every deployment stops the old server first, so do not deploy in the middle of a lecture.

## Updating an older copy

The app does not convert old databases. When only new tables are missing, an older database opens as usual. When an old table needs a new column, the server stops with "This database is from an older version". Your data was not changed. Start with a new folder:

```powershell
$env:SMARTCLASS_DATA_DIR = "data/new"
```

The very first version kept its database directly in `data/smartclass.db`. That file is not used any more and stays as it is.
