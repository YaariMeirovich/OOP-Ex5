# SmartScan

A camera that takes the photos by itself, for the optional photo estimate. The lecturer only points the phone and follows one short instruction at a time. **There is no shutter button.** The scan takes up to four photos: from the middle, one step to the left, one step to the right, and closer to the back rows. Then the lecturer looks at them and presses **Send** once. **The lecturer's own headcount decides.**

In Hebrew the button is called "סריקה חכמה". [מדריך קצר בעברית](#מדריך-קצר).

**We do not claim that SmartScan counts better.** It helps to avoid a dark, blurred or cut photo. If the estimate is closer to the truth because of it is unknown, and [this is how to measure it](smartscan-evaluation.md).

## The counting rule

- **The first photo, from the middle, shows the whole class, and it is the one that is counted.** The other photos help Gemini to see people who were hidden in it.
- **One number for all the photos. Numbers are never added.** Gemini gets the photos together, with what each one shows, and is asked for the people in the first photo and for the different people in the class. An answer in which the two are far apart is refused.
- **Only a person can say that the whole class is in the picture.** The scan notices somebody who is cut at an edge, and not somebody it did not find. So the review asks "Is everyone in the first photo?" before **Send**.
- **A step to the side has to be a step.** Turning in place shows nothing new, so the scan looks at the near rows: they move more than the far ones only when the phone really moved. This was tuned on drawn rooms, so in a real class it can be wrong in both directions.
- **A photo is never chosen by the number of people in it.**
- One photo is enough. Every step after the first can be skipped.

## The four stops

| Stop | What the lecturer does | When the photo is taken |
|---|---|---|
| Middle | Stands where everyone can be seen | Nobody is cut at an edge, the picture is steady, sharp and light enough, for about a second |
| Left | One step to the left, and points at the whole class | The same, and the phone really moved to the left |
| Right | Two steps to the right, and points at the whole class | The same, on the other side |
| Back rows | Points at the last rows. The camera moves closer by itself, up to 2×. Where the browser gives no zoom, the screen asks to walk closer | Steady and sharp, after a moment to aim. Skipped when the smallest people are already large in the picture |

What the scan does when it cannot take the photo at once. Only a picture that keeps moving or stays blurred at the first stop has no time limit: the screen says what to do, and **Count by hand** is always there.

| What does not work out | What happens |
|---|---|
| A side or the back rows, for 20 seconds | The stop is skipped |
| Somebody stays cut in the first photo and there is no room to step back, for 12 seconds | The photo is taken, and the review says who may be missing |
| The room stays dark or too bright, for 15 seconds | The same, and the review says so |
| The camera does not answer, or fails three times | The scan stops, says so, and offers the ordinary steps |

## What the lecturer sees

- the live picture, in a frame that turns green, with a bar that fills until the photo is taken
- one instruction, with an arrow when there is a direction
- a small map of the class: where to stand now, and what was already taken
- "Step 2 of 4", and the photos that are ready
- one button: **Count by hand** at the first stop, and **Skip this step** after it

## From the button to the number

1. The lecturer closes check-in and opens **Count with a photo**, then **Smart scan**. On a computer the first offer is **Use my phone**, with a QR code for the [phone page](running.md#use-real-phones). The phone page has the same button and needs no sign-in.
2. The browser asks for the camera. The scan never asks for the microphone.
3. The scan goes through the [four stops](#the-four-stops) and takes the photos by itself.
4. The review opens and the camera turns off. Each photo can be made larger, and each one but the first can be removed. **Scan again** starts from the beginning.
5. Next to **Send** it says that sending confirms that the class was told about the photos and agreed.
6. **Everyone is in the first photo. Send.** The answer shows one number and how many checked in. The lecturer types the headcount.

Sending also closes check-in, as with ordinary photos, and also when Gemini then fails. **Cancel** stops the waiting. Photos that already arrived at the server may still be counted, and the window says so.

## How it is built

```mermaid
flowchart LR
    subgraph Device["On the device"]
        CAM[camera.js: camera, zoom, full photo]
        MEA[measure.js: light, sharpness, movement]
        DET[detector.js and its worker: where people are]
        GUI[guide.js: what to say, when to take a photo]
        UI[smartscan.js: window, review, sending]
        CAM --> MEA --> GUI --> UI
        CAM --> DET --> GUI
        CAM -->|1 to 4 photos| UI
    end
    UI -->|only after Send| CNT[count.py]
    CNT -->|smaller copies, no metadata| G[Gemini]
```

| Part | What it does |
|---|---|
| `camera.js` | Opens the rear camera at its widest view, moves closer where the browser allows it, and takes one full picture as JPEG |
| `measure.js` | Measures a small grey copy of the picture: light, contrast, sharpness, how far the view moved, and whether the near rows moved more than the far ones |
| `detector.js`, `detector-worker.js` | A small model that marks where people are, only to notice somebody at an edge, very close, or behind others. It misses small and distant people. Never a count. [About the model](smartscan-model.md) |
| `guide.js` | The plan of the four stops: what to say, when to take a photo, when to skip. It has no camera and no clock of its own, so the tests can show it any situation |
| `smartscan.js` | The window, the review and the one request |

The files are in [frontend/js/smartscan](../frontend/js/smartscan). The server got no new route and no new table: the photos go to the same `POST /api/sessions/{id}/photos`, with the same link for the phone. One new field, `views`, says what each photo shows (`middle,side,side,back`). With it up to four photos are allowed and there is one number. Without it everything is as before: up to three photos and a number for each.

When the detector does not load or is too slow, the scan goes on without it and says so. Light, sharpness and movement are still checked.

## Privacy

**Get permission first.** The sentence beside **Send** is a reminder and not a legal permission. Before anybody films a class, check what your institution requires, get its permission, and tell the class what is photographed, why, and who receives it. A student who does not want to be in the picture has to have a real way to stay out of it.

| | What happens |
|---|---|
| Live picture | Analysed on the device, a few times in a second. No video is recorded or sent |
| Detector | Runs on the device. Its files come from this site, and it contacts nobody else |
| Photos before **Send** | In the memory of the page. Closing the scan drops them. They are not saved in the gallery |
| **Send** | The photos of the review, 1 to 4, go to our server over the connection of the site |
| Our server | Makes each photo smaller (up to 1600 pixels), writes it again without location and other metadata, and sends it to Gemini. A temporary file can exist during the upload and is deleted. **The app keeps the number and its time, not the photos** |
| The log | The status of a failed call, without photos, numbers or the secret part of the phone link |
| Reading aloud | Off until it is pressed, and only with a voice that the browser marks as local |

No face recognition, and nobody is identified. The faces are still in the photos that are sent.

### What happens at Google

Our app does not decide this. It depends on the Gemini key of the site and its settings. We read these pages in December 2026, and they can change, so whoever owns the key should read them again:

- **Unpaid key:** Google uses what is sent to improve its products, people may read it, and Google asks not to send personal information. **So do not use an unpaid key for photos of a class.** For users in the European Economic Area, Switzerland and the United Kingdom only the paid service may be offered. ([Terms](https://ai.google.dev/gemini-api/terms))
- **Paid key:** Google says that it does not use the content to improve its products. It still keeps requests and answers for a limited time to find misuse. ([Terms](https://ai.google.dev/gemini-api/terms))
- **How long:** the page about misuse says 55 days, and that authorized Google employees can look at the content. ([Abuse monitoring](https://ai.google.dev/gemini-api/docs/usage-policies))
- **Logs of the project:** separately from that, a project with billing can keep its own logs in Google AI Studio, by default up to 55 days. For projects created from 26 October 2026 they are on by default also for the kind of call that this app makes. The owner can turn them off there. ([Logs](https://ai.google.dev/gemini-api/docs/logs-policy))

So "SmartClass does not store them" on the screen says nothing about Google.

## Limits

- **The scan does not know whether the whole class is in the picture.** It can notice somebody cut at an edge, and it misses small and distant people. The lecturer decides.
- **A class that is wider than the picture** cannot be counted from one place. The scan asks to step back, and when there is no room it takes the photo and says that people may be missing. Then count by hand.
- People behind other people can stay hidden from all the places.
- More pixels do not reach Gemini: every photo is made smaller, up to 1600 pixels, as with ordinary photos. Somebody very small in the picture gets smaller.
- A sharp photo is not an exact number. Nobody checks how Gemini joins the photos, and it can count a person twice or miss one.
- Zoom depends on the phone and the browser. Where the browser does not offer it, the lecturer walks a few steps closer.
- The limits of the guide (how steady, how sharp, how far) were chosen on drawn pictures and not in a real class.
- The camera opens only on HTTPS or on `localhost`. Otherwise the scan says so, and choosing photo files still works.
- The scan needs the Gemini key of the site. Without it the button is off and says why. Count by hand.
- Up to 4 photos and 12 MB each. A phone link stops working at the approval and at the end of the lecture. It has no other time limit, so do not pass it on.
- **After a restart of the attendance, the old phone link stops.** Scan the new phone code on the lecturer's screen. The lecturer page closes an old scan by itself.
- Not tried in a real class, and not on a real phone. [What still has to be checked](#check-on-a-real-phone).

## Turning it off

`SMARTSCAN=0` in the variables of the server, and a restart. `GET /api/health` then says `"smartscan": false`, and both pages hide the button. The ordinary photo steps and the headcount stay. Remove the variable to bring the scan back. A page that was already open needs a reload.

To take the code out, revert its merge and deploy again:

```bash
git log --merges --oneline          # find the merge of the smartscan branch
git revert -m 1 <merge commit>
```

If it came in as ordinary commits, revert those with `git revert <first>^..<last>`. There is no database change, so nothing has to be converted in either direction.

## Trying it on your own computer

The scan needs a camera and a Gemini key. `manage.py demo` ignores keys on purpose, so there the button is off. Start the server like this:

```powershell
$env:DEMO = "1"; $env:DEMO_USE_SERVICES = "1"; $env:GEMINI_API_KEY = "<your key>"
.venv\Scripts\python -m uvicorn main:app
```

```bash
DEMO=1 DEMO_USE_SERVICES=1 GEMINI_API_KEY=<your key> .venv/bin/python -m uvicorn main:app
```

Open <http://localhost:8000>, enter as a lecturer, start a lecture, press **Close check-in**, open **Count with a photo** and press **Smart scan**. The webcam of a laptop is enough to see the instructions. **Send** really sends the photos to Google with your key.

**On a phone** a plain `http://192.168.…` address does not open the camera. This is a rule of the browsers. Three ways:

| Way | For |
|---|---|
| The deployed site, which has HTTPS | Every phone. The simplest |
| A USB cable with `adb reverse tcp:8000 tcp:8000`, and then `http://localhost:8000` on the phone | Android with USB debugging. `localhost` is allowed without HTTPS |
| Your own certificate that the phone trusts: `uvicorn main:app --host 0.0.0.0 --ssl-keyfile key.pem --ssl-certfile cert.pem`, and `PUBLIC_URL` with `https://` | iPhone on the local network |

Without any of these the scan says that the camera cannot open, and offers photo files. On a phone that button also opens the phone's own camera.

## מדריך קצר

1. סגרו את רישום הנוכחות ופתחו את **ספירה מצילום**. לחצו על **סריקה חכמה**. במחשב אפשר לבחור **צילום בטלפון** ולסרוק את הקוד.
2. ספרו לכיתה שמצלמים, למה, ושהתמונות נשלחות ל-Google. ודאו מראש שיש לכם אישור מהמוסד.
3. עמדו במקום שרואים ממנו את **כל** הכיתה, ואשרו לדפדפן להשתמש במצלמה.
4. פעלו לפי ההנחיה שעל המסך. בכל רגע יש רק הנחיה אחת.
5. אין כפתור צילום. כשהמסגרת ירוקה אל תזוזו, והתמונה מצולמת לבד.
6. אחרי התמונה מהאמצע המסך מבקש לזוז צעד שמאלה, ואחר כך ימינה. כוונו בכל פעם אל כל הכיתה.
7. בסוף המצלמה מתקרבת לבד אל השורות האחרונות. אם היא לא יכולה, המסך מבקש מכם להתקרב.
8. אפשר לדלג על כל שלב אחרי הראשון. תמונה אחת מספיקה.
9. בדקו שרואים את כולם בתמונה הראשונה, ולחצו על שליחה.
10. **ספרו בעצמכם והקלידו את המספר.** ההערכה היא רק עזרה, והספירה שלכם קובעת.

**המצלמה לא נפתחת?** אשרו גישה למצלמה בהגדרות הדפדפן, או בחרו קובצי תמונה בעמוד. ותמיד אפשר פשוט לספור.

## Demo in 60 seconds

**Before:** the deployed site or `localhost` with a key, a lecture with check-in closed, the camera already allowed for this site, and a few people who agreed to be photographed. Try the whole way once on the same phone and network.

| Seconds | Show | Say |
|---|---|---|
| 0–10 | **Count with a photo**, **Smart scan**, **Start camera** | "I only point the phone. There is no button for a photo" |
| 10–20 | Point so that somebody is cut at the edge, then at everyone | "It says where to turn. The frame is green, so it takes the photo" |
| 20–40 | One step left, two steps right, then the back rows | "The map shows what it already has. Now the camera moves closer by itself" |
| 40–50 | The review, then **Send** | "Nothing was sent until now" |
| 50–60 | The estimate, or the waiting screen. Type the headcount | "One number from all the photos, and nothing is added. My own count decides" |

Gemini can take longer than the demo. Do not wait: "it can take a minute, and meanwhile I count myself".

**If the camera is blocked:** the scan says why and what to do. Press **Close**, choose a photo file that you prepared with permission in the ordinary steps, tick the consent and send it. **If there is no key or no network:** type the headcount. Attendance never waits for the AI.

## Check on a real phone

The browser tests use Chromium on a computer, with a drawn classroom instead of a camera. **They cannot show what is in this list, and nobody has checked it yet.** Write the phone, the system, the browser and the date beside every line.

| Check | Android, Chrome | iPhone, Safari |
|---|---|---|
| The permission question appears, and the scan opens after **Allow** and explains itself after **Block** | ☐ | ☐ |
| The rear camera opens, with its ordinary wide lens and not a macro or zoom lens | ☐ | ☐ |
| The picture is not mirrored, and the arrows point to the right side, in Hebrew and in English | ☐ | ☐ |
| The photo in the review stands upright, held upright and sideways | ☐ | ☐ |
| The photos are sharp: real focus, dim light, a bright window behind the class | ☐ | ☐ |
| Zoom: the camera moves closer by itself, or the screen asks to walk closer | ☐ | ☐ |
| Every photo is taken without a press, also by somebody whose hand is not steady | ☐ | ☐ |
| One real step to the side is accepted, and turning in place is not | ☐ | ☐ |
| The detector loads over mobile data, and the instructions stay smooth | ☐ | ☐ |
| The phone does not get hot or slow after three scans in a row | ☐ | ☐ |
| A phone call, a locked screen and another app: the scan pauses and continues, and the photos are still there | ☐ | ☐ |
| The camera light turns off in the review, after **Close** and after Back | ☐ | ☐ |
| All buttons can be reached with one hand, above the bar of the browser and the notch, also with large text | ☐ | ☐ |
| TalkBack or VoiceOver reads each instruction once, and the aloud button reads it in Hebrew if the phone has a local voice | ☐ | ☐ |
| Slow or lost Wi-Fi while sending: a clear message, and the photos stay | ☐ | ☐ |
| The camera inside another app (a link opened in WhatsApp or Gmail): opens, or says what to do | ☐ | ☐ |
| In a real class with permission: a person can stand where everybody is in the picture | ☐ | ☐ |
