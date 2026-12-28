# Technical Tools Report

This report lists only trials that really happened. Trials from Ex2 are marked as Ex2 and were not repeated. Section 8 lists what we did not run for real.

## 1. Live updates
| Option | Result |
|---|---|
| Refresh every 5 seconds (Ex2) | Simple, but a slide change could reach a phone up to 5 seconds late |
| **WebSocket** ✓ | One open connection per lecture screen. The server sends the full state after every change |

**Trial with our first prototype:** 100 simulated students on one Windows computer, server and clients together.

| Event | Received | Median | p95 | Maximum |
|---|---:|---:|---:|---:|
| Slide change | 100/100 | 72.8 ms | 126.1 ms | 132.3 ms |
| New poll | 100/100 | 66.8 ms | 120.6 ms | 126.5 ms |
| All votes counted, seen on every phone | 100/100 | 763.9 ms | 768.9 ms | 770.0 ms |

This measures our server, not classroom Wi-Fi. Results of the final version are in the [Testing Strategy](testing-strategy.md#results).

**Problems we found in review:** one frozen phone could delay the update for the whole class, a failed database read was not tried again, and counting the online students could crash while somebody joined. Each screen now has its own sender, only the newest state waits for it, and failed reads are retried. All three have a test in `tests/test_hub.py`.

**Choice:** both, each where it fits. The live lecture uses a WebSocket inside FastAPI, one room per lecture, in the memory of one worker. No Redis, because one class does not need it. Pages where 5 seconds do not matter (courses, homework, notifications, the check-in list) keep the simple Ex2 refresh every 5 seconds.

## 2. QR codes
| Tool | Used for | What we saw |
|---|---|---|
| `qrcode.js` in the page | Drawing the QR in the browser | The server sends only the text and does not make a picture for every rotation |
| `html5-qrcode` 2.3.8 | Scanner inside the page | We gave Chromium a fake camera that films the QR on the board, and the student was checked in. The library reads large phone pictures badly at full size, so the page tries smaller copies |
| `zxing-cpp` | Tests only | An independent reader. It decodes the QR from the picture on the lecturer's screen, so the test checks what students really see |

- In Ex2 `html5-qrcode` worked on real Android and iPhone phones (Ex2 trial).
- A problem from Ex2 is still true: the camera inside a page opens only on HTTPS. The QR is now a link, so the **phone's own camera app** can open it without HTTPS.
- Both libraries are now stored in the project. Ex2 loaded the scanner from another website.

## 3. Slides
| Tool | Result |
|---|---|
| **PDFium** (`pypdfium2`) ✓ | Renders a PDF to one image per slide and reads its text. Installed by `pip`, no other program. Tested with a real 3-page PDF |
| LibreOffice | Converts PPTX to PDF. Large, so it is optional and included only in the Docker image. Not installed on our computers. A test with a real PPTX runs only where LibreOffice exists |

PDFium is not safe for two threads at once, so decks are rendered one at a time. Every phone gets the same images, but animations are lost.

## 4. Counting people
| Tool | Result (Ex2 trials on class photos) |
|---|---|
| OpenCV (HOG) | Light, but missed many sitting or half-hidden students |
| YOLOv8 | Good detection, but needs PyTorch, which made the server heavy |
| **Gemini vision** ✓ | Counted sitting and distant students well, no extra libraries |

In this project we made [one small trial](testing-strategy.md#one-trial-with-the-real-gemini) with 6 public photos and **measured no accuracy**. What changed is the role of the number: the lecturer's headcount decides, and the photos are advice.

**Do three angles help?** This is a hypothesis. Another angle can show people who were hidden, but two bad angles can also pull the median away from a good photo. Each photo must show the whole room, so the numbers are compared and never added together.

`tools/evaluate_counts.py` is ready to check the hypothesis: write the manual count and the three estimates of the same moment in a CSV with the header `manual,front,left,right`, and it compares the front photo with the median of three. Its built-in example uses invented numbers and only shows the calculation. A second format compares an ordinary photo, three photos and the [smart scan](smartscan-evaluation.md).

**Finding people on the phone itself.** The smart scan uses ONNX Runtime Web and YOLOX-Nano, only to guide the framing. We rejected MediaPipe because it sends usage metrics to Google. Sizes, licences and limits: [smartscan-model.md](smartscan-model.md).

## 5. Sign-in
- **PyJWT** signs the session cookie. A table of open sessions lets the server end one before it expires, which a JWT alone cannot do.
- **smtplib**, part of Python, sends the code with STARTTLS. Tested only against a simulated mail server.
- **Brevo or Resend** send the code over HTTPS, with `httpx`. We added them because Railway blocks SMTP on its Hobby plan. Brevo needs one verified sender address, and Resend needs your own domain to write to other people. Tests use prepared answers.

## 6. Server and data
**FastAPI + SQLAlchemy + SQLite**, as in Ex2. SQLite allows one writer at a time. Votes, check-ins and approvals take the write lock before they read, so two quick taps cannot count twice. `openpyxl` creates the Excel file.

**Railway** hosts the site from our `Dockerfile`. One small server with one disk fits an app with one worker and SQLite, and it passes WebSockets and HTTPS without more setup. The price: every deployment stops the server for a moment, and SMTP is closed on the small plan.

Attendance from home needed no new library. The number for the call is an HMAC, like the QR code, so it is not stored.

Marked slides, practice questions and the course page needed no new tool or service. They use the same database, the same upload code and the same Gemini client.

## 7. AI for summaries and homework
**Google Gemini API** (`gemini-3.5-flash`, with `gemini-3.5-flash-lite` as a backup), from Ex2. The Ex2 trials covered PDF, Word and ZIP homework and recordings of 1–2 hours, and showed that Gemini is sometimes busy (429 / 503). We kept the retries and the backup model. In this project homework review and video summary ran only with prepared answers in tests.

For slides and Zoom transcripts we do not use AI. A small function picks the sentences whose words repeat most. It costs nothing, works offline and copies text instead of writing it. It does not understand charts or scanned pages.

How many students did not understand a slide is counted by us. Gemini only groups their notes and questions into topics, writes practice questions, checks open answers, and reads the syllabus. It receives a PDF syllabus as a file, so a scanned one can be read too. The chat of the practice zone sends the slides and the last messages with each question. Somebody is waiting there, and on the live site `gemini-3.5-flash` took about 9 to 13 seconds or more. So in the chat `gemini-3.5-flash-lite` answers first and `gemini-3.5-flash` is its backup, each with one try. Tests use prepared answers, and [one small trial](testing-strategy.md#one-trial-with-the-real-gemini) used the real service.

## 8. Not tried for real
| Tool | State |
|---|---|
| Sending email (SMTP, or Brevo or Resend over HTTPS) | Simulated in tests |
| Gemini in this project | Simulated in tests, and [one small trial](testing-strategy.md#one-trial-with-the-real-gemini) of the syllabus, counting, practice and topics. Notebook photos, homework review and video were not tried |
| Zoom API and webhook | Simulated in tests |
| PPTX conversion | Simulated in local tests. One real PPTX was converted on Linux with LibreOffice. Not tried in the Docker image |
| Docker image | Built on GitHub, started, checked on its health page and restarted with a volume (24 December). Not built on our own computers |

## Summary
| Need | Tool |
|---|---|
| Server | FastAPI, SQLite, one Uvicorn worker |
| Live updates | WebSocket |
| Client | HTML and plain JavaScript, no build step |
| QR | qrcode.js, html5-qrcode |
| Slides | PDFium, optional LibreOffice |
| People estimate, recording summary, homework review | Gemini API (optional) |
| Reports | openpyxl, csv |
| Tests | pytest, Playwright, zxing-cpp, our own load test |
