# Testing Strategy

## How we test
| Level | What | How |
|---|---|---|
| Unit and API | Logic, permissions, errors, parallel requests and saved data, with a real temporary database | `pytest`, FastAPI `TestClient` |
| Browser | The real page in Chromium: English and Hebrew, desktop and phone size, the QR read from the screen | Playwright, zxing-cpp |
| Load | 100 students in one lecture over real HTTP and WebSocket | `tools/load_test.py` |
| Manual | Real phones and a projector | [10-minute demo](../guides/demo-script.md), checklists of [SmartScan](../smartscan/how-it-works.md#check-on-a-real-phone) and the [admin portal](../guides/admin-portal.md#check-by-hand-after-a-deployment) |

```bash
pytest -q --ignore=tests/browser    # unit and API
pytest -q tests/browser             # browser. TEST_THEME=light, future or classic
python manage.py load-test
```

**Email, Gemini and Zoom are simulated, so a green test says that our side works, not that the real service was tried.** The test with a real PPTX is skipped on a computer without LibreOffice.

GitHub Actions runs all of this on every push to `main`, with the browser tests in the three looks, and builds and starts the Docker image. [See the runs](https://github.com/YaariMeirovich/OOP-Ex5/actions).

## Tests per area
| Area | What we check | API tests | Browser tests |
|---|---|---|---|
| Sign-in and courses | A code works once, for 5 minutes and 5 tries. Joining, approval, invitation links | [auth](../../tests/test_auth.py), [courses](../../tests/test_courses.py), [course_links](../../tests/test_course_links.py) | [email_codes](../../tests/browser/test_email_codes.py), [course_link](../../tests/browser/test_course_link.py) |
| Permissions and limits | Every private route as signed-out, as an outsider and as another lecturer. Large files, private words in the log | [permissions](../../tests/test_permissions.py), [security](../../tests/test_security.py), [limits](../../tests/test_limits.py) |  |
| Attendance | Code time, duplicates, headcount, mismatch, restart, Excel. Home, late, without a phone | [attendance](../../tests/test_attendance.py), [exceptions](../../tests/test_exceptions.py) | [work](../../tests/browser/test_work.py), [connected](../../tests/browser/test_connected.py) |
| Photo estimate | Photo counts are never added together. Consent, metadata removed, bad AI answers | [count](../../tests/test_count.py), [evaluate_counts](../../tests/test_evaluate_counts.py) |  |
| SmartScan | Guiding, the detector, the window and the sending, on a drawn classroom | [smartscan_server](../../tests/test_smartscan_server.py) | [smartscan](../../tests/browser/test_smartscan.py), [smartscan_engine](../../tests/browser/test_smartscan_engine.py), [smartscan_detector](../../tests/browser/test_smartscan_detector.py) |
| Live lecture | Slides, reconnect, frozen phone, projector without names, lectures in preparation | [live](../../tests/test_live.py), [hub](../../tests/test_hub.py), [drafts](../../tests/test_drafts.py) | [core](../../tests/browser/test_core.py), [drafts](../../tests/browser/test_drafts.py) |
| Slides and Zoom | Real PDF, bad files, a real PPTX, signed Zoom events | [media](../../tests/test_media.py), [pptx_real](../../tests/test_pptx_real.py) |  |
| Questions and polls | "Me too", two rounds, results only after a vote | [discussion](../../tests/test_discussion.py) | [learning](../../tests/browser/test_learning.py) |
| After class | What was not understood, without names. Summaries | [unclear](../../tests/test_unclear.py), [summaries](../../tests/test_summaries.py) | [after_class](../../tests/browser/test_after_class.py), [course_tools](../../tests/browser/test_course_tools.py) |
| Homework | Nothing visible before approval and the due date, revisions, late work, names removed, updates by email | [assignments](../../tests/test_assignments.py), [deadlines](../../tests/test_deadlines.py) | [class_notes](../../tests/browser/test_class_notes.py), [work](../../tests/browser/test_work.py), [everyday](../../tests/browser/test_everyday.py) |
| Practice and course page | Each kind of answer, hints, private chat, a page from a syllabus | [practice](../../tests/test_practice.py), [tutor](../../tests/test_tutor.py), [course_page](../../tests/test_course_page.py) | [practice_topics](../../tests/browser/test_practice_topics.py), [practice_chat](../../tests/browser/test_practice_chat.py) |
| Gemini client | Retries, backup model, clear errors | [ai](../../tests/test_ai.py) |  |
| Public site and demo | Settings, daily limits, test accounts, the ready example in both languages | [hosting](../../tests/test_hosting.py), [public_instructor](../../tests/test_public_instructor.py), [smoke](../../tests/test_smoke.py), [demo](../../tests/test_demo.py), [example](../../tests/test_example.py), [example_hebrew](../../tests/test_example_hebrew.py) | [invite](../../tests/browser/test_invite.py), [hebrew_demo](../../tests/browser/test_hebrew_demo.py) |
| Admin portal and membership files | Access, institutions, people, CSV import, a restart | [admin_access](../../tests/test_admin_access.py), [admin_portal](../../tests/test_admin_portal.py), [admin_import](../../tests/test_admin_import.py), [members](../../tests/test_members.py) | [admin](../../tests/browser/test_admin.py) |
| Tour, help and look | Every stop and every **?**, three looks, nine widths, keyboard, less motion | [tour](../../tests/test_tour.py), [theme](../../tests/test_theme.py) | [tour](../../tests/browser/test_tour.py), [area_help](../../tests/browser/test_area_help.py), [top_bar](../../tests/browser/test_top_bar.py), [access](../../tests/browser/test_access.py), [motion](../../tests/browser/test_motion.py) |
| Problems found in reviews | One test for each problem that was proved | [regressions](../../tests/test_regressions.py) | [review_fixes](../../tests/browser/test_review_fixes.py), [student_details](../../tests/browser/test_student_details.py) |

## Bugs we found and fixed (with a test)
These are the 20 most instructive ones. The others are in the tests. "Simulated class", "Simulated users" and the reviewers are AI agents, not real people ([their review](../history/feature-selection.md#review-by-simulated-users)).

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

## Results
| Check | Last result |
|---|---|
| Unit and API tests | **827 of 827 passed** on 29 December 2026 (Linux, Python 3.14) |
| Browser tests | **No failures** in our run of 28 December 2026 (Linux, Python 3.13). Light look: 420 passed. Future and classic: 414 passed and 6 skipped in each, because they test a bar that only the light look has |
| Load test, 100 students | **Pass**, nothing lost ([times](#load-test)) |
| Public site | On 25 December we uploaded slides, a syllabus and homework with test accounts, handed in a file and deleted it all |
| Real Gemini | [One small trial](#one-trial-with-the-real-gemini) on 25 December |
| Real phones on the class network | **Not done yet** |
| SmartScan with a real phone or class | **Not done yet** |
| Admin portal with a real code on the live site | **Not done yet** |

**Five browser tests sometimes fail.** Each one also passed in other runs of the same tests:

| Test | What we saw |
|---|---|
| `test_after_class_the_desk_opens_at_its_top` | The page sometimes ends a few pixels from its top. Not repaired yet |
| `test_scanner_in_the_page_reads_the_board` | Alone it failed in 2 of 18 runs |
| `test_little_motion_and_a_window_that_changes` | Failed once, and then passed 6 of 6 times alone |
| `test_a_clicker_moves_the_slides_on_the_page_of_the_lecturer` | Failed once on GitHub on 29 December, in the classic look only |
| `test_picture_of_the_qr_checks_in` | Failed once on GitHub on 29 December, in the future look only |

### Load test
100 students, one worker, server and clients on one computer: the version of 24 December, Windows, Python 3.14, 16 logical processors. Times are in milliseconds.

| Event | Median | p95 | Maximum |
|---|---:|---:|---:|
| Slide change on every phone | 117 | 119 | 119 |
| Poll appears | 109 | 112 | 112 |
| All votes of round 1 on every phone | 1194 | 1196 | 1196 |
| All votes of round 2 on every phone | 790 | 791 | 791 |
| QR check-in request | 245 | 424 | 473 |
| Reconnected with the current state | 253 | 255 | 255 |

It also passed on Linux with 4 processors, with slower votes (median 1300 and 1644) and check-ins (556). The test fails if one message, vote or check-in is missing, or if a result reaches a student too early. It does not measure Wi-Fi or real phones.

## Known limits
- **The QR does not prove presence.** A code works for up to 20 seconds, and a student in the room can send it to a friend. That is why the lecturer counts the room.
- **The count compares numbers, not names.** One check-in for an absent friend and one present student who did not scan cancel each other.
- **Attendance from home is declared, not verified.**
- **Photo counts are an estimate.** We do not know if several angles or SmartScan make it better. [The plan to measure it](../smartscan/evaluation.md).
- **"Names are not shown" is not full anonymity.** In a very small class the lecturer can guess who marked a slide. [What the server keeps](srs.md#4-privacy-what-is-kept).
- **One worker and SQLite.** Enough for a class, not for a whole university. Do not start several workers. The load test covers one lecture at a time.
- **Somebody who knows your email can block your sign-in for a few minutes** with wrong codes. People who are already signed in are not affected.
- **On the public test site all visitors share one lecturer account.** They can see, change and delete each other's courses and files.
- **Not tested:** real email and Zoom, Safari and Firefox, a screen reader, and a real class. So we have no evidence about learning.
- **The permission tests find missing checks,** not every possible security problem.

## One trial with the real Gemini
On 25 December 2026, on the live site, with test accounts and material that we entered ourselves.

| What | Result |
|---|---|
| Syllabus: a scanned Hebrew PDF | The goal, 4 weeks, grade parts, book and office hour were on the course page. A parking notice and two advertisements were left out. About 32 seconds |
| Counting people: 6 public photos from the COCO dataset | People marked in the dataset → count: 13 → 13, 12 → 13, 11 → 15, 11 → 11, 9 → 9, 9 → 9. Up to about 90 seconds each |
| Practice: 3 questions from slides about stacks | 2 choice questions and 1 open question, all about the slides |
| Checking the open answer "I don't know" | "Not yet", with a hint and without the solution |
| Topics from 2 notes and 1 question | 1 topic, linked to the right slide |

On 28 December we also tried the practice chat on the live site (5 answers, 1 to 6 seconds each), 3 new questions (28 seconds) and 2 hints (6 and 8 seconds).

This shows that the connection works. It is not a measure of accuracy: the photos were not of our classroom, and each room had one angle. Notebook photos, homework review and video summary were not tried with the real service.
