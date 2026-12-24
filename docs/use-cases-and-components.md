# Use Cases & Main Components

## 1. Client stories
We wrote these stories ourselves. They are not interviews with real lecturers or students.

| # | As a… | I want to… | So that… |
|---|---|---|---|
| 1 | student | see what to do before the next class | I arrive ready |
| 2 | lecturer | know which topics students need help with before class | I plan the time |
| 3 | student | check in with my phone camera | it takes a few seconds |
| 4 | student | understand what went wrong when check-in fails | I know the next step |
| 5 | lecturer | compare check-ins with my own count | students can't check in for friends |
| 6 | lecturer | download attendance with absent students too | I have a full record |
| 7 | student | see the slide on my phone and look back | I don't lose the lecture because of one slide |
| 8 | student | write a note that only I can see | I can study from it later |
| 9 | student | say "I'm lost" without my name | I don't have to be the one who stops the class |
| 10 | student | add "Me too" to a question | I don't write it again |
| 11 | lecturer | know which questions are still open | nobody is forgotten |
| 12 | lecturer | let students vote, discuss and vote again | they explain the topic to each other |
| 13 | student | practise the hard questions again | I check myself at home |
| 14 | student | get homework feedback with clear things to fix | I improve the work and not only read a grade |
| 15 | lecturer | approve or change every AI suggestion | the decision is mine |
| 16 | lecturer | bring hard topics back in the next class | a problem does not disappear after the lecture |
| 17 | lecturer | show the projector without names | private information stays private |

## 2. Use case diagram

```mermaid
flowchart LR
    L([Lecturer])
    V([Visitor])
    A([Site manager])
    S([Student])
    M([Email server])
    AI([Gemini, optional])
    Z([Zoom, optional])

    subgraph SmartClass Live
        UC1[Sign in with a code]
        UC2[Ask to join / approve]
        UC3[Prepare for class]
        UC4[Check in with QR]
        UC5[Count, approve, export]
        UC6[Follow slides, look back, notes]
        UC7[Ask and answer]
        UC8[Polls and practice]
        UC9[Homework and revision]
        UC10[Plan the next class]
        UC11[Summaries]
        UC12[Zoom link]
        UC13[Try a test account]
        UC14[Update the people]
    end

    L --- UC1 & UC2 & UC3 & UC5 & UC6 & UC7 & UC8 & UC9 & UC10 & UC11 & UC12
    S --- UC1 & UC2 & UC3 & UC4 & UC6 & UC7 & UC8 & UC9 & UC11
    V --- UC13
    A --- UC14
    UC1 --- M
    UC5 & UC9 & UC11 --- AI
    UC11 & UC12 --- Z
```

## 3. Main use cases

### UC-1: Follow one topic through two lectures (main)
**Actors:** lecturer, students

1. In lecture 1 many students press "I'm lost" on a slide, and one asks a question about it.
2. After the lecture the course page suggests this topic, with its numbers.
3. The lecturer adds it to the plan and writes it in their own words.
4. The topic goes into the preparation for lecture 2. Students tick if they need help.
5. In lecture 2 the lecturer sees the topic in the plan and asks a concept question about it.
6. The result appears next to the topic, and the lecturer ticks "covered".

**Other cases:** the lecturer ignores the suggestions → nothing happens and the lecture works as usual. Fewer than 3 answers → totals stay hidden.

### UC-2: Take attendance
**Actors:** lecturer, students, Gemini (optional)

1. The lecturer starts a lecture. The QR appears on the projector.
2. Students scan it and are checked in.
3. The lecturer presses **Close check-in** and counts the room.
4. The app compares the headcount with the check-ins.
5. The lecturer approves and downloads Excel or CSV.

**Other cases:**
- More check-ins than people → restart, count again, or approve with the difference recorded.
- Optional photos → an estimate per photo. The lecturer still types the number.
- A student came late → "Reopen check-ins" before the approval.

### UC-3: Check in
**Actor:** student

1. The student points the phone camera at the QR and opens the link.
2. They sign in if needed.
3. They see "You are checked in" with the time.

**Errors, each with one next step:** old code, check-in closed, not in the course, not a student account, QR of another lecture, camera blocked, no connection.

### UC-4: Follow the lecture
**Actors:** lecturer, student

1. The lecturer uploads the slides and moves between them. All phones follow.
2. The student looks back at an earlier slide, writes a note, and returns to live.
3. The phone loses Wi-Fi and reconnects. It shows the current slide.

### UC-5: Vote, discuss, vote again
**Actors:** lecturer, students

1. The lecturer opens a concept question. Students vote alone.
2. The lecturer sees the split. Students do not.
3. The lecturer presses **Discuss and revote**. Students talk and vote again.
4. The lecturer closes the voting. Everyone sees both rounds and the correct answer.
5. The lecturer can add the question to practice, with an explanation.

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

### UC-8: Try the site without an account
**Actor:** visitor

1. The visitor presses **Enter as a lecturer**, starts a lecture in the test course and shows the QR.
2. On a phone, or in a private window, a second visitor presses **Enter as a student** and checks in.
3. Both can use questions, polls and slides. Everything is fictional and shared by all visitors.

**Other cases:** uploads, AI, Zoom and links are refused. A full test course asks to start a new lecture. Two accounts in one browser → the older tab stops and explains.

### UC-9: Update the people
**Actor:** site manager

1. The manager edits `institution/lecturers.csv` and `institution/students.csv`.
2. `members preview` shows who would be added, renamed or switched off. Nothing changes yet.
3. `members apply` makes exactly these changes, here or on the server.

**Other cases:** a bad row, or a list that changed since the preview → nothing is changed. More than half of a list would disappear → an extra confirmation.

## 4. Main software components

```mermaid
flowchart TB
    subgraph Client["Browser: frontend/"]
        HOME["Course pages: app.js, sign-in.js, notifications.js, homework.js, summary.js"]
        CHECK["Attendance: scanner.js, attendance.js"]
        LIVEJS["Live lecture: live.js, discussion.js"]
        LOOP["Learning loop: planning.js, study.js"]
        PROJ["Projector: projector.js"]
    end

    subgraph Server["FastAPI: backend/app.py"]
        AUTH["auth.py, limits.py: codes, session"]
        MAIL["mail.py: sends the codes"]
        PEOPLE["members.py, sync.py, roster.py: people of the institution"]
        SAND["invites.py, sandbox.py: test accounts"]
        COMMON["common.py: permissions, transactions"]
        COURSE["courses.py: courses, joining, notifications"]
        ATT["attendance.py, count.py: QR, headcount, photos, report"]
        LIVE["live.py: WebSocket, slides, lost signal"]
        DISC["discussion.py: questions, polls"]
        PLAN["planning.py: preparation, plan"]
        STUDY["study.py: notes, practice"]
        HW["assignments.py, review.py, comparison.py, uploads.py: homework"]
        SUM["summaries.py: recordings"]
        HUB["hub.py: one room per lecture"]
        MEDIA["media.py: slide images, Zoom"]
        AI["ai.py: Gemini client"]
    end

    DB[("SQLite: models.py, database.py")]
    FILES[("Data folder: slides, homework")]
    SMTP[Email server]
    GEM[Gemini API]
    ZOOM[Zoom API]

    Client -->|HTTPS| Server
    HUB <-->|WebSocket| LIVEJS
    HUB <-->|WebSocket| PROJ
    ATT & DISC & LIVE & SUM --> HUB
    LIVE --> MEDIA
    ATT & HW & SUM --> AI
    Server --> DB
    MEDIA & HW --> FILES
    AUTH --> MAIL --> SMTP
    AI --> GEM
    MEDIA --> ZOOM
```

| Component | What it does |
|---|---|
| **backend/accounts/auth.py** | Checks the code and creates the session. The only place that decides who the user is |
| **backend/accounts/roster.py, backend/accounts/limits.py** | Imports the roster CSV. Counts events for all the limits |
| **backend/services/mail.py** | Sends the codes with Brevo, Resend or SMTP |
| **backend/accounts/members.py, backend/accounts/sync.py** | Compares the membership files with the accounts, and applies the changes. Here or over HTTPS |
| **backend/core/invites.py, backend/accounts/sandbox.py** | The fictional test accounts, and the short list of what they may do |
| **backend/core/theme.py** | Which look the pages use |
| **backend/core/common.py** | Permission checks and the write transaction that all modules share |
| **backend/courses/courses.py** | Courses, join requests, students, notifications |
| **backend/classroom/attendance.py, backend/classroom/count.py** | Rotating QR, check-in, headcount, approval, report. Photo estimate |
| **backend/core/hub.py** | Sends one fresh state to all open screens of a lecture. Joins many quick changes into one update |
| **backend/classroom/live.py** | WebSocket, slide position, "I'm lost", Zoom link |
| **backend/classroom/discussion.py** | Questions, replies, "Me too", heatmap, polls |
| **backend/courses/planning.py** | Preparation, suggested topics, plan, student's next steps |
| **backend/learning/study.py** | Private notes, notebook, practice |
| **backend/homework/assignments.py, backend/homework/uploads.py** | Homework files, submissions, approval, revision |
| **backend/classroom/example.py** | The finished example in the demo and in the public test course |
| **backend/homework/review.py, backend/homework/comparison.py** | The AI review with its retries, and the comparison for the lecturer |
| **backend/learning/summaries.py, backend/classroom/media.py** | Recording summaries. Slide images, key sentences, Zoom |
| **backend/services/ai.py** | All calls to Gemini, with retries and a backup model |
| **frontend/** | The Ex2 page, now split into files by topic, plus the projector window and the phone photo page |
