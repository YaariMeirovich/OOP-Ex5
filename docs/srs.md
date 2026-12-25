# Software Requirements Specification (SRS)

## 1. Introduction
SmartClass Live is a web app for lecturers and students. It covers preparation, attendance, a live lecture with slides, questions, polls, practice, homework and planning the next class. It continues the Ex2 website.

**Users**
- **Lecturer** – owns courses, runs lectures, approves attendance, join requests and grades, chooses topics for the next class.
- **Student** – belongs to courses, prepares, checks in, asks, votes, takes notes, practises, submits homework.
- **Projector** – a window the lecturer opens for the class. It shows no personal data.

**Priority:** M = must have, S = should have, C = could have (optional service).
**New:** ● = new in this project, ◐ = existed in Ex2 and changed, blank = as in Ex2.

Test names are in the `tests` folder. "Browser" means the browser tests in `tests/browser`.

## 2. Functional requirements

### Sign-in and courses
| ID | Requirement | P | New | Verified by |
|---|---|---|---|---|
| FR-1 | Sign in with an institutional email and an 8-digit code. The code is valid for 5 minutes, works once, and stops after 5 wrong tries. | M | ◐ | `test_sign_in_and_single_use`, `test_five_wrong_guesses_cancel_the_code`, `test_code_expires` |
| FR-2 | At most one new code per email per minute. After a successful sign-in, a new code can be requested at once. The answer is the same for registered and unregistered emails. | M | ● | `test_one_code_a_minute`, `test_unregistered_email_gets_the_same_answers` |
| FR-3 | Outside demo mode the code is sent by email and never appears in the browser. | M | ● | `test_real_mode_emails_the_code_and_marks_the_cookie_secure` (simulated mail) |
| FR-4 | Every request takes the user from a signed session. Sign-out ends that session on the server and closes its live screens. | M | ● | `test_forged_and_expired_tokens`, `test_client_cannot_choose_an_identity`, `test_logout_closes_every_window_of_that_login_only` |
| FR-5 | Users, courses and enrollments are imported from a CSV file. A bad row cancels the import. | M | ● | `test_import_merges_and_can_be_repeated`, `test_one_bad_row_cancels_the_whole_import` |
| FR-6 | A lecturer creates, renames and deletes courses. Each course gets a unique ID. | M | | `test_create_course_generates_unique_ids`, `test_delete_course_removes_everything` |
| FR-7 | A course code only creates a join request. It gives no access until the lecturer approves. A declined student cannot ask again, but the lecturer can add them. | M | ◐ | `test_course_id_only_creates_a_request`, `test_declined_student_cannot_ask_again_but_can_be_added`, `test_outsider_who_guessed_the_course_id_gets_nothing` |
| FR-8 | The lecturer adds registered students and removes students. A removed student loses the live screen. | S | ◐ | `test_lecturer_adds_and_removes_a_student`, `test_removed_student_is_disconnected` |
| FR-9 | One live lecture per course. The lecturer can rename it, end it, and delete it after it ended. | M | | `test_parallel_starts_open_one_lecture`, `test_delete_past_lecture_with_its_data` |

### Who can enter, and the public test site
| ID | Requirement | P | New | Verified by |
|---|---|---|---|---|
| FR-10 | The people of the institution are kept in two CSV files, lecturers and students. A preview shows every change before it is applied, on this computer or on a server over HTTPS with a secret key. | M | ● | `test_preview_changes_nothing_and_apply_adds`, `test_the_largest_list_fits_and_strangers_send_nothing` |
| FR-11 | A person removed from the files cannot sign in, and open screens and photo links stop. All history stays, and putting the person back opens the account again. | M | ● | `test_removed_person_is_switched_off_and_keeps_history`, `test_photo_link_ends_when_the_lecturer_is_switched_off` |
| FR-12 | Optional: a new person with a real email can become a student after typing the code. The student is in no course until a lecturer approves. | C | ● | `tests/test_hosting.py` |
| FR-13 | Sign-in emails have a daily limit. People outside the lists can use at most half of it. | S | ● | `test_self_made_accounts_do_not_use_up_the_mail_of_the_institution` |
| FR-14 | Optional: visitors open fictional test accounts, a lecturer and five students, without a code. They create, change and delete their own courses, lectures and homework. The sample course stays as it is. No real data, uploads, AI or Zoom, and limited amounts. | S | ● | `tests/test_public_instructor.py`, `test_parallel_requests_do_not_overfill_a_public_room` |
| FR-15 | The demo and the public test course open with two finished lectures that show one topic from start to end. The demo can start with the same course in Hebrew. | S | ● | `tests/test_example.py`, `tests/test_example_hebrew.py`, browser |
| FR-16 | When a second tab signs in with another account, the first tab stops and explains why. | S | ● | Browser: `test_another_account_in_a_second_tab_stops_the_first` |
| FR-17 | One command switches the look (light, future or the classic Ex2 look) while the server runs. | C | ● | `test_theme.py`, browser |

The numbers show the order in which requirements were added, so a newer number can stand in an earlier group.

### Prepare
| ID | Requirement | P | New | Verified by |
|---|---|---|---|---|
| FR-18 | The lecturer writes one open preparation per course: a goal, an HTTPS link and up to 4 topics. Topics cannot change after the first answer. | S | ● | `test_prep_reaches_students_once_and_only_an_open_one_can_be_answered`, `test_topics_are_fixed_after_the_first_answer`, `test_bad_links_are_refused` |
| FR-19 | A student ticks the topics where they need help and can change the answer until the lecture starts. The lecturer sees totals from 3 answers up, without names. | S | ● | `test_totals_hide_small_groups_and_a_removal_reveals_nothing`, `test_parallel_answers_of_one_student_count_once` |
| FR-20 | Starting a lecture closes the open preparation and links it to that lecture. | S | ● | `test_a_lecture_takes_the_open_prep` |
| FR-21 | The student's course page starts with "next steps": live lecture, preparation, homework, revision, answers to confirm, practice, and one line for own questions of ended lectures that nobody answered yet. Only own data, no percentage, rank or class average. | S | ● | `test_steps_in_order_with_only_my_own_data`, `test_one_step_for_my_questions_that_nobody_answered` |
| FR-69 | The lecturer writes the parts of the next class in order: talk, task, question or break, each with minutes. Up to 8, and only the lecturer sees them before they start. | S | ● | `test_editing_ordering_and_the_limit`, `test_students_and_the_projector_never_see_what_comes_next` |

### Attend
| ID | Requirement | P | New | Verified by |
|---|---|---|---|---|
| FR-22 | The QR changes every 10 seconds. Only the lecturer can read the code from the server. | M | ◐ | `test_student_never_receives_the_code`, `test_qr_payload` |
| FR-23 | The current and the previous code are accepted, so a code works for at most 20 seconds and only for its own lecture. | M | ◐ | `test_code_is_valid_for_its_slot_and_the_next`, `test_code_of_another_lecture_is_refused` |
| FR-24 | A student checks in with the phone camera link, the in-page scanner, a picture of the QR, or the typed digits. | M | ◐ | Browser: `test_check_in_with_the_code_on_the_board`, `test_picture_of_the_qr_checks_in`, `test_scanner_in_the_page_reads_the_board`. A real phone: not yet |
| FR-25 | Only enrolled students, once per lecture. Scanning again is a success message with the original time. | M | ◐ | `test_who_cannot_check_in`, `test_parallel_scans_make_one_row`, `test_already_checked_in_is_success_even_later` |
| FR-26 | Every check-in problem shows one message and one next step. | S | ● | `test_every_check_in_problem_has_one_next_step`. Error codes: `test_pause_and_reopen`, `test_who_cannot_check_in` |
| FR-27 | The lecturer sees the number and the list of check-ins live. | M | | `test_live_state_lists_everyone_newest_first`, `test_changes_reach_live_screens` |
| FR-28 | The lecturer types a headcount. This locks check-in and is the only number compared with the check-ins. | M | ◐ | `test_headcount_locks_check_in`, `test_crosscheck` |
| FR-29 | More check-ins than people: restart, count again, or approve with the difference recorded. No headcount also needs an explicit choice, and is shown as "approved without a headcount", never as a difference. | M | ◐ | `test_more_check_ins_than_people_needs_an_explicit_choice`, `test_missing_headcount_needs_an_explicit_choice` |
| FR-30 | After approval, download Excel or CSV with every course student: name, email, time, Present / Absent. The file is in the language of the page. | M | ◐ | `test_report_has_the_whole_roster`, `test_report_neutralises_formulas`, `test_report_keeps_hebrew_and_drops_control_characters`, `test_hebrew_files_have_no_english_words_of_ours` |
| FR-31 | Optional: 1–3 photos of the **same whole** room (front, left side, right side). One estimate per photo, with median and range. They are never added together and never become the headcount. | C | ◐ | `test_counts_are_never_added_and_never_become_the_headcount`, `test_estimate_does_not_replace_a_headcount` |
| FR-32 | When the photos differ a lot, the app asks to count by hand. A typed number outside the photo range asks "save anyway?" and never blocks. | C | ● | `test_photos_that_disagree` (warning). "Save anyway?": `test_number_outside_the_photo_range_asks_first` |
| FR-33 | Photos need confirmed consent. They can be sent from the lecturer's phone with a link that works only for this lecture and stops at approval. | C | ◐ | `test_consent_is_required`, `test_phone_link_belongs_to_one_lecture`, `test_phone_link_dies_with_the_round` |
| FR-70 | A student at home types the 4-digit number that the lecturer says in the call. The lecturer accepts or declines each request. The report says "Home, declared", and people at home are never compared with the headcount. | S | ● | `test_a_student_at_home_asks_and_the_lecturer_decides`, `test_home_is_never_compared_with_the_headcount` |
| FR-71 | The lecturer adds a student who has no working phone or came late, also after the approval. No phone counts as a person in the room. A late student can only explain a higher headcount. | S | ● | `test_no_phone_counts_in_the_room_and_late_does_not`, `test_a_late_student_explains_a_higher_count_and_nothing_else` |
| FR-72 | The approval saves who was in the course. The report says where each student was and what the lecturer added, and one Excel file covers all approved lectures. | S | ● | `test_course_file_has_every_approved_lecture`, `test_the_reports_say_where_and_why` |
| FR-73 | Opening check-in again needs a new headcount. A student who asked from home and then scanned stays visible to the lecturer. | S | ● | `test_opening_check_in_again_needs_a_new_count`, `test_the_report_says_that_a_student_asked_from_home_and_then_scanned` |

### Follow
| ID | Requirement | P | New | Verified by |
|---|---|---|---|---|
| FR-34 | Open lecture screens update by WebSocket. Other pages refresh every 5 seconds. After a disconnect they reconnect and receive the full current state, and the message about the lost connection goes away. | M | ● | `test_slide_sync_and_reconnect`, `tools/load_test.py` |
| FR-35 | The lecturer uploads one PDF or PPTX per lecture (20 MB, 100 slides). Phones follow the lecturer's slide. | M | ● | `test_upload_slides`, `test_real_pdf_and_failed_upload`, `test_pptx` (simulated converter) |
| FR-36 | During the lecture a student can look back at slides already shown and return to live with one tap. Slides not shown yet are refused by the server. All slides open after class. | S | ● | `test_students_cannot_look_ahead_during_the_lecture` |
| FR-37 | The projector window shows the slide, QR, check-in count and poll. It receives no names, emails, comments or questions. | M | ● | `test_projector_shows_no_personal_or_forum_content` |
| FR-38 | A student can press "I'm lost". The lecturer sees only a number, and it clears when the slide changes. | S | ● | `test_lost_is_an_anonymous_count`, `test_late_tap_is_not_credited_to_the_next_slide` |
| FR-39 | For a lecture with slides, the highest "I'm lost" number of a slide is kept for the lecturer, only from 3 students up. The student is told before pressing. | S | ● | `test_lost_peak_is_remembered_for_the_lecturer`, `test_lost_without_slides_stores_nothing` |
| FR-40 | A student writes private notes and bookmarks per slide, searches them in the course and exports them. No lecturer route returns them. Two open tabs cannot silently overwrite each other. | S | ● | `test_study.py`, browser: `test_two_tabs_keep_both_texts`, `test_draft_stays_with_its_slide_during_class_and_a_restart` |
| FR-74 | During the lecture one button starts the next part. A task or a break shows one instruction and one clock on the lecturer's page, phones and projector, and a question opens its vote. A question that was made from a plan topic is linked to it, also when its text changed. Otherwise only the same text links it: the name of exactly one open topic, or the question that its slide had before. A reload or a lost connection returns to the same state. | S | ● | `test_one_clock_for_every_screen`, `test_a_question_part_checks_the_open_topic_with_the_same_text`, `test_starting_the_next_part_ends_the_one_before`, browser: `test_the_plan_runs_the_lecture_on_every_screen` |
| FR-75 | During a task students press "I'm done", "Need more time" or "I'm stuck". The lecturer sees totals, only from 3 students. | S | ● | `test_signals_are_totals_from_three_students` |
| FR-76 | Parts that were not reached move to the next class or are left out. After class both roles see what the class did, with links to the slide and the question. A part that moved is shown to the lecturer only, because its question will be asked next time. When a part that was made from a topic ends, the lecturer is asked if the topic was covered. | S | ● | `test_what_was_not_reached_moves_or_is_dropped`, browser: `test_a_part_that_ends_asks_if_its_topic_was_covered` |
| FR-77 | A student sees where to continue: slides that were not opened, new answers since the last visit, and practice, each with a link to the exact place. This also works after a missed lecture, and during class after a lost connection. | S | ● | `tests/test_resume.py`, browser: `test_continue_from_the_first_slide_that_was_not_opened` |
| FR-82 | "Worth another look": after class a student sees the slides that were not clear, with every reason: the last vote was wrong, a bookmark, an open practice question, or "I'm lost" pressed on this device. The student opens the slide, tries its question again without the lecturer's approval, and says "Clear now" (with Undo) or "Not yet". Only finished lectures, no total for anybody, and an old tab changes nothing. | S | ● | `test_another_look.py`, browser: `test_the_question_again_the_slide_and_back`, `test_an_old_tab_loads_the_list_again` |
| FR-83 | The "I'm lost" mark of a student is kept only on the device, for the list above. It is saved when the server accepted the press, or when there was no connection, and then it is never sent later. Clearing it, or trying the question of such a slide again, sends no request, and signing out deletes it. | S | ● | Browser: `test_a_press_stays_on_the_phone_and_clearing_it_sends_nothing`, `test_a_press_without_a_connection_is_kept_and_never_sent_later`, `test_signing_out_deletes_the_marks_and_another_account_never_sees_them` |
| FR-84 | On an open row of the list a student can ask to go over the slide in class. Only this button sends it, once per slide, and never the reason. The student can take it back, and "Clear now" takes it back too. | S | ● | `test_who_may_ask_and_when`, `test_clear_now_takes_the_request_back_and_undo_does_not_send_it`. Browser: `test_a_request_is_taken_back_by_its_button_and_by_clear_now` |

### Questions
| ID | Requirement | P | New | Verified by |
|---|---|---|---|---|
| FR-41 | Members ask and reply during and after the lecture. A question can belong to a slide. | M | ◐ | `test_question_slide_is_validated_and_defaults_to_the_current_one`, `test_forum_shows_names_but_no_emails` |
| FR-42 | The asker marks an answer "Got it" or "Still unclear". No mark is shown as "Not confirmed". A new reply clears the mark. | S | ● | `test_only_the_asker_confirms_and_a_new_answer_resets_it` |
| FR-43 | The lecturer can filter open questions (unanswered or still unclear), grouped by slide. | S | ● | `test_lecturer_filters_open_questions` |
| FR-44 | A student can press "Me too" on a classmate's question. Everyone sees the number and nobody sees who. | S | ● | `test_me_too_counts_each_student_once`, `test_me_too_never_names_the_supporter`, `test_me_too_is_for_other_enrolled_students` |
| FR-45 | After class a heatmap shows how many questions each slide got and how many are open. | S | ● | `test_heatmap` |
| FR-78 | "Save for follow-up" keeps a question open until everybody can read an answer. The promise comes back when the lecture ends and on the course page. It has no score and no "late" label. | S | ● | `test_promises.py`, browser: `test_a_promised_answer_comes_back_until_it_is_written` |

### Polls and practice
| ID | Requirement | P | New | Verified by |
|---|---|---|---|---|
| FR-46 | Polls with 2–12 options, single or multiple choice, comments, live results. | M | | `test_ordinary_poll`, `test_multiple_choice_toggles`, `test_poll_comments` |
| FR-47 | A live poll closes with the lecture. A poll on a past lecture has a time limit. | M | | `test_close_ends_live_polls_and_keeps_timed_ones`, `test_poll_after_the_lecture_has_a_deadline` |
| FR-48 | Concept question: vote, discuss, vote again. One vote per student in each round. Afterwards both rounds are shown with the number of voters. | S | ● | `test_parallel_votes_count_once_per_student_and_round`, `test_concept_poll_hides_results_until_closed` |
| FR-49 | Until a concept question closes, students and the projector receive no results and no correct answer from any route. | M | ● | `test_concept_results_do_not_leak_through_any_screen`, `tools/load_test.py` |
| FR-50 | The lecturer can approve a closed concept question for practice, with an explanation. A student can try again, and a wrong answer links to the slide. The answer is sent only after it is solved, or revealed after a wrong try. | S | ● | `test_answer_leaves_the_server_only_when_solved_or_asked_for`, browser: `test_missed_question_to_its_slide_and_back_until_solved` |
| FR-79 | After two rounds the lecturer sees how the answers of the same students changed, with groups only from 5 students. | S | ● | `test_movement_shows_what_equal_totals_hide` |
| FR-80 | "Check this slide": when 3 students are lost on the current slide, the lecturer asks one question about it, new or from the plan, with a marked answer. The first vote closes without the answer, the lecturer explains, and the class votes again. The result compares only students who voted twice, from 3 up. The number of lost students is shown separately. The lecturer then marks the slide as clear or brings it back next class. A later "clear" in the same lecture removes the topic from the plan, unless the lecturer edited it or asked about it. A check and a part of the class plan never run together. A slide without a decision stays in the panel. | S | ● | `test_slide_check.py`, browser: `test_an_undecided_slide_stays_reachable`, `test_the_projector_shows_every_answer_beside_the_code`, `test_from_lost_to_clear`, `test_a_question_of_the_plan_a_reload_and_the_other_tabs`, `test_problems_keep_the_text_and_say_what_to_do` |
| FR-81 | In a live lecture a concept question (asked freely, from the class plan or about a slide) is the only open vote. A second one is refused with a clear message, also from two windows at once. | S | ● | `test_a_check_and_other_votes_are_never_open_together`, `test_two_windows_open_one_vote`, `test_an_ad_hoc_and_a_planned_question_race_for_one_place` |

### Improve: homework
| ID | Requirement | P | New | Verified by |
|---|---|---|---|---|
| FR-51 | The lecturer creates, edits and deletes assignments with an optional file and rubric. | M | | `test_brief_file_rubric_edit_and_download`, `test_delete_removes_rows_files_and_old_notifications` |
| FR-52 | A student submits up to 10 files (50 MB). | M | | `test_upload_limits`, `test_several_files_are_zipped` |
| FR-53 | Gemini suggests a review and a grade. The lecturer can also write feedback, with or without AI. The student sees none of it before the lecturer approves, in any route. | M | ◐ | `test_student_sees_nothing_before_approval_in_any_route`, `test_lecturer_feedback_reaches_only_its_student_after_approval` |
| FR-54 | The lecturer cannot approve a version that changed after they opened it. | S | ● | `test_approval_of_something_the_lecturer_did_not_see_is_refused` |
| FR-55 | With the approval the lecturer can ask for a revision: 1–5 checklist items and an optional date. The student ticks items, writes what changed and submits again. The earlier approved grade stays until the new one is approved. | S | ● | `test_revision_from_request_to_approval_without_ai`, `test_bad_revision_requests`, `test_grade_needs_the_version_and_a_newer_upload_wins` |
| FR-56 | The lecturer sees the old and new version, with a text comparison when both have text. | S | ● | `test_compare_needs_two_versions_and_text` |
| FR-57 | Approved reviews appear in the class feedback without name or grade. | M | | `test_names_and_emails_do_not_reach_gemini_or_classmates` |
| FR-58 | The lecturer compares submissions. Text overlap is shown as a hint, not as proof of copying. | M | | `test_comparison`, `test_ai_comparison_without_key` |

### Plan the next class
| ID | Requirement | P | New | Verified by |
|---|---|---|---|---|
| FR-59 | The lecturer gets suggested topics from the last 5 ended lectures: open questions, concept questions under 70% correct, lost slides, preparation needs, practice. Each number is shown with its base, and different kinds are never mixed into one score. | S | ● | `test_poll_is_suggested_below_70_percent_from_3_voters`, `test_only_the_last_five_ended_lectures_interleaved_and_at_most_12`, `test_no_names_in_any_lecturer_payload` |
| FR-60 | The lecturer adds a topic to the plan, edits its wording and ticks it when covered. Topics can start the next preparation, after the lecturer reads and edits the text. | S | ● | `test_plan_item_lifecycle`, `test_a_source_must_exist_in_this_course` |
| FR-61 | Open plan topics appear for the lecturer during the next lecture, and a concept question can be linked to a topic. The result then appears next to the topic. It is never called an improvement. | S | ● | `test_before_and_now_come_from_the_question_asked_from_the_plan` |
| FR-62 | A student sees that a topic from a preparation came back in class, with a link to that lecture. Other topics of the plan stay private. | S | ● | `test_a_student_sees_that_a_shared_topic_came_back_and_nothing_else_of_the_plan` |
| FR-85 | When 3 or more students ask, the slide appears in the suggestions with that number. If the slide is already suggested, the number joins that row. Below 3 nothing is shown. This works for every finished lecture. The next class page shows it at the top. When the lecturer covers the topic, the students who asked read "The class went back to this", and only new requests count. A student reads "Planned for the next class" only if the topic is in the preparation. One press adds a topic to the parts of the class. After the class went back to a slide, the student's list asks "Is it clear now?". | S | ● | `test_nothing_below_three_and_each_student_counts_once`, `test_requests_join_the_row_of_the_same_slide`, `test_planned_is_told_only_when_the_topic_is_in_the_preparation`, `test_a_covered_topic_comes_back_only_after_three_new_requests`, `test_whoever_asked_learns_that_the_class_went_back_also_when_the_topic_was_not_shared`. Browser: `test_from_the_third_request_to_the_plan_and_back`, `test_after_the_class_went_back_to_it_the_student_says_if_it_is_clear` |
| FR-86 | A topic whose slide already had a question with a marked answer offers the same question again: one press adds it to the parts of the next class, or fills the form during the lecture, where the lecturer can still change it. When the same words were asked, the plan shows "Last time" and "Now", only from 3 voters each, and says that the voters may be different. | S | ● | `test_the_same_question_comes_back_with_the_topic_and_is_compared`, `test_another_question_is_not_compared_with_the_last_one`. Browser: `test_the_question_of_a_hard_slide_is_asked_again_and_compared` |

### Summaries, Zoom and other
| ID | Requirement | P | New | Verified by |
|---|---|---|---|---|
| FR-63 | Key sentences are copied from the text of each slide, without AI, and labelled that way. | S | ● | `test_real_pdf_and_failed_upload` |
| FR-64 | Gemini summarizes a recording (500 MB) or a public YouTube link in the background. The lecturer can write or edit the summary. | M | | `test_uploaded_video`, `test_youtube_job_from_start_to_finish`, `test_job_does_not_overwrite_the_lecturers_edit` (simulated Gemini) |
| FR-65 | Optional: create a Zoom meeting and show its link. | C | ● | `test_zoom_link`, `test_create_meeting` (simulated Zoom) |
| FR-66 | Optional: a signed Zoom event adds key sentences from the transcript, without speaker names. | C | ● | `test_webhook_signature_and_replay`, `test_transcript_event_is_idempotent`, `test_transcript_token_never_leaves_zoom` (simulated Zoom) |
| FR-67 | In-app notifications, private to each user. | S | | `test_notifications_are_private`, `test_mark_one_course_and_all_as_read_then_clear` |
| FR-68 | The interface works in English and Hebrew (right to left). | S | | Browser |

## 3. Non-functional requirements
| ID | Requirement | Verified by |
|---|---|---|
| NFR-1 | **Simple:** works in a phone browser at 375 px, no install. | Browser |
| NFR-2 | **Live:** 100 students in one lecture, no lost message, vote or check-in. | `tools/load_test.py` |
| NFR-3 | **Robust:** a slow or frozen phone does not delay the others. | `test_slow_phone_does_not_delay_the_class`, `test_failed_snapshot_is_retried` |
| NFR-4 | **Security:** every private route refuses signed-out users, students outside the course and lecturers of other courses. | `tests/test_permissions.py` checks all routes automatically |
| NFR-5 | **Other sites** cannot send commands or open the live connection. | `test_cross_site_write_is_blocked`, `test_other_sites_cannot_connect` |
| NFR-6 | **AI honesty:** no key or a bad answer gives a clear message, never an invented count, grade or summary. | `test_without_a_key_nothing_is_invented`, `test_unusable_answer_is_refused`, `test_without_key_nothing_is_invented`, `test_invalid_ai_answers_give_no_grade` |
| NFR-7 | **Student data for AI:** the student's name and email addresses in the text of homework are removed before it is sent. | `test_names_and_emails_do_not_reach_gemini_or_classmates` |
| NFR-8 | **Small groups:** class totals about needs or practice are hidden below 3 students. | `test_totals_hide_small_groups_and_a_removal_reveals_nothing`. Practice totals: `test_practice_and_lost` |
| NFR-9 | **Runs anywhere:** Windows, macOS, Linux or Docker. One worker, SQLite. | Local runs on Windows, and all tests on Linux. Docker: built, started and restarted on GitHub. macOS was not tested |

## 4. Privacy: what is kept
We write "names are not shown" and not "anonymous", because the server knows more than the screen shows.

| Data | What happens |
|---|---|
| Sign-in code | Only a keyed hash is stored. Deleted after a successful sign-in |
| Email address for a code | Sent to the email service that the site uses (Brevo, Resend or an SMTP server), together with the code |
| People removed from the lists | The account is switched off, not deleted, so attendance and grades stay correct |
| Class photos | Made smaller, location and other metadata removed, sent to Gemini, not saved by the app. The upload can pass through a temporary file. Google has its own rules for what it receives |
| "I'm lost" | See below |
| "Me too" | The database keeps the email, only to count each student once. No screen or route returns it |
| Preparation answers, practice tries | The database keeps the email, so students can see and change their own. The lecturer sees totals from 3 students up |
| Notes | Only the writer can open them in the app. They are stored as plain text, so whoever manages the server could read the database |
| Questions and replies | Shown with the name to the course, never on the projector |
| Requests from home, late, no phone | Kept with the lecture: the student's name, email, kind and decision. Only the lecturer and that student see it, and it is in the report |
| Class list | The names and emails at the approval, so a later change of the course does not change an old report |
| Buttons during a task | The database keeps the email until the lecture is deleted. The lecturer sees totals from 3 students up |
| Opened slides | Which slides a student opened, and when. Only that student sees it. "Opened" does not mean "read" |
| "Worth another look" | What a student marked as clear, and tries of a class question, with the email. Only that student sees them, and no class total uses them |
| "Ask to go over it in class" | The database keeps the email, the slide and the time, so the student can take it back. The lecturer sees a number from 3 students up. A request of a student who left the course still counts, so a removal reveals nothing |
| Who waits for a promised answer | The database keeps the email, to send one notification. Others see a number, from 3 people up |
| Scanned PDF homework | Sent to Gemini as a file if it has no readable text. Names inside the picture cannot be removed |

**"I'm lost": people see only a number.** The technical limits:
- While a slide is on screen, the server memory keeps a keyed hash for each student who pressed, so that pressing twice counts once. The key is random and disappears on restart. The hash is not written to the database, but somebody who controls the running server could match it to an email.
- The web server's access log can show that an address called the "lost" route and when, but not whether it was turned on or off.
- The database keeps one number per slide, the highest count, and only if it was 3 or more. When the lecturer checks a slide, it also keeps how many were lost at that moment, again only from 3.
- The browser of the student keeps the lecture and the slide of an own press, so the slide can be revisited after class. This mark is not sent, and signing out deletes it. It is plain text in the browser, so somebody who uses the same signed-in device could find it.
- If "I'm lost" is the only reason that a slide is in the student's list, the device checks a new try of its question by itself and sends nothing. For that, the list of a student contains the right option of closed class questions, which the lecture page already shows after the vote.
- The live number is shown also for one or two students, so in a very small class a lecturer can guess who pressed.

**Why 3 and not 5?** A higher limit protects better, but then a small class would never see any total. We chose 3 and say so. It reduces the chance of recognizing somebody and does not remove it.
