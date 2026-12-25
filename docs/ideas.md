# Ideas

What we added to Ex2, which ideas we considered, and why we rejected some of them.

> **Who gave the opinions?** The designer, lecturer, graders and challengers in this document were AI agents (Claude) that played a role. We did not survey real lecturers or students. The scores are opinions that helped us choose, not research.

## 1. Every addition compared with Ex2

"Test" is a name in the `tests` folder. "Browser" is a test in `tests/browser`.

### Access and safety
| Feature | Ex2 before | Now | Why | Evidence | Limit |
|---|---|---|---|---|---|
| Sign-in code | Shown on screen | Sent by email. Hash only, 5 minutes, 5 tries, one per minute | A code on screen proves nothing | `test_real_mode_emails_the_code_and_marks_the_cookie_secure` | Real email not tried. Demo mode still shows it |
| Identity | Email in the URL | Signed session, checked on every request | One student could act as another | `test_client_cannot_choose_an_identity`, `test_forged_and_expired_tokens` | Whoever controls the mailbox controls the account |
| Roster | Users in the code | CSV import, all or nothing | Real courses need real lists | `test_one_bad_row_cancels_the_whole_import` | Command line only. People who left are switched off through the [membership files](../institution/README.md) |
| Joining | The course code was enough | Request, lecturer approves | IDs can be guessed or forwarded | `test_outsider_who_guessed_the_course_id_gets_nothing` | One more click for the lecturer, unless the roster is imported |
| All routes checked | Tests for selected routes | Automatic check of every route | A forgotten check is the common mistake | `tests/test_permissions.py` | Checks access, not every attack |

### Prepare
| Feature | Ex2 before | Now | Why | Evidence | Limit |
|---|---|---|---|---|---|
| Preparation | Nothing | Goal, link, up to 4 topics, "I need help with this" | Know the needs before class | `test_prep_reaches_students_once_and_only_an_open_one_can_be_answered` | Self-report. Hidden below 3 answers |
| Class plan | Nothing | Parts written before class: talk, task, question, break. One button starts the next, with one clock on all screens | The lecturer teaches and does not search for windows | `tests/test_runner.py` | No automatic timing. A part ends when the lecturer ends it |
| Next steps | Lists of lectures and homework | Short personal list with direct links | Students see what to do now | `test_steps_in_order_with_only_my_own_data` | Own data only. No grade average or progress percentage |

### Attend
| Feature | Ex2 before | Now | Why | Evidence | Limit |
|---|---|---|---|---|---|
| QR code access | Any user could read it from the server | Lecturer only | It allowed check-in from home | `test_student_never_receives_the_code` | A friend can still send a photo within 20 s |
| Ways to scan | In-page camera or typing | Also the phone's camera app and a picture of the QR | The in-page camera needs HTTPS | Browser | Phone and server must be on a reachable network |
| Check-in errors | A line of text | One message and one next step | It is the first thing every student does | Browser, `test_already_checked_in_is_success_even_later` | Good error handling, not an innovation |
| Room count | One photo decided, manual correction | The lecturer's headcount decides | An AI number must not judge students | `test_estimate_does_not_replace_a_headcount` | The lecturer has to count |
| Photo estimate | One photo | 1–3 photos of the same whole room, median and range, never a sum | Another angle may show hidden people | `test_counts_are_never_added_and_never_become_the_headcount` | **A hypothesis.** Accuracy never measured here |
| Photo disagreement | Nothing | "The photos disagree. Count by hand." | Different numbers are a warning | `test_photos_that_disagree` | Photos that agree can all be wrong |
| Attendance without a scan | Absent | From home with a number said in the call, late, or without a phone. The lecturer decides and the report says which | The report should be fair and show how each student was marked | `tests/test_exceptions.py` | The number can be forwarded, so it is not a proof |
| Report | Students who checked in, Excel | All course students, Present / Absent, Excel and CSV | Absent students matter too | `test_report_has_the_whole_roster` | Times follow the clock of the lecturer's computer |

### Follow
| Feature | Ex2 before | Now | Why | Evidence | Limit |
|---|---|---|---|---|---|
| Live updates | Refresh every 5 s | WebSocket with reconnect | Slides and votes must move together | `test_slide_sync_and_reconnect`, `tools/load_test.py` | One worker |
| Slides | Nothing | PDF / PPTX on every phone | Gives questions and notes a place | `test_upload_slides` | One deck per lecture, no animations. PPTX: one real file was converted in a test on Linux |
| Projector | Full-screen QR | Separate window without personal data | Names must not appear on a wall | `test_projector_shows_no_personal_or_forum_content` | The lecturer's own screen must not be mirrored |
| "I'm lost" | Nothing | One button, only a number is shown | Many students will not ask aloud | `test_lost_is_an_anonymous_count` | A feeling, not a measure. See [privacy](srs.md#4-privacy-what-is-kept) |
| Lost slides after class | Nothing | Highest number per slide, from 3 up | A silent hard slide looked fine | `test_lost_peak_is_remembered_for_the_lecturer` | Accidental taps count too |
| Check this slide | Nothing | From 3 lost students: a question, an explanation, a second vote, and a decision | Before, the lecturer saw the number and had no quick next step | `tests/test_slide_check.py` | Takes a few minutes of class. Shows a change after an explanation, not learning |
| Look back | Nothing | Earlier slides, then "Return to live" | One missed slide should not cost the rest | `test_students_cannot_look_ahead_during_the_lecture` | Only slides already shown |
| Private notes | Nothing | Note and bookmark per slide, search, export | Notes stay next to the slide | `test_second_tab_never_overwrites_the_first` | Text only. Stored as plain text in the database |

### Questions, polls and practice
| Feature | Ex2 before | Now | Why | Evidence | Limit |
|---|---|---|---|---|---|
| Questions per slide | One list | Slide number and heatmap after class | Shows where the problem was | `test_heatmap` | Many questions can also mean interest |
| Closing a question | Nothing | "Got it" / "Still unclear" by the asker | An answer is not always understood | `test_only_the_asker_confirms_and_a_new_answer_resets_it` | Silence stays "Not confirmed" |
| Follow-up questions | Nothing | A question the lecturer could not finish stays open until everybody can read the answer | "I will check" is easily forgotten | `tests/test_promises.py` | The app reminds, but does not force an answer |
| "Me too" | Nothing | One tap, number only | Fewer repeated questions, clear priority | `test_me_too_counts_each_student_once`, `test_me_too_never_names_the_supporter` | The database knows who, so it can count once |
| Vote, discuss, vote again | One vote | Two rounds, results hidden until the end | Students explain to each other | `test_concept_results_do_not_leak_through_any_screen` | Shows a change after discussion, not learning. Needs class time |
| Practice | Nothing | Approved questions with explanation and link to the slide | A second chance at home | `test_missed_question_to_its_slide_and_back_until_solved` | Self-study, not a test. The class already saw the answer |

### Improve and plan
| Feature | Ex2 before | Now | Why | Evidence | Limit |
|---|---|---|---|---|---|
| Homework privacy | Text sent as written | Names and emails removed before AI | Less personal data outside | `test_names_and_emails_do_not_reach_gemini_or_classmates` | Not possible inside scanned pages |
| Safe approval | Could approve a changed version | Refused if the version changed | The lecturer must see what is approved | `test_approval_of_something_the_lecturer_did_not_see_is_refused` | |
| Revision | A new submission replaced everything | Checklist up to 5 items, what changed, old and new side by side | Feedback should lead to an action | `test_revision_from_request_to_approval_without_ai` | Text comparison only when both files have text |
| Where to continue | Nothing | The first slide that was not opened, new answers, and practice that is left | A student who missed a part does not search | `tests/test_resume.py` | "Opened" does not mean "read" |
| Worth another look | Nothing | A private list of slides that were not clear, with their question to try again | "I'm lost" disappeared when the slide changed | `tests/test_another_look.py` | "I'm lost" is remembered only on the phone where it was pressed |
| The same question next class | Nothing | A topic brings the question of its slide, and the plan shows last time and now | A single vote does not say if the topic was still clear a week later | `test_the_same_question_comes_back_with_the_topic_and_is_compared` | Voters can be different, and some remember the answer |
| Requests for the next class | Nothing | A student asks to go over a slide. The lecturer sees a number, from 3 up, and marks the topic as covered | The student had no way to say "still not clear" after class | `tests/test_bring_back.py` | In a small class 3 requests may never come together |
| Hard topics | Nothing | Suggestions from the last 5 lectures, with numbers | The signs were in five different places | `test_poll_is_suggested_below_70_percent_from_3_voters` | Numbers can mislead. The lecturer chooses |
| Plan | Nothing | Topics return in the next preparation and lecture | Problems were forgotten after class | `test_plan_item_lifecycle` | Extra work, so it is optional |

### Optional
| Feature | Ex2 before | Now | Why | Evidence | Limit |
|---|---|---|---|---|---|
| Key sentences | Nothing | Copied from each slide, no AI | A free and honest summary | `test_real_pdf_and_failed_upload` | Does not understand charts or scans |
| Zoom | Out of scope | Link, and key sentences from the transcript | Hybrid lectures | `test_webhook_signature_and_replay` | Simulated only |

## 2. The map: from separate tools to one circle
| Step | Ex2 | After rounds 1 and 2 | Round 3 |
|---|---|---|---|
| Course page | Lists of lectures, homework, students | Same, plus approved joining | "Next steps" for students, "Next class" for the lecturer |
| Before class | Nothing | Nothing | Goal, link, topics, who needs help |
| Attendance | QR, one photo decides | Better QR, clear errors, headcount decides | Three guided angles, warning when photos disagree |
| During class | Forum, polls | Slides, live updates, "I'm lost", concept questions, "Me too" | Look back, private notes, topics from the plan |
| After class | Video summary | Heatmap, key sentences, open questions | Notebook, practice |
| Homework | AI review, approval | Same, safer | Revision checklist, old and new version |
| Lecturer's decisions | Grades, attendance | Also the heatmap | Hard topics, plan for the next class |

## 3. Round 1: small improvements to the lecture
A designer (D) and a lecturer (L) proposed five ideas each. Two graders scored educational value, demo reliability and scope from 1 to 5. The brief of Ex2 was the baseline, because this is not an official grading table.

| # | Idea | Grader A | Grader B | Decision |
|---|---|---|---|---|
| L2 | Asker confirms the answer, open questions list | 4 / 5 / 5 = **14** | 4 / 5 / 5 = **14** | **Built** |
| D3 | Check-in errors with one next step | 2 / 5 / 5 = **12** | 2 / 5 / 5 = **12** | **Built** |
| L1 | Vote, discuss, vote again | 5 / 3 / 3 = **11** | 5 / 3 / 3 = **11** | **Built** |
| D4 | Show a question on the board without a name | 3 / 4 / 4 = 11 | 11 | Rejected: somebody must check public text during class |
| L3 | Exit ticket at the end of a lecture | 3 / 4 / 3 = 10 | 10 | Rejected: repeats "I'm lost" and the heatmap |
| L4 | Catch-up page for absent students | 3 / 4 / 3 = 10 | 3 / 3 / 3 = 9 | Rejected: mostly the same content on another page |
| D5 | Dark mode and mixed-direction text | 1 / 4 / 4 = 9 | 9 | Rejected: the board screens are already dark, and wrong text direction is a bug to fix |
| L5 | Request to correct attendance | 1 / 4 / 3 = 8 | 1 / 4 / 4 = 9 | Rejected: a second approval list |
| D2 | Phone as a remote for the lecturer | 2 / 3 / 2 = 7 | 7 | Rejected: a second control screen |
| D1 | Save actions while offline and send later | 2 / 2 / 2 = 6 | 6 | Rejected: old votes could arrive late |

Where only a total is shown, only the total was recorded.

**What the graders disagreed about**
1. *Is D3 worth it?* A wanted it first, because every student meets it first. B said it is error handling that we owe anyway. **Settled:** built first, and described as quality, not as innovation.
2. *Is L1 too risky?* It touches vote rules, live messages and the load test. **Settled:** only with a condition: no result leaks, one vote per round, and the load test passes.
3. *Is D4 a good reserve?* A finally agreed with conditions, B did not. **Settled:** not needed after L1 was accepted.

Both insisted on the words "change after discussion" and never "learning gain".

## 4. Round 2: more ideas from real classroom problems
Two new graders scored value, novelty, low effort, privacy and demo reliability. C looked for classroom value. D wanted less, private and reliable.

| # | Idea | Grader C | Grader D | Decision |
|---|---|---|---|---|
| R1 | "Me too" on a question | 5 / 3 / 4 / 4 / 5 = **21** | 5 / 4 / 4 / 4 / 5 = **22** | **Built** |
| R2 | Remember where the class was lost | 5 / 5 / 4 / 4 / 4 = **22** | 4 / 4 / 3 / 3 / 3 = **17** | **Built**, stricter |
| R5 | Look back without losing the class | 4 / 3 / 3 / 5 / 3 = 18 | 4 / 3 / 3 / 4 / 3 = 17 | Rejected here, built in round 3 |
| R4 | Open questions from last time | 3 / 2 / 4 / 5 / 3 = 17 | 3 / 2 / 4 / 4 / 3 = 16 | Rejected alone, became part of the plan |
| R3 | Ask without showing my name | 4 / 4 / 2 / 2 / 3 = 15 | 4 / 3 / 2 / 2 / 3 = 14 | Rejected: one forgotten place shows the name, and "hidden" is easy to misunderstand |
| R6 | Slide as readable text | 3 / 3 / 2 / 5 / 2 = 15 | 3 / 3 / 2 / 5 / 2 = 15 | Rejected: Hebrew text from a PDF can come out in the wrong order |

**The dispute about R2.** D rejected it: a signal of one moment becomes a record, hiding 1–2 does little when the live number was already seen, and taps can be accidental. C agreed that hiding is not full protection, and offered a notice before tapping, a neutral name, and visibility for the lecturer only. D agreed that without it the heatmap was misleading, because a slide where many were lost and nobody wrote looked fine. **Settled:** built, with the stricter version. Nothing below 3 is stored, and students are told before they press.

## 5. Round 3: from features to a learning loop
Rounds 1 and 2 improved mostly polls and questions. Then the scope was widened to the whole product. We looked for one idea that connects all parts and chose the **topic that the class finds hard**. The parts are preparation, look back, notes, practice, revision, plan, and guided photos.

This time two challengers attacked the plan before the code was written.

**Challenger 1: is it useful in a classroom?**
| Attack | What changed |
|---|---|
| No link between a topic and a later result, so the circle is not closed | A concept question can be linked to a topic, and its result appears next to it |
| Too many small jobs for the lecturer | The app suggests, shows 3 suggestions first, and every step can be skipped |
| The student home page is too big | 3 steps, then "Show all". No extra table |
| Eight checklist items are too many | 5 at most, and at most 3 filled in from the AI review |
| "Front, left, right" sounds like three parts to add | "Each photo must show the whole room" |
| "Use median" invites the lecturer to skip counting | The button was removed. The lecturer types the number |

**Challenger 2: is it correct and private?**
| Attack | What changed |
|---|---|
| Students could open slides that were not shown yet | The server refuses them during the lecture |
| Answers point to a topic by its position, so editing topics changes their meaning | Topics are locked after the first answer |
| Totals of a small group can point to a person | Totals only from 3 students. We say "names are not shown", not "anonymous" |
| Practice cannot be called secret, because the class saw the answer | Described as self-study. The answer is held back only so that trying again has a meaning |
| Two versions of homework can cross each other | Grading needs the version that was opened. The old version is saved together with the new one |

**Rejected from the challenges**
- *Database migration.* At that time no version was online, so a new database was enough. [Running it](running.md#updating-an-older-copy) says how.
- *A limit higher than 3.* 5 protects better, but a small class would never see totals. We chose 3 and documented the cost.

**What round 3 changed in earlier decisions**
- *Look back (R5)* was rejected because a second slide position could confuse sync and "I'm lost". It was accepted with rules: only slides already shown, a clear "Return to live", "I'm lost" hidden while looking back, and a question belongs to the slide on the screen.
- *Open questions from last time (R4)* repeated existing data. Inside the plan it leads to a decision.

**Status and evidence:** all parts of the loop are built. The whole path is clicked through in `test_topic_from_plan_to_practice`, and the parts are tested in `test_planning.py`, `test_study.py` and `test_assignments.py`. Not built: the "Use median" button and a separate catch-up page.

## 6. Round 4: a new look and an outside review

The light look changed several times. Section 9 describes the current one.
**Look.** The classic Ex2 style is kept, with the new features in it, and stays one command away. The new one of that round, now called `future`, is a separate stylesheet on top of it, so a design change cannot break a feature. We studied four example sites at [claudecms.com/examples](https://claudecms.com/examples/) and took principles, not designs:

| Example | Principle we used |
|---|---|
| Pulseboard | Deep dark background, data that is easy to compare |
| SIGNAL | Confident headings and small technical status labels |
| Grain City | Restraint: thin lines, little decoration |
| Tarn Fusion | One bright colour, only for what matters |

In round 1 we rejected a dark mode (D5) as a personal switch for each user. This was a different decision: one look for the whole site, chosen by its owner with one command.

**Later: a light default.** In a bright classroom and on a projector dark ink on white is easier to read, and the reviewers found too many equal buttons on the dark pages. So the default is now `light`: white pages with dark ink, and one strong colour only for what is live now (section 7 tells how it became calmer). `future` and `classic` are still one command away. We have not measured which look students read faster.

**Review.** Independent agents checked security, correctness and usability without seeing each other's results. The defects and their tests are in the [Testing Strategy](testing-strategy.md#bugs-we-found-and-fixed-with-a-test). Two findings changed the product:

| Finding | What changed |
|---|---|
| The lecturer's own page became the projector, so one click could show names to the class | The projector is always a separate window, and names are hidden until "Show names" |
| Practice told a student what was missed, but not what to do next | A private next step opens the slide, returns to the question, and disappears once solved |

## 7. Round 5: is it enough for a final project?
A professor, a lecturer and a student (played by an AI reviewer) judged the finished product. They agreed that the ideas are enough and that a new area would only blur them. The weak point was that a visitor could not **see** the main idea. So this round added no new area:

| Problem | What changed |
|---|---|
| A visitor met an empty course | The test course opens with two finished lectures and one topic from start to end |
| A student said "I need help" and never saw what happened | The course page shows the topics that the class came back to |
| The sign-in page described attendance, polls and summaries | It opens with the topic that comes back, drawn with the same rows as the real Next class card. Below it: the six stages, what changed since Ex2, and the known limits |

**Design.** For the light look we studied light examples from the same site. Again we took principles:

| Example | Principle | Where we used it |
|---|---|---|
| Meadow Health | The action stands beside the thing it is about, and choices are large | "I'm lost" beside the slide, the two sign-in buttons |
| Vantage Sails | Facts beside the work | The homework brief stays next to the submissions |
| Wonder Lab | The subject's name is the largest thing on its card | Course cards |
| Ashcombe Vale | Remove what does not help | One short line instead of a card for a closed check-in |

**Then calmer.** Blue for actions and yellow for live things still competed, and every card had a shadow. The light look then followed four rules (round 7 replaced them):

- One accent, a steel blue (`#1f5280`). It means live, checked in or covered. The next step is a black button. (An earlier version used green.)
- Lines of 1px instead of shadows. Only menus and dialogs float.
- Inter for English, Heebo for Hebrew, and JetBrains Mono for codes, slide numbers and counts, so a number never looks like a sentence.
- No illustration where a piece of the product can explain itself.

Attendance and homework are useful parts of the course, but they do not feed the plan. QR attendance, polls, questions with votes and slides on phones exist in other tools too. What we built is the way they lead to one topic and back.

## 8. Round 6: a new design and four connected features
The light look was designed again as a quiet working tool: neutral greys, lines of 1px, one steel blue, and one clear next step on every page. No feature was removed.

Then eight agents looked for problems and proposed 24 ideas, and ten other agents scored them. The full table, with the rejected ideas and the strongest argument against each winner, is in [How the features were chosen](selection.md).

| Built | Why it connects to the rest | Limit |
|---|---|---|
| **A class plan that runs the lecture** | The topics that come back get a place and a time. A question of the plan becomes a vote, and what was not reached opens the next plan | The lecturer has to write it. A lecture without a plan works as before |
| **Answers still coming** | A question that nobody could answer in class does not disappear | It helps only if the lecturer writes the answer |
| **Attendance at home, late or without a phone** | The report was wrong for people who could not scan | "Home" is what the student says. The number can be forwarded |
| **Where to continue** | It joins slides, answers and practice for a student who stopped, lost the connection or was absent | It knows which slides were opened, not what was understood |

**What this changed in earlier decisions**
- *Request to correct attendance (L5)* was rejected as a second approval list. Now the lecturer had no way to correct one student except to delete all check-ins, so a short list was added, inside the attendance card.
- *Catch-up page (L4)* was rejected as the same content on another page. "Where to continue" is not a page. It is one line with a link to the exact slide, question or practice.

**Test by simulated users.** Six new agents used the finished pages as two students, two lecturers, a QA engineer and a strict grader. Four others repeated it after the fixes. They found real defects, for example a break that never reached the projector after a vote, and an old headcount that still approved later check-ins. The defects and their tests are in the [Testing Strategy](testing-strategy.md#review-by-simulated-users).

## 9. Round 7: a new identity
The calm grey look was correct but had no face, so the light look was drawn again from an empty page. Features, data and server stayed the same.

Three separate directions were drawn, and a simulated student and a simulated lecturer chose between them. "The Lit Room" won: the product is one lecture hall, from the sign-in page to the projector.

| Rule | Where it shows |
|---|---|
| Colour is a surface, not a line | The slide hangs on an ultramarine wall. What happens now is seafoam. What needs an answer is apricot |
| One main action in every state | "Next" under the slide, "Start this part" beside it, "I'm lost" on the phone |
| A course is a book | Every course code has one of six covers. The course page has places: overview, timeline, lectures, work, students |
| Drawings are ours | The symbol (an open book that broadcasts), the hall, the icons. No image or font comes from another site |

Two new critics then compared the running screens with the old ones. Their main findings were fixed: the lit tab did not match the part in view, the QR code was below the first screen, the page after class was a narrow column, and a small screen repeated its headings.

## 10. Round 8: from a confusing slide to the next class
The main idea had two gaps. The lecturer saw how many students were lost but could do nothing about it in one step, and a student had no place with "what I did not understand". Two teams of simulated users walked through the whole app and brought ten ideas. A strict simulated grader and a design reviewer scored them, each alone.

| Idea | Value | Demo | New | Small | Safe | Decision |
|---|---:|---:|---:|---:|---:|---|
| Slide check: question, explanation, second vote | 9 | 10 | 7 | 6 | 6 | **Built** |
| A private list of slides that were not clear | 9 | 8 | 7 | 5 | 6 | **Built** ("Worth another look") |
| "Still not clear" reaches the next class | 6 | 6 | 6 | 7 | 6 | **Built** after the list, because it closes the circle |
| One explanation and one question added after class | 7 | 6 | 6 | 4 | 5 | Not built: votes on understanding belong to a live lecture |
| Open the class with last week's question | 7 | 6 | 2 | 8 | 8 | Exists: a question can be asked from a topic of the plan |
| Ten minutes before the exam | 6 | 5 | 3 | 7 | 8 | Not built: a filter over the practice questions |
| The lecture without a connection | 6 | 5 | 9 | 2 | 2 | Not built: old pages and private data would stay on phones |
| Homework mistakes feed the plan | 5 | 4 | 7 | 6 | 6 | Not built |
| Questions attached to slides before class | 5 | 4 | 4 | 4 | 5 | Not built: slides are uploaded when the lecture starts |

Later test users then used the result and brought three more ideas. All are small and use only what was there:
- **"Was this topic covered?"** When a part of the class ends and it was made from a topic, the lecturer answers with one press. Before, a topic that was taught still waited for the next class unless the lecturer found its checkbox.
- **"Is it clear now?"** When the class went back to a slide from the student's list, the student answers "Yes, it is clear" or "Not yet", and "Not yet" offers to ask again. This closes the circle for the student too.
- **"Ask the same question again."** A hard slide returns to the next class together with its question. One press asks it again, and the plan shows last time beside now. The lecturer does not type it twice, and two classes can be compared. Students may remember the answer, so the lecturer can change the question before it opens, and then nothing is compared.

**Rules that shaped them**
- "I'm lost" stays anonymous. The mark that a student sees later is kept only on that phone, and nothing the student does with it is sent.
- A request is a separate press. The lecturer sees a number from 3 students up, never a name or a reason.
- "First 1 of 3, now 3 of 3" compares the same students in two votes. It is not called learning.
- The app never writes a question or marks an answer as correct.

The scores are simulated. Fresh testers then tried to break each feature, and what they found is in the [Testing Strategy](testing-strategy.md).

## 11. What we do not claim
- No proof that students learn more. "Before" and "after" are answers, sometimes to different questions and from different students.
- No accuracy for Gemini. It was not measured in this project.
- No proof that three photos are better than one. `tools/evaluate_counts.py` can compare them on real paired counts later.
- No proof of presence. The QR limits sharing to about 20 seconds, and the lecturer's count is the check.

## 12. Possible future work
| Idea | What must be solved first |
|---|---|
| Try it with a real class and ask students and lecturers | Permission, real accounts, HTTPS |
| Measure photo counts with one and three angles | Consent, manual counts, enough different rooms |
| Question on the board (D4) | A quick and safe way to check the text |
| Ask without a name (R3) | One place in the code that decides about names |
| Slide as text (R6) | Correct reading order in Hebrew |
| Phone remote (D2), offline actions (D1) | Clear rules for two controls and for late votes |
| Several workers | A shared message service instead of memory |
