# Software Requirements Specification (SRS)

## 1. Introduction
SmartClass Live is a web app for lecturers and students. It covers attendance, a live lecture with slides, questions, polls, what was not understood, practice, homework and a page for each course. It continues the Ex2 website.

**Users**
- **Lecturer** – owns courses, runs lectures, approves attendance, join requests and grades, sees what was not understood.
- **Student** – belongs to courses, checks in, follows the slides, asks, votes, marks what is not clear, practises, submits homework.
- **Administrator** – the one person who manages institutions, lecturers and students. Not a role of an account: it is the address in `SUPER_ADMIN_EMAIL`.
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
| FR-3 | Outside demo mode the code is sent by email and never appears in the browser. The email form is always on the sign-in page. On a site without a mail service its button says that email codes are not connected yet. | M | ● | `test_real_mode_emails_the_code_and_marks_the_cookie_secure`, browser: `test_a_new_student_signs_in_with_a_code_from_the_email` (simulated mail), `test_without_a_mail_service_the_email_form_says_so` |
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
| FR-14 | Optional: visitors open fictional test accounts, a lecturer and five students, without a code. They can do everything that a real account can, with limited amounts and without any way to real data. | S | ● | `tests/test_public_instructor.py`, `test_parallel_requests_do_not_overfill_a_public_room` |
| FR-15 | The demo and the public test course open with two finished lectures, practice questions and a course page. The demo can start with the same course in Hebrew. | S | ● | `tests/test_example.py`, `tests/test_example_hebrew.py`, browser |
| FR-16 | When a second tab signs in with another account, the first tab stops and explains why. | S | ● | Browser: `test_another_account_in_a_second_tab_stops_the_first` |
| FR-17 | One command switches the look (light, future or the classic Ex2 look) while the server runs. | C | ● | `test_theme.py`, browser |

The numbers show the order in which requirements were added, so a newer number can stand in an earlier group. Missing numbers belong to features that we took out on 25 December to keep the site simple ([Ideas](ideas.md#11-round-9-fewer-things)).

### Admin portal
| ID | Requirement | P | New | Verified by |
|---|---|---|---|---|
| FR-109 | One administrator, set on the server, signs in with the ordinary email code and gets a separate session of 8 hours. No other session opens the portal. A missing, wrong or changed address closes it, and everything else keeps working. | M | ● | `test_only_a_correct_code_opens_the_portal`, `test_everybody_else_is_refused_on_every_route`, `test_another_administrator_ends_the_old_sign_in_for_good`, `test_a_missing_or_wrong_setting_closes_the_portal_only` |
| FR-110 | The administrator's address is reserved: it cannot be added, imported or registered as an ordinary account, and cannot be disabled. An account that already had it keeps its courses and opens with a separate button. | M | ● | `test_the_address_is_reserved`, `test_the_administrator_cannot_lock_themselves_out`, `test_an_ordinary_sign_in_never_becomes_an_administrator` |
| FR-111 | Institutions are added, edited, disabled and enabled again, and never deleted. The same name twice is refused. Disabling signs all its people out. | M | ● | `test_add_edit_and_find_an_institution`, `test_the_same_institution_twice_is_refused`, `test_disabling_an_institution_stops_its_people_and_keeps_their_work` |
| FR-112 | Lecturers and students are added, edited, assigned, disabled and enabled again. A new person can sign in at once. Email and role change only while the account has no work. | M | ● | `test_new_people_sign_in_at_once_with_their_role`, `test_edit_a_person`, `test_an_account_with_work_keeps_its_email_and_role`, `test_a_disabled_person_leaves_an_open_lecture` |
| FR-113 | A CSV file is checked and shown before anything is saved. The import only adds, and adds all new people or nobody. The exported list has no private data and no formulas. | M | ● | `tests/test_admin_import.py` |
| FR-114 | Optional strict mode: only people with an active institution can sign in. | M | ● | `test_managed_access_lets_in_only_people_with_an_institution`, `test_managed_access_is_stronger_than_open_sign_up_and_invitations` |
| FR-115 | People of two institutions are never in one course. | M | ● | `test_people_of_two_institutions_do_not_share_a_course`, `test_students_of_two_institutions_do_not_meet_at_a_lecturer_without_one` |
| FR-116 | Every change in the portal is written to an activity log, in the same transaction. The numbers on the first page never count test accounts. | S | ● | `test_a_failure_in_the_middle_saves_nothing`, `test_the_numbers_are_the_real_numbers` |
| FR-117 | The portal works in Hebrew and English, from 360 px to 1920 px. | M | ● | Browser: `test_the_whole_story_of_an_administrator`, `test_hebrew_and_every_size` |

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
| FR-33 | Photos need confirmed consent. They can be sent from the lecturer's phone with a link that works only for this lecture and stops at approval, at a restart of the attendance and at the end of the lecture. | C | ◐ | `test_consent_is_required`, `test_phone_link_belongs_to_one_lecture`, `test_phone_link_dies_with_the_round`, `test_photos_of_an_old_round_do_not_close_the_new_check_in` |
| FR-124 | Optional: [SmartScan](smartscan.md), a guided camera on the lecturer page and on the phone page, takes the photos by itself and has no shutter button: the whole class from the middle, from the left and from the right, and the back rows. It shows one instruction, a map of the class and what was already taken. | C | ● | Browser: `test_the_whole_scan_without_one_press`, `test_the_screen_shows_what_happens`, `test_lecturer_from_the_button_to_the_estimate`, `test_phone_link_from_the_button_to_the_estimate`. A real phone: not yet |
| FR-125 | A photo is taken only when the picture is steady, sharp and light enough and nobody is cut at an edge. When that does not work out, the first photo is taken late and marked, and any other stop is skipped. A side needs a real step. A photo is never chosen by the number of people. | C | ● | Browser: `test_the_first_photo_waits_for_a_still_moment`, `test_no_room_to_step_back_gives_a_photo_that_says_so`, `test_a_side_that_does_not_work_out_is_skipped`, `test_turning_in_place_is_not_a_step`, `test_the_number_of_people_does_not_choose_the_photo` |
| FR-126 | For the back rows the camera moves closer by itself. Where it cannot, the lecturer is asked to walk closer. The scan gives one number for all its photos, based on the first, and never a sum. | C | ● | `test_a_whole_scan_is_one_question_with_one_number`, `test_a_number_that_cannot_be_right_is_refused`, browser: `test_the_camera_moves_closer_only_where_it_can`, `test_without_zoom_the_lecturer_walks_closer` |
| FR-127 | Nothing leaves the device before the lecturer looks at the photos and presses **Send**, which also confirms that the class agreed. One press is one request, and the estimate changes no attendance and approves nothing. | C | ● | `test_the_estimate_changes_no_attendance_and_approves_nothing`, browser: `test_many_taps_are_one_request`, `test_real_model_finds_people_and_stays_on_this_server` |
| FR-128 | A blocked or missing camera, a page without HTTPS, a lost connection or a missing detector shows what happened and what can be done. The camera turns off on every way out, and the ordinary photo steps and the headcount always stay. | C | ● | Browser: `test_no_camera_says_why_and_the_rest_works`, `test_a_page_without_https_offers_files`, `test_offline_then_one_more_try`, `test_without_the_detector_the_scan_still_works`, `test_every_way_out_of_the_lecturer_page_turns_the_camera_off` |
| FR-129 | `SMARTSCAN=0` hides SmartScan on both pages. The ordinary photo steps stay. | C | ● | `test_health_says_whether_the_scan_is_on`, `test_the_old_photo_steps_work_when_the_scan_is_off`, browser: `test_switched_off` |
| FR-70 | A student at home types the 4-digit number that the lecturer says in the call. The lecturer accepts or declines each request. The report says "Home, declared", and people at home are never compared with the headcount. | S | ● | `test_a_student_at_home_asks_and_the_lecturer_decides`, `test_home_is_never_compared_with_the_headcount` |
| FR-71 | The lecturer adds a student who has no working phone or came late, also after the approval, and also a student who joined the course only then. No phone counts as a person in the room. A late student can only explain a higher headcount. | S | ● | `test_no_phone_counts_in_the_room_and_late_does_not`, `test_a_late_student_explains_a_higher_count_and_nothing_else`, `test_a_student_who_joined_after_the_approval_can_be_added` |
| FR-72 | The approval saves who was in the course. After the lecture a student who was absent sees "Missed" beside it. The report says where each student was and what the lecturer added, and one Excel file covers all approved lectures. After the lecture the attendance tab of the lecturer shows the same people as the report, who was absent and who was present, only after pressing **Show names**. | S | ● | `test_course_file_has_every_approved_lecture`, `test_the_reports_say_where_and_why`, `test_the_names_on_the_page_are_those_of_the_report`, browser: `test_the_names_after_class_wait_for_a_press` |
| FR-73 | Opening check-in again needs a new headcount. A student who asked from home and then scanned stays visible to the lecturer. | S | ● | `test_opening_check_in_again_needs_a_new_count`, `test_the_report_says_that_a_student_asked_from_home_and_then_scanned` |

### Follow
| ID | Requirement | P | New | Verified by |
|---|---|---|---|---|
| FR-34 | Open lecture screens update by WebSocket. Other pages refresh every 5 seconds. After a disconnect they reconnect and receive the full current state, and the message about the lost connection goes away. | M | ● | `test_slide_sync_and_reconnect`, `tools/load_test.py` |
| FR-35 | The lecturer uploads one PDF or PPTX per lecture (20 MB, 100 slides), and can replace it. Marks and questions stay with the number of their slide. Phones follow the lecturer's slide. | M | ● | `test_the_lecturer_replaces_the_slides`, `test_upload_slides`, `test_real_pdf_and_failed_upload`, `test_pptx` (simulated converter) |
| FR-36 | During the lecture only the lecturer moves the slides, and every student sees the same slide. A note that is being written stays with its slide. Slides not shown yet are refused by the server. All slides open after class. | S | ● | `test_students_cannot_look_ahead_during_the_lecture`. Browser: `test_only_the_lecturer_moves_the_slides` |
| FR-96 | A student opens the slide on the whole screen, and it keeps following the lecturer. | S | ● | Browser: `test_a_student_sees_the_slide_on_the_whole_screen` |
| FR-100 | The lecturer prepares a lecture before class: name, slides and polls. Only the lecturer sees it, and nobody gets a notification. It can be changed or deleted until it starts. | S | ● | `test_nobody_but_the_lecturer_sees_a_lecture_in_preparation`, `test_everything_can_change_before_class`, `test_nothing_stays_after_deleting` |
| FR-101 | Starting a prepared lecture opens a normal lecture with its slides ready and check-in open. Only one lecture of a course is live. | S | ● | `test_starting_opens_the_lecture_with_everything_ready`, `test_only_one_lecture_is_live`, browser: `test_a_lecture_is_prepared_and_then_started` |
| FR-102 | A prepared poll waits in the lecture, and students see it only after the lecturer opens it. | S | ● | `test_a_prepared_poll_waits_until_the_lecturer_opens_it`, `test_a_poll_that_was_not_used_is_not_opened_after_class`, browser: `test_a_lecture_is_prepared_and_then_started` |
| FR-107 | A lecture always begins in preparation: a course has one button, **New lecture**. When the lecturer starts it, it opens on the screens of the students who are in the app. A student in the middle of something is asked first. | M | ● | Browser: `test_a_lecture_is_prepared_and_then_started`, `test_a_lecture_that_starts_comes_to_the_students` |
| FR-108 | After class every tab of the lecturer shows its result before it is opened, and all the slides are listed with the share of the class that did not understand each one. | S | ● | Browser: `test_every_tab_says_its_result_and_the_class_is_drawn` |
| FR-97 | After class a student sees the slides they marked with their own notes. The training zone lists them too and, with a Gemini key, makes questions only about them. A slide leaves the list after a right answer about it, or when the student says that it is clear by now. | S | ● | `test_practice_starts_from_what_the_student_marked`, browser: `test_what_i_did_not_understand_waits_for_me_after_class`, `test_the_marked_slides_of_a_lecture_lead_to_the_practice` |
| FR-119 | A student marks a topic as understood in one press, sees how many are left, and can take it back. The word of the student wins over an earlier answer. The lecturer does not see it. | S | ● | `test_a_student_says_what_is_clear_by_now`, browser: `test_a_topic_is_practiced_and_becomes_clear` |
| FR-37 | The projector window shows the slide, QR, check-in count and poll. It receives no names, emails, comments or questions. | M | ● | `test_projector_shows_no_personal_or_forum_content` |
| FR-38 | A student can mark a slide as not clear with "I'm lost", and add a note of up to 300 characters. It works for every slide that was already shown, and the same press takes it back. Without slides the button is not shown. The lecturer sees the percentage of the class, the number and the notes, without names. | M | ● | `test_a_mark_with_a_note_reaches_the_lecturer_without_a_name`, `test_an_earlier_slide_can_be_marked_and_a_later_one_cannot`, `test_who_and_when`, browser: `test_a_slide_that_was_not_understood_reaches_the_lecturer` |
| FR-87 | After class the lecturer sees without a click all marked slides and questions by slide, the hardest first, with the percentage of the class. The class is whoever attended or marked a slide, or the whole course when nobody attended. | M | ● | `test_percentages_of_the_class`, `test_the_hardest_slide_comes_first`, `test_a_removed_student_is_not_counted` |
| FR-88 | With a Gemini key the notes and questions are grouped into topics when the lecture ends, or with a button. Names and emails are removed first. Without a key, or after a bad answer, nothing is invented. | S | ● | `test_the_report_is_written_when_the_lecture_ends`, `test_no_key_and_bad_answers_invent_nothing`, `test_nothing_is_sent_when_nothing_was_marked` (simulated Gemini) |

### Questions
| ID | Requirement | P | New | Verified by |
|---|---|---|---|---|
| FR-41 | Members ask and reply during and after the lecture. A question can belong to a slide. | M | ◐ | `test_question_slide_is_validated_and_defaults_to_the_current_one`, `test_forum_shows_names_but_no_emails` |
| FR-42 | The asker marks an answer "Got it" or "Still unclear". No mark is shown as "Not confirmed". A new reply clears the mark. | S | ● | `test_only_the_asker_confirms_and_a_new_answer_resets_it` |
| FR-43 | The lecturer can filter open questions (unanswered or still unclear), grouped by slide. | S | ● | `test_lecturer_filters_open_questions` |
| FR-44 | A student can press "Me too" on a classmate's question. Everyone sees the number and nobody sees who. | S | ● | `test_me_too_counts_each_student_once`, `test_me_too_never_names_the_supporter`, `test_me_too_is_for_other_enrolled_students` |

### Polls and practice
| ID | Requirement | P | New | Verified by |
|---|---|---|---|---|
| FR-46 | Polls with 2–12 options, single or multiple choice, comments, live results. A student and the projector receive no results of an open poll. A student receives them after voting, and the projector when the poll closes. | M | ◐ | `test_a_student_sees_the_results_only_after_voting`, `test_ordinary_poll`, `test_multiple_choice_toggles`, `test_poll_comments` |
| FR-47 | A live poll closes with the lecture. A poll on a past lecture has a time limit. | M | | `test_close_ends_live_polls_and_keeps_timed_ones`, `test_poll_after_the_lecture_has_a_deadline` |
| FR-48 | Concept question: vote, discuss, vote again. One vote per student in each round. Afterwards both rounds are shown with the number of voters. | S | ● | `test_parallel_votes_count_once_per_student_and_round`, `test_concept_poll_hides_results_until_closed` |
| FR-49 | Until a concept question closes, students and the projector receive no results and no correct answer from any route. | M | ● | `test_concept_results_do_not_leak_through_any_screen`, `tools/load_test.py` |
| FR-79 | After two rounds the lecturer sees how the answers of the same students changed, with groups only from 5 students. | S | ● | `test_movement_shows_what_equal_totals_hide` |
| FR-81 | A concept question in a live lecture is the only open vote. A second one is refused with a clear message. | S | ● | `test_a_concept_question_is_the_only_open_vote` |

### Practice
| ID | Requirement | P | New | Verified by |
|---|---|---|---|---|
| FR-89 | Gemini writes practice questions from the slides and assignments that the student chose. The questions are private. The training zone is only for students. Slides that the class did not see yet are not used. | M | ● | `test_a_student_makes_private_questions`, `test_the_training_zone_is_only_for_students`, `test_only_the_wanted_kind_and_source`, `test_slides_that_were_not_shown_stay_out` (simulated Gemini) |
| FR-90 | Each kind has its own way to answer: choice, a code window, and a text field that also takes a photo of the notebook or a screenshot. Math adds buttons for signs. During a lecture a student has only questions and polls. Practice and assignments are in the page of the course, not in the page of a lecture. | M | ● | Browser: `test_every_kind_of_question_has_its_own_way_to_answer`, `test_a_math_answer_takes_signs_text_and_a_picture`, `test_practice_and_assignments_are_in_the_course_and_practice_only_for_students` |
| FR-91 | The solution leaves the server only after a right answer, or when the student opens it. Nobody else sees the answers of a student. Without a key a choice is still checked, and an open answer is compared with the solution by the student. | S | ● | `test_a_choice_is_checked_here`, `test_an_open_answer_is_compared_with_the_solution`, `test_answers_are_private`, `test_a_photo_of_the_notebook` |
| FR-120 | While the AI writes new questions, the page says so and the other questions stay open. When they come, the page says how many and marks them. After a failure it says why and offers to try again. | S | ● | Browser: `test_a_topic_is_practiced_and_becomes_clear`, `test_the_form_opens_beside_its_button_and_a_failure_can_be_tried_again` |
| FR-121 | A student who is stuck asks for a hint, up to three for a question. Each hint goes one step further and none is meant to give the answer. | S | ● | `test_hints_go_step_by_step_without_the_solution`, `test_a_hint_needs_the_ai`, browser: `test_a_hint_helps_without_the_answer` (simulated Gemini) |
| FR-118 | The practice zone has two parts: practice questions, and a chat with the AI for free questions. The chat answers from the slides and from what the student marked, and keeps to hints about graded assignments. A question that fails goes back to the field. The quick Gemini model answers, and when it does not, the strong one takes over at once. | M | ● | `tests/test_tutor.py`, `test_a_chat_moves_to_the_backup_model_at_once`, `test_a_quick_answer_comes_from_the_light_model_first`, browser: `test_a_student_asks_and_the_backup_model_answers`, `test_a_question_is_not_lost` (simulated Gemini) |

### Course page and joining
| ID | Requirement | P | New | Verified by |
|---|---|---|---|---|
| FR-92 | The lecturer chooses or drops a syllabus file (PDF, Word or text, up to 5 MB), or pastes text. Gemini reads the file, a scanned one too, and keeps only what is about the course. Without a key simple rules arrange the text. | M | ● | `test_gemini_reads_the_pdf_itself`, `test_gemini_sorts_the_syllabus_and_a_failure_falls_back`, `test_rules_make_a_page_without_a_key`, `test_hebrew_syllabus` (simulated Gemini) |
| FR-93 | The lecturer edits the page, and students see it only after it is published. | M | ● | `test_only_the_lecturer_changes_it`, browser: `test_a_syllabus_becomes_a_page_that_students_see_after_publishing` |
| FR-94 | The lecturer adds students by email. Whoever has no account yet waits in the list and joins at the first sign-in. An email that was not added is shown with the reason. | M | ● | Browser: `test_students_join_by_email`, `test_an_email_that_was_not_added_is_shown_with_the_reason` |
| FR-106 | The lecturer creates an invitation link for a course. A student who opens it and signs in is in the course at once. The sign-in page names the course, and nothing else about it is shown before the sign-in. The lecturer can replace the link or turn it off, and then the old one opens nothing and the sign-in page says so. | M | ● | `tests/test_course_links.py`, browser: `test_the_link_leads_through_the_sign_in_into_the_course`, `test_a_pasted_link_and_a_link_that_was_replaced`, `test_the_sign_in_page_names_the_course` |
| FR-95 | A course and an ended lecture can be deleted where they are shown, after a question that names them. Every course numbers its own lectures from 1. | S | ◐ | `test_every_course_counts_its_own_lectures`, `test_delete_past_lecture_with_its_data`, browser: `test_a_visitor_makes_a_course_with_a_student_and_homework` |

### Improve: homework
| ID | Requirement | P | New | Verified by |
|---|---|---|---|---|
| FR-51 | The lecturer creates, edits and deletes assignments with an optional file and rubric. The due date has an hour (23:59 if nothing else is chosen). It is kept as a moment in UTC and shown in the time zone of the reader, and work sent after that moment is marked late. A date from before there was an hour lasts until the end of its day. | M | ◐ | `test_brief_file_rubric_edit_and_download`, `test_delete_removes_rows_files_and_old_notifications`, `test_late_is_after_the_exact_moment`, browser: `test_the_due_hour_is_the_same_moment_in_every_time_zone` |
| FR-52 | A student submits up to 10 files (50 MB), also photos of the notebook and pasted screenshots, sees when the work was submitted and opens it again. A picture is up to 12 MB, and a broken one is refused at once. | M | ◐ | `test_a_photo_of_the_notebook_is_homework`, `test_a_broken_picture_is_refused_at_once`, `test_upload_limits`, `test_several_files_are_zipped`, `test_a_student_opens_their_own_file_and_it_never_runs` |
| FR-53 | Gemini suggests a review and a grade. The lecturer can also write feedback, with or without AI. The student sees none of it before the lecturer approves, in any route. | M | ◐ | `test_student_sees_nothing_before_approval_in_any_route`, `test_lecturer_feedback_reaches_only_its_student_after_approval` |
| FR-54 | The lecturer cannot approve a version that changed after they opened it. | S | ● | `test_approval_of_something_the_lecturer_did_not_see_is_refused` |
| FR-55 | With the approval the lecturer can ask for a revision: 1–5 checklist items and an optional due date with an hour. The student ticks items, writes what changed and submits again. The earlier approved grade stays until the new one is approved. | S | ● | `test_revision_from_request_to_approval_without_ai`, `test_bad_revision_requests`, `test_grade_needs_the_version_and_a_newer_upload_wins` |
| FR-56 | The lecturer sees the old and new version, with a text comparison when both have text. | S | ● | `test_compare_needs_two_versions_and_text` |
| FR-57 | Approved reviews appear in the class feedback without name or grade. | M | | `test_names_and_emails_do_not_reach_gemini_or_classmates` |
| FR-98 | The lecturer sees who submitted, who did not and what waits for a grade, and downloads the grades to Excel. A student cannot reach any of it. | M | ● | `test_the_lecturer_sees_who_submitted_and_a_student_does_not`, `test_the_grades_file_has_every_student`, browser: `test_only_the_lecturer_sees_who_did_not_submit` |
| FR-99 | The home page lists the open assignments of all courses: name, course, due date with its hour, and state. | S | ● | `test_the_home_page_lists_the_assignments_of_all_my_courses`, browser: `test_the_home_page_lists_the_homework` |
| FR-103 | At the first sign-in a student or a lecturer is offered a quick tour of six short stops, with **Start** and **Skip**. It runs on the real screens with a sample course that exists only in the memory of the page. **Help** opens it again. Each role has its own stops. | S | ● | Browser: `test_the_whole_tour_fits_the_window_and_touches_nothing`, `test_everything_can_be_tried`, `test_a_lecturer_can_try_everything`, `test_everybody_decides_alone_and_sees_their_own_tour` |
| FR-104 | Leaving the tour in any way removes the sample course and returns to the same place. The welcome waits while a lecture is live, and a scanned code closes the tour. | S | ● | Browser: `test_leaving_in_the_middle_returns_to_the_same_place`, `test_a_reload_in_the_middle_leaves_nothing_behind`, `test_a_live_lecture_and_a_scanned_code_come_first`, `test_a_lecturer_who_teaches_now_is_not_stopped` |
| FR-105 | The page of the tour cannot connect to the server or open the camera. | M | ● | `test_the_tour_page_is_closed_to_the_outside`, browser: `test_the_browser_keeps_the_tour_from_the_server` |
| FR-130 | A **?** beside the title of every area opens a window that says what the place is and what can be done there, for a student and for a lecturer, during class and after it. A made-up example moves on with a press and never reaches the server. | S | ● | Browser: `test_every_place_of_a_course_explains_itself`, `test_every_part_of_a_lecture_explains_itself`, `test_a_lecture_in_preparation_and_an_assignment` |
| FR-58 | The lecturer compares submissions. Text overlap is shown as a hint, not as proof of copying. | M | | `test_comparison`, `test_ai_comparison_without_key` |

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
| NFR-8 | **No names:** the lecturer never receives who marked a slide, and the answers of a student in practice are private. How the same students changed their vote is shown only from 5 students in a group. | `test_a_mark_with_a_note_reaches_the_lecturer_without_a_name`, `test_answers_are_private`, `test_movement_shows_what_equal_totals_hide` |
| NFR-9 | **Runs anywhere:** Windows, macOS, Linux or Docker. One worker, SQLite. | Local runs on Windows, and all tests on Linux. Docker: built, started and restarted on GitHub. macOS was not tested |

## 4. Privacy: what is kept
We write "names are not shown" and not "anonymous", because the server knows more than the screen shows.

| Data | What happens |
|---|---|
| Sign-in code | Only a keyed hash is stored. Deleted after a successful sign-in |
| Email address for a code | Sent to the email service that the site uses (Brevo, Resend or an SMTP server), together with the code |
| People removed from the lists | The account is switched off, not deleted, so attendance and grades stay correct |
| Admin portal | The administrator sees names, emails, roles, institutions, and how many courses a person has. Never grades, submissions, questions or notes |
| Activity log of the portal | The change, its time, and the number of the account. The name and email are read from the account when the page opens |
| Class photos | Made smaller, location and other metadata removed, sent to Gemini, not saved by the app. The upload can pass through a temporary file. Google has [its own rules](smartscan.md#what-happens-at-google) for what it receives |
| Live picture of SmartScan | Analysed on the device and never sent. Only the photos of the review go out, after **Send**, and then the line above applies |
| "I'm lost" | See below |
| Practice answers, hints and topics marked as understood | Kept with the email, so the student can continue. The lecturer has no page or route that shows them. For a hint, Gemini receives the question, its solution and what the student wrote so far. A photo of a notebook or a screenshot is sent to Gemini and not saved |
| Chat with the AI | The last 100 messages are kept with the email, until the student starts a new chat. The lecturer has no page or route that shows them. The student's own name and email addresses are removed before a question is sent to Gemini. With it go the texts of the slides, the homework instructions, and the slides that the student marked |
| Syllabus | The file and the page are kept with the course. With a key the file is sent to Gemini |
| Emails that wait for a first sign-in | Kept with the course until the person signs in or the lecturer removes them |
| "Me too" | The database keeps the email, only to count each student once. No screen or route returns it |
| Questions and replies | Shown with the name to the course, never on the projector |
| Requests from home, late, no phone | Kept with the lecture: the student's name, email, kind and decision. Only the lecturer and that student see it, and it is in the report |
| Class list | The names and emails at the approval, so a later change of the course does not change an old report |
| Scanned PDF homework | Sent to Gemini as a file if it has no readable text. Names inside the picture cannot be removed |

**"I'm lost": the lecturer sees a number and the notes, never a name.** The technical limits:
- The database keeps the email with the marked slide and the note, so that a press counts once and the student can take it back. No screen or route gives it to the lecturer or to classmates.
- A note is shown in the student's own words, so a student who writes a name or a personal detail reveals it.
- The number is shown also for one or two students. In a very small class a lecturer can guess who pressed.
- The marks are deleted with the lecture.
