# Statement of Work (SoW)

## Goal
Turn our Ex2 website into one simple place for a lecture. Students check in, follow the slides, ask, vote and say what was not clear. After class the lecturer sees what was not understood, and students practise. Keep it simple (KISS) and keep the Ex2 workflow that already works.

## Scope
**In scope:**
- **Access:** one-time code by email, people from CSV files, joining by email or with a course code and lecturer approval
- **Administration:** a portal for one administrator: institutions, lecturers, students, import and export, activity log
- **Attend:** changing QR, headcount by the lecturer, approval, Excel / CSV report, optional estimate from 1–3 photos of the same room, and students at home, late or without a phone, decided by the lecturer
- **Follow:** slides on every phone, moved only by the lecturer, that stay after class, questions per slide, polls, projector window, reconnect
- **What was not understood:** "I'm lost" on a slide with a note, and after class the slides and topics that were hard
- **Practise:** questions from the slides and assignments, each kind with its own way to answer
- **Homework:** review by AI with lecturer approval, revision checklist, comparison
- **Course page:** made from the syllabus of the lecturer
- Lecture summary, written by the lecturer or made from a recording, and an optional Zoom link
- English and Hebrew

**Out of scope:**
- Moodle or university systems, ID numbers, open sign-up by default (a site can turn it on)
- Zoom inside the page (SDK)
- Face recognition or any identification from photos
- Ranking, scoring or tracking individual students
- Several servers or a large database
- More than one administrator, deleting people, and acting as another person

## Deliverables
1. GitHub repo with README and setup for Windows, macOS / Linux and Docker
2. Technical tools report
3. SoW (this document) and SRS
4. Use cases and main components
5. Class and sequence diagrams
6. Testing strategy, automated tests and a load test
7. Ideas document: what was added to Ex2, what was rejected and why
8. Working web app with a demo mode that needs no keys
9. 10-minute demo in class

## Milestones
| # | Milestone | Done |
|---|---|---|
| 1 | Ex2 website reviewed, gaps listed, scope chosen | ✓ |
| 2 | Sign-in, roster, permissions | ✓ |
| 3 | Attendance, approval, reports, optional photo estimate | ✓ |
| 4 | Live lecture: WebSocket, slides, questions, polls | ✓ |
| 5 | Summaries, homework, optional Zoom | ✓ |
| 6 | Learning loop: preparation, notes, practice, revision, plan | ✓ |
| 7 | Tests, load test, independent review and fixes | ✓ Real phones and real services were not tested |
| 8 | New design, class plan, promised answers, attendance without a scan, where to continue. Tested by simulated users | ✓ |
| 9 | "Check this slide", "Worth another look", requests for the next class, a demo in Hebrew | ✓ |
| 10 | Fewer things: features far from the main idea were taken out. Added: notes on slides that were not clear, practice zone, course page from a syllabus, joining by email | ✓ |
| 11 | Admin portal: institutions, people, CSV, strict access. Reviewed by independent AI agents | ✓ Not tried with a real code on the live site yet |
| 12 | Demo in class and conclusions | After the presentation |

## Team
Yair Cohen and Yaari Meirovich.
We used AI coding agents (Claude) for proposals, criticism, code, tests and documents. The review roles in [Ideas](ideas.md) were also played by agents.

## Assumptions
- Students have a phone with a browser and internet.
- Real use needs HTTPS, an email account that can send codes, and a roster from the institution.
- Gemini and Zoom are optional. The main flow works without them.
- One lecture has about 100 students. This is the size we test.

## Risks
| Risk | What we do |
|---|---|
| Wi-Fi drops in the hall | Phones reconnect by themselves and get the current state |
| In-page camera is blocked | Phone camera link, picture of the QR, or typing the code |
| AI is wrong or unavailable | The lecturer decides. Manual count, manual grade and manual summary always work |
| Students share the QR | Code valid for up to 20 s, plus the lecturer's headcount |
| Attendance from home is only what the student says | The report says "declared", the lecturer decides on each one, and the headcount compares only the room |
| The AI writes a wrong question or topic | Students can open the solution, delete their own question, and the page says that Gemini wrote it |
| Too many features for one demo | The site shows one thing at a time, and the demo tells one story in 10 minutes |
