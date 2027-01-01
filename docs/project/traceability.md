# Traceability: from a requirement to its test

For each requirement of the [SRS](srs.md): the [use case](use-cases-and-components.md#3-main-use-cases) it belongs to, the main code, and the tests that would fail without it. The files of the server are in `backend/`, those of the pages in `frontend/`. The names of the tests are written without `test_`, and each one links to its file.

A test ([test_docs.py](../../tests/test_docs.py)) checks this page: every requirement of the SRS is here once, and every file and test exists. A green line means that our side works with simulated email, Gemini and Zoom. What was not tried for real is in the [Testing Strategy](testing-strategy.md#results).

## Functional requirements

### Sign-in and courses
| ID | Use case | Code | Tests |
|---|---|---|---|
| FR-1 | UC-16 | [accounts/auth.py](../../backend/accounts/auth.py) | [code_expires](../../tests/test_auth.py)<br>[five_wrong_guesses_cancel_the_code](../../tests/test_auth.py)<br>[parallel_requests_redeem_a_code_once](../../tests/test_auth.py) |
| FR-2 | UC-16 | [accounts/auth.py](../../backend/accounts/auth.py) | [one_code_a_minute](../../tests/test_auth.py)<br>[unregistered_email_gets_the_same_answers](../../tests/test_auth.py) |
| FR-3 | UC-16 | [services/mail.py](../../backend/services/mail.py) | [real_mode_emails_the_code_and_marks_the_cookie_secure](../../tests/test_auth.py)<br>[real_mode_without_smtp_says_so](../../tests/test_auth.py) |
| FR-4 | UC-16 | [accounts/auth.py](../../backend/accounts/auth.py) | [forged_and_expired_tokens](../../tests/test_auth.py)<br>[logout_ends_the_session_on_the_server](../../tests/test_auth.py)<br>[logout_closes_every_window_of_that_login_only](../../tests/test_live.py) |
| FR-5 | UC-9 | [accounts/roster.py](../../backend/accounts/roster.py) | [one_bad_row_cancels_the_whole_import](../../tests/test_auth.py)<br>[import_merges_and_can_be_repeated](../../tests/test_auth.py) |
| FR-6 | UC-7 | [courses/courses.py](../../backend/courses/courses.py) | [create_course_generates_unique_ids](../../tests/test_courses.py)<br>[rename_course_notifies_students](../../tests/test_courses.py)<br>[delete_course_removes_everything](../../tests/test_courses.py) |
| FR-7 | UC-7 | [courses/courses.py](../../backend/courses/courses.py) | [course_id_only_creates_a_request](../../tests/test_courses.py)<br>[declined_student_cannot_ask_again_but_can_be_added](../../tests/test_courses.py) |
| FR-8 | UC-7 | [courses/courses.py](../../backend/courses/courses.py) | [lecturer_adds_and_removes_a_student](../../tests/test_courses.py)<br>[removed_student_is_disconnected](../../tests/test_live.py) |
| FR-9 | UC-4 | [classroom/attendance.py](../../backend/classroom/attendance.py) | [one_live_lecture_per_course](../../tests/test_attendance.py)<br>[rename_lecture](../../tests/test_attendance.py)<br>[delete_past_lecture_with_its_data](../../tests/test_attendance.py) |

### Who can enter, and the public test site
| ID | Use case | Code | Tests |
|---|---|---|---|
| FR-10 | UC-9 | [accounts/members.py](../../backend/accounts/members.py) | [preview_changes_nothing_and_apply_adds](../../tests/test_members.py)<br>[sync_previews_applies_and_signs_out](../../tests/test_members.py) |
| FR-11 | UC-9 | [accounts/members.py](../../backend/accounts/members.py) | [removed_person_is_switched_off_and_keeps_history](../../tests/test_members.py)<br>[a_code_sent_before_the_removal_does_not_work](../../tests/test_members.py) |
| FR-12 | UC-16 | [accounts/auth.py](../../backend/accounts/auth.py) | [sign_up_creates_a_student_only_after_the_right_code](../../tests/test_hosting.py) |
| FR-13 | UC-16 | [services/mail.py](../../backend/services/mail.py) | [daily_quota_is_stored_and_keeps_half_for_registered_people](../../tests/test_hosting.py)<br>[updates_leave_half_of_the_daily_emails_for_sign_in_codes](../../tests/test_deadlines.py) |
| FR-14 | UC-8 | [core/invites.py](../../backend/core/invites.py), [accounts/sandbox.py](../../backend/accounts/sandbox.py) | [the_lecturer_opens_together_with_the_students](../../tests/test_public_instructor.py)<br>[no_way_from_the_public_lecturer_to_real_data](../../tests/test_public_instructor.py) |
| FR-15 | UC-8 | [classroom/example.py](../../backend/classroom/example.py) | [it_shows_every_part_of_a_course](../../tests/test_example.py)<br>[demo_in_hebrew](../../tests/test_demo.py) |
| FR-16 | UC-8 | [js/app.js](../../frontend/js/app.js) | [another_account_in_a_second_tab_stops_the_first](../../tests/browser/test_invite.py) |
| FR-17 | UC-8 | [core/theme.py](../../backend/core/theme.py) | [switch_between_all_looks_and_keep_data](../../tests/test_theme.py)<br>[look_switches_while_the_lecture_runs](../../tests/browser/test_core.py) |

### Admin portal
| ID | Use case | Code | Tests |
|---|---|---|---|
| FR-109 | UC-15 | [accounts/administrator.py](../../backend/accounts/administrator.py) | [only_a_correct_code_opens_the_portal](../../tests/test_admin_access.py)<br>[everybody_else_is_refused_on_every_route](../../tests/test_admin_access.py) |
| FR-110 | UC-15 | [accounts/administrator.py](../../backend/accounts/administrator.py) | [the_address_is_reserved](../../tests/test_admin_access.py)<br>[the_administrator_cannot_lock_themselves_out](../../tests/test_admin_access.py) |
| FR-111 | UC-15 | [admin/institutions.py](../../backend/admin/institutions.py) | [add_edit_and_find_an_institution](../../tests/test_admin_portal.py)<br>[disabling_an_institution_stops_its_people_and_keeps_their_work](../../tests/test_admin_portal.py) |
| FR-112 | UC-15 | [admin/users.py](../../backend/admin/users.py) | [edit_a_person](../../tests/test_admin_portal.py)<br>[an_account_with_work_keeps_its_email_and_role](../../tests/test_admin_portal.py)<br>[disable_and_reactivate_keep_everything](../../tests/test_admin_portal.py) |
| FR-113 | UC-15 | [admin/transfer.py](../../backend/admin/transfer.py) | [preview_changes_nothing_and_confirm_adds](../../tests/test_admin_import.py)<br>[everybody_or_nobody](../../tests/test_admin_import.py)<br>[the_exported_file_is_safe_and_can_be_imported](../../tests/test_admin_import.py) |
| FR-114 | UC-15 | [core/access.py](../../backend/core/access.py) | [managed_access_lets_in_only_people_with_an_institution](../../tests/test_admin_access.py) |
| FR-115 | UC-15 | [core/access.py](../../backend/core/access.py) | [people_of_two_institutions_do_not_share_a_course](../../tests/test_admin_access.py) |
| FR-116 | UC-15 | [admin/guard.py](../../backend/admin/guard.py), [admin/portal.py](../../backend/admin/portal.py) | [the_numbers_are_the_real_numbers](../../tests/test_admin_portal.py)<br>[a_failure_in_the_middle_saves_nothing](../../tests/test_admin_portal.py) |
| FR-117 | UC-15 | [js/admin](../../frontend/js/admin) | [hebrew_and_every_size](../../tests/browser/test_admin.py) |

### Attend
| ID | Use case | Code | Tests |
|---|---|---|---|
| FR-22 | UC-2 | [classroom/rotating_code.py](../../backend/classroom/rotating_code.py) | [student_never_receives_the_code](../../tests/test_attendance.py)<br>[qr_payload](../../tests/test_attendance.py) |
| FR-23 | UC-2, UC-3 | [classroom/rotating_code.py](../../backend/classroom/rotating_code.py) | [code_is_valid_for_its_slot_and_the_next](../../tests/test_attendance.py)<br>[code_of_another_lecture_is_refused](../../tests/test_attendance.py) |
| FR-24 | UC-3 | [js/scanner.js](../../frontend/js/scanner.js) | [check_in_with_the_code_on_the_board](../../tests/browser/test_core.py)<br>[scanner_in_the_page_reads_the_board](../../tests/browser/test_core.py)<br>[picture_of_the_qr_checks_in](../../tests/browser/test_core.py) |
| FR-25 | UC-3 | [classroom/attendance.py](../../backend/classroom/attendance.py) | [who_cannot_check_in](../../tests/test_attendance.py)<br>[parallel_scans_make_one_row](../../tests/test_attendance.py)<br>[already_checked_in_is_success_even_later](../../tests/test_attendance.py) |
| FR-26 | UC-3 | [js/scanner.js](../../frontend/js/scanner.js) | [every_check_in_problem_has_one_next_step](../../tests/browser/test_core.py) |
| FR-27 | UC-2 | [classroom/attendance.py](../../backend/classroom/attendance.py) | [live_state_lists_everyone_newest_first](../../tests/test_attendance.py)<br>[changes_reach_live_screens](../../tests/test_attendance.py) |
| FR-28 | UC-2 | [classroom/attendance.py](../../backend/classroom/attendance.py) | [crosscheck](../../tests/test_attendance.py)<br>[headcount_locks_check_in](../../tests/test_attendance.py) |
| FR-29 | UC-2 | [classroom/room_check.py](../../backend/classroom/room_check.py) | [more_check_ins_than_people_needs_an_explicit_choice](../../tests/test_attendance.py)<br>[missing_headcount_needs_an_explicit_choice](../../tests/test_attendance.py) |
| FR-30 | UC-2 | [classroom/attendance_report.py](../../backend/classroom/attendance_report.py) | [report_has_the_whole_roster](../../tests/test_attendance.py)<br>[report_uses_the_clock_of_the_lecturer](../../tests/test_attendance.py)<br>[count_approve_and_download](../../tests/browser/test_work.py) |
| FR-31 | UC-2 | [classroom/count.py](../../backend/classroom/count.py) | [the_heads_are_counted_and_never_become_the_headcount](../../tests/test_count.py)<br>[a_head_that_was_marked_twice_counts_once](../../tests/test_count.py) |
| FR-32 | UC-2 | [classroom/count.py](../../backend/classroom/count.py), [js/room-photos.js](../../frontend/js/room-photos.js) | [every_counted_person_has_a_dot_in_the_right_place](../../tests/browser/test_smartscan.py)<br>[number_that_differs_from_the_photo_asks_first](../../tests/browser/test_work.py) |
| FR-33 | UC-2 | [classroom/count.py](../../backend/classroom/count.py) | [consent_is_required](../../tests/test_count.py)<br>[phone_link_belongs_to_one_lecture](../../tests/test_count.py)<br>[phone_link_dies_with_the_round](../../tests/test_count.py) |
| FR-70 | UC-12 | [classroom/exceptions.py](../../backend/classroom/exceptions.py) | [a_student_at_home_asks_and_the_lecturer_decides](../../tests/test_exceptions.py)<br>[home_is_never_compared_with_the_headcount](../../tests/test_exceptions.py) |
| FR-71 | UC-12 | [classroom/exceptions.py](../../backend/classroom/exceptions.py) | [no_phone_counts_in_the_room_and_late_does_not](../../tests/test_exceptions.py)<br>[additions_after_the_approval_change_nothing_that_was_approved](../../tests/test_exceptions.py) |
| FR-72 | UC-12 | [classroom/attendance_report.py](../../backend/classroom/attendance_report.py) | [the_reports_say_where_and_why](../../tests/test_exceptions.py)<br>[course_file_has_every_approved_lecture](../../tests/test_attendance.py)<br>[a_student_sees_which_lectures_they_missed](../../tests/test_exceptions.py) |
| FR-73 | UC-12 | [classroom/attendance.py](../../backend/classroom/attendance.py) | [opening_check_in_again_needs_a_new_count](../../tests/test_exceptions.py)<br>[the_report_says_that_a_student_asked_from_home_and_then_scanned](../../tests/test_exceptions.py) |
| FR-124 | UC-2a | [js/smartscan/guide.js](../../frontend/js/smartscan/guide.js) | [one_photo_and_then_nothing](../../tests/browser/test_smartscan_engine.py)<br>[lecturer_from_the_button_to_the_estimate](../../tests/browser/test_smartscan.py) |
| FR-125 | UC-2a | [js/smartscan/guide.js](../../frontend/js/smartscan/guide.js), [js/smartscan/smartscan.js](../../frontend/js/smartscan/smartscan.js) | [the_frame_is_red_with_a_reason_and_then_green](../../tests/browser/test_smartscan.py)<br>[a_blurred_picture_is_said](../../tests/browser/test_smartscan.py)<br>[a_bad_picture_is_not_taken_and_is_explained](../../tests/browser/test_smartscan_engine.py) |
| FR-140 | UC-2a | [js/smartscan/camera.js](../../frontend/js/smartscan/camera.js), [js/smartscan/smartscan.js](../../frontend/js/smartscan/smartscan.js) | [the_lecturer_chooses_a_camera_and_it_is_remembered](../../tests/browser/test_smartscan.py)<br>[one_camera_needs_no_choice_until_another_is_connected](../../tests/browser/test_smartscan.py) |
| FR-126 | UC-2a | [js/smartscan/guide.js](../../frontend/js/smartscan/guide.js) | [the_lecturer_can_take_it_anyway](../../tests/browser/test_smartscan_engine.py)<br>[no_room_to_step_back_gives_a_photo_that_says_so](../../tests/browser/test_smartscan_engine.py)<br>[the_number_of_people_does_not_choose_the_photo](../../tests/browser/test_smartscan_engine.py) |
| FR-127 | UC-2a | [js/smartscan](../../frontend/js/smartscan) | [look_and_take_again](../../tests/browser/test_smartscan.py)<br>[the_estimate_changes_no_attendance_and_approves_nothing](../../tests/test_smartscan_server.py) |
| FR-128 | UC-2a | [js/smartscan](../../frontend/js/smartscan) | [no_camera_says_why_and_the_rest_works](../../tests/browser/test_smartscan.py)<br>[every_way_out_of_the_lecturer_page_turns_the_camera_off](../../tests/browser/test_smartscan.py) |
| FR-129 | UC-2a | [core/config.py](../../backend/core/config.py) | [a_photo_file_works_when_the_guided_camera_is_off](../../tests/test_smartscan_server.py)<br>[switched_off](../../tests/browser/test_smartscan.py) |

### Follow
| ID | Use case | Code | Tests |
|---|---|---|---|
| FR-34 | UC-4 | [core/hub.py](../../backend/core/hub.py), [js/live.js](../../frontend/js/live.js) | [slide_sync_and_reconnect](../../tests/test_live.py)<br>[slides_follow_and_catch_up_after_restart](../../tests/browser/test_core.py) |
| FR-35 | UC-4 | [classroom/media.py](../../backend/classroom/media.py) | [real_pdf_and_failed_upload](../../tests/test_media.py)<br>[the_lecturer_replaces_the_slides](../../tests/test_live.py) |
| FR-36 | UC-4 | [classroom/live.py](../../backend/classroom/live.py) | [students_cannot_look_ahead_during_the_lecture](../../tests/test_live.py)<br>[only_the_lecturer_moves_the_slides](../../tests/browser/test_learning.py) |
| FR-37 | UC-4 | [classroom/live.py](../../backend/classroom/live.py) | [projector_shows_no_personal_or_forum_content](../../tests/test_live.py)<br>[the_projector_window_moves_the_slides](../../tests/browser/test_class_notes.py) |
| FR-38 | UC-1 | [classroom/unclear.py](../../backend/classroom/unclear.py) | [a_mark_with_a_note_reaches_the_lecturer_without_a_name](../../tests/test_unclear.py) |
| FR-87 | UC-1 | [classroom/unclear.py](../../backend/classroom/unclear.py) | [the_hardest_slide_comes_first](../../tests/test_unclear.py)<br>[percentages_of_the_class](../../tests/test_unclear.py) |
| FR-88 | UC-1 | [classroom/unclear.py](../../backend/classroom/unclear.py) | [the_report_is_written_when_the_lecture_ends](../../tests/test_unclear.py)<br>[no_key_and_bad_answers_invent_nothing](../../tests/test_unclear.py) |
| FR-131 | UC-1 | [classroom/live.py](../../backend/classroom/live.py) | [after_class_the_page_says_how_far_the_class_got](../../tests/browser/test_class_notes.py) |
| FR-96 | UC-4 | [js/live.js](../../frontend/js/live.js) | [a_student_sees_the_slide_on_the_whole_screen](../../tests/browser/test_everyday.py) |
| FR-97 | UC-1, UC-10 | [js/stuck.js](../../frontend/js/stuck.js) | [what_i_did_not_understand_waits_for_me_after_class](../../tests/browser/test_everyday.py)<br>[the_marked_slides_of_a_lecture_lead_to_the_practice](../../tests/browser/test_practice_topics.py) |
| FR-100 | UC-13 | [classroom/drafts.py](../../backend/classroom/drafts.py) | [nobody_but_the_lecturer_sees_a_lecture_in_preparation](../../tests/test_drafts.py) |
| FR-101 | UC-13 | [classroom/drafts.py](../../backend/classroom/drafts.py) | [starting_opens_the_lecture_with_everything_ready](../../tests/test_drafts.py) |
| FR-102 | UC-13 | [classroom/drafts.py](../../backend/classroom/drafts.py) | [a_prepared_poll_waits_until_the_lecturer_opens_it](../../tests/test_drafts.py) |
| FR-107 | UC-13 | [js/drafts.js](../../frontend/js/drafts.js) | [a_lecture_is_prepared_and_then_started](../../tests/browser/test_drafts.py)<br>[a_lecture_that_starts_comes_to_the_students](../../tests/browser/test_course_link.py)<br>[the_call_to_a_lecture_is_not_answered_by_typing](../../tests/browser/test_student_details.py) |
| FR-108 | UC-1, UC-2 | [js/after-class.js](../../frontend/js/after-class.js) | [every_tab_says_its_result_and_the_class_is_drawn](../../tests/browser/test_after_class.py) |

### Questions
| ID | Use case | Code | Tests |
|---|---|---|---|
| FR-41 | UC-17 | [classroom/discussion.py](../../backend/classroom/discussion.py) | [question_slide_is_validated_and_defaults_to_the_current_one](../../tests/test_discussion.py)<br>[forum_shows_names_but_no_emails](../../tests/test_discussion.py) |
| FR-42 | UC-17 | [classroom/discussion.py](../../backend/classroom/discussion.py) | [only_the_asker_confirms_and_a_new_answer_resets_it](../../tests/test_discussion.py) |
| FR-43 | UC-17 | [js/discussion.js](../../frontend/js/discussion.js) | [lecturer_filters_open_questions](../../tests/browser/test_core.py) |
| FR-44 | UC-17 | [classroom/discussion.py](../../backend/classroom/discussion.py) | [me_too_counts_each_student_once](../../tests/test_discussion.py)<br>[me_too_never_names_the_supporter](../../tests/test_discussion.py) |

### Polls
| ID | Use case | Code | Tests |
|---|---|---|---|
| FR-46 | UC-5 | [classroom/polls.py](../../backend/classroom/polls.py) | [poll_validation](../../tests/test_discussion.py)<br>[a_student_sees_the_results_only_after_voting](../../tests/test_discussion.py) |
| FR-47 | UC-5 | [classroom/polls.py](../../backend/classroom/polls.py) | [close_ends_live_polls_and_keeps_timed_ones](../../tests/test_attendance.py)<br>[poll_after_the_lecture_has_a_deadline](../../tests/test_discussion.py) |
| FR-48 | UC-5 | [classroom/polls.py](../../backend/classroom/polls.py) | [a_question_before_and_after_a_discussion](../../tests/browser/test_learning.py)<br>[both_rounds_compares_the_same_students](../../tests/test_discussion.py) |
| FR-49 | UC-5 | [classroom/polls.py](../../backend/classroom/polls.py) | [concept_poll_hides_results_until_closed](../../tests/test_discussion.py)<br>[concept_results_do_not_leak_through_any_screen](../../tests/test_live.py) |
| FR-79 | UC-5 | [classroom/polls.py](../../backend/classroom/polls.py) | [movement_shows_what_equal_totals_hide](../../tests/test_discussion.py) |
| FR-81 | UC-5 | [classroom/polls.py](../../backend/classroom/polls.py) | [a_concept_question_is_the_only_open_vote](../../tests/test_discussion.py) |

### Practice
| ID | Use case | Code | Tests |
|---|---|---|---|
| FR-89 | UC-10 | [learning/practice.py](../../backend/learning/practice.py) | [a_student_makes_private_questions](../../tests/test_practice.py)<br>[slides_that_were_not_shown_stay_out](../../tests/test_practice.py) |
| FR-90 | UC-10 | [core/models/practice.py](../../backend/core/models/practice.py) | [every_kind_of_question_has_its_own_way_to_answer](../../tests/browser/test_course_tools.py)<br>[a_question_is_read_as_the_class_of_its_kind](../../tests/test_practice.py) |
| FR-91 | UC-10 | [learning/practice.py](../../backend/learning/practice.py), [learning/practice_ai.py](../../backend/learning/practice_ai.py) | [answers_are_private](../../tests/test_practice.py)<br>[an_open_answer_is_compared_with_the_solution](../../tests/test_practice.py) |
| FR-118 | UC-10 | [learning/tutor.py](../../backend/learning/tutor.py) | [the_chat_knows_the_homework_and_what_was_marked](../../tests/test_tutor.py)<br>[a_student_asks_and_the_backup_model_answers](../../tests/browser/test_practice_chat.py) |
| FR-119 | UC-10 | [learning/practice.py](../../backend/learning/practice.py) | [a_student_says_what_is_clear_by_now](../../tests/test_practice.py) |
| FR-120 | UC-10 | [js/practice.js](../../frontend/js/practice.js) | [the_form_opens_beside_its_button_and_a_failure_can_be_tried_again](../../tests/browser/test_practice_topics.py) |
| FR-121 | UC-10 | [learning/practice.py](../../backend/learning/practice.py) | [hints_go_step_by_step_without_the_solution](../../tests/test_practice.py) |

### Course page and joining
| ID | Use case | Code | Tests |
|---|---|---|---|
| FR-92 | UC-11 | [courses/page.py](../../backend/courses/page.py) | [gemini_sorts_the_syllabus_and_a_failure_falls_back](../../tests/test_course_page.py)<br>[rules_make_a_page_without_a_key](../../tests/test_course_page.py) |
| FR-93 | UC-11 | [courses/page.py](../../backend/courses/page.py) | [only_the_lecturer_changes_it](../../tests/test_course_page.py)<br>[a_syllabus_becomes_a_page_that_students_see_after_publishing](../../tests/browser/test_course_tools.py) |
| FR-94 | UC-7 | [courses/courses.py](../../backend/courses/courses.py) | [emails_open_the_course](../../tests/test_courses.py)<br>[an_email_that_was_not_added_is_shown_with_the_reason](../../tests/browser/test_everyday.py) |
| FR-95 | UC-7 | [courses/courses.py](../../backend/courses/courses.py) | [every_course_counts_its_own_lectures](../../tests/test_attendance.py)<br>[an_ended_lecture_has_a_date_and_is_deleted_by_its_name](../../tests/browser/test_review_fixes.py) |
| FR-106 | UC-7 | [courses/links.py](../../backend/courses/links.py) | [a_student_with_the_link_is_in_the_course](../../tests/test_course_links.py)<br>[an_old_link_and_a_link_that_is_off_open_nothing](../../tests/test_course_links.py) |

### Improve: homework
| ID | Use case | Code | Tests |
|---|---|---|---|
| FR-51 | UC-6 | [homework/assignments.py](../../backend/homework/assignments.py) | [brief_file_rubric_edit_and_download](../../tests/test_assignments.py)<br>[late_is_after_the_exact_moment](../../tests/test_assignments.py)<br>[the_file_of_an_assignment_opens_in_the_browser](../../tests/test_deadlines.py) |
| FR-52 | UC-6 | [homework/assignments.py](../../backend/homework/assignments.py), [services/uploads.py](../../backend/services/uploads.py) | [upload_limits](../../tests/test_assignments.py)<br>[a_photo_of_the_notebook_is_homework](../../tests/test_assignments.py)<br>[photos_inside_a_document_reach_the_reviewer](../../tests/test_documents_with_pictures.py)<br>[a_student_opens_their_own_file_and_it_never_runs](../../tests/test_assignments.py) |
| FR-53 | UC-6 | [homework/review.py](../../backend/homework/review.py), [homework/grading.py](../../backend/homework/grading.py) | [student_sees_nothing_before_approval_in_any_route](../../tests/test_assignments.py)<br>[lecturer_feedback_reaches_only_its_student_after_approval](../../tests/test_assignments.py) |
| FR-132 | UC-6 | [homework/publishing.py](../../backend/homework/publishing.py), [homework/deadlines.py](../../backend/homework/deadlines.py) | [a_grade_before_the_due_date_is_hidden_until_it_passes](../../tests/test_deadlines.py)<br>[a_late_upload_keeps_the_grade_that_waited](../../tests/test_edge_cases.py) |
| FR-133 | UC-6 | [homework/assignments.py](../../backend/homework/assignments.py) | [the_lecturer_hears_only_when_everyone_submitted](../../tests/test_deadlines.py) |
| FR-134 | UC-6 | [homework/email_updates.py](../../backend/homework/email_updates.py) | [a_new_assignment_and_its_grade_arrive_once](../../tests/test_deadlines.py)<br>[a_reminder_goes_only_to_whoever_did_not_submit](../../tests/test_deadlines.py)<br>[a_student_turns_the_emails_off_and_on](../../tests/browser/test_class_notes.py) |
| FR-135 | UC-19 | [homework/imports.py](../../backend/homework/imports.py), [homework/import_table.py](../../backend/homework/import_table.py), [services/github.py](../../backend/services/github.py) | [a_table_becomes_submissions](../../tests/test_imports.py)<br>[no_fixed_form](../../tests/test_imports.py)<br>[only_github_is_asked](../../tests/test_imports.py) |
| FR-136 | UC-19 | [homework/imports.py](../../backend/homework/imports.py), [js/import-submissions.js](../../frontend/js/import-submissions.js) | [every_problem_is_said_in_its_line](../../tests/test_imports.py)<br>[importing_again_brings_the_newest_version_until_there_is_a_grade](../../tests/test_imports.py)<br>[import_from_the_button_to_the_answer_of_every_line](../../tests/browser/test_import_and_quotes.py) |
| FR-139 | UC-19 | [homework/same_work.py](../../backend/homework/same_work.py), [homework/imports.py](../../backend/homework/imports.py), [homework/assignments.py](../../backend/homework/assignments.py) | [the_same_work_changes_nothing](../../tests/test_imports.py)<br>[other_work_and_the_one_of_the_lecturer_counts](../../tests/test_imports.py)<br>[both_at_the_same_moment](../../tests/test_imports.py)<br>[the_student_is_told_only_when_the_lecturer_was_first](../../tests/browser/test_import_and_quotes.py) |
| FR-141 | UC-19 | [core/common.py](../../backend/core/common.py), [courses/courses.py](../../backend/courses/courses.py), [homework/email_updates.py](../../backend/homework/email_updates.py) | [nobody_is_told_anything](../../tests/test_trial_course.py)<br>[a_student_on_the_list_cannot_find_it](../../tests/test_trial_course.py)<br>[create_paste_and_see_the_names](../../tests/browser/test_trial_course.py) |
| FR-137 | UC-6 | [homework/assessment.py](../../backend/homework/assessment.py), [homework/review_prompt.py](../../backend/homework/review_prompt.py) | [a_quote_that_is_not_in_the_work_is_removed_and_marked](../../tests/test_imports.py)<br>[the_server_adds_up_a_full_breakdown](../../tests/test_imports.py)<br>[the_points_show_the_words_they_stand_on](../../tests/browser/test_import_and_quotes.py) |
| FR-142 | UC-6 | [homework/second_opinion.py](../../backend/homework/second_opinion.py), [homework/review.py](../../backend/homework/review.py) | [two_reviews_and_the_stricter_one_is_shown](../../tests/test_assignments.py)<br>[the_main_model_is_shown_and_not_the_light_one](../../tests/test_assignments.py)<br>[the_assignment_is_solved_once_without_seeing_a_work](../../tests/test_assignments.py)<br>[points_above_the_maximum_are_corrected_and_marked](../../tests/test_imports.py)<br>[the_lecturer_sees_what_to_doubt_in_a_review](../../tests/browser/test_import_and_quotes.py) |
| FR-54 | UC-6 | [homework/grading.py](../../backend/homework/grading.py) | [approval_of_something_the_lecturer_did_not_see_is_refused](../../tests/test_assignments.py)<br>[grade_needs_the_version_and_a_newer_upload_wins](../../tests/test_assignments.py) |
| FR-55 | UC-6 | [core/models/homework.py](../../backend/core/models/homework.py), [homework/grading.py](../../backend/homework/grading.py) | [revision_from_request_to_approval_without_ai](../../tests/test_assignments.py)<br>[a_revision_is_never_due_before_the_student_sees_it](../../tests/test_edge_cases.py) |
| FR-56 | UC-6 | [homework/grading.py](../../backend/homework/grading.py) | [compare_needs_two_versions_and_text](../../tests/test_assignments.py)<br>[diff_limits](../../tests/test_assignments.py) |
| FR-57 | UC-6 | [homework/grading.py](../../backend/homework/grading.py) | [names_and_emails_do_not_reach_gemini_or_classmates](../../tests/test_assignments.py) |
| FR-58 | UC-6 | [homework/comparison.py](../../backend/homework/comparison.py) | [comparison](../../tests/test_assignments.py)<br>[shared_words_are_counted_once](../../tests/test_edge_cases.py) |
| FR-98 | UC-6 | [homework/overview.py](../../backend/homework/overview.py) | [the_lecturer_sees_who_submitted_and_a_student_does_not](../../tests/test_assignments.py)<br>[the_grades_file_has_every_student](../../tests/test_assignments.py) |
| FR-99 | UC-6 | [homework/overview.py](../../backend/homework/overview.py) | [the_home_page_lists_the_assignments_of_all_my_courses](../../tests/test_assignments.py) |

### Quick tour and help
| ID | Use case | Code | Tests |
|---|---|---|---|
| FR-103 | UC-14 | [js/tour](../../frontend/js/tour) | [the_whole_tour_fits_the_window_and_touches_nothing](../../tests/browser/test_tour.py)<br>[a_lecturer_can_try_everything](../../tests/browser/test_tour.py) |
| FR-104 | UC-14 | [js/tour](../../frontend/js/tour) | [leaving_in_the_middle_returns_to_the_same_place](../../tests/browser/test_tour.py)<br>[a_live_lecture_and_a_scanned_code_come_first](../../tests/browser/test_tour.py) |
| FR-105 | UC-14 | [app.py](../../backend/app.py) | [the_browser_keeps_the_tour_from_the_server](../../tests/browser/test_tour.py) |
| FR-130 | UC-14 | [js/help](../../frontend/js/help) | [every_place_of_a_course_explains_itself](../../tests/browser/test_area_help.py)<br>[every_part_of_a_lecture_explains_itself](../../tests/browser/test_area_help.py) |

### Summaries, Zoom and other
| ID | Use case | Code | Tests |
|---|---|---|---|
| FR-64 | UC-18 | [learning/summaries.py](../../backend/learning/summaries.py), [learning/summary_job.py](../../backend/learning/summary_job.py) | [youtube_job_from_start_to_finish](../../tests/test_summaries.py)<br>[uploaded_video](../../tests/test_summaries.py)<br>[lecturer_writes_and_clears_the_summary](../../tests/test_summaries.py) |
| FR-138 | UC-18 | [learning/recording.py](../../backend/learning/recording.py) | [the_summary_is_checked_against_the_transcript_and_the_slides](../../tests/test_summaries.py)<br>[a_long_lecture_goes_on_in_another_answer](../../tests/test_summaries.py)<br>[a_designed_summary_and_the_transcript_for_the_lecturer](../../tests/browser/test_import_and_quotes.py) |
| FR-143 | UC-18 | [learning/recording.py](../../backend/learning/recording.py), [learning/summaries.py](../../backend/learning/summaries.py) | [the_headings_are_ours_and_in_the_language_of_the_lecture](../../tests/test_summaries.py)<br>[a_summary_in_another_language_is_written_again](../../tests/test_summaries.py)<br>[a_full_quota_waits_and_goes_on_from_the_transcript_alone](../../tests/test_summaries.py)<br>[a_long_lecture_is_read_in_pieces_so_that_no_fact_is_lost](../../tests/test_summaries.py)<br>[code_that_nobody_said_is_removed](../../tests/test_summaries.py)<br>[a_failed_summary_is_written_later_from_the_saved_transcript](../../tests/test_summaries.py) |
| FR-65 | UC-18 | [classroom/media.py](../../backend/classroom/media.py) | [create_meeting](../../tests/test_media.py)<br>[zoom_link](../../tests/test_live.py) |
| FR-66 | UC-18 | [classroom/media.py](../../backend/classroom/media.py) | [webhook_signature_and_replay](../../tests/test_media.py)<br>[transcript_event_is_idempotent](../../tests/test_media.py) |
| FR-67 | UC-4, UC-6 | [core/common.py](../../backend/core/common.py), [courses/courses.py](../../backend/courses/courses.py) | [notifications_are_private](../../tests/test_courses.py)<br>[students_are_notified_of_a_new_lecture](../../tests/test_courses.py) |
| FR-68 | all | [js/i18n](../../frontend/js/i18n) | [every_text_has_hebrew](../../tests/browser/test_area_help.py)<br>[hebrew_on_every_screen](../../tests/browser/test_smartscan.py)<br>[the_page_starts_in_hebrew_and_remembers_another_choice](../../tests/browser/test_hebrew_demo.py) |

## Non-functional requirements
| ID | Code | Checked by |
|---|---|---|
| NFR-1 | [css](../../frontend/css) | [small_screens_hold_the_whole_lecture](../../tests/browser/test_core.py)<br>[everything_in_the_bar_fits_every_width](../../tests/browser/test_top_bar.py)<br>[all_eight_digits_of_the_code_are_seen_on_a_narrow_phone](../../tests/browser/test_student_details.py) |
| NFR-2 | [core/hub.py](../../backend/core/hub.py) | [load_test.py](../../tools/load_test.py)<br>[burst_is_merged_and_the_last_value_arrives](../../tests/test_hub.py)<br>[parallel_votes_count_once_per_student_and_round](../../tests/test_discussion.py) |
| NFR-3 | [core/hub.py](../../backend/core/hub.py) | [slow_phone_does_not_delay_the_class](../../tests/test_hub.py)<br>[failed_snapshot_is_retried](../../tests/test_hub.py) |
| NFR-4 | [core/common.py](../../backend/core/common.py) | [every_private_route_needs_a_sign_in](../../tests/test_permissions.py)<br>[outsider_who_guessed_the_course_id_gets_nothing](../../tests/test_permissions.py)<br>[another_courses_lecturer_gets_nothing](../../tests/test_permissions.py) |
| NFR-5 | [app.py](../../backend/app.py) | [cross_site_write_is_blocked](../../tests/test_smoke.py)<br>[other_sites_cannot_connect](../../tests/test_live.py)<br>[every_page_limits_scripts_camera_and_microphone](../../tests/test_security.py) |
| NFR-6 | [services/ai.py](../../backend/services/ai.py) | [without_a_key_nothing_is_invented](../../tests/test_count.py)<br>[invalid_ai_answers_give_no_grade](../../tests/test_assignments.py)<br>[unusable_answer_is_refused](../../tests/test_count.py) |
| NFR-7 | [services/redaction.py](../../backend/services/redaction.py), [homework/work.py](../../backend/homework/work.py) | [names_and_emails_do_not_reach_gemini_or_classmates](../../tests/test_assignments.py) |
| NFR-8 | [classroom/unclear.py](../../backend/classroom/unclear.py), [classroom/live.py](../../backend/classroom/live.py) | [a_mark_with_a_note_reaches_the_lecturer_without_a_name](../../tests/test_unclear.py)<br>[answers_are_private](../../tests/test_practice.py)<br>[projector_shows_no_personal_or_forum_content](../../tests/test_live.py) |
| NFR-9 | [core/database.py](../../backend/core/database.py) | [tests.yml](../../.github/workflows/tests.yml)<br>[everything_is_there_after_a_restart](../../tests/test_admin_portal.py)<br>[older_database_is_refused_and_not_changed](../../tests/test_security.py) |
| NFR-10 | [core/once.py](../../backend/core/once.py) | [a_question_sent_again_is_saved_once](../../tests/browser/test_lost_answers.py)<br>[a_try_that_comes_while_the_first_still_works_waits_for_it](../../tests/test_once.py) |
