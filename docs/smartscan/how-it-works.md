# SmartScan

**[למדריך הקצר בעברית](#מדריך-קצר)**

SmartScan is a guided camera for the optional photo estimate. The lecturer points the phone and follows one short instruction at a time, and the photos are taken by themselves. **There is no shutter button.** Then the lecturer looks at the photos and presses **Send** once. **The lecturer's own headcount decides.**

**We do not know if SmartScan counts better.** It helps to avoid a dark, blurred or cut photo, and [this is how to measure it](evaluation.md). It was not tried on a real phone or in a real class.

<div dir="rtl">

## מדריך קצר

1. לחצו על **סגירת הרישום**, פתחו את **ספירה מצילום** ולחצו על **סריקה חכמה**. במחשב אפשר לבחור **צילום בטלפון** ולסרוק את הקוד בטלפון.
2. ודאו מראש שיש לכם אישור מהמוסד. ספרו לכיתה שמצלמים, למה, ושהתמונות נשלחות ל-Google.
3. עמדו באמצע, במקום שרואים ממנו את **כל** הכיתה. לחצו על **פתיחת המצלמה** ואשרו לדפדפן להשתמש בה.
4. פעלו לפי ההנחיה שעל המסך. אין כפתור צילום: כשהמסגרת ירוקה אל תזוזו, והתמונה תצולם לבד.
5. אחרי התמונה מהאמצע זוזו צעד אחד שמאלה, ואחר כך שני צעדים ימינה. בסוף מצלמים מקרוב את השורות האחרונות.
6. תמונה אחת מספיקה. אפשר ללחוץ על **דילוג על השלב הזה** בכל שלב אחרי הראשון.
7. בדקו שרואים את כולם בתמונה הראשונה, ולחצו על **רואים את כולם, אפשר לשלוח**.
8. **ספרו בעצמכם והקלידו את המספר.** ההערכה היא רק עזרה, והספירה שלכם קובעת.

**המצלמה לא נפתחת?** אשרו גישה למצלמה בהגדרות הדפדפן, או בחרו קובצי תמונה בעמוד.

</div>

## The counting rule

- **The first photo, from the middle, is the base of the count.** The other photos only help Gemini to see people who are hidden or too small in it.
- **There is one number for all the photos. Numbers are never added.** Gemini also says how many people are in the first photo. If the two numbers are far apart, the server refuses the answer.
- **Only a person can say that the whole class is in the picture.** So the review asks "Is everyone in the first photo?" before sending.

## The four stops

| Stop | What the lecturer does | When the photo is taken |
|---|---|---|
| Middle | Stands where everyone can be seen | Nobody is cut at an edge, and the picture is steady, sharp and light enough for about a second |
| Left | One step to the left, and points at the whole class | The same, and the phone really moved to the left |
| Right | Two steps to the right, and points at the whole class | The same, on the other side |
| Back rows | Points at the last rows. The camera moves closer by itself, or the screen asks to walk closer | Steady and sharp |

One photo is enough. Every stop after the first can be skipped, and it is skipped by itself after 20 seconds.

At the first stop, when somebody stays cut at an edge for 12 seconds, or the room stays dark or too bright for 15 seconds, the scan takes the photo anyway and the review says what may be wrong. While the picture moves or is blurred, the scan waits and says what to do. **Count by hand** is there all the time.

## From the button to the number

1. The lecturer presses **Close check-in**, opens **Count with a photo** and presses **Smart scan**. On a computer, **Use my phone** shows a QR code for the phone, which needs no sign-in.
2. The lecturer presses **Start camera** and allows the camera. The scan goes through the four stops.
3. The camera turns off and the review opens. The lecturer can remove a photo, except the first, or press **Scan again**.
4. The lecturer presses **Everyone is in the first photo. Send**. This confirms that the class was told about the photos and agreed. It also closes check-in, if it is still open.
5. The estimate appears, and the lecturer types the headcount.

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

The files are in [frontend/js/smartscan](../../frontend/js/smartscan). The [detector](model.md) guides the framing and never counts. Without it the scan still works, with less guidance.

The photos use the route of the ordinary photos, `POST /api/sessions/{id}/photos`. One extra field, `views`, says what each photo shows.

## Privacy

**Get permission first.** Check what your institution requires, and tell the class what is photographed, why, and who receives it. A student who does not want to be in the picture must have a real way to stay out of it.

| What | What happens to it |
|---|---|
| Live picture | Stays on the device. No video is recorded or sent |
| Photos before **Send** | Stay in the memory of the page. Closing the scan deletes them |
| Photos after **Send** | Our server makes them smaller, removes location and other metadata, and sends them to Gemini. **The app keeps the number and its time, not the photos** |

There is no face recognition. The faces are still in the photos that Google receives.

### What happens at Google

This depends on the Gemini key of the site. We read these pages in December 2026, and they can change:

- **Unpaid key:** Google uses the content to improve its products, and people may read it. **Do not use an unpaid key for photos of a class.** ([Terms](https://ai.google.dev/gemini-api/terms))
- **Paid key:** Google says that it does not use the content to improve its products. It keeps requests and answers for 55 days to find misuse, and authorized employees can look at them. ([Abuse monitoring](https://ai.google.dev/gemini-api/docs/usage-policies))
- **Logs of the project:** a project with billing can also keep its own logs, by default up to 55 days. For projects created from 26 October 2026 they are on by default. The owner can turn them off in Google AI Studio. ([Logs](https://ai.google.dev/gemini-api/docs/logs-policy))

## Limits

- The detector misses small and distant people, so the scan cannot know that everybody is in the picture.
- A class that is wider than the picture cannot be counted from one place. Count by hand.
- People can stay hidden from all the places, and Gemini can miss a person or count one twice.
- Every photo is made smaller, up to 1600 pixels, so people far away get even smaller.
- The limits of the guide, such as how steady and how sharp, were chosen on drawn pictures.
- The camera opens only on HTTPS or `localhost`. Otherwise, choose photo files.
- A phone link works without a sign-in until the attendance is approved or restarted, or the lecture ends. Do not pass it on.

## Turning it off

Set `SMARTSCAN=0` and restart the server. The ordinary photo steps and the headcount stay.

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

Open <http://localhost:8000> and choose **Use this computer's camera**. **Send** really sends the photos to Google.

A phone needs one of these:

- The deployed site, which has HTTPS. This is the simplest.
- An Android phone with USB debugging: `adb reverse tcp:8000 tcp:8000`, and then `http://localhost:8000` on the phone.
- A certificate that the phone trusts: add `--host 0.0.0.0 --ssl-keyfile key.pem --ssl-certfile cert.pem`, and set `PUBLIC_URL` to the `https://` address.

## Demo in 60 seconds

**Prepare** a site with a key, a lecture with check-in closed, and a few people who agreed to be photographed. Allow the camera, and try the demo once on the same phone.

| Seconds | Show | Say |
|---|---|---|
| 0–10 | **Count with a photo**, **Smart scan**, **Start camera** | "I only point the phone. There is no button for a photo" |
| 10–20 | Point so that somebody is cut at the edge, then at everyone | "It says where to turn. When the frame is green, it takes the photo" |
| 20–40 | One step left, two steps right, then the back rows | "The map shows what it already has. Now the camera moves closer by itself" |
| 40–50 | The review, then **Send** | "Nothing was sent until now" |
| 50–60 | The estimate, or the waiting screen. Type the headcount | "One number from all the photos, and nothing is added. My own count decides" |

**If Gemini is slow or there is no network,** type the headcount and go on. **If the camera is blocked,** press **Close** and choose a photo file that you prepared with permission.

## Check on a real phone

The browser tests use Chromium with a drawn classroom, so they cannot check these things. **Nobody has checked them yet.** Write down the phone, the browser and the date.

| Check | Android, Chrome | iPhone, Safari |
|---|---|---|
| The rear camera opens after **Allow**, and the scan explains itself after **Block** | ☐ | ☐ |
| The arrows point to the correct side, in Hebrew and in English | ☐ | ☐ |
| The photos are upright and sharp, also in dim light and with a bright window | ☐ | ☐ |
| The camera moves closer, or the screen asks to walk closer | ☐ | ☐ |
| Every photo is taken without a press, also with an unsteady hand | ☐ | ☐ |
| A real step to the side is accepted, and turning in place is not | ☐ | ☐ |
| The phone stays fast and cool after three scans | ☐ | ☐ |
| After a phone call or a locked screen, **Continue scanning** works and the photos are still there | ☐ | ☐ |
| The camera light turns off in the review and after **Close** | ☐ | ☐ |
| All buttons can be reached, also with large text | ☐ | ☐ |
| TalkBack or VoiceOver reads each instruction once | ☐ | ☐ |
| When Wi-Fi is lost while sending, there is a clear message and the photos stay | ☐ | ☐ |
| In a real class, with permission, one person can get everybody into the picture | ☐ | ☐ |
