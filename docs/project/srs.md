# Software Requirements Specification (SRS)

## 1. Introduction
SmartClass Live is a web app for a whole lecture and what comes after it. It continues the Ex2 website.

**Users**
- **Lecturer** – owns courses, runs lectures, approves attendance, join requests and grades.
- **Student** – checks in, follows the slides, asks, votes, practices and submits homework.
- **Administrator** – the one person who manages institutions, lecturers and students. It is the address in `SUPER_ADMIN_EMAIL`, not a role of an account.
- **Site manager** – runs the server, and can update the lists of people with files and a command. Usually the same person as the administrator.
- **Projector** – a window that the lecturer opens for the class.

**How to read the tables**
- M = must have, S = should have, C = could have.
- ● = new in this project, ◐ = changed since Ex2, no mark = as in Ex2.
- The missing numbers belong to features that we [took out](../history/design-decisions.md#round-9-fewer-things).

Every requirement leads to its use case, code and tests in the [traceability table](traceability.md). Check-in and SmartScan were not tried on a real phone.

## 2. Functional requirements

### Sign-in and courses
| ID | Requirement | Priority |
|---|---|---|
| FR-1 | Sign in with an email and an 8-digit code. The code is valid for 5 minutes, works once, and stops after 5 wrong tries. | M ◐ |
| FR-2 | At most one new code per email per minute, unless the last one was used. The answer does not reveal whether an email is registered. | M ● |
| FR-3 | Outside demo mode the code arrives only by email. A site without a mail service says so. | M ● |
| FR-4 | The server knows the user only from a signed session. Sign-out ends it and closes its live screens. | M ● |
| FR-5 | Users, courses and enrollments are imported from a CSV file. A bad row cancels the import. | M ● |
| FR-6 | A lecturer creates, renames and deletes courses. Each course gets a unique code. | M |
| FR-7 | A course code only creates a join request, and the lecturer decides. A declined student cannot ask again. | M ◐ |
| FR-8 | The lecturer adds and removes students. A removed student loses the live screen. | S ◐ |
| FR-9 | One live lecture per course. The lecturer can rename it, end it, and then delete it. | M |

### Who can enter, and the public test site
| ID | Requirement | Priority |
|---|---|---|
| FR-10 | Two CSV files list the lecturers and students of the institution. A preview shows every change before it is applied, on this computer or on a server. | M ● |
| FR-11 | A person removed from the files cannot sign in. The history stays, and adding the person again opens the account. | M ● |
| FR-12 | Optional: anyone with a real email can open a student account. It gives access to no course. | C ● |
| FR-13 | Emails have a daily limit. People outside the lists can use at most half of it, and updates about homework stop at half of it. | S ● |
| FR-14 | Optional: visitors open test accounts, a lecturer and five students, without a code. Amounts are limited, and there is no way to real data. | S ● |
| FR-15 | The demo and the public test course open with two finished lectures, practice questions and a course page. The demo also runs in Hebrew. | S ● |
| FR-16 | When a second tab signs in with another account, the first tab stops and explains why. | S ● |
| FR-17 | One command switches between three looks while the server runs. | C ● |

### Admin portal
| ID | Requirement | Priority |
|---|---|---|
| FR-109 | One administrator signs in with an email code and gets a separate session of 8 hours. No other session opens the portal. | M ● |
| FR-110 | The administrator's address cannot be added as an ordinary account or disabled. An account that already had it keeps its courses. | M ● |
| FR-111 | Institutions are added, edited, disabled and enabled, never deleted. Disabling one signs its people out. | M ● |
| FR-112 | Lecturers and students are added, edited, assigned, disabled and enabled. Email and role change only while the account has no work. | M ● |
| FR-113 | A CSV file is checked and shown before anything is saved. The import adds all the new people or nobody. The list can be exported. | M ● |
| FR-114 | Optional strict mode: only people with an active institution can sign in. | M ● |
| FR-115 | People of two institutions are never in one course. | M ● |
| FR-116 | Every change is written to an activity log. The numbers on the first page never count test accounts. | S ● |
| FR-117 | The portal works in Hebrew and English, from 360 px to 1920 px. | M ● |

### Attend
| ID | Requirement | Priority |
|---|---|---|
| FR-22 | The QR changes every 10 seconds. Only the lecturer can read its code from the server. | M ◐ |
| FR-23 | A code works for at most 20 seconds, and only for its own lecture. | M ◐ |
| FR-24 | A student checks in with the phone camera, the scanner in the page, a picture of the QR, or the typed digits. | M ◐ |
| FR-25 | Only enrolled students check in, once per lecture. Scanning again shows the original time. | M ◐ |
| FR-26 | Every check-in problem shows one message and one next step. | S ● |
| FR-27 | The lecturer sees the number and the list of check-ins live. | M |
| FR-28 | The lecturer types a headcount. This closes check-in, and only this number is compared with the check-ins. | M ◐ |
| FR-29 | Approving with more check-ins than people, or without a headcount, needs an explicit choice and is recorded. | M ◐ |
| FR-30 | After approval the lecturer downloads an Excel file with the name, email, time and status of every student, in the language of the page. | M ◐ |
| FR-31 | Optional: Gemini marks every head in **one photo of the whole class**, and our server counts the marks. The estimate never becomes the headcount. | C ◐ |
| FR-32 | The lecturer sees the photo with a dot on everyone who was counted. A headcount that differs from the estimate needs a confirmation. | C ● |
| FR-33 | The photo needs confirmed consent. A phone link sends it for this lecture only, until approval, a restart or the end of the lecture. | C ◐ |
| FR-70 | A student at home types the 4-digit number that the lecturer says in the call, and the lecturer decides. The report says "Home, declared", and the headcount never includes them. | S ● |
| FR-71 | The lecturer adds a student who came late or has no working phone, also after the approval. A student without a phone is counted as in the room. A late student only explains why the headcount is higher than the check-ins. | S ● |
| FR-72 | The approval saves the class list. The report says where each student was, one Excel file covers all approved lectures, and an absent student sees "Missed". The names on the lecturer's screen are hidden until **Show names** is pressed. | S ● |
| FR-73 | Opening check-in again needs a new headcount. The lecturer sees who asked from home and then scanned. | S ● |
| FR-124 | Optional: a [guided camera](../smartscan/how-it-works.md) (SmartScan) takes one photo by itself when the picture is good. | C ● |
| FR-125 | A thin frame is red while something is wrong, with one reason in words, such as a blurred picture or a class that is cut off. It turns green when the picture is approved. | C ● |
| FR-140 | On a computer with more than one camera the lecturer chooses which one takes the photo, and the choice is remembered. With one camera, or on a phone, there is nothing to choose. | C ● |
| FR-126 | The lecturer can take the photo anyway. After a time the camera also accepts a room that stays dark or somebody who stays cut off, and the review says so. The number of people never chooses the moment. | C ● |
| FR-127 | Nothing leaves the device before the lecturer checks the photo and presses **Send**. The estimate changes no attendance. | C ● |
| FR-128 | A missing camera, HTTPS, connection or detector is explained. Closing the window in any way turns the camera off, and a photo file can always be chosen. | C ● |
| FR-129 | `SMARTSCAN=0` hides the guided camera. | C ● |

### Follow
| ID | Requirement | Priority |
|---|---|---|
| FR-34 | Lecture screens update by WebSocket, and other pages every 5 seconds. After a disconnect a screen reconnects and gets the full current state. | M ● |
| FR-35 | The lecturer uploads one PDF or PPTX per lecture (20 MB, 100 slides) and can replace it. Marks and questions stay with their slide number. | M ● |
| FR-36 | Only the lecturer moves the slides during the lecture, and the server refuses slides not shown yet. All slides open after class. | S ● |
| FR-37 | The projector shows the slide, QR, check-in count and poll. It receives no names, emails, comments or questions. The lecturer can move the slides from it. | M ● |
| FR-38 | A student marks a shown slide with "I'm lost", can add a note of 300 characters, and can take it back. The lecturer sees the percentage and the notes, without names, and nothing when everybody understands. | M ● |
| FR-87 | After class the lecturer sees the marked slides and questions, the hardest slide first, with the percentage of the class. | M ● |
| FR-88 | Gemini groups the notes and questions into topics, after names and emails are removed. | S ● |
| FR-131 | After class the page says up to which slide the class got. | S ● |
| FR-96 | A student opens the slide on the whole screen, and it keeps following the lecturer. | S ● |
| FR-97 | After class a student sees the marked slides with their own notes, and can get practice questions only about them. | S ● |
| FR-100 | The lecturer prepares a lecture before class: name, slides and polls. Only the lecturer sees it. | S ● |
| FR-101 | Starting a prepared lecture opens it with its slides ready and check-in open. | S ● |
| FR-102 | Students see a prepared poll only after the lecturer opens it. | S ● |
| FR-107 | **New lecture** always begins in preparation. When the lecture starts, it opens on the students' screens, and a student in the middle of something is asked first. | M ● |
| FR-108 | In the light look, after class every tab of the lecturer shows its result before it is opened, and the list of slides shows the share that did not understand each one. | S ● |

### Questions
| ID | Requirement | Priority |
|---|---|---|
| FR-41 | Members ask and reply during and after the lecture. A question can belong to a slide. | M ◐ |
| FR-42 | The asker marks an answer "Got it" or "Still unclear". A new reply clears the mark. | S ● |
| FR-43 | The lecturer can filter open questions, grouped by slide. | S ● |
| FR-44 | A student can press "Me too" on a classmate's question. Everyone sees the number and nobody sees who. | S ● |

### Polls
| ID | Requirement | Priority |
|---|---|---|
| FR-46 | Polls have 2–12 options, single or multiple choice, and comments. A student sees the results after voting. The projector shows them when the poll closes. | M ◐ |
| FR-47 | A live poll closes with the lecture. A poll on a past lecture has a time limit. | M |
| FR-48 | Concept question: vote, discuss, vote again. Afterwards both rounds are shown. | S ● |
| FR-49 | Until a concept question closes, students and the projector receive no results and no correct answer. | M ● |
| FR-79 | The lecturer sees how many students changed their answer, when at least 5 voted in both rounds. | S ● |
| FR-81 | While a concept question is open in a live lecture, no other poll can be open. | S ● |

### Practice
| ID | Requirement | Priority |
|---|---|---|
| FR-89 | Gemini writes private practice questions from the slides and assignments that the student chose. Slides not shown yet are not used. | M ● |
| FR-90 | Each kind of question has its own way to answer: a choice, code, or text with a photo or screenshot. Practice is in the page of the course, only for students. | M ● |
| FR-91 | The solution arrives only after a right answer, or when the student opens it. Nobody else sees the answers of a student. | S ● |
| FR-118 | A chat with the AI answers from the slides and from what the student marked, and gives only hints about graded assignments. A backup model takes over when the first one fails. | M ● |
| FR-119 | A student can mark a topic as understood and take it back. The lecturer does not see it. | S ● |
| FR-120 | While the AI writes, the other questions stay open. A failure is explained and can be tried again. | S ● |
| FR-121 | A student can ask for up to three hints for a question, each a step further. | S ● |

### Course page and joining
| ID | Requirement | Priority |
|---|---|---|
| FR-92 | The lecturer adds a syllabus as a file (PDF, Word or text, 5 MB) or as pasted text, and Gemini makes a course page. Without a key simple rules arrange the text. | M ● |
| FR-93 | The lecturer edits the page, and students see it only after it is published. | M ● |
| FR-94 | The lecturer adds students by email. Whoever has no account joins at the first sign-in, and a refused email is shown with the reason. | M ● |
| FR-95 | Deleting a course or an ended lecture asks first and names it. Every course numbers its own lectures from 1. | S ◐ |
| FR-106 | An invitation link brings a student into the course right after the sign-in. The lecturer can replace it or turn it off. | M ● |

### Improve: homework
| ID | Requirement | Priority |
|---|---|---|
| FR-51 | The lecturer creates, edits and deletes assignments, with an optional file and rubric. The due hour is shown in the reader's time zone, and later work is marked late. A PDF, picture or text file opens in the browser without a download. The AI review reads this file too, with the drawings in it. | M ◐ |
| FR-52 | A student submits up to 10 files (50 MB together), also photos and screenshots (12 MB each), and can open them again. The AI review also reads the formulas of a Word file and sees the pictures inside a Word file or a PDF, up to 12 for each work. A long screenshot is sent in pages, and the files of a ZIP that is beside or inside the work are read too. | M ◐ |
| FR-53 | Gemini suggests a review and a grade, and the lecturer can add feedback. The student sees none of it before the lecturer approves. | M ◐ |
| FR-132 | A grade approved before the due date is published by itself when the date passes, to the whole class together. A grade nobody approved stays hidden. | M ● |
| FR-133 | The lecturer gets no notification about each submission, only one when everyone submitted. | S ● |
| FR-134 | Students get emails about a new assignment, a published grade (without the grade itself) and an assignment or a revision due within 24 hours that they did not submit. They can turn these emails off. | S ● |
| FR-135 | The lecturer imports an Excel or CSV file with a student, or a few who worked together (email or name), and a link to a public GitHub repository in each line. An email is sure. A name beside the email of another student gets no work, and the lecturer is told. Every repository becomes an ordinary submission. | M ● |
| FR-136 | Every line of the file gets an answer: added, not replaced, or why not. Work that has a grade is never replaced, and imported work is never called late. | M ● |
| FR-139 | When a student handed in for the same assignment too, the contents are compared without names, folders and line ends. The same content changes nothing. Other content: until the grade is out the work of the lecturer counts, whoever was first, and the newest one of the student is kept aside. Only a student who comes after the lecturer is told that the work of the lecturer is the one that will be graded. | M ● |
| FR-141 | A course can be created as a trial, to try the import and the AI review on real work. Only its lecturer can open it. Its students are a list of names and emails: nobody on it gets access, an account, an email, a notification or a grade. A trial course cannot become an ordinary one. | S ● |
| FR-137 | The AI review gives points for each criterion with quotes from the work. A quote that is not in the work is removed, and the lecturer is told. The server adds up the points. | S ● |
| FR-142 | Every work gets two separate AI reviews, and both are compared with a solution or checks that the AI wrote without seeing the work. The review of the main model is shown, and when one model wrote both, the stricter one. The lecturer, and not the student, sees when the two are 10 points apart or more, that code was not run, points that were corrected, the solution, and which model wrote. | S ● |
| FR-54 | The lecturer cannot approve a version that changed after they opened it. | S ● |
| FR-55 | With the approval the lecturer can ask for a revision: 1–5 checklist items and an optional due date, which must be after the student can see the request. Without that date the new version is never marked late. The approved grade stays until the new one is approved. | S ● |
| FR-56 | The lecturer sees the old and new version, with a text comparison when both have text. | S ● |
| FR-57 | Approved AI reviews appear in the class feedback without name or grade. A student sees those of classmates, and their own in their review. | M |
| FR-58 | The lecturer compares submissions. Text overlap is a hint, not proof of copying. | M |
| FR-98 | Only the lecturer sees who submitted, who did not and what waits for a grade, and downloads the grades to Excel. | M ● |
| FR-99 | The home page lists the open assignments of all courses. | S ● |

### Quick tour and help
| ID | Requirement | Priority |
|---|---|---|
| FR-103 | At the first sign-in a student or lecturer is offered a quick tour of six stops, with a sample course. **Help** opens it again. | S ● |
| FR-104 | Leaving the tour removes the sample course and returns to the same place. The tour is not offered during a live lecture or while a scanned code waits. | S ● |
| FR-105 | The page of the tour cannot connect to the server or open the camera. | M ● |
| FR-130 | A **?** beside the title of every area explains the place, with an invented example. | S ● |

### Summaries, Zoom and other
| ID | Requirement | Priority |
|---|---|---|
| FR-64 | Gemini summarizes a recording (500 MB) or a public YouTube link in the background. The lecturer can write or edit the summary. | M |
| FR-138 | Before the summary Gemini writes a full transcript with times, and after it the summary is compared with the transcript and the slides, and corrected. Only the lecturer sees the transcript. | S ● |
| FR-143 | The summary is in the language of the lecture, with fixed headings. When Google's limit for a minute is used, the app waits and goes on from the transcript. A long lecture is first read in pieces, so that dates, points and rules are not lost, and code that nobody said is removed. The lecturer can write the summary again from the saved transcript, without the recording. | S ● |
| FR-65 | Optional: create a Zoom meeting and show its link. | C ● |
| FR-66 | Optional: a signed Zoom event adds key sentences from the transcript, chosen without AI and without speaker names. | C ● |
| FR-67 | In-app notifications, private to each user. | S |
| FR-68 | The interface works in English and Hebrew (right to left). | S |

## 3. Non-functional requirements
| ID | Requirement | How we know that it holds |
|---|---|---|
| NFR-1 | **Simple:** the pages work in a phone browser from 360 px, also held sideways, with nothing to install and nothing wider than the screen. | Browser tests in nine widths, and of the lecture, the opening page and the tour held sideways |
| NFR-2 | **Live:** with 100 students in one lecture no message, vote or check-in is lost. 95% of the phones show a new slide or poll within 0.5 seconds, and 95% of the check-ins are answered within 2 seconds. | The load test fails otherwise. It runs on every push, on one computer without Wi-Fi |
| NFR-3 | **Robust:** a slow phone does not delay the others. A phone that takes no update for 5 seconds is disconnected, and gets the full state when it returns. | A test with a frozen phone |
| NFR-4 | **Security:** every private route refuses signed-out users, students outside the course and lecturers of other courses. | A test goes over all the routes of the server, so a new route is checked too |
| NFR-5 | **Other sites** cannot send commands, open the live connection, put the site in a frame or run their scripts in it. | Tests with a foreign origin, and of the headers |
| NFR-6 | **AI honesty:** a missing key or a bad answer gives a clear message, never an invented count, grade or summary. | Tests with no key, with errors and with broken answers |
| NFR-7 | **Student data for AI:** the student's name and all email addresses are removed from the text of homework before it is sent. | A test reads what was sent |
| NFR-8 | **No names:** the lecturer never receives who marked a slide, who changed a vote, or a student's practice answers. | Tests search the answers of the server for names and emails |
| NFR-9 | **Runs anywhere:** Windows, macOS, Linux or Docker, with one worker and SQLite. | GitHub tests Linux and Docker on every push. Windows was tried by hand. macOS was not tested |
| NFR-10 | **Once:** when the connection fails and the person presses again, a question, poll, course or assignment is not created twice. | Tests lose the answer of the server on its way and press again |

## 4. Privacy: what is kept
We write "names are not shown" and not "anonymous", because the server knows more than the screen shows.

| Data | What happens |
|---|---|
| Sign-in code | Only a keyed hash is stored. The email service of the site gets the address and the code |
| Updates by email | The email service gets the address, the course, the title of the assignment and its due date, never the grade. We keep which update was sent to whom |
| Removed people | The account is switched off, not deleted, so attendance and grades stay correct |
| Class list | Saved at the approval, with names and emails |
| Requests from home, late, no phone | Kept with the lecture. Only the lecturer and that student see them |
| Admin portal | Shows names, emails, roles, institutions and the number of courses. Never grades, submissions, questions or notes |
| Class photo | Sent to Gemini, smaller and without location or other metadata. The app keeps the number and not the photo, but [Google has its own rules](../smartscan/how-it-works.md#what-happens-at-google) |
| Live picture of the guided camera | Stays on the device |
| "Me too" | The email is kept, only to count each student once |
| Questions and replies | Shown with the name to the course, never on the projector |
| Practice answers and hints | Kept with the email, and the lecturer cannot see them. Pictures are sent to Gemini and not saved |
| Chat with the AI | The last 100 messages are kept until the student starts a new chat. The lecturer cannot see them, and the student's name and emails are removed before sending |
| Homework | Text goes to Gemini without the name of the student, the full names of the others in the course, and emails. Pictures, also those inside a document, and scanned PDFs are sent as they are, so names inside them stay |
| Imported repositories | Downloaded from GitHub and kept like any other submission. Work of the student that does not count because of it stays on the server until the assignment is deleted |
| Students of a trial course | Names and emails stay in the list of that course and disappear with it. The numbers beside them in a pasted table (an ID, a phone) are not sent to the server |
| Recording and transcript | The recording goes to Gemini and is deleted there after the summary. The app keeps the transcript with the lecture, for the lecturer only. Voices of students can be in it, without their names |
| Syllabus | Kept with the course, and sent to Gemini when there is a key |
| Daily copies of the database | Kept for a week, so something that was deleted disappears from them after 7 days |

**"I'm lost": the lecturer sees a number and the notes, never a name.**
- The database keeps the email with the mark, so that a press counts once. No screen or route shows it to the lecturer or to classmates.
- A note is shown in the student's own words, so it can reveal who wrote it.
- In a very small class the lecturer can guess who pressed.
- The marks are deleted with the lecture.
