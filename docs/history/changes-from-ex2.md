# What changed since Ex2

The main additions and the limit of each one. The [SRS](../project/srs.md) lists every requirement and marks the new ones with ●. The tests are in the [Testing Strategy](../project/testing-strategy.md#tests-per-area).

## Access and safety
| Feature | Ex2 | Now | Limit |
|---|---|---|---|
| Sign-in code | Shown on the screen | Sent by email. Valid for 5 minutes and 5 tries | Not tried with a real email service. The demo still shows the code |
| Identity | An email in the URL | A signed session, checked on every request | Whoever controls the mailbox controls the account |
| List of people | Two users in the code | CSV files, or the [admin portal](../guides/admin-portal.md) | The portal was not tried with a real code on the live site |
| Joining a course | The course code was enough | The lecturer approves a request, adds emails or sends an invitation link | Whoever has the link can join until it is replaced or turned off |
| Permission tests | Selected routes | Every route, found automatically | Checks access, not every attack |

## Attendance
| Feature | Ex2 | Now | Limit |
|---|---|---|---|
| QR code | Anybody could read it from the server | Only the lecturer receives it | A photo of the code works for up to 20 seconds |
| Ways to scan | Camera in the page, or typing | Also the phone's camera app and a picture of the QR | Not tried with real phones on a class network |
| Check-in errors | A line of text | One message and one next step | |
| Room count | A photo, or a manual correction | The lecturer's headcount decides | The lecturer has to count |
| Photo estimate | One photo and a number | One photo, with a dot on everyone who was counted | We never measured the accuracy |
| [Guided camera](../smartscan/how-it-works.md) | – | A red frame says what is wrong with the picture, and a green one takes the photo | Not tried on a real phone or in a real class |
| Without a scan | Not in the report | At home, late or without a phone. The lecturer decides | "At home" is declared, not verified |
| Report | Excel of the students who checked in | Excel of the whole course, Present or Absent | Times are in the time zone of the lecturer's computer |

## During the lecture
| Feature | Ex2 | Now | Limit |
|---|---|---|---|
| Live updates | Refresh every 5 seconds | WebSocket that reconnects by itself | One server process |
| Slides | – | PDF or PowerPoint on every phone. Only the lecturer moves them during class | One deck per lecture, no animations |
| Preparation | – | Name, slides and polls are ready before class | |
| Projector | The QR on the full screen | A separate window without personal data | The lecturer's own screen must not be mirrored |
| "I'm lost" | – | One press marks the slide, and a note can say why. The lecturer sees no names | In a very small class the lecturer can guess who pressed |
| Questions | One list | A question can belong to a slide. "Me too", "Got it" and "Still unclear" | The database knows who pressed "Me too", so that it counts once |
| Poll results | Shown to everybody at once | A student sees them only after voting | |
| Vote, discuss, vote again | – | Two rounds, with results hidden until the end | Shows a change of answers, not learning |

## After the lecture
| Feature | Ex2 | Now | Limit |
|---|---|---|---|
| Not understood | – | The marked slides with the percentage of the class, the hardest first. With a Gemini key, also topics | The real Gemini was tried once |
| Summary of a recording | One question to the AI | A transcript, a summary, and a check of the summary against the transcript and the slides | Takes longer and costs more. [Measured](../project/testing-strategy.md#accuracy-of-the-review-and-the-summary) with our own examples |
| Practice | – | Questions from the slides and assignments, with hints, for students only | Needs a key for new questions. AI questions can be wrong |
| Chat with the AI | – | Answers from the slides and assignments of the course | Needs a key. Answers can be wrong |
| Course page | – | Made from the syllabus, then edited and published by the lecturer | Without a key, simple rules arrange the text |

## Homework
| Feature | Ex2 | Now | Limit |
|---|---|---|---|
| Import | – | An Excel file with links to GitHub repositories | Only public repositories |
| AI review | The first 32,000 characters | The whole work twice, beside an independent solution, with quotes that our server looks for in it | [Measured](../project/testing-strategy.md#accuracy-of-the-review-and-the-summary) with our own examples. Code is not run |
| Overview | Only the submissions | Who submitted, who did not, what waits for a grade, and the grades in Excel | |
| Privacy | Text sent to the AI as written | Student names and emails are removed first | Not possible inside scanned pages and photos |
| Approval | A changed version could be approved | Refused if the version changed | |
| Publishing | At once, one student at a time | All approved grades together, when the due date passes | |
| Updates by email | – | New assignment, near due date, published grade | Not tried with a real mail service |
| Revision | A new version replaced the old one | A checklist of up to 5 items, and both versions side by side | The text is compared only when both files have text |

## Other
| Feature | Ex2 | Now | Limit |
|---|---|---|---|
| Quick tour and **?** help | – | A short tour at the first sign-in, and help beside every area | Not tried with real new users |
| Zoom | Out of scope | A meeting link, and key sentences copied from the transcript | Tested only with a simulated Zoom |
