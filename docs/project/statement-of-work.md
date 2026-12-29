# Statement of Work (SoW)

## Goal
Turn our Ex2 website into one simple place for a lecture. Students check in, follow the slides, ask, vote and say what was not clear. After class the lecturer sees what was not understood, and students practice it.

## Scope
**In scope:**
- **Access:** sign-in by email code, joining a course, a portal for one administrator
- **Attend:** changing QR, headcount, approval, Excel report, optional photo estimate
- **Follow:** slides on every phone, questions, polls, projector
- **After class:** what was not understood, practice, summary, course page
- **Homework:** AI review that the lecturer approves, revision, comparison
- English and Hebrew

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
| 4 | Design | [Use cases and components](use-cases-and-components.md), [diagrams](class-and-sequence-diagrams.md) |
| 5 | Testing strategy, automated tests, load test | [Strategy](testing-strategy.md), [tests](../../tests) |
| 6 | Guides | [Running](../guides/running.md), [admin portal](../guides/admin-portal.md), [SmartScan](../smartscan/how-it-works.md) |
| 7 | What changed since Ex2 and why | [History](../history/changes-from-ex2.md) |
| 8 | 10-minute demo in class | [Script](../guides/demo-script.md) |

## Milestones
| # | Milestone | Done |
|---|---|---|
| 1 | Ex2 reviewed, scope chosen | ✓ |
| 2 | Sign-in, permissions, attendance, reports | ✓ |
| 3 | Live lecture: slides, questions, polls | ✓ |
| 4 | Summaries, homework, optional Zoom | ✓ |
| 5 | Tests, load test, reviews by AI agents | ✓ |
| 6 | More learning features and a new design | ✓ Many were [taken out](../history/design-decisions.md#round-9-fewer-things) in 7 |
| 7 | A simpler site: "I'm lost" with notes, practice, course page | ✓ |
| 8 | Admin portal | ✓ Not tried with a real code on the live site |
| 9 | SmartScan | ✓ Not tried on a real phone or in a real class |
| 10 | Demo in class and conclusions | After the presentation |

## Team
Yair Cohen and Yaari Meirovich.
We used AI coding agents (Claude) for proposals, code, tests and documents. The reviewers and test users were AI agents too.

## Assumptions
- Students have a phone with a browser and internet.
- Real use needs HTTPS, an email account that can send codes, and a list of people from the institution.
- Gemini and Zoom are optional.
- A lecture has about 100 students, as in our load test.

## Risks
| Risk | What we do |
|---|---|
| Wi-Fi drops in the hall | Phones reconnect and get the current state |
| The camera in the page is blocked | The phone's own camera, a picture of the QR, or the typed code |
| Students share the QR | A code works for up to 20 seconds, and the lecturer counts the room |
| Attendance from home is not proof | The lecturer decides, and the report says "declared" |
| AI is wrong or unavailable | The lecturer decides. Count, grades and summary can be done by hand |
| Too many features for one demo | The demo tells one story in 10 minutes |
