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

Every push is also checked with `ruff check .` for unused and unknown names, risky patterns and long lines.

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
| Problems found in reviews | One test for each problem that was proved | [regressions](../../tests/test_regressions.py), [second look](../../tests/test_second_look.py), [third look](../../tests/test_third_look.py) | [review_fixes](../../tests/browser/test_review_fixes.py), [student_details](../../tests/browser/test_student_details.py), [polish](../../tests/browser/test_polish.py) |
| Documents | Every link opens, and every requirement leads to a test that exists | [docs](../../tests/test_docs.py) |  |

## Bugs we found and fixed (with a test)
Almost every bug that was proved got a test; two drawing bugs were checked by eye. Eight examples, and [the full list](../history/bugs-found.md):

| Bug | Found in | Test |
|---|---|---|
| Any student could read the current QR code from the server and check in from home | Ex2 | `test_student_never_receives_the_code` |
| The server trusted the email in the URL, so one student could act as another | Ex2 | `test_client_cannot_choose_an_identity` |
| One frozen phone delayed the updates of the whole class | This project | `test_slow_phone_does_not_delay_the_class` |
| A second lecturer tab replaced an approved grade without a warning | Review | `test_second_tab_cannot_replace_an_approved_grade` |
| A tiny Word file could keep the processor busy, and files were read before checking who sends them | Security review | `test_docx_text_and_a_tiny_bomb`<br>`test_large_body_is_refused_before_sign_in` |
| An unsaved summary was lost, and the next lecturer on the same computer saw a half-written assignment | Simulated class | `test_typed_text_waits_for_its_owner_only` |
| In Firefox a Hebrew sentence that changed during the lecture was drawn backwards | First run in Firefox | `test_the_way_firefox_gets_its_hebrew_translates_the_whole_page_too` checks our side. The drawing itself was checked by eye |
| When one student of the course had no name yet, the import gave them the work of every line with an empty cell | Reading the code | `test_an_empty_cell_is_not_a_student_without_a_name` |

## Results
| Check | Last result |
|---|---|
| Unit and API tests | **1109 of 1109 passed** on 2 January 2027 (Linux, Python 3.13) |
| Browser tests | 529 tests. On 1 January 2027 GitHub ran the 470 of version `1e50bc7`: all passed in the light look, and in each of the other two looks 462 passed and 8 were skipped. GitHub runs all of them again on every push |
| Firefox and Safari | On 31 December 2026 a script opened the main screens in Firefox 162 and in WebKitGTK 2.52, the engine of Safari, in Hebrew and in the three looks. A lecturer and a student in two different browsers held one lecture: sign-in, check-in by code, slides, a poll, a question and the projector. Later runs covered homework with a grade and a revision, a summary, the practice chat and both cameras (with a drawn picture instead of a real camera). The three faults that it found are fixed ([the list of bugs](../history/bugs-found.md)) |
| Load test, 100 students | **Pass**, nothing lost ([times](#load-test)) |
| Public site | On 25 December we uploaded slides, a syllabus and homework with test accounts, handed in a file and deleted it all |
| Real Gemini | [One small trial](ai-accuracy.md#one-trial-with-the-real-gemini) on 25 December |
| Import from GitHub | On 30 December one public repository was really downloaded and became a submission |
| Homework review, transcript and summary with the real Gemini | [Measured](ai-accuracy.md) on 30 December and 31 December, with work and recordings that we wrote |
| The new photo count with the real Gemini | **Not done yet** |
| Real phones on the class network | **Not done yet** |
| Guided photo with a real phone or class | **Not done yet** |
| Admin portal with a real code on the live site | **Not done yet** |

Nine browser tests once failed now and then on slow computers. [The reason of each one and what we changed](../history/bugs-found.md#browser-tests-that-failed-now-and-then).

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

## Accuracy of the AI
Measured on 30 and 31 December 2026 with work and recordings that we wrote ourselves, so we knew every mistake in them. [All numbers](ai-accuracy.md).

- **Homework review:** the main model found all four wrong functions of a large program in each of three runs, and the light model found none. So the lecturer sees which model wrote, and a warning when two reviews are far apart.
- **Summary:** 9 or 10 of the 10 announcements that we planted in a lecture of 67 minutes reached the summary.
- This is not a measurement of a real class.
