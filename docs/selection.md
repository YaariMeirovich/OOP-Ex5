# How the new features were chosen

Every opinion on this page comes from **AI agents that played a role**. No student, lecturer or grader was asked, and
no number here is an official grade. The scores helped us to compare ideas with each other. They do not prove that an
idea works in a real class.

## The process
1. Eight agents proposed ideas without seeing each other's work: two lecturers, two students, two for original product
   ideas, two designers. They wrote 24 proposals. Equal ones were merged, and two examples of the project owner were
   added, so 21 ideas were scored.
2. Seven other agents scored all 21, each alone: two students, two lecturers, a strict professor, an accessibility
   specialist and a QA engineer. A veto means "unsafe or cannot be tested honestly".
3. The best five were rewritten after the objections. Three fresh agents scored them again.

Points: useful every day 25, new compared with the code we already have 20, effect in a demo 15, ease and accessibility
15, feasible and reliable 15, privacy and academic fit 10.

## Round 1
Students and lecturers are averages of two judges. The average is over all seven.

| # | Idea | Students | Lecturers | Professor | Accessibility | QA | Average | Vetoes | What happened |
|---|---|---|---|---|---|---|---|---|---|
| 2 | Class task with one shared clock | 80 | 87 | 78 | 89 | 86 | **83.9** |  | **Built**, with 20 |
| 1 | Answers still coming (promises) | 81.5 | 82.5 | 81 | 84 | 87 | **82.9** |  | **Built**, with 14 |
| 4 | Two doors (home, late, no phone) | 70 | 74 | 82 | 76 | 75 | **74.4** |  | **Built**, with the "no phone" part of 7 |
| 16 | While you were away | 83 | 72.5 | 68 | 70 | 68 | **73.9** |  | Not built as a replay. Its useful part, where to resume, uses data that exists |
| 13 | Room check | 73 | 74.5 | 67 | 77 | 71 | **72.9** |  | Rejected in round 2 |
| 20 | Run of show (owner's example) | 64 | 83.5 | 64 | 71 | 76 | **72.3** |  | Merged into 2 |
| 10 | Sealed answer | 60.5 | 69 | 62 | 70 | 79 | **67.1** |  | Rejected |
| 14 | Correction notice | 62.5 | 67.5 | 70 | 65 | 67 | **66.0** |  | Merged into 1 |
| 3 | Help round for labs | 58.5 | 70.5 | 59 | 68 | 72 | **65.3** |  | Rejected |
| 8 | Not the only one | 70 | 61 | 57 | 63 | 68 | **64.3** |  | Rejected |
| 18 | Next meeting | 65.5 | 62 | 55 | 65 | 63 | **62.6** |  | Rejected |
| 12 | The other side | 61.5 | 65.5 | 62 | 58 | 63 | **62.4** | 1 | Rejected |
| 15 | Say it in words | 57 | 55 | 51 | 72 | 58 | **57.9** |  | Rejected |
| 9 | Loose ends | 61 | 56.5 | 49 | 58 | 62 | **57.7** |  | Rejected |
| 17 | Hand-over | 60 | 53 | 52 | 53 | 61 | **56.0** |  | Rejected |
| 21 | Personal workspace (owner's example) | 53.5 | 53 | 49 | 56 | 52 | **52.9** |  | Rejected |
| 19 | Paper to wall | 43 | 56 | 44 | 53 | 53 | **49.7** | 4 | Rejected |
| 7 | Counted twice | 45 | 45.5 | 54 | 49 | 60 | **49.1** |  | "No phone" merged into 4, the rest rejected |
| 6 | Second chair (assistant role) | 44.5 | 50.5 | 47 | 50 | 50 | **48.1** |  | Rejected |
| 5 | Voice in the room | 45.5 | 47 | 46 | 49 | 39 | **45.6** | 5 | Rejected |
| 11 | Trade an explanation | 43 | 44 | 36 | 42 | 49 | **43.0** | 1 | Rejected |

Why the vetoed ideas were dropped: a student who must speak aloud for a stranger may stay silent, and nobody would know (5), handwriting on
the wall identifies its writer (19), a list of weak topics is shown to classmates (11), and with three or four voters the
writer of a "nameless" reason can be guessed (12).

## Round 2: the best five, rewritten

| Idea | Student | Lecturer | Strict grader | Decision |
|---|---|---|---|---|
| A. A class plan that runs the lecture (2 + 20) | 82 | 82 | 79 | Built |
| B. Answers still coming (1 + 14) | 82 | 82 | 81 | Built |
| C. Two doors: at home, late, without a phone (4) | 80 | 77 | 74 | Built |
| D. While you were away (16) | 71 | 63 | 64 | Not built as a replay |
| E. Room check (13) | 73 | 67 | 68 | Rejected |

All three judges chose A, B and C. B did not come from the owner's examples. Three of the eight
agents proposed it independently.

### The strongest argument against each winner, and what we changed
- **A** is the largest state machine: next part, open poll, task and leftovers can contradict each other. So one task
  can run at a time, "Next" names the part it expects, and a part that already started or was left out is refused.
- **B** only helps if the lecturer closes the promise. So it returns at "End lecture", on the page of that lecture and first under "Next class". It has no score and no "late" label.
- **C** proves little: a friend can send the word of the call. So it says "declared", never "verified", the lecturer
  decides on every request, and the headcount is compared only with the people in the room.

### A second comparison, by the project owner
The owner ran three simulated panels of their own on another list: a catch-up digest of changes 89, a help queue for
teams 87.7, a prepared lesson runner 82, personal practice across lectures 79.3 and an appeal with evidence 78. The two
lists used different descriptions, so the numbers cannot be compared directly. They agree on the lesson runner. The
digest was their first choice and a replay was our weakest finalist, so we built the part both support: the student
sees where to continue and what was answered or changed, with a link to the question, slide or practice itself.

So four things were built: the three winners, and "Where to continue" from the idea in fourth place.

## Show each one in 90 seconds
Start `python manage.py demo`, with the lecturer in one window and a student in a private window.

**A class plan that runs the lecture.** (1) On the course page show the parts and move one with an arrow. (2) Start a
lecture, open **Project** and press **Start this part**, then **Start the task**. The same clock runs on three screens.
(3) Reload the student's page: the clock continues. (4) Press **Open the question**: the task ends and the vote opens.
(5) End the lecture: the break that was not reached is already in the next plan.

**Answers still coming.** (1) A student asks something. (2) The lecturer presses **Save for follow-up**. (3) At **End
lecture** the dialog says that one question was saved for follow-up. (4) The lecturer writes the answer on the page of the lecture. (5) The
student gets a notification that opens the question itself.

**At home, late or without a phone.** (1) The lecturer opens the card and reads the 4-digit number aloud. (2) The student
presses **I'm not in the room** and types it. (3) The lecturer accepts. (4) Type a headcount without that student: the
numbers still match. (5) The Excel says "Home, declared".

**Where to continue.** (1) A student opens slide 1 of a finished lecture and leaves. (2) The course page says "You opened
1 of 3 slides". (3) **Continue from slide 2** opens slide 2.

## What simulated users said about the finished features
The rounds, the scores and the defects are in the [Testing Strategy](testing-strategy.md#review-by-simulated-users).
