# 10-minute demo
How to show SmartClass Live with one lecturer and three students. A [test](../../tests/test_public_instructor.py) checks the main steps on the server. More in the [Testing Strategy](../project/testing-strategy.md).

**Before class:**
- Run `python manage.py demo`, or use the public site, where the example is in Hebrew. The course already has two finished lectures, practice questions and a course page.
- Press **Enter as a lecturer** or **Enter as a student**.
- Phones need the public site, or [your own server on the network](running.md#use-real-phones).
- Give every student another browser or a phone. Private windows of one browser share one account.

| Min | Show | Say | If it fails |
|---|---|---|---|
| 0–2 | Open the course and the finished lecture **Stacks** (מחסנית). It opens on **Not understood** | Which slides were hard, with notes and without names | [Screenshot](../screenshots/unclear.png) |
| 2–4 | **New lecture**, **Choose slides** with [examples/demo.pdf](../../examples/demo.pdf), **Start the lecture** and confirm. Then **Project**. Three students scan the QR | The code changes every 10 seconds | Type the 8 digits under the QR |
| 4–5 | **Close check-in**. Type a number **lower** than the check-ins and **Save headcount**: a warning. Correct it, **✓ Approve**, open **↓ Attendance (Excel)** | The person decides, not the AI | Show the approved numbers on the page |
| 5–6 | Move to slide 3. A student presses **I'm lost** and sends a note | The lecturer sees how many are lost and the note, without a name | A second browser instead of a phone |
| 6–8 | **Polls**, **＋ New poll**, the question below. Tick **Vote, discuss with a classmate, vote again**, choose the correct answer, **Publish poll**, vote, **Discuss and revote**, vote again, **Close voting** | Students see no results until the end | Vote from the second browser |
| 8–9 | **End lecture**. **Not understood** shows the new note. The student opens **Practice** in the course and answers the code question | Each kind of question has its own way to answer | [Screenshot](../screenshots/practice.png) |
| 9–10 | **Course page**, then **עברית** to switch to Hebrew | The page can be made from a syllabus. Limits: the QR is not proof, and the real Gemini was measured only with our own examples | |

**Text for the question:**
```text
A phone misses two updates and reconnects. Which slide should appear?
The slide where it stopped
The first slide it missed
The slide the class is on now
```
The third answer is correct.

**One more minute:** [the guided photo in 60 seconds](../smartscan/how-it-works.md#demo-in-60-seconds), after **Close check-in**.

**Alone:** `python manage.py demo --with-students`, and the [steps in the README](../../README.md#try-it).

**The guided photo, Gemini and Zoom** need keys. Try them before class. They are off in `manage.py demo`, which ignores keys.
