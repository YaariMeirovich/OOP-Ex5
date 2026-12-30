# Security: what could go wrong and what stops it

Each line has a test. Tests and reviews by AI agents find many mistakes, but they are not a professional security check.

| Danger | What stops it | Test |
|---|---|---|
| A student opens the page or the data of another course | Every private route checks the signed-in person and the course | [test_permissions.py](../../tests/test_permissions.py) goes over all the routes |
| Somebody acts as another person | The identity comes only from a signed cookie that scripts cannot read, never from the request | `test_client_cannot_choose_an_identity`, `test_forged_and_expired_tokens` |
| Guessing a sign-in code | 8 digits, 5 minutes, 5 tries, and limits for each address. Only a keyed hash is stored | `test_five_wrong_guesses_cancel_the_code`, `test_code_is_stored_only_as_a_digest` |
| Finding out who is registered | The same answer for every address | `test_unregistered_email_gets_the_same_answers` |
| Checking in from home with the QR | A code lives up to 20 seconds, only the lecturer can read it, and the lecturer counts the room | `test_student_never_receives_the_code` |
| Another site sends commands with the student's cookie | The origin of every change and of the live connection is checked | `test_cross_site_write_is_blocked`, `test_other_sites_cannot_connect` |
| Text of a user runs as a script | Text is escaped. The browser runs only script files of our site: a script written inside a page is blocked | `test_every_page_limits_scripts_camera_and_microphone` |
| A harmful file | Limits before and while reading, ZIP and Word bombs are refused, student code is shown and never run | `test_zip_bombs_are_not_unpacked`, `test_a_student_opens_their_own_file_and_it_never_runs` |
| A formula in a name runs in Excel | Such text is written as plain text | `test_report_neutralises_formulas` |
| Two people change the same thing | A write lock, unique rows in the database, and a version for every grade | `test_parallel_scans_make_one_row`, `test_grade_needs_the_version_and_a_newer_upload_wins` |
| A link in an Excel file sends our server to another place | The address is built from the name of the repository and always goes to GitHub. Redirects are not followed, and the size is limited | `test_only_github_is_asked`, `test_a_repository_that_is_too_large`, `test_a_table_that_unpacks_to_a_huge_one` |
| Names leave to the AI | Name and email addresses are removed from texts, and location and other metadata from photos | `test_names_and_emails_do_not_reach_gemini_or_classmates`, `test_photos_are_shrunk_turned_and_stripped` |
| A visitor of the test site reaches real people | Test accounts and real accounts never share a course | `test_sandbox_and_real_courses_never_meet` |
| Secrets in the log or in Git | Keys are only in the settings of the server. The log has no addresses, tokens or search words | `test_access_log_has_no_private_words`, `test_health_never_reports_secrets` |
| Data lost by a mistake | One copy of the database a day, for a week | `test_one_copy_a_day_for_the_last_week` |

**Packages.** On 30 December 2026 `pip-audit` found one open problem in our Python packages: CVE-2026-137940 in Pillow, which has no fixed version yet. It is in a part of Pillow (`ImageMath`) that we do not use.

**What stays open** is in the [known limits](testing-strategy.md#known-limits) and in [what is kept](srs.md#4-privacy-what-is-kept).
