# Testing Strategy

## How we test
| Level | What | How |
|---|---|---|
| Unit | Small logic: QR codes, cross-check, key sentences, safe file names, Gemini retries | `pytest` |
| API | Every feature with a real temporary database: permissions, errors, parallel requests, saved data | `pytest` + FastAPI `TestClient` |
| Permissions | All routes of the app, found automatically | `tests/test_permissions.py` |
| Live | WebSocket: who may connect, what each screen receives, reconnect, slow phones | `tests/test_live.py`, `tests/test_hub.py` |
| Browser | The real page in Chromium: English, Hebrew, desktop, phone size, QR read from the screen | `tests/browser` (Playwright, zxing-cpp) |
| Load | 100 students in one lecture over real HTTP and WebSocket | `tools/load_test.py` |
| Manual | Real phones, projector and the demo script | Checklist below |

Tests use a temporary data folder. A blocked network makes a test fail if it tries to call Gemini or Zoom, and email is replaced by a simulated server. **A green test of email, Gemini or Zoom therefore says that our side works, not that the real service was tried.** One PPTX test uses the real LibreOffice. It is skipped on a computer without it. The browser tests run three times, once in each look (`TEST_THEME=light`, `future` or `classic`).

```bash
pytest -q --ignore=tests/browser
pytest -q tests/browser
python manage.py load-test
```

## Tests per area
| Area | What we check | File |
|---|---|---|
| Sign-in, roster | Code once, 5 minutes, 5 tries, parallel tries, same answer for unknown emails, forged cookies, CSV errors | [test_auth.py](../tests/test_auth.py) |
| Courses, joining | Request, approve, decline, remove, notifications | [test_courses.py](../tests/test_courses.py) |
| Permissions | Every private route as signed-out, as an outsider with a pending request, and as a lecturer of another course | [test_permissions.py](../tests/test_permissions.py) |
| Attendance | QR time, duplicates, late scan, headcount, mismatch, restart, Excel and CSV | [test_attendance.py](../tests/test_attendance.py) |
| Photos | Never added together, consent, metadata removed, phone link, bad AI answers | [test_count.py](../tests/test_count.py) |
| Count comparison tool | One photo against the median of three | [test_evaluate_counts.py](../tests/test_evaluate_counts.py) |
| Live lecture | Slides, reconnect, projector privacy, "I'm lost" | [test_live.py](../tests/test_live.py) |
| Live engine | Many changes at once, frozen phone, failed read | [test_hub.py](../tests/test_hub.py) |
| Questions, polls | Slide of a question, "Got it", "Me too", heatmap, two rounds, hidden results | [test_discussion.py](../tests/test_discussion.py) |
| Check this slide | From 3 lost students to a decision, one vote at a time, and what students and the projector receive | [test_slide_check.py](../tests/test_slide_check.py), [browser](../tests/browser/test_slide_check.py) |
| Slides, Zoom | Real PDF, bad files, signature, repeated event. A real PPTX when LibreOffice is installed | [test_media.py](../tests/test_media.py), [test_pptx_real.py](../tests/test_pptx_real.py) |
| Summaries | Job stages, limits, the lecturer's text is not overwritten | [test_summaries.py](../tests/test_summaries.py) |
| Homework | Nothing visible before approval, revision, versions, limits, names removed, comparison | [test_assignments.py](../tests/test_assignments.py) |
| Gemini client | Retries, backup model, clear errors | [test_ai.py](../tests/test_ai.py) |
| Start of the app | Health page without secrets, requests from other sites | [test_smoke.py](../tests/test_smoke.py) |
| Preparation, plan | Totals from 3 students, no names, one open preparation, sources of the same course | [test_planning.py](../tests/test_planning.py) |
| Notes, practice | Only the writer, two tabs, search, no answer before it is solved | [test_study.py](../tests/test_study.py), [browser](../tests/browser/test_study.py) |
| Class plan | Order, one clock, totals from 3 students, two windows, what was not reached | [test_runner.py](../tests/test_runner.py), [browser](../tests/browser/test_class_run.py) |
| Promised answers | Who waits, no names, answered, taken back, back again when still unclear | [test_promises.py](../tests/test_promises.py), [browser](../tests/browser/test_connected.py) |
| Home, late, no phone | Wrong numbers, decisions, comparison with the headcount, corrections after the approval, both Excel files | [test_exceptions.py](../tests/test_exceptions.py), [browser](../tests/browser/test_connected.py) |
| Where to continue | Lost connection, missed lecture, new answers, nobody else sees it | [test_resume.py](../tests/test_resume.py), [browser](../tests/browser/test_resume.py) |
| Worth another look | Which slides are listed, privacy, two tabs, Undo, what never leaves the phone | [test_another_look.py](../tests/test_another_look.py), [browser](../tests/browser/test_another_look.py) |
| Ask to go over it in class | The number from 3 up, taking it back, one row for each slide, what the student learns about the plan | [test_bring_back.py](../tests/test_bring_back.py), [browser](../tests/browser/test_bring_back.py) |
| Look | Switch between the three looks while the server runs, data stays | [test_theme.py](../tests/test_theme.py), `test_look_switches_while_the_lecture_runs` |
| Public site | Start on Railway, email services, daily limits, invite codes, sign-up | [test_hosting.py](../tests/test_hosting.py) |
| Test accounts | What a visitor can and cannot do, and that no way leads to real data | [test_public_instructor.py](../tests/test_public_instructor.py), [browser](../tests/browser/test_invite.py) |
| Membership files | Preview, apply, switching off and on, sync over HTTPS | [test_members.py](../tests/test_members.py) |
| Demo and its example | A ready course in a temporary folder. The example is added once, and the lecturer's own changes stay | [test_demo.py](../tests/test_demo.py), [test_example.py](../tests/test_example.py) |
| Problems found in reviews | One test for each problem that was proved | [test_regressions.py](../tests/test_regressions.py) |
| Limits, demo safety | Large bodies, private words in the log, keys of the computer ignored | [test_limits.py](../tests/test_limits.py), [test_security.py](../tests/test_security.py) |

## Bugs we found and fixed (with a test)
| Bug | Where | Test |
|---|---|---|
| Any student could read the current QR code from the server and check in from home | Ex2 | `test_student_never_receives_the_code` |
| The server trusted the email in the URL, so one student could act as another | Ex2 | `test_client_cannot_choose_an_identity` |
| Knowing or guessing a course code was enough to enter a course | Ex2 and our prototype | `test_outsider_who_guessed_the_course_id_gets_nothing` |
| The one-minute limit answered differently for registered emails and revealed who is registered | This project | `test_unregistered_email_gets_the_same_answers` |
| One frozen phone delayed updates for the class | This project | `test_slow_phone_does_not_delay_the_class` |
| After a failed database read, screens stayed old until the next change | This project | `test_failed_snapshot_is_retried` |
| Counting online students could crash while somebody joined | This project | `test_online_is_safe_while_students_join_and_leave` |
| Starting a lecture filled the lecturer's screen with the QR, and leaving that view showed names on the wall | Review | `test_lecturer_page_hides_names_and_ends_once` |
| After deleting a lecture, a topic in the plan could show the numbers of another question | Review | `test_plan_topic_never_shows_another_questions_numbers` |
| Comments gave the answer away while a concept vote was open | Review | `test_comments_wait_until_a_concept_vote_closes` |
| "Vote now" on a phone scrolled the question behind "Return to live" | Simulated class | `test_vote_now_shows_the_question_below_return_to_live` |
| Late homework was accepted but not marked late, and an open page kept the old instructions | Simulated class | `test_late_work_and_changed_homework_are_shown` |
| An unsaved summary was lost, and the next lecturer on the same computer saw a half-written assignment | Simulated class | `test_typed_text_waits_for_its_owner_only` |
| Two tabs could overwrite each other's summary, and words typed while saving were lost | Review | `test_a_second_tab_never_overwrites_an_unseen_summary`, `test_summary_is_saved_without_losing_words` |
| A reload during a lecture opened the course list | Simulated class | `test_reload_returns_to_the_lecture` |
| A tick in a revision could land on another item after the lecturer changed the list | Review | `test_changed_or_withdrawn_request_keeps_what_the_student_prepared` |
| A tiny Word file could keep the processor busy, and files were read before checking who sends them | Security review | `test_docx_text_and_a_tiny_bomb`, `test_large_body_is_refused_before_sign_in` |
| AI reviews interrupted by a restart waited forever | Review | `test_interrupted_reviews_start_again` |
| After an assignment was deleted, an open page could send the work to the next one | Review | `test_numbers_of_deleted_work_are_not_reused` |
| A second lecturer tab replaced an approved grade without a warning | Review | `test_second_tab_cannot_replace_an_approved_grade` |
| An old "restart attendance" question deleted the new round | Review | `test_old_restart_question_keeps_the_new_round` |
| A slow vote of the first round counted in the second | Review | `test_late_first_vote_is_not_a_second_vote` |
| A covered topic came back as a new suggestion, so the circle never closed | Demo review | `test_topic_from_plan_to_practice` |
| Poll results on the projector were too small for the back row | Design review | `test_results_can_be_read_from_the_back_row` |
| Home did not show that a lecture is live, so a reload in class was confusing | Final review | `test_home_shows_the_live_lecture_until_it_ends` |
| "Discuss and revote" worked with 0 votes and ended the first round | Final review | `test_concept_poll_hides_results_until_closed` |
| On a wrong headcount the brightest button was "Approve anyway" | Final review | `test_more_check_ins_than_people_suggests_another_count` |
| A database of an older version started, and then some pages failed | Installation review | `test_older_database_is_refused_and_not_changed` |
| After an update a browser could run old scripts with the new page | Last review | `test_the_browser_never_mixes_two_versions` |
| One mailbox with many addresses could use up all sign-in emails of a day | Last review | `test_self_made_accounts_do_not_use_up_the_mail_of_the_institution` |
| A stranger could use up the codes of somebody else for a day | Last review | `test_a_stranger_does_not_use_up_the_codes_of_somebody` |
| The photo link of a lecturer who was switched off still worked | Last review | `test_photo_link_ends_when_the_lecturer_is_switched_off` |
| A second tab with another account wrote in the wrong name | Last review | `test_another_account_in_a_second_tab_stops_the_first` |
| A student who opened new homework saw the upload window before the instructions | Usability review | `test_homework_opens_at_its_top` |
| "Refresh" reported success without a connection | Design review | `test_refresh_tells_the_truth` |
| A break after a vote never reached the projector | Simulated users | `test_a_break_after_a_vote_reaches_the_projector` |
| An old headcount still approved check-ins that came after "Reopen" | Simulated users | `test_opening_check_in_again_needs_a_new_count` |
| A student who asked from home and then used a forwarded code looked like everybody else | Simulated users | `test_the_report_says_that_a_student_asked_from_home_and_then_scanned` |
| The Back button left the app, a reload lost the page, and Back changed the page behind an open window | Simulated users | `test_back_and_reload_stay_inside_the_app`, `test_back_closes_an_open_window_and_a_newer_page_wins` |
| A double click on "Start" ended the part that had just started | Simulated users | `test_a_double_click_on_start_does_not_end_the_part` |
| A mistake in the attendance could not be corrected after the lecture | Simulated users | `test_a_mistake_is_corrected_after_the_approval_and_the_approved_numbers_stay` |
| A student who had scrolled down did not see a new task, and a screen reader heard "one minute left" at 6 seconds | Simulated users | `test_a_task_is_seen_and_said_correctly_further_down_the_page` |
| When a student joined the attendance list, the attendance card took the keyboard from a lecturer who was typing elsewhere | Repeated browser tests on a busy computer | `test_the_attendance_card_never_takes_the_keyboard` |
| Results of a vote hid a running task on the projector | Simulated users | `test_a_vote_during_a_task_gives_the_projector_back` |
| After "Bring back next class" and then "Clear now" the topic stayed in the plan | Simulated users | `test_slide_check.py` |
| The projector cut off the fourth answer of a long question while the QR was shown | Simulated users | browser: `test_slide_check.py` |
| A task could start during a slide check and end it without a word | Simulated users | `test_slide_check.py` |
| Trying a question again could tell the server who had pressed "I'm lost" | Simulated users | `test_a_question_that_only_the_phone_lists_is_checked_on_the_phone` |
| After a session ended by itself, the next student on the same page could see the private list of the last one | Code review | `test_the_list_of_one_student_is_never_shown_to_the_next_one` |
| Requests about a lecture disappeared after five newer lectures | Simulated users, code review | `test_a_request_about_an_old_lecture_or_one_without_slides_is_suggested` |
| On the public site one visitor could block the check-in of the next one | Simulated users | `test_wrong_codes_of_one_visitor_do_not_lock_the_next_one_out` |
| With two open tabs, a second press on the same answer removed the vote while the first tab still showed it | Simulated users | `test_a_press_on_an_old_screen_never_undoes_a_vote`, `test_two_tabs_of_one_student_show_the_same_marks` |
| When the lecture ended, the page moved away from a question that a student was typing | Simulated users | `test_a_question_that_is_being_written_survives_the_end_of_the_lecture` |
| After class students could read the question that was planned for the next class | Simulated users | `test_what_was_not_reached_moves_or_is_dropped` |
| A topic could be marked as covered only while the lecture was open, although the last part often ends with it | Code review | `test_the_last_topic_can_be_covered_after_the_lecture_ended` |
| A vote from another phone was missing on a phone that had lost the connection | Code review | `test_a_vote_from_another_phone_is_shown_after_the_connection_returns` |
| "Is it clear now?" was asked again after every reload, although the student had answered "Not yet" | Code review | `test_after_the_class_went_back_to_it_the_student_says_if_it_is_clear` |
| "Start" soon after "+2 minutes" was taken for a double click and did nothing | A browser test that failed once, then code review | `test_a_quick_start_after_another_button_counts` |
| A vote that arrived while the space bar was down made the press on "Start" disappear | Code review | `test_a_vote_that_arrives_during_a_press_of_the_space_bar_does_not_lose_it` |
| A Hebrew question that started with code was laid out from the left, also on the projector | Simulated users | `test_a_hebrew_question_that_starts_with_code_is_read_from_the_right` |
| While a course was renamed, its old name stayed beside the field | Simulated users | `test_a_course_is_renamed_in_place` |
| Excel, CSV and the notes file were in English for a Hebrew page | Simulated users | `test_hebrew_files_have_no_english_words_of_ours`, `test_the_notebook_file_in_hebrew` |
| Past lectures had no date, and the question before deleting one did not say its name | Simulated users | `test_an_ended_lecture_has_a_date_and_is_deleted_by_its_name` |
| The brackets of `stack.pop()` jumped to the other side of a Hebrew line | Simulated users | `test_code_inside_a_hebrew_sentence_keeps_its_brackets` |
| "Last time" and "now" could compare a second vote with a first one | Code review | `test_first_votes_are_compared_when_few_voted_twice` |
| One student who voted again hid the first vote of the whole class, so a hard topic was not suggested | Simulated grader | `test_one_or_two_second_votes_do_not_hide_the_first_vote` |
| A press on "Bring back next class" right after a reload did nothing | Simulated users | `test_the_first_press_after_a_reload_counts` |

## Review by simulated users
AI agents played students, lecturers, a QA engineer and a strict grader, and used the running pages. **They are not people, and there is no verified rubric of Ex5, so the scores are simulated and not a grade.** They helped to find defects. Every serious defect has a test in the table above.

| Round | Student | Lecturer | QA | Strict grader |
|---|---|---|---|---|
| 1 | 79 (English), 81 (Hebrew, accessibility) | 78, and 80 on a first visit | 79 | 84 |
| 2, after about 45 fixes | 85 | 85 | 86 | 89 |
| 3, two fresh agents | 87 | 88 | 83 | 87 |

Each round found more defects, and they were fixed after its scores. The lowest score of round 3 came from a mistake in the fixes of round 2: a reload added steps to the Back button. `test_back_and_reload_stay_inside_the_app` now counts the steps.

The night before this version was finished had more rounds, each with fresh agents that did not know the earlier scores:

| Area | Simulated scores of the last rounds |
|---|---|
| Strict grader, whole project | 85, 85, 87 |
| Correctness, from reading the code | 91 |
| Code and object design | 86, 77, 86, 79 |
| Lecturer | 84, 84, 80 |
| Student | 87, 90, 86 |
| Hebrew | 83, 86, 88 |
| Visual design | 87, 88 |
| Accessibility | 85, 81 |

The scores did not simply rise, because every round looked at other pages. The defects of the last round were fixed after its scores, and nobody scored the final version.

## Results
| Check | Result |
|---|---|
| Unit and API tests | 693 passed on Linux, with Python 3.13 and 3.14, with LibreOffice, so the conversion of a real PPTX is included. Without LibreOffice this one test is skipped |
| Browser tests | 175 passed in each look: light, future and classic |
| Private routes checked for permissions | 121, found automatically. The rest are public on purpose, such as sign-in and the health check |
| GitHub Actions | **The last published version (`bfcd28d`, 24 December) failed.** All 533 API tests passed, and the Docker image was built, started and restarted. In the light look 69 browser tests passed and one ran out of time: the picture of the QR code. The other looks and the load test did not start. The library misses a few sharp codes at one size, so the app now tries more sizes. The version described here was not published yet, so GitHub has not checked it |
| Real phones on the class network | **Not done yet.** Only a phone-size window, and a scanner that reads a film of the code instead of a camera |

**Load test**, 100 students, one worker, server and clients on the same computer: **pass**, nothing lost (Windows, Python 3.14, 16 logical processors). All times are in milliseconds.

| Event | Median | p95 | Maximum |
|---|---:|---:|---:|
| Slide change on every phone | 117 | 119 | 119 |
| Poll appears | 109 | 112 | 112 |
| All votes of round 1 on every phone | 1194 | 1196 | 1196 |
| All votes of round 2 on every phone | 790 | 791 | 791 |
| QR check-in request | 245 | 424 | 473 |
| Reconnected with the current state | 253 | 255 | 255 |

The same test on Linux with 4 processors and the final version: **pass**, nothing lost. Median: slide 108, poll 117, all votes of round 1 on every phone 2104, of round 2 1740, check-in request 853 (maximum 1545), reconnected 934.

The test fails if one message, vote or check-in is missing, or if a result reaches a student before the voting closes. It does not measure Wi-Fi, slide download time or real phones.

## Rehearsal without credentials (10 minutes)
No email, no key, no internet and no phone. Everything runs on one computer with invented people, and the data is deleted at the end.

Start with `python manage.py demo`. Open one **private** window for the first student and a **different browser** for the second, because private windows of one browser share one account. The third student is only needed for the totals.

| Min | Do | You should see |
|---|---|---|
| 0–1 | **Enter as a lecturer**. Open the course | **Next class**: one topic that came back and one that waits, and the parts of the class |
| 1–2 | **Edit** one part, move one with the arrows | The order changes. Students do not see it |
| 2–3 | **Start new lecture**, then **Project**. In the private window: **Enter as a student**. In the other browser: sign in with the email `student2@example.com` and the code shown on the screen | The projector shows the QR and 8 digits |
| 3–4 | One student types the 8 digits. The other presses **I'm not in the room** and types the 4-digit number. It is on the lecturer's page, in the closed box "At home, late or without a phone" | "You are checked in", and "Your request from home was sent" |
| 4–5 | **Close check-in**. Type 0, see the warning. Type 1, **Approve**. Accept the request from home | A warning first, then "The numbers match". The Excel says "Home, declared" |
| 5–7 | **Start this part**, then **Start the task**. A student presses **I'm stuck**. Press **+2 minutes** | The same clock on every screen. "Fewer than 3 answers now", because totals need 3 students |
| 7–8 | A student asks a question. The lecturer presses **Save for follow-up** | "Answer still coming" on the phone |
| 8–9 | **Open the question**, vote, **Close the question**. **End lecture** | The dialog says what was not reached and what was saved for follow-up |
| 9–10 | **Write the answer** on the page of the lecture. The student opens the course | "Your question has an answer", with a link to it. **Continue from slide…** opens the slide |

**Alone, without a second browser:** `python manage.py demo --with-students` and the [six steps in the README](../README.md). It takes about two minutes and shows the slide check from the first press to the request for the next class.

## 10-minute demo
**Before class (15 minutes earlier).** On one computer, `python manage.py demo` does steps 1, 3 and 5 for you, without `PUBLIC_URL`, so phones cannot connect.

1. ☐ Start with a new data folder, `DEMO=1`, any `JWT_SECRET` of 32 characters (so a restart signs nobody out) and the right `PUBLIC_URL`. Open the address on a phone.
2. ☐ Sign in: lecturer on the laptop, three students on two phones and a second browser. The same email can ask for a code only once a minute.
3. ☐ Prepare **lecture 1**: upload [examples/demo.pdf](../examples/demo.pdf), let three students press "I'm lost" on slide 3 and one ask about it, then end the lecture. Now there is something to plan.
4. ☐ Create an empty second course for the join request.
5. ☐ On the course page add the lost slide and the question to the plan.
6. ☐ Open in tabs: these [screenshots](screenshots), the Ex2 website if you want to compare, and this page to copy the poll text.
7. ☐ Start lecture 2 only during the demo. Upload examples/demo.pdf to it when you reach minute 6.

| Min | Show | Say | If it fails |
|---|---|---|---|
| 0–1 | Ex2 next to this version | One topic that comes back | Screenshots |
| 1–2 | Lecturer: the topics from lecture 1. Press "Prepare the class": they are already filled in. Share | Numbers with their base, no names | Type the topic by hand |
| 2–3 | Students answer the preparation. The lecturer sees totals | Totals appear from 3 answers | Use the second browser instead of a phone |
| 3–5 | Start lecture 2, projector, scan the QR. Scan an old code | An old code gives one clear next step | Type the 8 digits. No network: student in a second browser on the laptop |
| 5–6 | Type a number **lower** than the check-ins, see the warning, correct it, approve, open the Excel | The person decides, not the AI | CSV instead of Excel |
| 6–7 | Upload the slides, move to slide 2, look back on a phone, return to live. Three students press "I'm lost" | Only a number reaches the lecturer | Deck does not load: use the slides of lecture 1 |
| 7–9 | **Check this slide**: the question below, first vote, close and explain, second vote, close. Press **Bring back next class** | Students see no results until the end. The page compares the same students in both votes | Vote from the second browser |
| 9–10 | **End lecture**. A student opens **Worth another look**. On the course page the topic waits in **Next class**. Switch to Hebrew | The circle is closed. Limits: QR is not proof, AI was not tested here | Screenshots |

**Text for the question** (copy it, minute 7–9). Correct answer: the second.
```text
push A, push B, pop. What is on top now?
B
A
The stack is empty
```
**What to explain between the votes:** pop takes out B, because it was the last one in. This is the tightest part. If time is short, give the discussion only 20 seconds.

**If there is time or a question:** join request, homework revision, notes, practice.
**Do not show live:** Gemini, Zoom, PPTX. Say that they are optional. Gemini and Zoom were not tested with the real services in this project.

## Known limits
- **One worker and SQLite.** Live rooms, the "I'm lost" signals and login limits are in the memory of one process. Do not start it with several workers. Enough for a class, not for a whole university.
- **The QR does not prove presence.** A code works for up to 20 seconds, so it limits sharing. A student in the room can still send it to a friend quickly. That is why the lecturer counts the room.
- **The comparison is about numbers, not names.** One check-in for an absent friend and one present student who did not scan cancel each other. The app says so and suggests calling a few names.
- **Attendance from home is declared, not verified.** The number that the lecturer says in the call can be forwarded.
- **"Opened" does not mean "read".** The app knows which slides were on the screen of a student.
- **Photo counts are an estimate.** We never measured Gemini's accuracy here, and that several angles help is only a hypothesis. `tools/evaluate_counts.py` can check it later on real paired counts.
- **Totals from 3 answers can still hint at one person**, for example if two of the three compare their answers.
- **Somebody who knows your email can block your sign-in for a few minutes** by asking for codes and typing wrong ones. The code itself has 8 digits and stops after 5 tries. People who are already signed in are not affected.
- **Homework:** late versions are accepted and marked late, and of the older versions only the last approved one is kept.
- **"Names are not shown" is not full anonymity.** The [SRS](srs.md#4-privacy-what-is-kept) explains what the server keeps.
- **Invite codes are for a test site.** They prove that somebody has the code, not who the person is.
- **One browser holds one account.** Open the second role in a private window or on a phone.
- The light look has its fonts in the project. The other two looks load fonts from Google, and without internet they use system fonts.
- Email, Gemini and Zoom were not tested with the real services. PowerPoint was not used in a real class.
- A student who was added as late is never "one too many", so the app only warns that the lecturer may have counted that student.
- No screen reader was used. Tests check names, focus and spoken texts in the page.
- When 100 students open the course page at the same second on a small server with 4 cores, "Your next steps" can take several seconds (seen once, about 8; not part of the load test).
- On the public test site the plan parts that one visitor writes stay for the next one.
- Chromium only. Safari and Firefox were not tested automatically.
- The filmed code and the phone-size window are not a real phone. Real phones need the manual check above.
- No test with real students, so we have no evidence about learning.
- The load test covers one lecture. Several full lectures at the same time were not tested.
- A test of all routes finds missing permission checks, not every possible security problem.
