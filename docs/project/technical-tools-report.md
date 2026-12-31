# Technical Tools Report

The tools we chose, and only trials that really happened. Trials marked "Ex2" were not repeated. [Section 9](#9-not-tried-for-real) lists what we did not run for real.

## 1. Live updates
| Option | Result |
|---|---|
| Refresh every 5 seconds (Ex2) | Simple, but a slide change could reach a phone up to 5 seconds late |
| **WebSocket** ✓ | One open connection per screen. The server sends the full state after every change |

**Trial with our first prototype:** 100 simulated students, server and clients on one Windows computer. It measures our server, not classroom Wi-Fi.

| Event | Received | Median | p95 | Maximum |
|---|---:|---:|---:|---:|
| Slide change | 100/100 | 72.8 ms | 126.1 ms | 132.3 ms |
| New poll | 100/100 | 66.8 ms | 120.6 ms | 126.5 ms |
| All votes counted, seen on every phone | 100/100 | 763.9 ms | 768.9 ms | 770.0 ms |

Later results are in the [Testing Strategy](testing-strategy.md#load-test).

**Choice:** the live lecture uses a WebSocket, with its state in the memory of one worker. One class does not need Redis. Courses, homework, notifications and the check-in list keep the simple refresh of Ex2.

## 2. QR codes
| Tool | Used for | What we saw |
|---|---|---|
| `qrcode.js` | Drawing the QR in the browser | The server sends only text, not a picture for every change |
| `html5-qrcode` 2.3.8 | Scanner inside the page | Worked on real Android and iPhone phones (Ex2). Here Chromium read the QR from a filmed board |
| `zxing-cpp` | Tests only | An independent reader that checks the QR on the screen |

The camera inside a page opens only on HTTPS or `localhost`. The QR is now a link, so the **phone's own camera app** can open it without HTTPS.

## 3. Slides
| Tool | Result |
|---|---|
| **PDFium** (`pypdfium2`) ✓ | Turns a PDF into one image per slide and reads its text. Installed by `pip`. Tried with a real 3-page PDF |
| LibreOffice | Converts PPTX to PDF. Large, so it is optional and included only in the Docker image |

Every phone gets the same images, but animations are lost.

## 4. Counting people
| Tool | Result (Ex2 trials on class photos) |
|---|---|
| OpenCV (HOG) | Light, but missed many sitting or half-hidden students |
| YOLOv8 | Good detection, but needs PyTorch, which made the server heavy |
| **Gemini vision** ✓ | Counted sitting and distant students well, no extra libraries |

In this project we made [one small trial](testing-strategy.md#one-trial-with-the-real-gemini) and **measured no accuracy**. The lecturer's headcount decides, and the photos are advice.

**One photo.** We built a scan with up to four photos, and nothing showed that it counted better. Our lecturer asked for something simpler, so it is one photo again.

**Marks instead of a number.** Gemini gives the place of every head and our server counts the places. A person can then see who was missed, which a number alone does not show.

**The guided camera** finds people on the phone itself with ONNX Runtime Web and YOLOX-Nano, only to see if somebody is cut off. We rejected MediaPipe because it sends usage metrics to Google ([details](../smartscan/model.md)).

**Can we train it with a dataset?** Two models are involved, and [the answer is different for each](../smartscan/evaluation.md#two-models-and-what-a-dataset-does-for-each). The Gemini API offers no training. A labelled dataset first tells us how much the count is wrong: `python manage.py evaluate-counts`.

## 5. Sign-in
| Tool | Used for |
|---|---|
| PyJWT | Signs the session cookie. A table of open sessions lets the server end one early |
| `smtplib` | Sends the code by SMTP with STARTTLS |
| Brevo or Resend | Send the code over HTTPS, because Railway blocks SMTP on its Hobby plan. Brevo needs one verified sender address, Resend needs your own domain |

## 6. Server and data
- **FastAPI, SQLAlchemy and SQLite**, as in Ex2. SQLite allows one writer at a time. Votes, check-ins and approvals lock before they read, so two quick taps cannot count twice.
- **openpyxl** creates the Excel files.
- **Railway** hosts the site from our `Dockerfile`: one small server with one disk, HTTPS and WebSockets. The price is a short stop at every deployment.

## 7. AI for summaries and homework
**Google Gemini API**, from Ex2: `gemini-3.5-flash`, with `gemini-3.5-flash-lite` as a backup. The Ex2 trials covered PDF, Word and ZIP homework and recordings of 1–2 hours. Gemini was sometimes busy (429 or 503), so we kept the retries and the backup.

| Use | How |
|---|---|
| Topics, practice questions, checking answers, syllabus | Gemini. Our own code counts how many students did not understand a slide |
| Practice chat and hints | On the live site `gemini-3.5-flash` took from 9 to over 35 seconds, so here the lite model answers first (1 to 6 seconds in 5 tries) |
| Summary of a recording | Three questions: a transcript with times, the summary, and a check of the summary against the transcript and the slides. The headings come from our code. When Google's limit for a minute is used, we wait and go on from the transcript. It costs more than one question, and we chose accuracy |
| Homework review | Points for each criterion with quotes. Two separate reviews, both compared with a solution that was written without seeing the work. The main model writes the first, and the light one the solution and the second, because the free plan gives the main model 20 requests a day. Our own code looks for every quote in the work and adds up the points. Code is not run. The whole repository is sent, up to 400,000 characters |
| Submissions from a table | `openpyxl` reads the file. The repositories come from GitHub's own ZIP address, so no key and no `git` are needed |
| Summary of a Zoom transcript | No AI. A small function copies the sentences whose words repeat most |

## 8. Alternatives we did not take
We wrote this comparison at the end of the project, to explain the choices. **We did not build a trial with these tools.**

| Instead of | We considered | Why not here |
|---|---|---|
| FastAPI | Flask, Django | Ex2 was already in FastAPI. It has WebSockets, checks every input by its type and writes the API page by itself. Django would give an admin page and accounts, but our sign-in and permissions are different |
| SQLite | PostgreSQL | Better for many writers and several servers. We have one server and one class, and a file needs no installation for whoever checks the project |
| Plain JavaScript | React | Good for large screens with much state. It adds a build step and a second language of components, and Ex2 was plain JavaScript |
| WebSocket | Server-Sent Events | Simpler, and enough for updates in one direction. We chose WebSocket because it closes with a reason, which tells the page if the student signed out, was removed or only lost the network |
| Playwright | Selenium | Playwright waits by itself for the page, replaces the camera and opens several people in one browser |
| Email code | Passwords, Google sign-in | A password must be stored and restored. Google sign-in needs a project at Google, and not every institution uses it |

## 9. Not tried for real
| Tool | State |
|---|---|
| Sending email | Simulated in tests |
| Gemini | Simulated in tests, and [one small trial](testing-strategy.md#one-trial-with-the-real-gemini). The review and the summary were [measured](testing-strategy.md#accuracy-of-the-review-and-the-summary) with our own examples. Notebook photos were not tried in this project |
| Zoom API and webhook | Simulated in tests |
| PPTX conversion | One real PPTX was converted on Linux with LibreOffice. Not tried in the Docker image |
| Docker image | Built, started and restarted on GitHub (24 December). Not built on our own computers |

## Summary
| Need | Tool |
|---|---|
| Server | FastAPI, SQLite, one Uvicorn worker |
| Live updates | WebSocket |
| Client | HTML and plain JavaScript, no build step |
| QR | qrcode.js, html5-qrcode |
| Slides | PDFium, optional LibreOffice |
| AI | Gemini API (optional) |
| Guided photo | ONNX Runtime Web, YOLOX-Nano |
| Reports | openpyxl |
| Tests | pytest, Playwright, zxing-cpp, our own load test |
