# Testing Strategy

## How we test
| Level | What | How |
|---|---|---|
| Unit and API | Logic, permissions, errors, parallel requests and saved data, with a real temporary database | `pytest`, FastAPI `TestClient` |
| Browser | The real page in Chromium: English and Hebrew, desktop and phone size, the QR read from the screen | Playwright, zxing-cpp |
| Load | 100 students in one lecture over real HTTP and WebSocket | `tools/load_test.py` |
| Manual | Real phones and a projector | [10-minute demo](../guides/demo-script.md), checklists of the [guided photo](../smartscan/how-it-works.md#check-on-a-real-phone) and the [admin portal](../guides/admin-portal.md#check-by-hand-after-a-deployment) |

```bash
pytest -q --ignore=tests/browser    # unit and API
pytest -q tests/browser             # browser. TEST_THEME=light, future or classic
python manage.py load-test
```

**Email, Gemini and Zoom are simulated, so a green test says that our side works, not that the real service was tried.** The test with a real PPTX is skipped on a computer without LibreOffice.

GitHub Actions runs all of this on every push to `main`, with the browser tests in the three looks, and builds and starts the Docker image. [See the runs](https://github.com/YaariMeirovich/OOP-Ex5/actions).

Every push is also checked with `ruff check .` for unused and unknown names and risky patterns.

## Tests per area
Which test checks which requirement is in the [traceability table](traceability.md).

| Area | What we check | API tests | Browser tests |
|---|---|---|---|
| Sign-in and courses | A code works once, for 5 minutes and 5 tries. Joining, approval, invitation links | [auth](../../tests/test_auth.py), [courses](../../tests/test_courses.py), [course_links](../../tests/test_course_links.py) | [email_codes](../../tests/browser/test_email_codes.py), [course_link](../../tests/browser/test_course_link.py) |
| Permissions and limits | Every private route as signed-out, as an outsider and as another lecturer. Large files, private words in the log | [permissions](../../tests/test_permissions.py), [security](../../tests/test_security.py), [limits](../../tests/test_limits.py) |  |
| Attendance | Code time, duplicates, headcount, mismatch, restart, Excel. Home, late, without a phone | [attendance](../../tests/test_attendance.py), [exceptions](../../tests/test_exceptions.py) | [work](../../tests/browser/test_work.py), [connected](../../tests/browser/test_connected.py) |
| Photo estimate | Every head counts once. Consent, metadata removed, bad AI answers. The arithmetic of the comparison with a dataset | [count](../../tests/test_count.py), [evaluate_counts](../../tests/test_evaluate_counts.py) |  |
| Guided photo | The red and green frame, the detector, the window, the sending and the dots, on a drawn classroom | [smartscan_server](../../tests/test_smartscan_server.py) | [smartscan](../../tests/browser/test_smartscan.py), [smartscan_engine](../../tests/browser/test_smartscan_engine.py), [smartscan_detector](../../tests/browser/test_smartscan_detector.py) |
| Live lecture | Slides, reconnect, frozen phone, projector without names, lectures in preparation | [live](../../tests/test_live.py), [hub](../../tests/test_hub.py), [drafts](../../tests/test_drafts.py) | [core](../../tests/browser/test_core.py), [drafts](../../tests/browser/test_drafts.py) |
| Slides and Zoom | Real PDF, bad files, a real PPTX, signed Zoom events | [media](../../tests/test_media.py), [pptx_real](../../tests/test_pptx_real.py) |  |
| Questions and polls | "Me too", two rounds, results only after a vote | [discussion](../../tests/test_discussion.py) | [learning](../../tests/browser/test_learning.py) |
| After class | What was not understood, without names. Transcript, summary and its check | [unclear](../../tests/test_unclear.py), [summaries](../../tests/test_summaries.py) | [after_class](../../tests/browser/test_after_class.py), [course_tools](../../tests/browser/test_course_tools.py) |
| Homework | Nothing visible before approval and the due date, revisions, late work, names removed, updates by email | [assignments](../../tests/test_assignments.py), [deadlines](../../tests/test_deadlines.py), [edge_cases](../../tests/test_edge_cases.py) | [class_notes](../../tests/browser/test_class_notes.py), [work](../../tests/browser/test_work.py), [everyday](../../tests/browser/test_everyday.py) |
| Import and quotes | Tables in many forms, only GitHub is asked, two works for one student in both orders and at the same moment, invented quotes are removed | [imports](../../tests/test_imports.py) | [import_and_quotes](../../tests/browser/test_import_and_quotes.py) |
| Practice and course page | Each kind of answer, hints, private chat, a page from a syllabus | [practice](../../tests/test_practice.py), [tutor](../../tests/test_tutor.py), [course_page](../../tests/test_course_page.py) | [practice_topics](../../tests/browser/test_practice_topics.py), [practice_chat](../../tests/browser/test_practice_chat.py) |
| Gemini client | Retries, backup model, clear errors | [ai](../../tests/test_ai.py) |  |
| Public site and demo | Settings, daily limits, test accounts, the ready example in both languages | [hosting](../../tests/test_hosting.py), [public_instructor](../../tests/test_public_instructor.py), [smoke](../../tests/test_smoke.py), [demo](../../tests/test_demo.py), [example](../../tests/test_example.py), [example_hebrew](../../tests/test_example_hebrew.py) | [invite](../../tests/browser/test_invite.py), [hebrew_demo](../../tests/browser/test_hebrew_demo.py) |
| Admin portal and membership files | Access, institutions, people, CSV import, a restart | [admin_access](../../tests/test_admin_access.py), [admin_portal](../../tests/test_admin_portal.py), [admin_import](../../tests/test_admin_import.py), [members](../../tests/test_members.py) | [admin](../../tests/browser/test_admin.py) |
| Tour, help and look | Every stop and every **?**, three looks, nine widths, keyboard, less motion | [tour](../../tests/test_tour.py), [theme](../../tests/test_theme.py) | [tour](../../tests/browser/test_tour.py), [area_help](../../tests/browser/test_area_help.py), [top_bar](../../tests/browser/test_top_bar.py), [access](../../tests/browser/test_access.py), [motion](../../tests/browser/test_motion.py) |
| Problems found in reviews | One test for each problem that was proved | [regressions](../../tests/test_regressions.py) | [review_fixes](../../tests/browser/test_review_fixes.py), [student_details](../../tests/browser/test_student_details.py), [polish](../../tests/browser/test_polish.py) |
| Documents | Every link opens, and every requirement leads to a test that exists | [docs](../../tests/test_docs.py) |  |

## Bugs we found and fixed (with a test)
These are the 32 most instructive ones. The others are in the tests. "Simulated class", "Simulated users" and the reviewers are AI agents, not real people ([their review](../history/feature-selection.md#review-by-simulated-users)).

| Bug | Found in | Test |
|---|---|---|
| Any student could read the current QR code from the server and check in from home | Ex2 | `test_student_never_receives_the_code` |
| The server trusted the email in the URL, so one student could act as another | Ex2 | `test_client_cannot_choose_an_identity` |
| Knowing or guessing a course code was enough to enter a course | Ex2 and our prototype | `test_outsider_who_guessed_the_course_id_gets_nothing` |
| The limit of one code a minute gave another answer for registered emails, so it revealed who is registered | This project | `test_unregistered_email_gets_the_same_answers` |
| One frozen phone delayed the updates of the whole class | This project | `test_slow_phone_does_not_delay_the_class` |
| After a failed database read, screens stayed old until the next change | This project | `test_failed_snapshot_is_retried` |
| Starting a lecture filled the lecturer's screen with the QR, and leaving that view showed names on the wall | Review | `test_lecturer_page_hides_names_and_ends_once` |
| Comments gave the answer away while a concept vote was open | Review | `test_comments_wait_until_a_concept_vote_closes` |
| A slow vote of the first round counted in the second | Review | `test_late_first_vote_is_not_a_second_vote` |
| Two tabs could overwrite each other's summary, and words typed while saving were lost | Review | `test_a_second_tab_never_overwrites_an_unseen_summary`<br>`test_summary_is_saved_without_losing_words` |
| A second lecturer tab replaced an approved grade without a warning | Review | `test_second_tab_cannot_replace_an_approved_grade` |
| After an assignment was deleted, an open page could send the work to the next one | Review | `test_numbers_of_deleted_work_are_not_reused` |
| A tiny Word file could keep the processor busy, and files were read before checking who sends them | Security review | `test_docx_text_and_a_tiny_bomb`<br>`test_large_body_is_refused_before_sign_in` |
| An unsaved summary was lost, and the next lecturer on the same computer saw a half-written assignment | Simulated class | `test_typed_text_waits_for_its_owner_only` |
| Poll results on the projector were too small for the back row | Design review | `test_results_can_be_read_from_the_back_row` |
| After an update a browser could run old scripts with the new page | Last review | `test_the_browser_never_mixes_two_versions` |
| An old headcount still approved check-ins that came after **Reopen check-ins** | Simulated users | `test_opening_check_in_again_needs_a_new_count` |
| On the public site one visitor with wrong codes could block the check-in of the next one | Simulated users | `test_wrong_codes_of_one_visitor_do_not_lock_the_next_one_out` |
| The brackets of `stack.pop()` jumped to the other side of a Hebrew line | Simulated users | `test_code_inside_a_hebrew_sentence_keeps_its_brackets` |
| Five wrong guesses of a stranger cancelled the code of the only administrator | Security review (AI agent) | `test_a_stranger_who_guesses_does_not_cancel_the_code_of_the_administrator` |
| A late upload removed a grade that was already approved and only waited for the due date | Last review (AI agent) | `test_a_late_upload_keeps_the_grade_that_waited` |
| A new name for the lecture during an upload lost the slides | Last review (AI agent) | `test_a_new_name_during_the_upload_does_not_lose_the_slides` |
| A server that stopped exactly while a prepared lecture started lost its slides | Last review (AI agent) | `test_a_server_that_stops_while_a_lecture_starts_keeps_the_slides` |
| In Firefox a Hebrew sentence that changed during the lecture was drawn backwards | First run in Firefox | `test_the_way_firefox_gets_its_hebrew_translates_the_whole_page_too` checks our side. The drawing itself was checked by eye |
| In Firefox the hint inside an empty Hebrew text field was invisible | First run in Firefox | By eye |
| In the engine of Safari the due time 23:59 was shown as 59:23 on a Hebrew page | First run in WebKitGTK | By eye |
| In the high contrast mode of Windows buttons had no edges, and nothing showed which tab was open | Screens in that mode | `test_high_contrast_of_windows_keeps_edges_the_open_tab_and_icons` |
| On paper the bars of the screen covered the text | Pages saved as PDF | `test_on_paper_only_the_open_part_without_the_bars` |
| Next, back and next again, quickly: the class stayed one slide behind the clicker | A test that failed now and then | `test_quick_presses_on_the_clicker_are_never_lost` |
| A half-written assignment, grade or feedback was lost when the page was loaded again | Reading the code | `test_words_of_the_lecturer_that_were_not_sent_survive_a_reload` |
| When one student of the course had no name yet, the import gave them the work of every line with an empty cell | Reading the code | `test_an_empty_cell_is_not_a_student_without_a_name` |
| In the admin portal an error was never seen when the window was closed before the answer | Reading the code | `test_a_refusal_is_seen_also_after_its_window_was_closed` |

## Results
| Check | Last result |
|---|---|
| Unit and API tests | **1015 of 1015 passed** on 1 January 2027 (Linux, Python 3.13) |
| Browser tests | 461 tests. On 31 December 2026 GitHub ran them in the three looks for version `3b07e3e`, and all passed. The tests that were added later the same day passed here. GitHub runs all of them again on every push |
| Firefox and Safari | On 31 December 2026 a script opened the main screens in Firefox 162 and in WebKitGTK 2.52, the engine of Safari, in Hebrew and in the three looks. A lecturer and a student in two different browsers held one lecture: sign-in, check-in by code, slides, a poll, a question and the projector. Later runs covered homework with a grade and a revision, a summary, the practice chat and both cameras (with a drawn picture instead of a real camera). The three faults that it found are fixed (in the table above) |
| Load test, 100 students | **Pass**, nothing lost ([times](#load-test)) |
| Public site | On 25 December we uploaded slides, a syllabus and homework with test accounts, handed in a file and deleted it all |
| Real Gemini | [One small trial](#one-trial-with-the-real-gemini) on 25 December |
| Import from GitHub | On 30 December one public repository was really downloaded and became a submission |
| Homework review, transcript and summary with the real Gemini | [Measured](#accuracy-of-the-review-and-the-summary) on 30 December and 31 December, with work and recordings that we wrote |
| The new photo count with the real Gemini | **Not done yet** |
| Real phones on the class network | **Not done yet** |
| Guided photo with a real phone or class | **Not done yet** |
| Admin portal with a real code on the live site | **Not done yet** |

**Seven browser tests failed now and then, on slow computers.** On 30 December we looked for the reason of each one:

| Test | Reason | What we changed |
|---|---|---|
| `test_scanner_in_the_page_reads_the_board` | The filmed code grew old while a busy computer started the camera | The film shows the current code, like a real board. On 31 December also: it waits until the camera closes |
| `test_picture_of_the_qr_checks_in` | Probably the same: the picture was read after its code changed | Like a student, the test then takes a new picture |
| `test_little_motion_and_a_window_that_changes` | It looked while the page was still moving to its new place | It waits until the page stands, for at most 10 seconds |
| `test_a_clicker_moves_the_slides_on_the_page_of_the_lecturer` | Probably the key was pressed before the live connection was ready | It waits for the connection |
| `test_after_class_the_desk_opens_at_its_top` | Not proved. We suspect a smooth scroll that a closing window started | Closing a window no longer scrolls the page |
| `test_open_poll_calls_for_a_vote` | A smooth scroll still ran and carried the page away, or the slide had not arrived yet | It waits for both |
| `test_the_file_opens_and_the_grade_waits_for_the_due_date` | It read the link before the assignment had loaded | It waits until the link is visible |

A rare failure needs many runs to show that it is gone, so we do not claim that yet.

### Load test
100 students, one worker, server and clients on one computer: the version of 30 December, Linux, Python 3.13, 4 processors. Times are in milliseconds.

| Event | Median | p95 | Maximum |
|---|---:|---:|---:|
| Slide change on every phone | 114 | 116 | 116 |
| Poll appears | 111 | 112 | 112 |
| All votes of round 1 on every phone | 1354 | 1355 | 1356 |
| All votes of round 2 on every phone | 1202 | 1203 | 1203 |
| QR check-in request | 470 | 790 | 865 |
| Reconnected with the current state | 616 | 619 | 619 |

On 24 December it also passed on Windows with 16 processors, with faster check-ins (median 245). The test fails if one message, vote or check-in is missing, if a result reaches a student too early, or if the p95 of a slide or a poll passes 500 ms and of a check-in 2000 ms ([NFR-2](srs.md#3-non-functional-requirements)). It does not measure Wi-Fi or real phones.

## Known limits
- **The QR does not prove presence.** A code works for up to 20 seconds, and a student in the room can send it to a friend. That is why the lecturer counts the room.
- **The count compares numbers, not names.** One check-in for an absent friend and one present student who did not scan cancel each other.
- **Attendance from home is declared, not verified.**
- **The photo count is an estimate.** We did not measure it. [How to measure it with a dataset](../smartscan/evaluation.md).
- **A checked summary can still be wrong.** The transcript is written by the same AI, so a word that it heard wrong is wrong in both.
- **A quote that is in the work does not prove that the points are right.** It only shows that the AI looked at the right place.
- **The import reads only public repositories on GitHub,** and it does not know when the student made the last change.
- **"Names are not shown" is not full anonymity.** In a very small class the lecturer can guess who marked a slide. [What the server keeps](srs.md#4-privacy-what-is-kept).
- **One worker and SQLite.** Enough for a class, not for a whole university. Do not start several workers. The load test covers one lecture at a time.
- **Somebody who knows your email can block your sign-in for a few minutes** with wrong codes. People who are already signed in are not affected.
- **On the public test site all visitors share one lecturer account.** They can see, change and delete each other's courses and files.
- **Not tested:** real email and Zoom, an iPhone or a Mac (only the engine of Safari, on Linux, without a camera), a screen reader, and a real class. So we have no evidence about learning.
- **The permission tests find missing checks,** not every possible security problem.

## Accuracy of the review and the summary
On 30 and 31 December 2026, on the live site, with test accounts and with work and recordings that we wrote ourselves, so we knew every mistake in them. "Before" is one review of the whole work. "Now" is two reviews beside an independent solution (FR-142). Each number is the grade that the AI suggested and the lecturer sees.

| Work | What we expect | Before | Now, light model | Now, main model |
|---|---:|---:|---:|---:|
| Correct program | 100 | 100, 100, 100 | 100 | not run |
| Correct large program | 100 | 100, 100, 100 | 100, 100 | did not answer in time |
| Program with 6 planted faults | about 61 | 66, 71 | 69, 66 | 62 |
| Correct mathematics | 100 | 100, 100, 100 | 100, 100 | 100 |
| Mathematics with small mistakes | about 68 | 88, 88, 90 | 72, 66 | 67 |
| Mathematics with wrong answers | about 35 | 80, 84, 84 | 50, 58 | 42 |
| Mathematics, answers without the way | about 40 | 84, 40, 40 | 32, 32, 38 | did not answer |
| Large program with 4 functions that give wrong results | about 60 | 100, 100, 100 | **100, 100** | 60, 78, 60 |

- **The main model found all four wrong functions in each of three runs. The light model found none.** The lecturer sees which model wrote, and a warning when the two are far apart.
- **The free plan of Google gives the main model 20 requests a day for the whole site.** So it writes one review for each work, and the light model writes the solution and the second review. After about 20 works in a day, or when Google is busy, the light model writes both. We learned about this limit on 30 December, and do not know which model wrote the reviews of "Before".
- The code is still not run, and the lecturer is told so.
- The work is ours and there is little of it. This is not a measurement of a real class.

**The summary** (three recordings with computer voices, on the free plan):

| Recording | Before | Now |
|---|---|---|
| Hebrew, 4 minutes | Written in English. 4 details missing | In Hebrew, with clean headings and the 4 details. One term that the lecturer invented is wrong, because the transcript already heard it wrong |
| English, 4 minutes | Right facts. Our instructions in the headings | Right facts, clean headings. That an invented term will be in the exam is missing |
| English, 67 minutes | A full transcript and no summary | A summary after a wait of a minute, with 9 of the 10 planted announcements and rules. Written again from the transcript it kept only half of them. After we made it read the transcript in pieces: 10 and 9 |

- The first long summary held code that nobody said, from the memory of the model. Now such code is removed when the summary was written without the recording. The rule compares words, so it can miss some.
- In both short recordings a sentence that was covered by noise is not in the summary, and nothing says so.

## One trial with the real Gemini
This was before the changes of 30 December. The questions about counting, summaries and homework are different now.

On 25 December 2026, on the live site, with test accounts and material that we entered ourselves.

| What | Result |
|---|---|
| Syllabus: a scanned Hebrew PDF | The goal, 4 weeks, grade parts, book and office hour were on the course page. A parking notice and two advertisements were left out. About 32 seconds |
| Counting people: 6 public photos from the COCO dataset | People marked in the dataset → count: 13 → 13, 12 → 13, 11 → 15, 11 → 11, 9 → 9, 9 → 9. Up to about 90 seconds each |
| Practice: 3 questions from slides about stacks | 2 choice questions and 1 open question, all about the slides |
| Checking the open answer "I don't know" | "Not yet", with a hint and without the solution |
| Topics from 2 notes and 1 question | 1 topic, linked to the right slide |

On 28 December we also tried the practice chat on the live site (5 answers, 1 to 6 seconds each), 3 new questions (28 seconds) and 2 hints (6 and 8 seconds).

This shows that the connection works. It is not a measure of accuracy: the photos were not of our classroom, and each room had one angle. Notebook photos were not tried with the real service.
