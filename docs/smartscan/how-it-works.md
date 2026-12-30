# The guided photo (SmartScan)

**[למדריך הקצר בעברית](#מדריך-קצר)**

The lecturer takes **one photo of the whole class**, and Gemini marks everyone it sees. A thin frame around the live picture is red while something is wrong, with the reason in words. When it turns green, the photo is taken by itself. **The lecturer's own headcount decides.**

**We do not know how accurate the count is.** [This is how to measure it](evaluation.md). It was not tried on a real phone or in a real class.

<div dir="rtl">

## מדריך קצר

1. לחצו על **סגירת הרישום**, פתחו את **ספירה מצילום** ולחצו על **צילום הכיתה**. במחשב אפשר לבחור **צילום בטלפון** ולסרוק את הקוד בטלפון, או **צילום במצלמת המחשב**. אם מחוברת יותר ממצלמה אחת, בוחרים אותה ברשימה שמתחת לתמונה.
2. ודאו מראש שיש לכם אישור מהמוסד. ספרו לכיתה שמצלמים, למה, ושהתמונה נשלחת ל-Google.
3. עמדו במקום שרואים ממנו את **כל** הכיתה, לחצו על **פתיחת המצלמה** ואשרו לדפדפן להשתמש בה.
4. כל עוד המסגרת אדומה כתוב מה לתקן, למשל "התמונה מטושטשת" או "לא כל הכיתה בתמונה". כשהיא הופכת לירוקה אל תזוזו, והתמונה תצולם לבד.
5. לא רוצים לחכות? לחצו על **לצלם בכל זאת**.
6. בדקו שרואים את כולם, ולחצו על **רואים את כולם, אפשר לשלוח**.
7. בתוצאה יש נקודה על כל אדם שנספר. בדקו אם יש מישהו בלי נקודה.
8. **ספרו בעצמכם והקלידו את המספר.** ההערכה היא רק עזרה, והספירה שלכם קובעת.

**המצלמה לא נפתחת?** אשרו גישה למצלמה בהגדרות הדפדפן, או בחרו קובץ תמונה בעמוד.

</div>

## The frame

| Frame | When | What the screen says |
|---|---|---|
| Red | The picture is blurred | The picture is blurred. Hold the camera still |
| Red | Somebody is cut at an edge, or too near | Not the whole class is in the picture. Turn slightly left, right, up or down, or step back |
| Red | Too dark, too bright, or no class in the picture | What to do about it |
| Green | Sharp, light enough, steady for about a second, and nobody is cut off | The picture is good. Hold still, taking the photo |

- **Take the photo anyway** is there all the time. The lecturer may know better than the camera.
- Some things cannot be fixed. When somebody stays cut off for 12 seconds, or the room stays dark or too bright for 15 seconds, the frame turns green anyway and the review says what may be wrong.
- **Only a person can say that the whole class is in the picture,** because the camera misses small and distant people. So the review asks before sending.

## Which camera

- **On a phone** the rear camera opens. The lecturer scans a QR code on the computer, and the phone needs no sign-in.
- **On a computer** with more than one camera, such as its own and one on a cable, a list under the picture chooses between them. The browser remembers the choice. With one camera there is no list.
- A camera of a computer is not shown like a mirror, because it should point at the class. So "turn left" is the left of the camera.

## The count

Gemini does not answer with a number. It gives the place of every head, and [count.py](../../backend/classroom/count.py) counts the places. Two marks in the same place are one head. The page draws a dot on every place, so the lecturer sees who was missed.

The picture that is sent is up to 3072 pixels wide, because people in the back rows are small.

## How it is built

```mermaid
flowchart LR
    subgraph Device["On the device"]
        CAM[camera.js: camera, full photo]
        MEA[measure.js: light, sharpness, movement]
        DET[detector.js and its worker: where people are]
        GUI[guide.js: what is wrong, and when the picture is good]
        UI[smartscan.js: window, frame, review, dots]
        CAM --> MEA --> GUI --> UI
        CAM --> DET --> GUI
        CAM -->|one photo| UI
    end
    UI -->|only after Send| CNT[count.py]
    CNT -->|smaller copy, no metadata| G[Gemini]
```

The files are in [frontend/js/smartscan](../../frontend/js/smartscan). The [detector](model.md) guides the framing and never counts. Without it the frame still checks light, sharpness and movement.

## Privacy

**Get permission first.** Check what your institution requires, and tell the class what is photographed, why, and who receives it. A student who does not want to be in the picture must have a real way to stay out of it.

| What | What happens to it |
|---|---|
| Live picture | Stays on the device. No video is recorded or sent |
| The photo before **Send** | Stays in the memory of the page. Closing the window deletes it |
| The photo after **Send** | Our server makes it smaller, removes location and other metadata, and sends it to Gemini. **The app keeps the number and its time, not the photo** |

There is no face recognition. The faces are still in the photo that Google receives.

### What happens at Google

This depends on the Gemini key of the site. We read these pages in December 2026, and they can change:

- **Unpaid key:** Google uses the content to improve its products, and people may read it. **Do not use an unpaid key for a photo of a class.** ([Terms](https://ai.google.dev/gemini-api/terms))
- **Paid key:** Google says that it does not use the content to improve its products. It keeps requests and answers for 55 days to find misuse, and authorized employees can look at them. ([Abuse monitoring](https://ai.google.dev/gemini-api/docs/usage-policies))
- **Logs of the project:** a project with billing can also keep its own logs, by default up to 55 days. For projects created from 26 October 2026 they are on by default. The owner can turn them off in Google AI Studio. ([Logs](https://ai.google.dev/gemini-api/docs/logs-policy))

## Limits

- The detector misses small and distant people, so a green frame does not prove that everybody is in the picture.
- A class that is wider than the picture cannot be counted from one place. Count by hand.
- One photo does not show people who are hidden behind others. Gemini can also miss a person or mark one twice.
- The limits of the guide, such as how steady and how sharp, were chosen on drawn pictures.
- The camera opens only on HTTPS or `localhost`. Otherwise, choose a photo file.
- A phone link works without a sign-in until the attendance is approved or restarted, or the lecture ends. Do not pass it on.

## Turning it off

Set `SMARTSCAN=0` and restart the server. Choosing a photo file and the headcount stay.

## Trying it on your own computer

`manage.py demo` ignores keys, so start the server like this:

```bash
DEMO=1 DEMO_USE_SERVICES=1 GEMINI_API_KEY=<your key> .venv/bin/python -m uvicorn main:app
```

On Windows (PowerShell):

```powershell
$env:DEMO = "1"; $env:DEMO_USE_SERVICES = "1"; $env:GEMINI_API_KEY = "<your key>"
.venv\Scripts\python -m uvicorn main:app
```

Open <http://localhost:8000> and choose **Use this computer's camera**. **Send** really sends the photo to Google.

A phone needs one of these:

- The deployed site, which has HTTPS. This is the simplest.
- An Android phone with USB debugging: `adb reverse tcp:8000 tcp:8000`, and then `http://localhost:8000` on the phone.
- A certificate that the phone trusts: add `--host 0.0.0.0 --ssl-keyfile key.pem --ssl-certfile cert.pem`, and set `PUBLIC_URL` to the `https://` address.

## Demo in 60 seconds

**Prepare** a site with a key, a lecture with check-in closed, and a few people who agreed to be photographed. Allow the camera, and try the demo once on the same phone.

| Seconds | Show | Say |
|---|---|---|
| 0–10 | **Count with a photo**, **Take a photo of the class**, **Start camera** | "One photo, and the camera tells me when it is good" |
| 10–25 | Point so that somebody is cut at the edge, then move fast | "The frame is red, and it says what is wrong" |
| 25–35 | Point at everyone and hold still | "Green. The photo is taken by itself" |
| 35–45 | The review, then **Send** | "Nothing was sent until now" |
| 45–60 | The photo with the dots. Type the headcount | "I see who was counted. My own count decides" |

**If Gemini is slow or there is no network,** type the headcount and go on. **If the camera is blocked,** press **Close** and choose a photo file that you prepared with permission.

## Check on a real phone

The browser tests use Chromium with a drawn classroom, so they cannot check these things. **Nobody has checked them yet.** Write down the phone, the browser and the date.

| Check | Android, Chrome | iPhone, Safari |
|---|---|---|
| The rear camera opens after **Allow**, and the window explains itself after **Block** | ☐ | ☐ |
| The frame turns red for a blurred picture and for somebody who is cut off, and green for a good one | ☐ | ☐ |
| The arrows point to the correct side, in Hebrew and in English | ☐ | ☐ |
| The photo is upright and sharp, also in dim light and with a bright window | ☐ | ☐ |
| The photo is taken without a press, also with an unsteady hand | ☐ | ☐ |
| The dots are on the heads | ☐ | ☐ |
| After a phone call or a locked screen, **Open the camera again** works | ☐ | ☐ |
| On a computer with a camera on a cable: the list shows both cameras, and the choice is remembered | ☐ (computer) | – |
| The camera light turns off in the review and after **Close** | ☐ | ☐ |
| All buttons can be reached, also with large text | ☐ | ☐ |
| TalkBack or VoiceOver reads each instruction once | ☐ | ☐ |
| When Wi-Fi is lost while sending, there is a clear message and the photo stays | ☐ | ☐ |
| In a real class, with permission, one person can get everybody into the picture | ☐ | ☐ |
