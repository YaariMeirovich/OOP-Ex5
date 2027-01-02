# Use Cases & Main Components

## 1. Client stories
We wrote these stories ourselves. They are not interviews with real lecturers or students.

| # | As a… | I want to… | So that… |
|---|---|---|---|
| 1 | student | check in with my phone camera | it takes a few seconds |
| 2 | student | understand what went wrong when check-in fails | I know the next step |
| 3 | lecturer | compare check-ins with my own count | a shared code is noticed more easily |
| 4 | lecturer | download attendance with absent students too | I have a full record |
| 5 | student | see the slide on my own screen | I don't lose the lecture because of one slide |
| 6 | student | open the slides after class | I can study from them |
| 7 | student | say that a slide is not clear, and write what exactly, without my name | I don't have to be the one who stops the class |
| 8 | lecturer | see after class what was not understood | I know what to explain again |
| 9 | student | add "Me too" to a question | I don't write it again |
| 10 | lecturer | know which questions are still open | nobody is forgotten |
| 11 | lecturer | let students vote, discuss and vote again | they explain the topic to each other |
| 12 | student | practice with questions from my own course | I check myself at home |
| 13 | student | answer in the way that fits: choose, write code, write text, or photograph my notebook | I practice the real thing |
| 14 | student | get homework feedback with clear things to fix | I improve the work and not only read a grade |
| 15 | lecturer | approve or change every AI suggestion | the decision is mine |
| 16 | lecturer | show the projector without names | private information stays private |
| 17 | student | ask for attendance from home, or be added when my phone is dead | the report is fair |
| 18 | lecturer | upload my syllabus and get a course page | I do not write it twice |
| 19 | student | find the schedule, the grades and the books on one page | I do not search in old emails |
| 20 | lecturer | paste the emails of my students | they join without a course code |
| 21 | administrator | add a lecturer or a student from any computer or phone | they can sign in at once, without files and commands |
| 22 | administrator | disable a person and bring them back | access ends today, and no grade is lost |

## 2. Use case diagram
The number leads to the description in [part 3](#3-main-use-cases). Which requirement belongs to which use case is in the [traceability table](traceability.md).

```mermaid
flowchart LR
    L([Lecturer])
    V([Visitor])
    A([Site manager / administrator])
    S([Student])
    M([Email server])
    AI([Gemini, optional])
    Z([Zoom, optional])
    GH([GitHub])

    subgraph APP["SmartClass Live"]
        P1["Sign in with a code (UC-16)"]
        P2["Join a course (UC-7)"]
        P3["Check in with QR (UC-3)"]
        P4["Count, approve, export (UC-2)"]
        P5["Attendance without a scan (UC-12)"]
        P6["Follow the slides (UC-4)"]
        P7["Say what is not clear (UC-1)"]
        P8["See what was not understood (UC-1)"]
        P9["Ask and answer (UC-17)"]
        P10["Polls (UC-5)"]
        P11["Practice (UC-10)"]
        P12["Homework and revision (UC-6)"]
        P13["Course page from a syllabus (UC-11)"]
        P14["Summary (UC-18)"]
        P15["Zoom link (UC-18)"]
        P16["Try a test account (UC-8)"]
        P17["Update the people (UC-9)"]
        P18["Prepare a lecture (UC-13)"]
        P19["Take the quick tour (UC-14)"]
        P20["Manage institutions (UC-15)"]
        P21["Manage lecturers and students (UC-15)"]
        P22["Import and export people (UC-15)"]
        P23["Import submissions (UC-19)"]
    end

    L --- P1 & P2 & P4 & P5 & P6 & P8 & P9 & P10 & P12 & P13 & P14 & P15 & P18 & P19 & P23
    S --- P1 & P2 & P3 & P5 & P6 & P7 & P9 & P10 & P11 & P12 & P13 & P14 & P15 & P19
    V --- P16
    A --- P1 & P17 & P20 & P21 & P22
    P1 --- M
    P4 & P8 & P11 & P12 & P13 & P14 & P23 --- AI
    P23 --- GH
    P14 & P15 --- Z
```

## 3. Main use cases

### UC-1: Find out what was not understood (main)
**Actors:** students, lecturer, Gemini (optional)

1. During the lecture a student presses **I'm lost** on a slide and can write what is not clear.
2. The lecturer sees how many students marked the slide, and the notes, without names.
3. After the lecture the tab **Not understood** lists the marked slides and the questions, the hardest first.
4. With a Gemini key they are also grouped into topics, each with an idea for explaining it again.
5. At home the student opens the same slides and practices on them.

**Other case:** no key, or a bad answer from Gemini → the slides and notes are still there.

### UC-2: Take attendance
**Actors:** lecturer, students, Gemini (optional)

1. The lecturer starts a lecture and presses **Project**. The QR appears on the projector.
2. Students scan it and are checked in.
3. The lecturer presses **Close check-in**, counts the room and types the number.
4. The app compares the headcount with the check-ins.
5. The lecturer approves and downloads an Excel file.

**Other cases:**
- More check-ins than people → start again, count again, or approve anyway. The difference is recorded.
- An optional photo gives an estimate. The lecturer still types the number.

### UC-2a: Take one photo with the guided camera
**Actors:** lecturer, Gemini. **Before:** the institution allows it, the class was told and agreed, and the site has a Gemini key.

1. After closing check-in the lecturer presses **Take a photo of the class** and allows the camera.
2. The frame around the picture is red while something is wrong, and one sentence says what to fix.
3. When the picture is good the frame turns green and the photo is taken by itself.
4. The lecturer looks at the photo and presses **Everyone is in the photo. Send**. This confirms that the class agreed.
5. The page shows the number, and the photo with a dot on everyone who was counted. The lecturer types the headcount.

**Other cases:** the frame stays red → **Take the photo anyway**. A problem with the camera → choose a photo file. No answer from Gemini → count by hand. More in [the guided photo](../smartscan/how-it-works.md).

### UC-3: Check in
**Actor:** student

1. The student points the phone camera at the QR, opens the link and signs in if needed.
2. The page says "You are checked in" and shows the time.

**Errors, each with one next step:** old code, check-in closed, not in the course, not a student account, QR of another lecture, camera blocked, no connection.

### UC-4: Follow the lecture
**Actors:** lecturer, student

1. The lecturer uploads the slides and moves between them. All phones follow.
2. A phone that lost Wi-Fi reconnects and shows the current slide.
3. After class the slides stay in the course.

### UC-5: Vote, discuss, vote again
**Actors:** lecturer, students

1. The lecturer opens a concept question. Students vote alone.
2. The lecturer sees the results. Students see only how many voted.
3. The lecturer presses **Discuss and revote**. Students talk and vote again.
4. The lecturer closes the voting. Everyone sees both rounds, and the correct answer if the lecturer marked one.

### UC-6: Improve homework
**Actors:** student, Gemini (optional), lecturer

1. The student submits files. Gemini reviews them twice and suggests a grade that only the lecturer sees, with a warning when the two reviews are far apart.
2. The lecturer edits and approves them, and can ask for a revision with up to 5 items. The student sees them when the due date passes.
3. The student ticks what was fixed, writes what changed and submits again.
4. The lecturer compares the versions and approves again. Until then the earlier grade stays.

**Other cases:** no Gemini key → the lecturer reviews by hand. A new version arrived meanwhile → the app asks the lecturer to look again before approving.

### UC-7: Join a course
**Actors:** student, lecturer

1. The student enters the course code.
2. The lecturer sees the name and email, and approves or declines. Until then the student sees nothing of the course.

**Without a request:** the lecturer sends the invitation link of the course, or pastes the email addresses of the students.

### UC-8: Try the site without an account
**Actor:** visitor

1. The visitor presses **Enter as a lecturer**, starts a lecture in the test course and shows the QR.
2. On a phone, or in a private window, a second visitor presses **Enter as a student** and checks in.

Everything is fictional and shared by all visitors. The number of courses, files and other items is limited.

### UC-9: Update the people
**Actor:** site manager

1. The manager edits `institution/lecturers.csv` and `institution/students.csv`.
2. `members preview` shows who would be added, changed or switched off.
3. `members apply` asks for "yes" and makes these changes.

**Other cases:** a bad row, or a list that changed since the preview → nothing is changed. Most of a list would be switched off → refused, unless the manager adds `--allow-many`.

### UC-10: Practice
**Actors:** student, Gemini (optional)

1. The student opens the tab **Practice**. The topics that were not clear come first.
2. The student asks for new questions from chosen lectures or assignments.
3. The student answers with a choice, code, text or a photo, and can ask for up to three hints.
4. The page says whether the answer is right, partly right or wrong, explains why, and links to the slide.
5. For anything else there is **Chat with the AI**.

**Other case:** no key → no new questions and no chat. In the ready questions of the sample course the app checks a choice, and the student compares an open answer with the solution.

### UC-11: Make a course page
**Actors:** lecturer, Gemini (optional)

1. The lecturer opens **Course page** and chooses the syllabus file.
2. The app puts the text in sections: schedule, grades, books, rules, contact.
3. The lecturer reads, edits and publishes. Students get a notification.

**Other case:** a scanned file without a Gemini key → the page asks for the text.

### UC-12: Attendance without a scan
**Actors:** student, lecturer

1. The lecturer says a 4-digit number only in the video call.
2. The student at home presses **I'm not in the room** and types it.
3. The lecturer accepts or declines. After accepting, the report says "Home, declared".
4. In the room, the lecturer adds a student who came late or has no phone.

**Limit:** the number can be forwarded, so it proves nothing by itself.

### UC-13: Prepare a lecture
**Actor:** lecturer

1. In the course the lecturer presses **New lecture**, adds the slides and writes the polls. Students do not see it.
2. In class the lecturer presses **Start the lecture**. Check-in opens, and the students get a notification.
3. Each prepared poll waits in **Polls** until the lecturer presses **Open the poll**.

**Other case:** another lecture of the course is live → it has to end first.

### UC-14: Take the quick tour
**Actor:** student or lecturer

1. At the first sign-in the person presses **Start quick tour**, or **Skip**.
2. A sample course opens. In six stops the tour shows the main buttons, and the person can try them.
3. **Help** opens the tour again.

### UC-15: Manage the people of an institution
**Actor:** administrator

1. The administrator signs in with an email code. The admin portal opens.
2. They add an institution, or open one from the list.
3. They press **Add user**, write a name and an email, choose lecturer or student, and save.
4. The person can sign in at once.

**Other cases:** many people → **Import CSV**, with a preview. Somebody leaves → **Disable**: they are signed out at once, and their work stays.

### UC-16: Sign in
**Actors:** lecturer or student, email server

1. The person writes an email address and presses **Send me a code**.
2. An 8-digit code arrives by email. The page asks for it.
3. The person types the code and the home page opens. A link or a QR that brought them here continues from the same place.

**Other cases:** an address that is not in the lists gets the same answer, but no email. A wrong code can be tried 5 times. A site without a mail service says so.

### UC-17: Ask and answer
**Actors:** student, lecturer

1. During the lecture or after it a student writes a question. It belongs to the slide on the screen, or to no slide.
2. Classmates who have the same question press **Me too**. Everyone sees the number and nobody sees who.
3. The lecturer or a classmate answers.
4. The student who asked presses **Got it** or **Still unclear**. The lecturer can show only the open questions.

**Other case:** a new answer after **Got it** → the mark is cleared and the student decides again.

### UC-18: Summarize a lecture
**Actors:** lecturer, students (they read), Gemini (optional), Zoom (optional)

1. After the lecture the lecturer opens **Summary** and chooses a recording, or pastes a YouTube link.
2. In the background Gemini writes a transcript with times, writes a summary, and compares the summary with the transcript and the slides. The lecturer can continue working.
3. The lecturer reads the transcript when something looks wrong, and edits the summary. Students see it in the page of the lecture.

**Other cases:** no key → the lecturer writes the summary. The lecturer wrote something meanwhile → the text of the lecturer stays. The summary failed → the lecturer writes it again from the saved transcript. With Zoom, the lecturer creates a meeting from the lecture, and key sentences of its transcript are added after it, without the names of the speakers.

### UC-19: Import submissions from Excel
**Actors:** lecturer, GitHub, Gemini (optional). **Before:** the students are in the course, and their repositories are public.

1. The lecturer opens an assignment and chooses an Excel or CSV file. Each line has a student, by email or name, and a link to a repository.
2. The server downloads the repositories in the background. The page shows the state of every line.
3. Every repository becomes a submission, with an AI review like any other. The lecturer approves the grades as in UC-6.

**Other cases:** two students in one line → each gets the submission. A private repository, a wrong link or an unknown student → the line says so, and the others go on. The student handed in too → the same content changes nothing, and with other content the work of the lecturer counts and the other one is kept aside. The student is told only if the lecturer was first. Importing the same file again → the newest version, until there is a grade. Trying the review on real work → a **trial course**, which only the lecturer sees and nobody is told about.

## 4. Main software components

The arrows show the main dependencies, not every import. `backend/` and `frontend/` are the folders of the repository.

```mermaid
flowchart LR
    subgraph Client["Browser: frontend/"]
        HOME["Course pages: app.js, courses.js, lecture.js, homework.js, submission.js, review-view.js, grading.js, import-submissions.js, course-page.js and others"]
        CHECK["Attendance: scanner.js, attendance.js, room-photos.js, exceptions.js, mobile-photo.html"]
        SCAN["Guided photo: smartscan/"]
        LIVEJS["Live lecture: live.js, discussion.js, polls.js"]
        PREP["Before class: drafts.js"]
        TOUR["Quick tour and help: tour/, help/"]
        LOOP["After class: after-class.js, unclear.js, stuck.js, practice.js, practice-chat.js"]
        PROJ["Projector: projector.html, projector.js"]
        ADMINJS["Admin portal: admin.html, js/admin/"]
        SHARED["Shared by the pages: dom.js, ai-text.js, dialogs.js, motion.js, studio.js, i18n/"]
    end

    subgraph Server["FastAPI: backend/app.py"]
        AUTH["auth.py, administrator.py, limits.py: codes and sessions"]
        MAIL["mail.py: sends codes and updates"]
        PEOPLE["members.py, sync.py, roster.py: people of the institution"]
        ACCESS["access.py: who may use the site"]
        ADMIN["admin/: institutions, users, CSV, activity log"]
        SAND["invites.py, sandbox.py: test accounts"]
        COMMON["common.py, rules.py: permissions, errors, transactions"]
        COURSE["courses.py, links.py: courses, joining, notifications"]
        ATT["attendance.py, exceptions.py, count.py and others: attendance"]
        LIVE["live.py: WebSocket, slides"]
        DISC["discussion.py, polls.py: questions, polls"]
        DRAFT["drafts.py: lectures in preparation"]
        UNCLEAR["unclear.py: marked slides, notes, topics"]
        STUDY["practice.py, tutor.py: practice questions, and the chat with the AI"]
        PAGE["page.py: course page from a syllabus"]
        HW["assignments.py, grading.py, publishing.py, review.py, imports.py and others: homework"]
        SUM["summaries.py, summary_job.py, recording.py: recordings"]
        HUB["hub.py: one room per lecture"]
        MEDIA["media.py: slide images, Zoom"]
        AI["ai.py: Gemini client"]
        FILE["uploads.py, pictures.py, excel.py, clock.py, report_words.py: files"]
    end

    DB[("SQLite: models/, database.py, backup.py")]
    FILES[("Data folder: slides, homework")]
    SMTP["Email service"]
    GEM["Gemini API"]
    GH["GitHub"]
    ZOOM["Zoom API"]

    HW -->|"public repositories"| GH
    Client -->|HTTPS| Server
    SCAN -->|"one photo"| CHECK
    HUB -->|WebSocket| LIVEJS
    HUB -->|WebSocket| PROJ
    ATT & DISC & LIVE & DRAFT & UNCLEAR & SUM & COURSE & MEDIA --> HUB
    LIVE & DRAFT --> MEDIA
    ATT & HW & SUM & UNCLEAR & STUDY & PAGE --> AI
    Server --> DB
    MEDIA & HW & PAGE --> FILES
    ATT & HW & STUDY --> FILE
    AUTH --> MAIL --> SMTP
    AUTH & COURSE & PEOPLE & ADMIN --> ACCESS
    ADMINJS --> ADMIN
    AI --> GEM
    MEDIA --> ZOOM
```

### Server: `backend/`

| Folder | Main files |
|---|---|
| **core/** | `models/`: the tables and their rules. `access.py`: who may use the site or join a course. `common.py`: permission checks and transactions. `hub.py`: sends one fresh state to all open screens of a lecture. `once.py`: a press that is sent again after a lost answer is saved once. `backup.py`: one copy of the database a day. `assets.py`: the pages and their files, which the browser keeps until the next update |
| **accounts/** | `auth.py`: codes and sign-in. `administrator.py`: the separate sign-in of the administrator. `members.py`, `sync.py`: the membership files. `sandbox.py`: limits of the test accounts |
| **admin/** | The admin portal. `guard.py`: the permission check and the activity log |
| **courses/** | `courses.py`: courses, joining, notifications. `links.py`: invitation links. `page.py`: the course page |
| **classroom/** | `attendance.py`: QR, headcount, approval. `count.py`: photo estimate. `exceptions.py`: home, late, no phone. `live.py`: WebSocket and slides. `discussion.py`: questions. `polls.py`: polls. `drafts.py`: lectures in preparation. `unclear.py`: what was not understood. `media.py`: slide images and Zoom |
| **homework/** | `assignments.py`: assignments and submissions. `grading.py`: approval, revision, comparing versions. `publishing.py`: when a grade reaches the student. `views.py`: what each side may see of a submission. `review.py`: the AI review from the upload to the result, with its retries. `work.py`: what the AI gets, without names. `review_prompt.py`: the words of the question. `second_opinion.py`: the solution it is compared with, and the choice between two reviews. `assessment.py`: what is kept from the answer. `import_table.py`: reading the Excel file. `imports.py`: the submissions from it, as an `ImportJob` with an `ImportRow` for each line. `same_work.py`: whether two submissions hold the same work. `comparison.py`: comparison for the lecturer. `deadlines.py`: looks every minute which due dates have passed. `email_updates.py`: updates to students |
| **learning/** | `practice.py`: practice questions. `practice_ai.py`: what it asks of Gemini. `tutor.py`: the chat with the AI. `fitting.py`: which slides of a whole semester both of them send. `summaries.py`: the routes of a summary. `summary_job.py`: writing it in the background, and `recording.py`: the transcript, the summary and its check |
| **services/** | `ai.py`: all calls to Gemini, with retries and a backup model. `mail.py`: Brevo, Resend or SMTP. `uploads.py`: checks, stores and reads uploaded files. `redaction.py`: hides names and emails. `attachments.py`: the pictures and scanned pages that Gemini looks at. `github.py`: finds and downloads a public repository. `word_text.py` and `pdf_pictures.py`: the formulas of a Word file and the pictures inside a PDF. `word_lists.py`: the numbers that Word writes before a list. `pdf_lines.py`: the order of the words in a Hebrew PDF, and the steps of code. `pictures.py`: removes metadata from photos. `excel.py`: Excel files |

### Pages: `frontend/`

| Part | What it does |
|---|---|
| **index.html**, **js/** | The main page for lecturers and students, one file for each topic |
| **projector.html** | The projector window. It shows no names |
| **mobile-photo.html** | The phone page that takes the photo of the class |
| **js/smartscan/** | [The guided camera](../smartscan/how-it-works.md) (SmartScan) |
| **js/tour/**, **js/help/** | The quick tour, and the "?" of every area |
| **js/i18n/** | The Hebrew texts |
| **admin.html**, **js/admin/** | The admin portal |

## 5. Architecture: how it runs and why

```mermaid
flowchart LR
    PHONE["Phones and computers: a browser"]
    subgraph RAIL["Railway: one container from our Dockerfile"]
        PROXY["HTTPS and the public address"]
        APP["One Uvicorn worker: FastAPI, the live rooms and the background jobs"]
        VOL[("One disk: SQLite and the uploaded files")]
    end
    OUT["Gemini, Brevo, Zoom: all optional"]
    PHONE -->|"HTTPS and WebSocket"| PROXY --> APP --> VOL
    APP -->|HTTPS| OUT
```

**Three layers.** The browser draws and asks. The feature packages (`accounts`, `courses`, `classroom`, `homework`, `learning`, `admin`) check permissions and carry out one action each. `core` and `services` know nothing about the features above them.

| Rule | Why | What keeps it |
|---|---|---|
| The server decides everything. The page only hides what the server would refuse | A student can change the page, but not the server | The test of all routes |
| A rule about one object is a method of its class, for example `Session.approve_attendance`, `Poll.start_second_vote` or `Submission.put_version` | The rule cannot be forgotten in another route | Tests of the models through the API |
| All Gemini calls go through `services/ai.py`, and all emails through `services/mail.py` | Retries, limits and a stand-in for the tests are in one place | The tests block the network |
| Packages do not import each other in a circle | Each one can be read and tested alone | `test_packages_do_not_import_each_other_in_a_circle` |
| After every change the hub sends the full state of the lecture, not the difference | A phone that missed something is right again after one message | `test_slide_sync_and_reconnect` |

| Decision | What we gain | What we pay |
|---|---|---|
| One program and not several services | One command to run and one place to look. Two people can understand all of it | All parts are updated together, with a short stop |
| One worker, with the live rooms in its memory | No Redis. A slide reaches 100 phones in about 0.1 seconds | A second worker would not see the rooms of the first. For more classes the rooms would have to move to Redis, and SQLite to PostgreSQL |
| SQLite, with a write lock before checking | No server to install. Two scans at the same moment cannot count twice | One write at a time. Enough for a class, not for a university |
| Plain JavaScript without a build step | Opens and changes like in Ex2 | We keep the order of the files and the shared functions ourselves |
