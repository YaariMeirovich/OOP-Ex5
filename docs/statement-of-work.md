# Statement of Work (SoW)

## Goal
Turn our Ex2 website into a tool for the whole life of a lecture. A topic that the class finds hard is noticed, brought back in the next class, and ticked off when it was taught. Keep it simple (KISS) and keep the Ex2 screens that already work.

## Scope
**In scope:**
- **Access:** one-time code by email, users and courses from a CSV file, joining with lecturer approval
- **Prepare:** goal, link and up to 4 topics before class, with totals of who needs help
- **Attend:** changing QR, headcount by the lecturer, approval, Excel / CSV report, optional estimate from 1–3 photos of the same room, and students at home, late or without a phone, decided by the lecturer
- **Follow:** slides on every phone, look back, private notes, questions per slide, polls, "I'm lost", projector window, reconnect
- **Run the class:** parts written before class, one button for the next part, tasks with one clock on every screen, and answers that the lecturer promised
- **Continue:** where each student stopped and what is new, also after a missed lecture
- **Practise:** concept questions in class and approved practice after class
- **Improve:** homework review by AI with lecturer approval, revision checklist, comparison
- **Plan:** hard topics from the last lectures, carried into the next class
- Summaries from slides and recordings, optional Zoom link and transcript summary
- English and Hebrew

**Out of scope:**
- Moodle or university systems, ID numbers, open sign-up by default (a site can turn it on)
- Zoom inside the page (SDK)
- Face recognition or any identification from photos
- Ranking, scoring or tracking individual students
- Several servers or a large database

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
| 10 | Demo in class and conclusions | After the presentation |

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
| The loop becomes extra work for the lecturer | Every step is optional. The app offers a few topics and the lecturer picks |
| Too many features for one demo | One story in 10 minutes. Everything else is optional |
