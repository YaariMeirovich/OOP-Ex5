# Bugs we found and fixed

These are the 39 most instructive ones. The others are in the tests. "Simulated class", "Simulated users" and the reviewers are AI agents, not real people ([their review](feature-selection.md#review-by-simulated-users)).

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
| With 40 students waiting for a slow AI, nobody could check in, vote or sign in | Second look (AI agents) | `test_a_slow_gemini_never_takes_every_thread` |
| A mail service that was down for a few minutes used up the sign-in emails of the whole day | Second look (AI agents) | `test_a_mail_service_that_is_down_does_not_use_up_the_day` |
| A pasted list of 150 students was cut at 125 without a word | Second look (AI agents) | `test_a_long_list_of_students_is_not_cut` |
| With two windows open, saving one part of the course page replaced another part | Second look (AI agents) | `test_two_windows_never_save_over_another_part_of_the_course_page` |
| In Firefox a Hebrew sentence that changed during the lecture was drawn backwards | First run in Firefox | `test_the_way_firefox_gets_its_hebrew_translates_the_whole_page_too` checks our side. The drawing itself was checked by eye |
| In Firefox the hint inside an empty Hebrew text field was invisible | First run in Firefox | By eye |
| In the engine of Safari the due time 23:59 was shown as 59:23 on a Hebrew page | First run in WebKitGTK | By eye |
| In the high contrast mode of Windows buttons had no edges, and nothing showed which tab was open | Screens in that mode | `test_high_contrast_of_windows_keeps_edges_the_open_tab_and_icons` |
| On paper the bars of the screen covered the text | Pages saved as PDF | `test_on_paper_only_the_open_part_without_the_bars` |
| Next, back and next again, quickly: the class stayed one slide behind the clicker | A test that failed now and then | `test_quick_presses_on_the_clicker_are_never_lost` |
| A half-written assignment, grade or feedback was lost when the page was loaded again | Reading the code | `test_words_of_the_lecturer_that_were_not_sent_survive_a_reload` |
| When one student of the course had no name yet, the import gave them the work of every line with an empty cell | Reading the code | `test_an_empty_cell_is_not_a_student_without_a_name` |
| In the admin portal an error was never seen when the window was closed before the answer | Reading the code | `test_a_refusal_is_seen_also_after_its_window_was_closed` |
| In a Hebrew line a formula was shown from its end to its start: `f(3) - f(1) = 4` looked like `4 = f(1) - f(3)` | Third look | `test_a_formula_in_a_hebrew_line_is_not_turned_around` |
| In the import, a partner who was written by name got nothing, without a word, when the other student was written by email | Third look | `test_a_partner_who_is_written_by_name_is_not_forgotten` |
| The first fix for that partner gave one student the work of another with a similar name. It was live for under an hour, until the next review found it | Review of our own changes | `test_the_work_goes_only_to_whoever_is_surely_in_the_line` |
| An assignment called "Build a stack" was translated in the notification and in the browser's tab of a Hebrew page | Fourth look | `test_a_title_stays_as_it_was_written_in_a_notification_and_in_the_tab` |
| After a grade was approved the keyboard jumped to the top of the page | Fourth look | `test_after_a_grade_the_keyboard_is_at_the_next_work` |

## Browser tests that failed now and then
Nine browser tests failed now and then, on slow computers. Since 30 December we looked for the reason of each one:

| Test | Reason | What we changed |
|---|---|---|
| `test_scanner_in_the_page_reads_the_board` | The filmed code grew old while a busy computer started the camera | The film shows the current code, like a real board. On 31 December also: it waits until the camera closes |
| `test_picture_of_the_qr_checks_in` | Probably the same: the picture was read after its code changed | Like a student, the test then takes a new picture |
| `test_little_motion_and_a_window_that_changes` | It looked while the page was still moving to its new place | It waits until the page stands, for at most 10 seconds |
| `test_a_clicker_moves_the_slides_on_the_page_of_the_lecturer` | Probably the key was pressed before the live connection was ready | It waits for the connection |
| `test_after_class_the_desk_opens_at_its_top` | Not proved. We suspect a smooth scroll that a closing window started | Closing a window no longer scrolls the page |
| `test_a_double_press_in_attendance_is_sent_once` | Not proved. It failed once in one look, probably because the page was still scrolling to the button | Both presses go to the button itself |
| `test_a_summary_written_by_hand_is_not_called_a_failure` | A real bug, and not the test: entering the same lecture twice quickly could show an old message about a failed summary | The page drops the late answer, and the bug has a test of its own |
| `test_open_poll_calls_for_a_vote` | A smooth scroll still ran and carried the page away, or the slide had not arrived yet | It waits for both |
| `test_the_file_opens_and_the_grade_waits_for_the_due_date` | It read the link before the assignment had loaded | It waits until the link is visible |

A rare failure needs many runs to show that it is gone, so we do not claim that yet.
