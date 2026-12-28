# SmartScan

A guided camera for the optional photo estimate. The lecturer points the phone at the class, follows one short instruction at a time, and the scan takes up to three sharp photos by itself. The lecturer looks at them, chooses, and presses **Send**. From there everything is as before: the same request, the same estimate, and **the lecturer's own headcount decides**.

In Hebrew the button is called "סריקה חכמה". [מדריך קצר בעברית](#מדריך-קצר).

**We do not claim that SmartScan counts better.** It helps to avoid a dark, blurred or cut photo. If the estimate is closer to the truth because of it is unknown, and [this is how to measure it](smartscan-evaluation.md).

## The counting rule

- **Every photo that can be sent shows the same whole class.** The photos are different views of the same people and not parts of a room.
- **The numbers are never added.** Gemini counts each photo separately, and the page shows the median and the range.
- **Only a person can say that the whole class is in the picture.** No photo is taken before the lecturer presses **The whole class is in view**. Moving clearly away, zooming or turning the phone suspends this, and the scan asks again when the view is not the same one.
- **The same view is not taken twice.** Turning the phone in place does not help. A second photo needs one full step to the side, and the lecturer confirms every photo again. This was tuned on drawn rooms, so in a real class it can be wrong in both directions.
- **A photo is never chosen by the number of people in it.**
- One photo is enough. The page then says that there is nothing to compare the number with.

## Two modes

| | Wide view | Look closer |
|---|---|---|
| For | The photos that are counted | Checking the back rows and the sides |
| Zoom | Off | 1×, 1.5× and 2×, only where the camera really has them |
| Photos | Up to 3, taken by the scan at a sharp and steady moment | Up to 6, kept by hand, for looking only. **They cannot be sent** |
| Also shows | How many photos are ready | Which sides were looked at: left, center, right |

## From the button to the number

1. The lecturer closes check-in and opens **Count with a photo**, then **Smart scan**. On a computer the first offer is **Use my phone**, with a QR code for the [phone page](running.md#use-real-phones). The phone page has the same button and needs no sign-in.
2. The browser asks for the camera. The scan never asks for the microphone.
3. One instruction at a time: hold steady, move a little to one side, more light, fit the whole class.
4. The lecturer confirms the view. The scan takes a photo when the picture is steady and sharp, and then suggests one full step to the side, and a new confirmation.
5. After three photos, or when no new view comes for about nine seconds, the review opens and the camera turns off. Each photo can be made larger, left out, removed or taken again.
6. Two boxes have to be ticked: every chosen photo shows the whole class, and the class was told about the photo and agreed.
7. **Send.** The answer shows the median, the range and how many checked in. The lecturer types the headcount.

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
        CAM -->|1 to 3 photos| UI
    end
    UI -->|only after Send| CNT[count.py]
    CNT -->|smaller copies, no metadata| G[Gemini]
```

| Part | What it does |
|---|---|
| `camera.js` | Opens the rear camera, uses its real zoom steps, and takes one full picture as JPEG |
| `measure.js` | Measures a small grey copy of the picture: light, contrast, sharpness, and how far the view moved |
| `detector.js`, `detector-worker.js` | A small model that marks where people are, only to notice somebody at an edge, very close, or behind others. It misses small and distant people. Never a count. [About the model](smartscan-model.md) |
| `guide.js` | Decides what to say and when a photo may be taken. It has no camera and no clock of its own, so the tests can show it any situation |
| `smartscan.js` | The window, the review and the one request |

The files are in [frontend/js/smartscan](../frontend/js/smartscan). The server got no new route and no new table: the photos go to the same `POST /api/sessions/{id}/photos`, with the same limits and the same link for the phone.

When the detector does not load or is too slow, the scan goes on without it and says so. Light, sharpness and movement are still checked.

## Privacy

**Get permission first.** The boxes in the window are a reminder and not a legal permission. Before anybody films a class, check what your institution requires, get its permission, and tell the class what is photographed, why, and who receives it. A student who does not want to be in the picture has to have a real way to stay out of it.

| | What happens |
|---|---|
| Live picture | Analysed on the device, a few times in a second. No video is recorded or sent |
| Detector | Runs on the device. Its files come from this site, and it contacts nobody else |
| Photos before **Send** | In the memory of the page. Closing the scan drops them. They are not saved in the gallery |
| Photos for looking only | The same, and there is no way to send them |
| **Send** | The chosen photos, 1 to 3, go to our server over the connection of the site |
| Our server | Makes each photo smaller (up to 1600 pixels), writes it again without location and other metadata, and sends it to Gemini. A temporary file can exist during the upload and is deleted. **The app keeps the numbers and their time, not the photos** |
| The page after sending | The sent photos stay in the photo steps of the open page until they are removed, the page closes or another lecture opens |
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
- People behind other people stay hidden from every similar angle, and a small step to the side may not show them.
- More pixels do not reach Gemini: every photo is made smaller, up to 1600 pixels, as with ordinary photos. Somebody very small in the picture gets smaller.
- A sharp photo is not an exact number. Photos that agree can all be wrong.
- Zoom depends on the phone and the browser. Where the browser does not offer it, the buttons are not shown.
- The limits of the guide (how steady, how sharp, how far) were chosen on drawn pictures and not in a real class.
- The camera opens only on HTTPS or on `localhost`. Otherwise the scan says so, and choosing photo files still works.
- The scan needs the Gemini key of the site. Without it the button is off and says why. Count by hand.
- Up to 3 photos and 12 MB each. A phone link stops working at the approval and at the end of the lecture. It has no other time limit, so do not pass it on.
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
5. כשרואים את כולם, לחצו על **רואים את כל הכיתה** והחזיקו את הטלפון יציב. התמונה מצולמת לבד.
6. לתמונה נוספת זוזו צעד אחד הצידה, כך שעדיין רואים את כל הכיתה, ולחצו שוב. תמונה אחת מספיקה.
7. בדקו את התמונות. הורידו תמונה שלא רואים בה את כולם.
8. סמנו את שני האישורים ולחצו על שליחה.
9. **ספרו בעצמכם והקלידו את המספר.** ההערכה היא רק עזרה, והספירה שלכם קובעת.

**מבט מקרוב** מיועד לבדיקת השורות האחוריות. התמונות שנשמרות שם לא נשלחות ולא נספרות.

**המצלמה לא נפתחת?** אשרו גישה למצלמה בהגדרות הדפדפן, או בחרו קובצי תמונה בעמוד. ותמיד אפשר פשוט לספור.

## Demo in 60 seconds

**Before:** the deployed site or `localhost` with a key, a lecture with check-in closed, the camera already allowed for this site, and a few people who agreed to be photographed. Try the whole way once on the same phone and network.

| Seconds | Show | Say |
|---|---|---|
| 0–10 | **Count with a photo**, **Smart scan**, **Start camera** | "The live picture stays on the phone. It takes photos of the whole class, never of parts" |
| 10–20 | Move quickly, then cover the lens for a moment | "One instruction at a time: slower, more light" |
| 20–35 | Press **The whole class is in view**, hold still, take one full step to the side, press again | "Only I can say that everybody is in the picture. It takes a photo when the picture is sharp" |
| 35–45 | The review: leave one photo out, tick the two boxes, **Send** | "Nothing was sent until now" |
| 45–60 | The estimate, or the waiting screen. Type the headcount | "The numbers are compared and never added. My own count decides" |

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
| Zoom: the buttons do what they say, or are not shown | ☐ | ☐ |
| The detector loads over mobile data, and the instructions stay smooth | ☐ | ☐ |
| The phone does not get hot or slow after three scans in a row | ☐ | ☐ |
| A phone call, a locked screen and another app: the scan pauses and continues, and the photos are still there | ☐ | ☐ |
| The camera light turns off in the review, after **Close** and after Back | ☐ | ☐ |
| All buttons can be reached with one hand, above the bar of the browser and the notch, also with large text | ☐ | ☐ |
| TalkBack or VoiceOver reads each instruction once, and the aloud button reads it in Hebrew if the phone has a local voice | ☐ | ☐ |
| Slow or lost Wi-Fi while sending: a clear message, and the photos stay | ☐ | ☐ |
| The camera inside another app (a link opened in WhatsApp or Gmail): opens, or says what to do | ☐ | ☐ |
| In a real class with permission: a person can stand where everybody is in the picture | ☐ | ☐ |
