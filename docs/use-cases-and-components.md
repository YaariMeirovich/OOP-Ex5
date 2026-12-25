# Use Cases & Main Components

## 1. Client stories
We wrote these stories ourselves. They are not interviews with real lecturers or students.

| # | As a… | I want to… | So that… |
|---|---|---|---|
| 1 | student | see what to do before the next class | I arrive ready |
| 2 | lecturer | know which topics students need help with before class | I plan the time |
| 3 | student | check in with my phone camera | it takes a few seconds |
| 4 | student | understand what went wrong when check-in fails | I know the next step |
| 5 | lecturer | compare check-ins with my own count | a shared code is noticed more easily |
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
| 18 | lecturer | write the parts of the class the evening before and start them with one button | I teach and don't search for windows |
| 19 | student | see the task and the time left on my phone | I know what to do in a noisy room |
| 20 | student | be told that my question is not forgotten | I don't have to ask it again |
| 21 | student | ask for attendance from home, or be added when my phone is dead | the report is fair |
| 22 | student | know where to continue after I missed a part or a whole lecture | I don't search through everything |
| 23 | lecturer | ask one short question when many are lost on a slide, explain, and ask it again | I see if the explanation helped before I go on |
| 24 | student | keep a private list of slides I did not understand, and ask to go over one in class | my exact weak point returns, without my name |

## 2. Use case diagram

The numbers inside the diagram belong to the diagram only. The written use cases in section 3 have their own numbers.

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
        UC15[Run the class plan]
        UC16[Promise an answer]
        UC17[Attendance without a scan]
        UC18[Continue where I stopped]
        UC19[Check a slide that many do not understand]
        UC20[Return to slides that were not clear]
    end

    L --- UC1 & UC2 & UC3 & UC5 & UC6 & UC7 & UC8 & UC9 & UC10 & UC11 & UC12 & UC15 & UC16 & UC17 & UC19
    S --- UC1 & UC2 & UC3 & UC4 & UC6 & UC7 & UC8 & UC9 & UC11 & UC15 & UC17 & UC18 & UC19 & UC20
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
- A student came late or has no working phone → the lecturer adds the student with that reason (UC-12).
- "Reopen check-ins" → the old count is removed, and the lecturer counts again.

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

### UC-10: Run a class from the plan
**Actors:** lecturer, students

1. The evening before, the lecturer writes the parts: a talk, a task, a question, a break.
2. In class the lecturer presses **Start the task**. The instruction and one clock appear on every phone and on the projector.
3. Students press "I'm done", "Need more time" or "I'm stuck". The lecturer sees totals and adds 2 minutes.
4. The lecturer presses **Open the question**. The task ends and the vote opens.
5. The lecture ends before the last part. It moves to the next class.
6. After class students see what the class did, and open the slide or the question of each part.

**Other cases:** no plan → "Give a task now". Fewer than 3 students pressed → totals stay hidden. A second window or a double click → never starts or ends another part by mistake. The server restarts → the clock continues.

### UC-11: Promise an answer
**Actors:** lecturer, students

1. A student asks a question, and the lecturer does not know the answer yet.
2. The lecturer presses **Save for follow-up**. The question shows that an answer is still coming.
3. When the lecture ends, the app reminds the lecturer how many questions were saved for follow-up. The promise is on the course page.
4. The lecturer writes the answer. The student who asked, and everybody who waited, get a notification with a link to the question.

**Other cases:** promised aloud, without a question → the lecturer writes it on the course page. No answer exists → "I can't answer this", with a reason.

### UC-12: Attendance without a scan
**Actors:** student, lecturer

1. The lecturer says a 4-digit number only in the video call.
2. The student at home presses **I'm not in the room** and types it.
3. The lecturer accepts or declines. The student sees the decision, and the report says "Home, declared".
4. In the room, the lecturer adds a student without a phone, or one who came late.

**Other cases:** five wrong numbers → wait ten minutes. The student scans the QR after asking from home → the check-in counts, and the lecturer sees both. **Limit:** the number can be forwarded, so it proves nothing by itself.

### UC-13: Continue where I stopped
**Actor:** student

1. The student opens the course and sees "You opened 6 of 12 slides" and what was answered since the last visit.
2. **Continue from slide 7** opens this slide. A new answer opens the question itself, and practice opens the question that is left.
3. A student who missed the lecture starts from slide 1 and sees the parts of the class.
4. During class, a phone that lost the connection shows which slides were missed.
5. **Worth another look** lists the slides that were not clear. The student opens the slide, tries its question again, and presses **Clear now** or **Not yet**. After **Not yet** the student can ask to go over the slide in class. The lecturer sees a number in the suggestions, from 3 students up.

### UC-14: Check a slide that many do not understand
**Actors:** lecturer, students

1. Three students or more press "I'm lost" on the current slide. The lecturer sees the number, without names.
2. The lecturer presses **Check this slide**, writes a short question or takes one from the class plan, marks the correct answer and presses **Open voting**.
3. Students vote alone. Only the lecturer sees the split and the most common wrong answer.
4. The lecturer closes the vote and explains. Nobody can vote, and phones do not show the answer.
5. The same question opens for a second vote, and then closes. The result compares both votes.
6. The lecturer chooses **Clear now** or **Bring back next class**. The second choice puts the slide into the plan of the next class.
7. In the next class the lecturer presses **Ask the same question again**. The plan shows both results: last time and now.

**Other cases:** nobody voted → there is nothing to compare, so the question closes. A task or a break is running → the check waits until it ends. The class moved to another slide → the app asks the lecturer to go back first. **Limit:** the result shows a change after an explanation. It does not prove learning.

## 4. Main software components

```mermaid
flowchart TB
    subgraph Client["Browser: frontend/"]
        HOME["Course pages: app.js, sign-in.js, notifications.js, homework.js, summary.js, semester.js"]
        CHECK["Attendance: scanner.js, attendance.js, room-photos.js, exceptions.js"]
        LIVEJS["Live lecture: live.js, slide-check.js, runner.js, clock.js, discussion.js"]
        LOOP["Learning loop: planning.js, promises.js, resume.js, study.js, another-look.js"]
        PROJ["Projector: projector.js, clock.js"]
        SHARED["Shared by all pages: dom.js, i18n/, studio.js (light look)"]
    end

    subgraph Server["FastAPI: backend/app.py"]
        AUTH["auth.py, limits.py: codes, session"]
        MAIL["mail.py: sends the codes"]
        PEOPLE["members.py, sync.py, roster.py: people of the institution"]
        SAND["invites.py, sandbox.py: test accounts"]
        COMMON["common.py: permissions, transactions"]
        COURSE["courses.py: courses, joining, notifications"]
        ATT["attendance.py, attendance_report.py, exceptions.py, count.py: QR, headcount, home and late, photos, report"]
        RUN["runner.py: parts, clock, signals"]
        LIVE["live.py, lost_signals.py: WebSocket, slides, lost signal"]
        DISC["discussion.py, promises.py: questions, promised answers, polls"]
        PLAN["planning.py, evidence.py, slide_check.py, topics.py: preparation, reasons, plan, check of a slide"]
        STUDY["steps.py, study.py, resume.py, another_look.py: next steps, notes, practice, where to continue, slides to revisit"]
        HW["assignments.py, review.py, comparison.py, uploads.py: homework"]
        SUM["summaries.py: recordings"]
        HUB["hub.py: one room per lecture"]
        MEDIA["media.py: slide images, Zoom"]
        AI["ai.py: Gemini client"]
    end

    DB[("SQLite: models, database.py")]
    FILES[("Data folder: slides, homework")]
    SMTP[Email server]
    GEM[Gemini API]
    ZOOM[Zoom API]

    Client -->|HTTPS| Server
    HUB <-->|WebSocket| LIVEJS
    HUB <-->|WebSocket| PROJ
    ATT & DISC & LIVE & RUN & SUM --> HUB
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
| **backend/classroom/attendance.py, backend/classroom/count.py** | Rotating QR, check-in, headcount, approval. Photo estimate |
| **backend/classroom/attendance_report.py, backend/classroom/report_words.py** | The Excel and CSV files, and their Hebrew wording |
| **backend/classroom/lost_signals.py** | Who is lost right now: only in memory, under keys that cannot be turned back into a student |
| **backend/classroom/exceptions.py** | Students at home, late or without a phone. Every one is a decision of the lecturer |
| **backend/core/models/** | The tables, and the rules of the state of a lecture, a poll and a class part |
| **backend/classroom/room_check.py, backend/classroom/rotating_code.py** | The comparison of check-ins with the headcount, and the code inside the QR |
| **backend/classroom/part_kinds.py** | What a talk, a task, a question and a break do when they start and stop |
| **backend/classroom/runner.py** | The parts of a class: order, start, one clock, totals, and what moves to the next class |
| **backend/classroom/promises.py** | Answers that the lecturer promised, and who waits for them |
| **backend/classroom/topics.py** | The last question the class had about the slide of a topic |
| **backend/classroom/topic_visibility.py** | What students may know about the topics of the lecturer |
| **backend/learning/resume.py** | Slides that a student did not open yet, and what is new since the last visit |
| **backend/learning/another_look.py** | Slides that were not clear to this student, "Clear now", and a class question tried again |
| **backend/core/hub.py** | Sends one fresh state to all open screens of a lecture. Joins many quick changes into one update |
| **backend/classroom/live.py** | WebSocket, slide position, "I'm lost", Zoom link |
| **backend/classroom/discussion.py** | Questions, replies, "Me too", heatmap, polls |
| **backend/courses/slide_check.py** | A question about a slide where many are lost: two votes, the explanation between them, and the decision |
| **backend/courses/planning.py** | Preparation of the students, and the plan of the next class |
| **backend/courses/evidence.py** | Why a topic is suggested: questions, votes, lost slides, needs, practice, requests |
| **backend/learning/steps.py** | The student's next steps |
| **backend/learning/study.py** | Private notes, notebook, practice |
| **backend/homework/assignments.py, backend/homework/uploads.py** | Homework files, submissions, approval, revision |
| **backend/classroom/example.py** | The finished example in the demo and in the public test course |
| **backend/homework/review.py, backend/homework/comparison.py** | The AI review with its retries, and the comparison for the lecturer |
| **backend/learning/summaries.py, backend/classroom/media.py** | Recording summaries. Slide images, key sentences, Zoom |
| **backend/services/ai.py** | All calls to Gemini, with retries and a backup model |
| **frontend/** | The Ex2 page, now split into files by topic, plus the projector window and the phone photo page |
