# Use Cases & Main Components

## 1. Client stories
We wrote these stories ourselves. They are not interviews with real lecturers or students.

| # | As a… | I want to… | So that… |
|---|---|---|---|
| 1 | student | check in with my phone camera | it takes a few seconds |
| 2 | student | understand what went wrong when check-in fails | I know the next step |
| 3 | lecturer | compare check-ins with my own count | a shared code is noticed more easily |
| 4 | lecturer | download attendance with absent students too | I have a full record |
| 5 | student | see the slide on my own screen, also after class | I don't lose the lecture because of one slide |
| 6 | student | open the slides after class | I can study from them |
| 7 | student | say that a slide is not clear, and write what exactly, without my name | I don't have to be the one who stops the class |
| 8 | lecturer | see after class what was not understood | I know what to explain again |
| 9 | student | add "Me too" to a question | I don't write it again |
| 10 | lecturer | know which questions are still open | nobody is forgotten |
| 11 | lecturer | let students vote, discuss and vote again | they explain the topic to each other |
| 12 | student | practise with questions from my own course | I check myself at home |
| 13 | student | answer in the way that fits: choose, write code, write text, or photograph my notebook | I practise the real thing |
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

The numbers inside the diagram belong to the diagram only. The written use cases in section 3 have their own numbers.

```mermaid
flowchart LR
    L([Lecturer])
    V([Visitor])
    A([Site manager / administrator])
    S([Student])
    M([Email server])
    AI([Gemini, optional])
    Z([Zoom, optional])

    subgraph SmartClass Live
        UC1[Sign in with a code]
        UC2[Join a course]
        UC3[Check in with QR]
        UC4[Count, approve, export]
        UC5[Attendance without a scan]
        UC6[Follow the slides]
        UC7[Say what is not clear]
        UC8[See what was not understood]
        UC9[Ask and answer]
        UC10[Polls]
        UC11[Practise]
        UC12[Homework and revision]
        UC13[Course page from a syllabus]
        UC14[Summary]
        UC15[Zoom link]
        UC16[Try a test account]
        UC17[Update the people]
        UC18[Prepare a lecture]
        UC19[Take the quick tour]
        UC20[Manage institutions]
        UC21[Manage lecturers and students]
        UC22[Import and export people]
    end

    L --- UC1 & UC2 & UC4 & UC5 & UC6 & UC8 & UC9 & UC10 & UC12 & UC13 & UC14 & UC15 & UC18 & UC19
    S --- UC1 & UC2 & UC3 & UC5 & UC6 & UC7 & UC9 & UC10 & UC11 & UC12 & UC13 & UC14 & UC19
    V --- UC16
    A --- UC1 & UC17 & UC20 & UC21 & UC22
    UC1 --- M
    UC4 & UC8 & UC11 & UC12 & UC13 & UC14 --- AI
    UC14 & UC15 --- Z
```

## 3. Main use cases

### UC-1: Find out what was not understood (main)
**Actors:** students, lecturer, Gemini (optional)

1. During the lecture a student presses **I'm lost** on a slide and can write what exactly is not clear.
2. The lecturer sees how many students did not understand the slide, and the notes, without names.
3. The lecture ends. **Not understood** lists the marked slides and the questions, the hardest first.
4. With a Gemini key the notes and questions are grouped into topics, each with an idea how to explain it again.
5. At home the student opens the same slides and practises on them.

**Other cases:** the student understood after all → the same press takes the mark back. Nobody marked a slide → the page says so. No key, or a bad answer from Gemini → the slides and notes are still there, and nothing is invented.

### UC-2: Take attendance
**Actors:** lecturer, students, Gemini (optional)

1. The lecturer starts a lecture. The QR appears on the projector.
2. Students scan it and are checked in.
3. The lecturer presses **Close check-in** and counts the room.
4. The app compares the headcount with the check-ins.
5. The lecturer approves and downloads Excel or CSV.

**Other cases:**
- More check-ins than people → restart, count again, or approve with the difference recorded.
- Optional photos → an estimate per photo. The lecturer still types the number. A guided camera can take them (UC-2a).
- A student came late or has no working phone → the lecturer adds the student with that reason (UC-12).
- "Reopen check-ins" → the old count is removed, and the lecturer counts again.

### UC-2a: Take the photos with SmartScan
**Actors:** lecturer, Gemini. **Before:** the institution allows it, the class was told and agreed, the site has a Gemini key.

1. After closing check-in the lecturer opens **Smart scan**, on the phone or on the computer, and allows the camera.
2. The page says one thing at a time and shows it: an arrow, a frame that turns green, a map of the class.
3. When the whole class is in the picture, steady and sharp, the page takes the photo by itself. Then it asks for one step to the left, for two to the right, and moves the camera closer to the back rows.
4. The lecturer looks at the photos, removes what is not good and presses **Send**, which confirms that the class agreed.
5. The page shows one number for all the photos. The lecturer types the headcount.

**Other cases:** somebody is cut at the edge → the page says where to turn, and after a while takes the photo and marks it. A step does not work out → it is skipped, by the lecturer or by itself. No zoom → the page asks to walk closer. Camera blocked, no HTTPS or no camera → the reason, and photo files. No connection → the photos stay and can be sent again. No answer from Gemini → count by hand, as always.

### UC-3: Check in
**Actor:** student

1. The student points the phone camera at the QR and opens the link.
2. They sign in if needed.
3. They see "You are checked in" with the time.

**Errors, each with one next step:** old code, check-in closed, not in the course, not a student account, QR of another lecture, camera blocked, no connection.

### UC-4: Follow the lecture
**Actors:** lecturer, student

1. The lecturer uploads the slides and moves between them. All phones follow.
2. The student sees the same slide and cannot move it. Without slides this part of the screen is not shown.
3. The phone loses Wi-Fi and reconnects. It shows the current slide.
4. After class the slides stay in the course.

### UC-5: Vote, discuss, vote again
**Actors:** lecturer, students

1. The lecturer opens a concept question. Students vote alone.
2. The lecturer sees the split. Students do not.
3. The lecturer presses **Discuss and revote**. Students talk and vote again.
4. The lecturer closes the voting. Everyone sees both rounds and the correct answer.

### UC-6: Improve homework
**Actors:** student, Gemini (optional), lecturer

1. The student submits files. Gemini suggests a review and a grade that only the lecturer sees.
2. The lecturer edits, approves, and can ask for a revision with up to 5 items.
3. The student ticks what was fixed, writes what changed and submits again.
4. The lecturer compares the versions and approves again. Until then the earlier grade stays.

**Other cases:** no Gemini key → the lecturer reviews by hand. A new version arrived meanwhile → the app asks the lecturer to look again before approving.

### UC-7: Join a course
**Actors:** student, lecturer

1. The student enters the course code.
2. The lecturer sees the request with name and email, and approves or declines.
3. Before the approval the student sees nothing of the course.

**Other ways:** the lecturer sends the invitation link of the course, and a student who opens it and signs in is in the course at once. Or the lecturer pastes email addresses. A registered student is in the course at once, and whoever has no account yet joins at the first sign-in.

### UC-8: Try the site without an account
**Actor:** visitor

1. The visitor presses **Enter as a lecturer**, starts a lecture in the test course and shows the QR.
2. On a phone, or in a private window, a second visitor presses **Enter as a student** and checks in.
3. Both can use questions, polls and slides. Everything is fictional and shared by all visitors.

**Other cases:** a test account can do everything that a real account can. When a visitor reaches a limit on the amount, the page says so. Two accounts in one browser → the older tab stops and explains.

### UC-9: Update the people
**Actor:** site manager

1. The manager edits `institution/lecturers.csv` and `institution/students.csv`.
2. `members preview` shows who would be added, renamed or switched off. Nothing changes yet.
3. `members apply` makes exactly these changes, here or on the server.

**Other cases:** a bad row, or a list that changed since the preview → nothing is changed. More than half of a list would disappear → an extra confirmation.

### UC-10: Practise
**Actors:** student, Gemini (optional)

1. The student opens **Practice** in the page of the course. The topics that were not clear come first: practise one, or mark it as understood.
2. The student asks for new questions: from which lectures or assignments, and of which kind. The page shows that they are being written, and marks them when they come.
3. The answer fits the question: choose, a code window, or text with a photo of the notebook or a screenshot. Whoever is stuck asks for a hint, up to three times.
4. The page says right, partly or wrong, explains, and links to the slide.
5. For anything else the student opens **Chat with the AI**, writes a question or presses a ready one, and continues with more questions.

**Other cases:** no key → the ready questions work, a choice is checked, and an open answer is compared with the solution by the student. The chat says that it is not available. The first model does not answer → the backup model does. Both fail → the question stays in the field.

### UC-11: Make a course page
**Actors:** lecturer, Gemini (optional)

1. The lecturer opens **Course page** and chooses or drops the syllabus file.
2. The app keeps only what is about the course: schedule, grades, books, rules, contact.
3. The lecturer reads, edits and publishes. Students get a notification.

**Other cases:** a scanned file → Gemini can read it, and without a key the page asks for the text.

### UC-12: Attendance without a scan
**Actors:** student, lecturer

1. The lecturer says a 4-digit number only in the video call.
2. The student at home presses **I'm not in the room** and types it.
3. The lecturer accepts or declines. The student sees the decision, and the report says "Home, declared".
4. In the room, the lecturer adds a student without a phone, or one who came late.

**Other cases:** five wrong numbers → wait ten minutes. The student scans the QR after asking from home → the check-in counts, and the lecturer sees both. **Limit:** the number can be forwarded, so it proves nothing by itself.

### UC-13: Prepare a lecture
**Actor:** lecturer

1. In the course the lecturer presses **New lecture**. It opens in preparation, and the pencil gives it a name.
2. The lecturer adds the slides and writes the polls. Leaving and returning later is fine: the lecture waits in the course, marked **In preparation**.
3. In class the lecturer presses **Start the lecture**. The slides are ready and check-in opens. The lecture opens by itself for students who are in the app, and everybody gets a notification.
4. Each prepared poll waits in **Polls** until the lecturer presses **Open the poll**.

**Other cases:** another lecture of the course is live → it has to end first. A poll that was not opened → students never see it.

### UC-14: Take the quick tour
**Actor:** student or lecturer

1. At the first sign-in the person presses **Start quick tour**, or **Skip**.
2. A sample course opens. A light stands on the real button, and a card beside it says one sentence. The person may try it, or press **Next**. A student checks in, follows the slides, asks and votes. A lecturer starts a lecture, takes attendance, moves the slides and sees the votes.
3. After six stops the person is back in the same place. **Help** opens the tour again.

**Other cases:** a lecture is live → the offer waits. A code is scanned → the tour closes and the check-in opens. The page is loaded again in the middle → the sample is gone and the offer returns. The choice is kept in the browser, so another device offers the tour once more.

### UC-15: Manage the people of an institution
**Actor:** administrator

1. The administrator signs in on the ordinary page with an email code. The admin portal opens.
2. They add an institution, or open one from the list.
3. They press **Add user**, write a name and an email, choose lecturer or student, and save.
4. The person signs in with an email code, at once.

**Other cases:** many people → a CSV file, with a preview before anything is saved. Somebody leaves → **Disable**: they are signed out at once, and their work stays. The address already has an account → the page says so and changes nothing. The administrator also teaches → **My courses** opens that account.

## 4. Main software components

```mermaid
flowchart TB
    subgraph Client["Browser: frontend/"]
        HOME["Course pages: app.js, courses.js, course-link.js, lecture.js, sign-in.js, notifications.js, homework.js, summary.js, course-page.js"]
        CHECK["Attendance: scanner.js, attendance.js, room-photos.js, exceptions.js"]
        SCAN["SmartScan: smartscan/ camera.js, measure.js, detector.js, guide.js, smartscan.js"]
        LIVEJS["Live lecture: live.js, discussion.js"]
        PREP["Before class: drafts.js"]
        TOUR["Quick tour: tour/welcome.js, and sample.js, stops.js and guide.js inside its frame"]
        AREAS["Help of every area: help/areas.js, help/area-help.js"]
        LOOP["After class: after-class.js, unclear.js, stuck.js, practice.js, practice-chat.js"]
        PROJ["Projector: projector.js"]
        ADMINJS["Admin portal: admin.html, js/admin/"]
        SHARED["Shared by all pages: dom.js, dialogs.js, i18n/, studio.js (light look)"]
    end

    subgraph Server["FastAPI: backend/app.py"]
        AUTH["auth.py, limits.py: codes, session"]
        MAIL["mail.py: sends the codes"]
        PEOPLE["members.py, sync.py, roster.py: people of the institution"]
        ACCESS["access.py: who may use the site, and institutions apart"]
        ADMIN["admin/: institutions, users, CSV, activity log"]
        SAND["invites.py, sandbox.py: test accounts"]
        COMMON["common.py: permissions, transactions"]
        COURSE["courses.py: courses, joining, notifications"]
        ATT["attendance.py, attendance_report.py, exceptions.py, count.py: QR, headcount, home and late, photos, report"]
        LIVE["live.py: WebSocket, slides"]
        DISC["discussion.py: questions, polls"]
        DRAFT["drafts.py: lectures in preparation"]
        UNCLEAR["unclear.py: marked slides, notes, topics"]
        STUDY["practice.py, tutor.py: practice questions, and the chat with the AI"]
        PAGE["page.py: course page from a syllabus"]
        HW["assignments.py, overview.py, review.py, comparison.py, uploads.py: homework"]
        SUM["summaries.py: recordings"]
        HUB["hub.py: one room per lecture"]
        MEDIA["media.py: slide images, Zoom"]
        AI["ai.py: Gemini client"]
        FILE["pictures.py, excel.py, report_words.py: pictures and Excel files"]
    end

    DB[("SQLite: models, database.py")]
    FILES[("Data folder: slides, homework")]
    SMTP[Email server]
    GEM[Gemini API]
    ZOOM[Zoom API]

    Client -->|HTTPS| Server
    SCAN -->|"1 to 3 photos"| CHECK
    HUB <-->|WebSocket| LIVEJS
    HUB <-->|WebSocket| PROJ
    ATT & DISC & LIVE & UNCLEAR & SUM --> HUB
    LIVE --> MEDIA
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

| Component | What it does |
|---|---|
| **backend/accounts/auth.py** | Checks the code and creates the session. The only place that decides who the user is |
| **backend/accounts/roster.py, backend/accounts/limits.py** | Imports the roster CSV. Counts events for all the limits |
| **backend/services/mail.py** | Sends the codes with Brevo, Resend or SMTP |
| **backend/core/access.py** | The one place that answers "may this person use the site" and "may this person join this course" |
| **backend/accounts/administrator.py** | The separate session of the administrator |
| **backend/admin/** | The admin portal. `guard.py`: the one permission check and the activity log. `institutions.py`, `users.py`, `transfer.py` (CSV), `portal.py` (first page, sign-out). `accounts.py`: the shared questions to the database |
| **frontend/admin.html, frontend/js/admin/, frontend/css/admin/** | The pages of the portal, separate from the pages of the courses |
| **backend/accounts/members.py, backend/accounts/sync.py** | Compares the membership files with the accounts, and applies the changes. Here or over HTTPS |
| **backend/core/invites.py, backend/accounts/sandbox.py** | The fictional test accounts, and the limits on their amounts |
| **backend/core/theme.py** | Which look the pages use |
| **backend/core/common.py** | Permission checks and the write transaction that all modules share |
| **backend/courses/courses.py** | Courses, join requests, students, notifications |
| **backend/courses/links.py** | The invitation link of a course: create, replace, turn off, join, and the course name for the sign-in page |
| **backend/classroom/attendance.py, backend/classroom/count.py** | Rotating QR, check-in, headcount, approval. Photo estimate |
| **backend/classroom/attendance_report.py** | The Excel and CSV files of the attendance |
| **backend/services/excel.py, backend/services/report_words.py** | How every Excel file is built, and its Hebrew wording |
| **backend/services/pictures.py** | Checks a picture and removes its metadata before Gemini sees it |
| **backend/classroom/unclear.py** | Slides that students marked as not clear, their notes, and the topics after class |
| **backend/learning/practice.py** | Practice questions, checking, and the slides that the student marked. The kinds of questions are classes in backend/core/models/practice.py |
| **backend/learning/tutor.py** | The chat of the practice zone: what Gemini knows about the course, and the private conversation of each student |
| **backend/courses/page.py** | The course page, from the syllabus to publishing |
| **backend/classroom/exceptions.py** | Students at home, late or without a phone. Every one is a decision of the lecturer |
| **backend/core/models/** | The tables, and the rules of the state of a lecture and a poll |
| **backend/classroom/room_check.py, backend/classroom/rotating_code.py** | The comparison of check-ins with the headcount, and the code inside the QR |
| **backend/core/hub.py** | Sends one fresh state to all open screens of a lecture. Joins many quick changes into one update |
| **backend/classroom/live.py** | WebSocket, slide position, Zoom link |
| **backend/classroom/discussion.py** | Questions, replies, "Me too", polls |
| **backend/classroom/drafts.py** | A lecture in preparation: slides, polls, starting it, and opening a prepared poll |
| **backend/homework/assignments.py, backend/homework/uploads.py** | Homework files, submissions, approval, revision |
| **backend/homework/overview.py** | The assignments of a course and of the home page. For the lecturer: who submitted, and the grades file |
| **backend/classroom/example.py** | The finished example in the demo and in the public test course |
| **backend/homework/review.py, backend/homework/comparison.py** | The AI review with its retries, and the comparison for the lecturer |
| **backend/learning/summaries.py, backend/classroom/media.py** | Recording summaries. Slide images, key sentences, Zoom |
| **backend/services/ai.py** | All calls to Gemini, with retries and a backup model |
| **frontend/js/smartscan/** | [SmartScan](smartscan.md): the guided camera for the photo estimate. Everything before **Send** happens on the device |
| **frontend/** | The Ex2 page, now split into files by topic, plus the projector window and the phone photo page |
