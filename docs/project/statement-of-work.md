# Statement of Work (SoW)

## Goal
Turn our Ex2 website into one simple place for a lecture. Students check in, follow the slides, ask, vote and say what was not clear. After class the lecturer sees what was not understood, and students practice it.

## Scope
**In scope:**
- **Access:** sign-in by email code, joining a course, a portal for one administrator
- **Attend:** changing QR, headcount, approval, Excel report, optional photo estimate
- **Follow:** slides on every phone, questions, polls, projector
- **After class:** what was not understood, practice, summary, course page
- **Homework:** import from Excel with links to GitHub, AI review that the lecturer approves, revision, comparison
- English and Hebrew

**Small additions around the main idea, and why they stayed:**
- **Admin portal:** a university has many lecturers, and somebody must add and remove people without files and commands. The CSV files stay for the first list of a large institution.
- **The photo estimate:** counting 100 people by hand takes time in every lecture. After a talk with our lecturer it became one guided photo.
- **Import from Excel:** our lecturer collects homework as a table with links to GitHub.
- **Test accounts, tour and "?":** whoever checks the project can enter in one minute, alone.
- **Three looks:** one is the default. The other two show that the look is separate from the logic, and the browser tests run on all of them.
- **Zoom:** some lectures are given at home. It is optional and off without a key.

**Out of scope:**
- Moodle or university systems, ID numbers, Zoom inside the page
- Face recognition or any identification from photos
- Ranking or scoring students
- Several servers or a large database

## Deliverables
| # | What | Where |
|---|---|---|
| 1 | Web app with a demo mode that needs no keys | [README](../../README.md), [backend](../../backend), [frontend](../../frontend) |
| 2 | SoW and SRS | This document, [SRS](srs.md) |
| 3 | Technical tools report | [Report](technical-tools-report.md) |
| 4 | Design | [Use cases, components and architecture](use-cases-and-components.md), [diagrams](class-and-sequence-diagrams.md) |
| 5 | Testing strategy, automated tests, load test | [Strategy](testing-strategy.md), [from each requirement to its test](traceability.md), [tests](../../tests) |
| 6 | Guides | [Running](../guides/running.md), [admin portal](../guides/admin-portal.md), [guided photo](../smartscan/how-it-works.md) |
| 7 | What changed since Ex2 and why | [History](../history/changes-from-ex2.md) |
| 8 | 10-minute demo in class | [Script](../guides/demo-script.md) |

## Milestones
The dates are of the commits, in December 2026 and the first days of January 2027.

| # | Milestone | Date | State |
|---|---|---|---|
| 1 | Ex2 reviewed, scope chosen | 23 | ✓ |
| 2 | Sign-in, permissions, attendance, reports | 24 | ✓ |
| 3 | Live lecture: slides, questions, polls | 24 | ✓ |
| 4 | Summaries, homework, optional Zoom | 24 | ✓ |
| 5 | Tests, load test, reviews by AI agents | 24 | ✓ |
| 6 | More learning features and a new design | 24–25 | ✓ Many were [taken out](../history/design-decisions.md#round-9-fewer-things) in 7 |
| 7 | A simpler site: "I'm lost" with notes, practice, course page | 25 | ✓ |
| 8 | Admin portal | 27 | ✓ Not tried with a real code on the live site |
| 9 | SmartScan | 28–29 | ✓ Not tried on a real phone or in a real class |
| 10 | Grades that wait for the due date, updates by email | 29 | ✓ |
| 11 | A last review of the whole site and the documents | 30 | ✓ |
| 12 | After a talk with our lecturer: one photo, import from Excel, checked summaries and reviews | 30 | ✓ [Measured](ai-accuracy.md) with our own examples |
| 13 | More reviews, tries in Firefox and the engine of Safari, server code split into classes | 31–2 January | ✓ |
| 14 | A trial with real phones and a projector | | Not done yet |
| 15 | Demo in class and conclusions | | After the presentation |

## Team
Yair Cohen and Yaari Meirovich.
We used AI coding agents (Claude) for proposals, code, tests and documents. The reviewers and test users were AI agents too.

## Assumptions
- Students have a phone with a browser and internet.
- Real use needs HTTPS, an email account that can send codes, and a list of people from the institution.
- Gemini and Zoom are optional.
- A lecture has about 100 students, as in our load test.

## Risks
Chance and damage are our own estimate: low, medium or high.

| Risk | Chance | Damage | What we do |
|---|---|---|---|
| Students share the QR | High | Medium | A code works for up to 20 seconds, and the lecturer counts the room |
| Wi-Fi drops in the hall | High | Medium | Phones reconnect and get the current state |
| AI is wrong or unavailable | High | Low | The lecturer decides. Count, grades and summary can be done by hand |
| Too many features for one demo | High | Medium | The demo tells one story in 10 minutes |
| A real phone behaves differently from our browser tests | Medium | High | Three ways to check in without the camera of the page. A trial before the demo is milestone 14 |
| The camera in the page is blocked | Medium | Low | The phone's own camera, a picture of the QR, or the typed code |
| Attendance from home is not proof | Medium | Low | The lecturer decides, and the report says "declared" |
| The data is damaged by a mistake | Low | High | One copy of the database a day, for a week |
| The disk of the server is lost | Low | High | Attendance and grades can be downloaded to Excel. The daily copies of the database are on the same disk, so they do not help here |
