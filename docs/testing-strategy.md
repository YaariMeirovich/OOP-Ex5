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
| Slides, Zoom | Real PDF, bad files, signature, repeated event. A real PPTX when LibreOffice is installed | [test_media.py](../tests/test_media.py), [test_pptx_real.py](../tests/test_pptx_real.py) |
| Summaries | Job stages, limits, the lecturer's text is not overwritten | [test_summaries.py](../tests/test_summaries.py) |
| Homework | Nothing visible before approval, revision, versions, limits, names removed, comparison | [test_assignments.py](../tests/test_assignments.py) |
| Gemini client | Retries, backup model, clear errors | [test_ai.py](../tests/test_ai.py) |
| Start of the app | Health page without secrets, requests from other sites | [test_smoke.py](../tests/test_smoke.py) |
| Preparation, plan | Totals from 3 students, no names, one open preparation, sources of the same course | [test_planning.py](../tests/test_planning.py) |
| Notes, practice | Only the writer, two tabs, search, no answer before it is solved | [test_study.py](../tests/test_study.py), [browser](../tests/browser/test_study.py) |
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

## Results
| Check | Result |
|---|---|
| Unit and API tests | 531 passed, 1 skipped (real PPTX conversion, needs LibreOffice) |
| Browser tests | 69 passed in each look: light, future and classic |
| Private routes checked for permissions | 90, found automatically. The rest are public on purpose, such as sign-in and the health check |
| GitHub Actions | Configured, but **no run seen yet**. So the PPTX conversion with a real file and the Docker image are not verified |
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

The test fails if one message, vote or check-in is missing, or if a result reaches a student before the voting closes. It does not measure Wi-Fi, slide download time or real phones.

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
| 6–7 | Upload slides, move, look back, return to live. Turn Wi-Fi off and on for one phone | The phone returns to the current slide, sometimes only after several seconds | Reload the page, then press "Live now" on the course card. Deck does not load: use the slides of lecture 1 |
| 7–9 | On the plan card of the lecture press "Ask a concept question", so the result returns to the topic: "A phone misses two updates and reconnects. Which slide should appear?" Vote, discuss, vote again, close | Students see no results until the end | Vote from the second browser |
| 9–10 | Back to the topic: result next to it, tick "covered". Switch to Hebrew | The circle is closed. Limits: QR is not proof, AI not tested here | Screenshots |

**Text for the concept question** (copy it, minute 7–9). Correct answer: the third.
```text
A phone misses two updates and reconnects. Which slide should appear?
The slide where it stopped
The first slide it missed
The slide the class is on now
```
This is the tightest part. If time is short, give the discussion only 20 seconds, or skip the second vote and close.

**If there is time or a question:** join request, homework revision, notes, practice.
**Do not show live:** Gemini, Zoom, PPTX. Say that they are optional. Gemini and Zoom were not tested with the real services in this project.

## Known limits
- Chromium only. Safari and Firefox were not tested automatically.
- The filmed code and the phone-size window are not a real phone. Real phones need the manual check above.
- No test with real students, so we have no evidence about learning.
- Gemini's accuracy for counting or grading was not measured in this project.
- The load test covers one lecture. Several full lectures at the same time were not tested.
- A test of all routes finds missing permission checks, not every possible security problem.
