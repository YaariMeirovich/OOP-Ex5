# Testing Strategy

## How we test
| Level | What | How |
|---|---|---|
| Unit | Small logic: QR codes, cross-check, key sentences, safe file names, Gemini retries | `pytest` |
| API | Every feature with a real temporary database: permissions, errors, parallel requests, saved data | `pytest` + FastAPI `TestClient` |
| Permissions | All routes of the app, found automatically | `tests/test_permissions.py` |
| Live | WebSocket: who may connect, what each screen receives, reconnect, slow phones | `tests/test_live.py`, `tests/test_hub.py` |
| Browser | The real page in Chromium: English, Hebrew, desktop, phone size, QR read from the screen, SmartScan with a drawn classroom as the camera | `tests/browser` (Playwright, zxing-cpp) |
| Load | 100 students in one lecture over real HTTP and WebSocket | `tools/load_test.py` |
| Manual | Real phones, projector and the demo script | Checklist below, and [the one of SmartScan](smartscan.md#check-on-a-real-phone) |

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
| Invitation link | Joining, an old link, a link that is off, a declined student, guessing, test accounts apart from real ones, through the sign-in on a phone | [test_course_links.py](../tests/test_course_links.py), [browser](../tests/browser/test_course_link.py) |
| Permissions | Every private route as signed-out, as an outsider with a pending request, and as a lecturer of another course | [test_permissions.py](../tests/test_permissions.py) |
| Attendance | QR time, duplicates, late scan, headcount, mismatch, restart, Excel and CSV | [test_attendance.py](../tests/test_attendance.py) |
| Photos | Never added together, consent, metadata removed, phone link, bad AI answers | [test_count.py](../tests/test_count.py) |
| SmartScan: measuring and guiding | Dark, blurred and plain pictures, movement, the four stops, a real step against turning in place, zoom, people cut at an edge, what is skipped and when. Drawn pictures, no camera | [browser](../tests/browser/test_smartscan_engine.py) |
| SmartScan: detector | The real model in Chromium, no request to another site, a failed download, an old browser, a slow device | [browser](../tests/browser/test_smartscan_detector.py) |
| SmartScan: the window | From the button to the estimate on both pages, no camera, no HTTPS, no connection, Back, many taps, every way out, Hebrew, switched off | [browser](../tests/browser/test_smartscan.py) |
| SmartScan: server | All the photos of a scan are one question with one number, an answer that cannot be right, no change in the attendance, an old link, the wrong person, two sends at once, the off switch | [test_smartscan_server.py](../tests/test_smartscan_server.py) |
| Count comparison tool | One photo against the median of three. One photo, three photos and SmartScan in the same rooms: failures, unverified rooms, targets | [test_evaluate_counts.py](../tests/test_evaluate_counts.py) |
| Live lecture | Slides, reconnect, projector privacy | [test_live.py](../tests/test_live.py) |
| Live engine | Many changes at once, frozen phone, failed read | [test_hub.py](../tests/test_hub.py) |
| Questions, polls | Slide of a question, "Got it", "Me too", two rounds, results only after a vote | [test_discussion.py](../tests/test_discussion.py) |
| Lecture in preparation | Hidden from students, start, a poll that waits, changes, deleting | [test_drafts.py](../tests/test_drafts.py), [browser](../tests/browser/test_drafts.py) |
| Quick tour | Every stop in both languages and at several window sizes, for a student and for a lecturer, trying, Back, leaving in four ways, another person, no request to the server | [test_tour.py](../tests/test_tour.py), [browser](../tests/browser/test_tour.py) |
| Help of every area | Every **?** for a student and for a lecturer, computer and phone, the whole example, no request to the server, Escape and Back, Hebrew for every text | [browser](../tests/browser/test_area_help.py) |
| Bar on top | The account card, small covers in the list of courses, nothing overlaps at nine widths, both languages, lecturer and student | [browser](../tests/browser/test_top_bar.py) |
| Slides, Zoom | Real PDF, bad files, signature, repeated event. A real PPTX when LibreOffice is installed | [test_media.py](../tests/test_media.py), [test_pptx_real.py](../tests/test_pptx_real.py) |
| Summaries | Job stages, limits, the lecturer's text is not overwritten | [test_summaries.py](../tests/test_summaries.py) |
| Homework | Nothing visible before approval, revision, versions, limits, photos, names removed, comparison, who submitted | [test_assignments.py](../tests/test_assignments.py), [browser](../tests/browser/test_everyday.py) |
| Gemini client | Retries, backup model, clear errors | [test_ai.py](../tests/test_ai.py) |
| Start of the app | Health page without secrets, requests from other sites | [test_smoke.py](../tests/test_smoke.py) |
| Home, late, no phone | Wrong numbers, decisions, comparison with the headcount, corrections after the approval, both Excel files | [test_exceptions.py](../tests/test_exceptions.py), [browser](../tests/browser/test_connected.py) |
| What was not understood | Marks and notes without names, order, the report, bad AI answers | [test_unclear.py](../tests/test_unclear.py), [browser](../tests/browser/test_course_tools.py) |
| Practice | Each kind of answer, private questions, solutions that wait, slides that were not shown | [test_practice.py](../tests/test_practice.py), [browser](../tests/browser/test_course_tools.py) |
| Topics, new questions and hints | Marking a topic as understood and back, what the page says while questions are written, a failure, hints step by step | [test_practice.py](../tests/test_practice.py), [browser](../tests/browser/test_practice_topics.py) |
| Chat with the AI | What Gemini receives, private messages, limits, a failure, the backup model, another student on the same computer | [test_tutor.py](../tests/test_tutor.py), [browser](../tests/browser/test_practice_chat.py) |
| Course page | With and without a key, a scanned PDF, publishing, permissions | [test_course_page.py](../tests/test_course_page.py), [browser](../tests/browser/test_course_tools.py) |
| Look | Switch between the three looks while the server runs, data stays | [test_theme.py](../tests/test_theme.py), `test_look_switches_while_the_lecture_runs` |
| Public site | Start on Railway, email services, daily limits, invite codes, sign-up | [test_hosting.py](../tests/test_hosting.py) |
| Test accounts | A visitor can do what a real account can, limits on amounts, and no way to real data | [test_public_instructor.py](../tests/test_public_instructor.py), [browser](../tests/browser/test_invite.py) |
| Membership files | Preview, apply, switching off and on, sync over HTTPS | [test_members.py](../tests/test_members.py) |
| Admin portal: access | Codes, separate session, every route as everybody else, wrong and changed settings, strict mode, an older database | [test_admin_access.py](../tests/test_admin_access.py) |
| Admin portal: work | Institutions, people, numbers, log, a failure in the middle, a restart, the files and the roster beside it | [test_admin_portal.py](../tests/test_admin_portal.py) |
| Admin portal: CSV | Files as people save them, every kind of wrong row, all or nothing, safe export, 5,000 people | [test_admin_import.py](../tests/test_admin_import.py) |
| Admin portal: pages | The whole story with a restart, Hebrew at five sizes, assigning many people | [browser](../tests/browser/test_admin.py) |
| Demo and its example | A ready course in a temporary folder. The example is added once, and the lecturer's own changes stay | [test_demo.py](../tests/test_demo.py), [test_example.py](../tests/test_example.py) |
| Problems found in reviews | One test for each problem that was proved | [test_regressions.py](../tests/test_regressions.py) |
| Limits, demo safety | Large bodies, private words in the log, keys of the computer ignored | [test_limits.py](../tests/test_limits.py), [test_security.py](../tests/test_security.py) |

## Bugs we found and fixed (with a test)
Bugs of features that were taken out later are not listed, because their tests went with them.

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
| Comments gave the answer away while a concept vote was open | Review | `test_comments_wait_until_a_concept_vote_closes` |
| "Vote now" on a phone scrolled the question behind a bar | Simulated class | `test_vote_now_shows_the_question` |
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
| An old headcount still approved check-ins that came after "Reopen" | Simulated users | `test_opening_check_in_again_needs_a_new_count` |
| A student who asked from home and then used a forwarded code looked like everybody else | Simulated users | `test_the_report_says_that_a_student_asked_from_home_and_then_scanned` |
| The Back button left the app, a reload lost the page, and Back changed the page behind an open window | Simulated users | `test_back_and_reload_stay_inside_the_app`, `test_back_closes_an_open_window_and_a_newer_page_wins` |
| A mistake in the attendance could not be corrected after the lecture | Simulated users | `test_a_mistake_is_corrected_after_the_approval_and_the_approved_numbers_stay` |
| When a student joined the attendance list, the attendance card took the keyboard from a lecturer who was typing elsewhere | Repeated browser tests on a busy computer | `test_the_attendance_card_never_takes_the_keyboard` |
| On the public site one visitor could block the check-in of the next one | Simulated users | `test_wrong_codes_of_one_visitor_do_not_lock_the_next_one_out` |
| With two open tabs, a second press on the same answer removed the vote while the first tab still showed it | Simulated users | `test_a_press_on_an_old_screen_never_undoes_a_vote` |
| While a course was renamed, its old name stayed beside the field | Simulated users | `test_a_course_is_renamed_in_place` |
| Excel, CSV and the notes file were in English for a Hebrew page | Simulated users | `test_hebrew_files_have_no_english_words_of_ours` |
| Past lectures had no date, and the question before deleting one did not say its name | Simulated users | `test_an_ended_lecture_has_a_date_and_is_deleted_by_its_name` |
| The brackets of `stack.pop()` jumped to the other side of a Hebrew line | Simulated users | `test_code_inside_a_hebrew_sentence_keeps_its_brackets` |
| Five wrong guesses of a stranger cancelled the code of the only administrator | Independent security review (AI agent) | `test_a_stranger_who_guesses_does_not_cancel_the_code_of_the_administrator` |
| Students of two institutions could meet in a course whose lecturer had no institution yet | Independent security review (AI agent) | `test_students_of_two_institutions_do_not_meet_at_a_lecturer_without_one` |
| The admin portal stayed open in a browser after another person signed in there | Independent security review (AI agent) | `test_the_next_person_at_this_computer_does_not_find_the_portal_open` |

## Review by simulated users
AI agents played students, lecturers, a QA engineer and a strict grader, and used the running pages. **They are not people, and there is no verified rubric of Ex5, so the scores are simulated and not a grade.** They helped to find defects. A serious defect got a test. The scores below are of the version **before** we took features out, and nobody scored the simple version yet.

| Round | Student | Lecturer | QA | Strict grader |
|---|---|---|---|---|
| 1 | 79 (English), 81 (Hebrew, accessibility) | 78, and 80 on a first visit | 79 | 84 |
| 2, after about 45 fixes | 85 | 85 | 86 | 89 |
| 3, two fresh agents | 87 | 88 | 83 | 87 |

Each round found more defects, and they were fixed after its scores. The lowest score of round 3 came from a mistake in the fixes of round 2: a reload added steps to the Back button. `test_back_and_reload_stay_inside_the_app` now counts the steps.

The night of 24 December had more rounds, each with fresh agents that did not know the earlier scores:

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
| Unit and API tests | 719 passed on 27 December on Linux with Python 3.14. 616 of them are from before the admin portal, and none was weakened. The one test that needs LibreOffice runs only where it is installed |
| Chat with the AI | 28 December, on Linux with Python 3.13: 729 of 729 API tests, and 202 of 202 browser tests in the light look |
| Smart scan | 28 December, Linux, Python 3.13, together with the newest `main`: 783 of 783 API tests and 432 of 432 browser tests in the light look, and the load test passes. In the round before that merge: future 414 passed and 6 skipped, classic 413 passed, 6 skipped and 1 failed (`test_little_motion_and_a_window_that_changes`, a test of the tour that then passed 6 of 6 times alone). `test_scanner_in_the_page_reads_the_board` failed once in the light look. It is older than the scan: alone it failed 2 of 18 times here and 2 of 18 times on `main`. No real phone, real class or real Gemini was used |
| Smart scan that takes the photos by itself | 28 December, Linux, Python 3.13: 810 of 810 API tests. Browser tests: light 420 passed, future and classic 414 passed and 6 skipped each. A drawn classroom was the camera and Gemini was simulated. No real phone, real class or real Gemini was used |
| Smart scan: finding people | Chromium on a shared computer with 4 processors: 7.5 MB to download the first time, ready in 0.7 to 0.9 seconds, then 79 ms for one picture (median). Not measured on a phone |
| Topics, new questions and hints | 28 December, on Linux with Python 3.13: 736 of 736 API tests, and 212 of 212 browser tests in the light look |
| Browser tests | 27 December: 198 of 198 passed in the light and the future look, and 197 of 198 in the classic look. `test_after_class_the_desk_opens_at_its_top` sometimes ends a few pixels from the top of the page. It fails now and then in the version before the admin portal too, and we did not repair it yet |
| Admin portal with a real code on the live site | **Not done yet.** The mail service in the tests is simulated, and all the people are invented. The [checklist](admin-guide.md#check-by-hand-after-a-deployment) is for the first real sign-in |
| Private routes checked for permissions | Found automatically, so a new route cannot be forgotten |
| GitHub Actions | Every push to `main` runs the unit and API tests with LibreOffice, the browser tests in the three looks, the load test, and builds and starts the Docker image. [See the runs](https://github.com/YaariMeirovich/OOP-Ex5/actions) |
| The public site | On 25 December we uploaded slides, a syllabus and homework with test accounts on the real site, handed in a file and deleted it all again |
| Real phones on the class network | **Not done yet.** Only a phone-size window, and a scanner that reads a film of the code instead of a camera |

**Load test** of the version of 24 December, 100 students, one worker, server and clients on the same computer: **pass**, nothing lost (Windows, Python 3.14, 16 logical processors). All times are in milliseconds.

| Event | Median | p95 | Maximum |
|---|---:|---:|---:|
| Slide change on every phone | 117 | 119 | 119 |
| Poll appears | 109 | 112 | 112 |
| All votes of round 1 on every phone | 1194 | 1196 | 1196 |
| All votes of round 2 on every phone | 790 | 791 | 791 |
| QR check-in request | 245 | 424 | 473 |
| Reconnected with the current state | 253 | 255 | 255 |

The same test on Linux with 4 processors: **pass**, nothing lost. Median: slide 106, poll 110, all votes of round 1 on every phone 1300, of round 2 1644, check-in request 556 (maximum 1060), reconnected 692.

The test fails if one message, vote or check-in is missing, or if a result reaches a student before the voting closes. It does not measure Wi-Fi, slide download time or real phones.

## 10-minute demo
**Before class.** Run `python manage.py demo` on one computer, or use the public site with the two buttons. The course already has two finished lectures, practice questions and a course page. Phones need the public site, or your own server with the right `PUBLIC_URL`. Use a private window for the first student and a different browser or a phone for the next ones, because private windows of one browser share one account.

| Min | Show | Say | If it fails |
|---|---|---|---|
| 0–2 | Open the finished lecture: **Not understood** | Which slides were hard, with notes and without names | [Screenshot](screenshots/unclear.png) |
| 2–4 | **Start new lecture**, upload [examples/demo.pdf](../examples/demo.pdf), **Project**. Three students scan the QR | The code changes every 10 seconds | Type the 8 digits |
| 4–5 | **Close check-in**, type a number **lower** than the check-ins, see the warning, correct it, approve, open the Excel | The person decides, not the AI | CSV instead of Excel |
| 5–6 | Move to slide 3. A student presses **I'm lost** and writes a note | The lecturer sees the percentage of the class and the note | Second browser instead of a phone |
| 6–8 | A question in two votes: vote, talk, vote again, close | Students see no results until the end | Vote from the second browser |
| 8–9 | **End lecture**. **Not understood** shows the new note. The student opens **Practice** and answers a code question | Each kind of question has its own way to answer | [Screenshot](screenshots/practice.png) |
| 9–10 | **Course page**, then switch to Hebrew | Made from a syllabus. Limits: QR is not proof, the real Gemini was tried only once | |

**Text for the question:**
```text
A phone misses two updates and reconnects. Which slide should appear?
The slide where it stopped
The first slide it missed
The slide the class is on now
```
Correct answer: the third.

**If there is one more minute,** with a key and HTTPS that you tried before: [SmartScan in 60 seconds](smartscan.md#demo-in-60-seconds), after **Close check-in**. If the camera is blocked, choose a prepared photo file. If Gemini is slow, type the headcount and go on.

**Alone:** `python manage.py demo --with-students` and the [steps in the README](../README.md#try-it-now).
**Show only with a key that you tried before:** Gemini and Zoom.

## Known limits
- **One worker and SQLite.** Live rooms and login limits are in the memory of one process. Do not start it with several workers. Enough for a class, not for a whole university.
- **The QR does not prove presence.** A code works for up to 20 seconds, so it limits sharing. A student in the room can still send it to a friend quickly. That is why the lecturer counts the room.
- **The comparison is about numbers, not names.** One check-in for an absent friend and one present student who did not scan cancel each other. The app says so and suggests calling a few names.
- **Attendance from home is declared, not verified.** The number that the lecturer says in the call can be forwarded.
- **Photo counts are an estimate.** Six photos are not a measure of accuracy, and that several angles help is only a hypothesis. `tools/evaluate_counts.py` can check it later on real paired counts, by [this plan](smartscan-evaluation.md).
- **SmartScan was tested only in Chromium with a drawn classroom.** A real camera, focus, light, a warm phone, Safari and a real class [were not checked](smartscan.md#check-on-a-real-phone). It cannot know that the whole class is in the picture, and we do not know if it makes the estimate better.
- **In a very small class** the lecturer can guess who marked a slide, although no name is shown.
- **Somebody who knows your email can block your sign-in for a few minutes** by asking for codes and typing wrong ones. The code itself has 8 digits and stops after 5 tries. People who are already signed in are not affected.
- **Homework:** late versions are accepted and marked late, and of the older versions only the last approved one is kept.
- **"Names are not shown" is not full anonymity.** The [SRS](srs.md#4-privacy-what-is-kept) explains what the server keeps.
- **Invite codes are for a test site.** They prove that somebody has the code, not who the person is.
- **One browser holds one account.** Open the second role in a private window or on a phone.
- The light look has its fonts in the project. The other two looks load fonts from Google, and without internet they use system fonts.
- Email and Zoom were not tested with the real services, and Gemini only in the one trial below. PowerPoint was not used in a real class.
- A student who was added as late is never "one too many", so the app only warns that the lecturer may have counted that student.
- No screen reader was used. Tests check names, focus and spoken texts in the page.
- On the public test site visitors share one lecturer account: one visitor can change or delete a course that another one created, and see files that another one uploaded.
- Chromium only. Safari and Firefox were not tested automatically.
- The filmed code and the phone-size window are not a real phone. Real phones need the manual check above.
- No test with real students, so we have no evidence about learning.
- The load test covers one lecture. Several full lectures at the same time were not tested.
- A test of all routes finds missing permission checks, not every possible security problem.

## One trial with the real Gemini
On 25 December 2026, on the live site, with the test accounts. Everything was entered by us, and the temporary course was deleted afterwards.

| What | Result |
|---|---|
| Syllabus: a scanned Hebrew PDF without readable text | The goal, 4 weeks, the grade parts, the book and the office hour were on the course page. A parking notice and two advertisements in the file were left out. About 32 seconds |
| Counting people: 6 public photos from the COCO dataset, one photo each | People marked in the dataset → count: 13 → 13, 12 → 13, 11 → 15, 11 → 11, 9 → 9, 9 → 9. Up to about 90 seconds each. In the third photo the dataset may miss people in the background |
| Practice: 3 questions from a deck about stacks | 2 choice questions and 1 open question, all about the slides |
| Checking an open answer ("I don't know") | "Not yet", with a hint and without the solution |
| Topics from 2 notes and 1 question about one slide | 1 topic, linked to the right slide |

This shows that the connection works. It is not a measure of accuracy: the photos were not of our classroom, and several angles of one room were not tried. A photo of a notebook, homework review and video summary were not tried with the real service in this project.
