# Class & Sequence Diagrams

**Short on time?** These three show the main idea: [the overview](#overview), [a live update and a reconnect](#live-update-and-reconnect), and [a slide that was not understood](#a-slide-that-was-not-understood).

## 1. Class diagram
The tables are in `backend/core/models/`, one file for each subject. A class also holds the rules of its own state: a `Poll` knows when a second vote may start.

There are more than 40 classes, so a small overview comes first, and then one diagram for each area. The diagrams leave out the numeric `id`, minor columns and helper methods. An empty box is a class from another area.

### Overview

```mermaid
classDiagram
    direction LR
    Course "1" *-- "*" StudentCourse
    Course "1" *-- "*" Session
    Course "1" *-- "*" LectureDraft
    Course "1" *-- "*" Assignment
    Course "1" *-- "*" PracticeQuestion
    Session "1" *-- "*" AttendanceRecord
    Session "1" *-- "*" Poll
    Session "1" *-- "*" ForumPost
    Session "1" *-- "*" SlideFlag
    Assignment "1" *-- "*" Submission
    PracticeQuestion "1" *-- "*" PracticeAnswer
    Institution "0..1" -- "*" ManagedAccount
    User "1" -- "0..1" ManagedAccount
```

| Sign | Meaning |
|---|---|
| Filled diamond | Belongs to the other class and is deleted with it |
| Triangle | Inherits from |
| Plain line or arrow | A link. Nothing is deleted through it |
| Dashed arrow | Uses |

### Accounts and administration
`User` is an account. `Member` is a person in the membership files of the institution. The two sessions here are sign-in sessions, not lectures.

```mermaid
classDiagram
    direction LR
    class User {
        +str email
        +str name
        +str role
    }
    class Member {
        +str email
        +str role
        +bool active
    }
    class Institution {
        +str name
        +str name_key
        +bool active
    }
    class ManagedAccount {
        +int user_id
        +int institution_id
        +bool active
    }
    class AdminAction {
        +datetime at
        +str actor
        +str action
        +int user_id
        +int institution_id
        +str detail
    }
    class AdminSession {
        +str digest
        +str email
        +int expires
    }
    class LoginChallenge {
        +str email
        +bytes digest
        +int issued
        +int attempts
    }
    class LoginSession {
        +str id
        +str email
        +int expires
    }
    class MailCount {
        +int day
        +int sent
        +int to_new
    }
    User "1" -- "0..1" ManagedAccount : managed in the portal
    Institution "0..1" -- "*" ManagedAccount : people
    AdminAction "*" --> "0..1" User : about
    AdminAction "*" --> "0..1" Institution : about
```

### Course

```mermaid
classDiagram
    direction LR
    class Course {
        +str course_id
        +str title
        +str description
        +str lecturer_email
    }
    class StudentCourse {
        +str student_email
        +str course_id
    }
    class JoinRequest {
        +str student_email
        +str course_id
        +bool declined
    }
    class CourseInvite {
        +str email
        +str course_id
    }
    class CourseLink {
        +str course_id
        +str token
    }
    class CoursePage {
        +str course_id
        +json sections
        +bool published
        +bool by_ai
        +str file_name
    }
    class TrialCourse {
        +str course_id
    }
    class TrialStudent {
        +str course_id
        +str email
        +str name
    }
    class Notification {
        +str recipient_email
        +str course_id
        +str kind
        +str title
        +str message
        +str target_type
        +int target_id
        +datetime read_at
    }
    Course "1" *-- "*" StudentCourse : students
    Course "1" *-- "*" Notification : notifications
    Course "1" *-- "*" JoinRequest : join_requests
    Course "1" *-- "*" CourseInvite : invites
    Course "1" *-- "0..1" CourseLink : link
    Course "1" *-- "0..1" CoursePage : page
    Course "1" *-- "0..1" TrialCourse : trial
    TrialCourse "1" *-- "*" TrialStudent : students
```

### Lecture and attendance
A `Session` is one lecture.

```mermaid
classDiagram
    direction LR
    class Session {
        +str course_id
        +str title
        +bool is_active
        +datetime started_at
        +datetime ended_at
        +bool attendance_open
        +int attendance_round
        +json photo_counts
        +int headcount
        +datetime approved_at
        +bool approved_with_discrepancy
        +int slide
        +int slide_count
        +str zoom_url
        +str ai_summary
        +str transcript_summary
        +open_check_in()
        +count_people(people)
        +approve_attendance(check, class_list, allow_mismatch)
        +restart_attendance()
        +require_no_vote(alone)
        +end()
    }
    class AttendanceRecord {
        +int session_id
        +str student_email
        +str student_name
        +datetime timestamp
    }
    class AttendanceException {
        +int session_id
        +str student_email
        +str student_name
        +str kind
        +str status
    }
    class ClassList {
        +int session_id
        +json people
    }
    class RoomCheck {
        +int scanned
        +int people
        +int no_phone
        +int late
        +str status
        +str message
    }
    class RotatingCode {
        +int lecture_id
        +at(moment)
        +accepts(code, moment)
    }
    Course "1" *-- "*" Session : sessions
    Session "1" *-- "*" AttendanceRecord : attendance_records
    Session "1" *-- "0..1" ClassList : class_list
    Session "1" *-- "*" AttendanceException : exceptions
    Session ..> RoomCheck : approve_attendance
    RotatingCode ..> Session : lecture_id
```

### Preparing a lecture, and polls

```mermaid
classDiagram
    direction LR
    class LectureDraft {
        +str course_id
        +str title
        +int slide_count
        +int session_id
        +require_not_started()
    }
    class DraftPoll {
        +int draft_id
        +str question
        +json options
        +bool allow_multiple
        +bool is_concept
        +int correct_option
    }
    class Poll {
        +int session_id
        +str question
        +json options
        +bool allow_multiple
        +bool is_active
        +bool is_concept
        +int correct_option
        +int round
        +int slide
        +votes_in(number)
        +before_and_after()
        +start_second_vote()
        +require_vote(option, round)
        +after_press(chosen, option, wanted)
        +close()
    }
    class PollVote {
        +int poll_id
        +int round
        +str student_email
        +int option
    }
    class PollComment {
        +int poll_id
        +str email
        +str author_name
        +str message
    }
    Course "1" *-- "*" LectureDraft : drafts
    LectureDraft "1" *-- "*" DraftPoll : polls
    Session "0..1" *-- "0..1" LectureDraft : draft
    Session "1" *-- "*" Poll : polls
    Poll "1" *-- "*" PollVote : votes
    Poll "1" *-- "*" PollComment : comments
```

### The live lecture in memory
These two classes are not tables. They live only while somebody has the lecture open.

```mermaid
classDiagram
    direction LR
    class Room {
        +int session_id
        +set clients
        +run() sends one state after every change
        +deliver(client) one task for each screen
    }
    class Client {
        +WebSocket socket
        +str email
        +str role
        +str latest
        +send(text)
    }
    Room "1" o-- "*" Client : clients
    Room ..> Session : session_id
```

### Long work in the background
An import, an AI review and a summary of a recording go on after the page got its answer. Each one is an object that knows its own state. None of them is a table.

```mermaid
classDiagram
    direction LR
    class ImportJob {
        +bool running
        +plan(assignment_id, lines, members)$ ImportJob
        +start()
        +run()
        +view()
    }
    class ImportRow {
        +str state
        +str message
        +run(assignment_id)
    }
    class ImportedWork {
        +str email
        +save()
    }
    class Repository {
        +str owner
        +str name
        +str branch
        +download(target)
    }
    class Review {
        +int submission_id
        +str version
        +start(delays)
        +run_now()
        +give_up()
    }
    class Reviewer {
        +str solution
        +assess()
    }
    class Work {
        +str instructions
        +str answer
    }
    class Assessment {
        +int score
        +str review
        +read(reply, answer, pictures)$ Assessment
    }
    class Criterion {
        +float score
        +float max_score
        +list evidence
        +check_quotes(work, pictures)
    }
    class SummaryJob {
        +str stage
        +str error
        +start(email)
        +run()
        +view(for_lecturer)
    }
    class Recording {
        +str link
        +send(name)
        +forget()
    }
    ImportJob "1" *-- "1..*" ImportRow : rows
    ImportRow --> "0..1" Repository : downloads
    ImportRow ..> ImportedWork : one for each student
    ImportedWork ..> Review : starts
    Review ..> Reviewer : asks
    Reviewer --> Work : reads without names
    Reviewer ..> Assessment : checks the answer
    Assessment "1" *-- "*" Criterion : criteria
    SummaryJob --> "0..1" Recording : source
```

### Questions and slides that were not understood

```mermaid
classDiagram
    direction LR
    class ForumPost {
        +int session_id
        +str student_email
        +str student_name
        +str message
        +int slide
        +str asker_status
    }
    class ForumReply {
        +int post_id
        +str author_email
        +str author_name
        +str message
    }
    class QuestionSupport {
        +int post_id
        +str student_email
    }
    class SlideFlag {
        +int session_id
        +str student_email
        +int slide
        +str note
    }
    class UnderstoodSlide {
        +int session_id
        +str student_email
        +int slide
        +bool understood
    }
    class UnclearReport {
        +int session_id
        +str overview
        +json topics
    }
    class Transcript {
        +int session_id
        +str text
        +bool complete
    }
    Session "1" *-- "*" ForumPost : forum_posts
    Session "1" *-- "*" SlideFlag : flags
    Session "1" *-- "*" UnderstoodSlide : understood
    Session "1" *-- "0..1" UnclearReport : unclear_report
    Session "1" *-- "0..1" Transcript : transcript
    ForumPost "1" *-- "*" ForumReply : replies
    ForumPost "1" *-- "*" QuestionSupport : supports
```

### Homework

```mermaid
classDiagram
    direction LR
    class Assignment {
        +str course_id
        +str title
        +str description
        +str due_date
        +str rubric
        +str reference_name
        +str comparison_report
    }
    class Submission {
        +int assignment_id
        +str student_email
        +str filename
        +datetime submitted_at
        +str ai_status
        +str llm_review
        +str llm_grade
        +bool final_grade_approved
        +str feedback
        +json revision
        +json history
        +published() bool
        +imported() bool
        +lecturer_decides() bool
        +lecturer_was_first() bool
        +set_aside(filename, stored_path, submitted_at)
        +archive(answer)
        +put_version(filename, stored_path, text, note, answer)
        +approve(grade, due)
        +save_draft(grade)
        +ask_for_revision(items, due_date)
    }
    class SetAsideWork {
        +int submission_id
        +str filename
        +datetime submitted_at
    }
    class HeldGrade {
        +int submission_id
        +datetime approved_at
    }
    class EmailUpdate {
        +int assignment_id
        +str email
        +str kind
        +str state
    }
    class EmailOptOut {
        +str email
    }
    Course "1" *-- "*" Assignment : assignments
    Assignment "1" *-- "*" Submission : submissions
    Submission "1" *-- "0..1" HeldGrade : waits for the due date
    Submission "1" *-- "0..1" SetAsideWork : aside
    Assignment "1" *-- "*" EmailUpdate : email_updates
```

### Practice
Each kind of question is a class. All four are stored in the same table, and `kind` says which class it is.

```mermaid
classDiagram
    direction LR
    class PracticeQuestion {
        +str course_id
        +str student_email
        +str kind
        +str question
        +json options
        +int correct_option
        +str solution
        +str source
        +int session_id
        +int slide
        +bool by_ai
        +of_kind(kind) type
        +extra_fields(item) dict
        +answer_for(student_email) PracticeAnswer
    }
    class ChoiceQuestion {
        +has_option(option) bool
        +result_of(option) str
    }
    class CodeQuestion
    class TextQuestion
    class MathQuestion
    class PracticeAnswer {
        +int question_id
        +str student_email
        +int option
        +str text
        +str result
        +bool opened
        +str feedback
    }
    class PracticeHint {
        +int question_id
        +str student_email
        +str text
    }
    class TutorMessage {
        +str course_id
        +str student_email
        +bool by_ai
        +str text
    }
    Course "1" *-- "*" PracticeQuestion : practice_questions
    Course "1" *-- "*" TutorMessage : tutor_messages
    PracticeQuestion "1" *-- "*" PracticeAnswer : answers
    PracticeQuestion "1" *-- "*" PracticeHint : hints
    PracticeQuestion <|-- ChoiceQuestion
    PracticeQuestion <|-- CodeQuestion
    PracticeQuestion <|-- TextQuestion
    PracticeQuestion <|-- MathQuestion
    PracticeQuestion "*" --> "0..1" Session : session_id
```

### Files that come in and go out
These classes are not tables. They live while one request is answered.

```mermaid
classDiagram
    direction LR
    class Work {
        +str instructions
        +str rubric
        +str brief
        +str answer
        +str listed
        +list pictures
        +of(submission, names) Work
        +key() tuple
    }
    class WordReader {
        +list parts
        +read(xml, most) str
    }
    class Lists {
        +label(number, level) str
    }
    class Progress {
        +list members
        +list missing
        +int waiting
        +numbers() dict
    }
    class CourseAttendance {
        +list lectures
        +names() dict
        +status(email, lecture) str
        +student_rows(clock) list
        +lecture_rows(clock) list
    }
    class Clock {
        +int offset
        +str name
        +local(moment) datetime
    }
    Work ..> Submission : made from
    WordReader *-- Lists : lists
    Progress ..> Assignment : counts
    CourseAttendance o-- Session : lectures
    CourseAttendance ..> Clock : writes times with
```

`Work` is a submission as Gemini gets it, without names and emails. `WordReader` reads the text of a Word file, and `Lists` counts the numbers that Word shows but does not save. `CourseAttendance` is the Excel file of a whole course.

### Notes on the classes
- **The rules of a lecture, a poll and a submission are methods of their classes** (`Session`, `Poll`, `Submission`). The routes check who asks, and call them.
- **`CodeQuestion`, `TextQuestion` and `MathQuestion` differ only in what they say about themselves:** the words for Gemini, and whether a photo is an answer. `ChoiceQuestion` has rules of its own. The routes never compare `kind` with a word, so a new kind is one more class.
- **Not tables:** `RoomCheck` compares the check-ins with the headcount. `RotatingCode` makes and checks the code in the QR.
- **A lecture in preparation is a `LectureDraft`, not a `Session`,** so students never see it. Starting it makes a `Session`. Opening a `DraftPoll` makes a `Poll`.
- **Most tables link people by email, not by a foreign key.** A person who left the course therefore stays in an old attendance report.
- **A practice question stays when its lecture is deleted.** Its `session_id` becomes empty.

### Rules that the database itself enforces
| Table | Unique | Why |
|---|---|---|
| `User`, `Member` | email | One entry for each person |
| `Institution` | name_key | The same name in another spelling is not added twice |
| `ManagedAccount` | user | At most one institution for a person |
| `Course` | course_id | The ID that students type |
| `StudentCourse`, `JoinRequest`, `CourseInvite` | person, course | One enrollment, one request, one invitation |
| `TrialCourse`, `TrialStudent` | course; course and email | A course that only its lecturer sees, and the names on its list |
| `CoursePage`, `CourseLink` | course | One page and one invitation link |
| `AttendanceRecord` | lecture, student | One check-in, even with two quick scans |
| `AttendanceException` | lecture, student | At home, late or without a phone: one entry |
| `PollVote` | poll, round, student, option | The first and second vote are separate |
| `SlideFlag`, `UnderstoodSlide` | lecture, student, slide | One mark for a slide |
| `QuestionSupport` | question, student | "Me too" counts once |
| `Submission` | assignment, student | One current version. Earlier approved ones are in `history` |
| `PracticeAnswer` | question, student | Only the last answer is kept |
| `EmailUpdate` | assignment, person, kind, version | The same update is never sent twice |
| `EmailOptOut` | email | Whoever turned the updates off |

### Main functions
| Area | Functions |
|---|---|
| Sign-in | `auth.identify`, `auth.current_user`, `access.blocked`, `mail.send_code` |
| Permissions | `common.member_course`, `common.lecturer_course`, `guard.require_admin` |
| People | `members.compare`, `members.apply`, `users.assign`, `transfer.confirm` |
| Attendance | `RotatingCode.accepts`, `RoomCheck.status`, `Session.approve_attendance`, `exceptions.receipt` |
| Photo estimate | `pictures.from_upload`, `count.ask_gemini`, `count.read_heads` |
| Guided photo (in the browser) | `createScanGuide().see`, `createScanCamera().still`, `createPersonDetector().detect` |
| Live lecture | `live.snapshot`, `hub.publish`, `drafts.start`, `Poll.start_second_vote` |
| What was not understood | `unclear.mark_slide`, `unclear.write_report` |
| Practice | `practice.practice`, `practice.shown`, `tutor.ask_gemini` |
| Course page | `page.sections_from`, `page.page_view` |
| Recordings | `SummaryJob.run`, `recording.transcribe`, `recording.write`, `recording.check` |
| Homework | `ImportJob.plan`, `ImportRow.run`, `ImportedWork.save`, `Repository.download`, `Review.run`, `Reviewer.assess`, `Assessment.read`, `Criterion.check_quotes`, `grading.set_grade`, `publishing.publish_grades`, `overview.assignment_progress` |

## 2. Sequence diagrams

### Sign in with a one-time code
The code has 8 digits. It works for 5 minutes and allows 5 tries. In demo mode no email is sent, and the page gets the code.

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant A as auth.py
    participant DB as SQLite
    participant M as Email service

    U->>B: Enter email
    B->>A: POST /api/auth/request-otp
    A->>A: One request per minute for this email
    opt This email may sign in
        A->>DB: Save a keyed hash of the code
    end
    A-->>B: Same answer for every email
    A-)M: Send the code, if this email may sign in
    U->>B: Enter code
    B->>A: POST /api/auth/verify-otp
    A->>DB: Lock, then check the hash, the time and the tries
    alt Code is correct
        A->>DB: Delete the code, save the login
        A-->>B: Signed session cookie (HttpOnly)
    else Wrong or expired code
        A-->>B: 401 Invalid or expired code
    end
```

### Other ways to sign in
```mermaid
flowchart TB
    A["Email"] --> C{"Daily limit of emails left?"}
    C -- "no" --> F["Error 503, the same for every email"]
    C -- "yes" --> B{"Who is it?"}
    B -- "switched off" --> X["Same answer, no email"]
    B -- "known" --> M["Email a code"]
    B -- "new" --> D{"Invited by a lecturer, or open student sign-up?"}
    D -- "no" --> X
    D -- "yes" --> E{"Half of the daily limit left?"}
    E -- "no" --> X
    E -- "yes" --> M
    M --> S["Correct code: session. A new person becomes a student"]
    T["Test account"] --> O{"Open to everybody?"}
    O -- "yes" --> S2["Session. Test accounts and real people never share a course"]
    O -- "no" --> P["Private invite code"] --> S2
```

### Update the people of the institution
```mermaid
sequenceDiagram
    actor M as Manager
    participant T as tools/members.py
    participant S as sync.py on the server
    participant D as Database
    M->>T: manage.py members preview --site
    T->>S: Both lists and the secret key
    S->>S: Check the key, then read the lists
    S->>D: Compare, change nothing
    S-->>T: Who is added, changed or switched off
    T-->>M: Print the preview
    M->>T: manage.py members apply --site
    T->>S: Ask for a new preview
    S-->>T: The preview and its digest
    M->>T: Type "yes"
    T->>S: Both lists and the digest
    alt The people changed since the preview, or most would be switched off
        S-->>T: Refused, nothing changed
    else
        S->>D: Apply everything in one transaction
        S->>S: Close the open screens of the people who were switched off
        S-->>T: Done
    end
    T-->>M: Print the result
```

The option `--allow-many` allows a change that switches off most of a list.

### The administrator signs in and adds a person
```mermaid
sequenceDiagram
    actor M as Administrator
    participant A as auth.py
    participant P as backend/admin
    participant D as Database
    actor S as New student
    M->>A: Email, then the code from the email
    A->>D: Check the code, as for everybody
    A->>A: Is this the address in SUPER_ADMIN_EMAIL?
    A-->>M: A separate cookie for /api/admin, for 8 hours
    M->>P: Name, email, role, institution
    P->>D: Check the administrator again
    alt Not the administrator
        P-->>M: 401 or 403
    else
        P->>D: One transaction: User, ManagedAccount and AdminAction
        P-->>M: Saved
        S->>A: Ask for a code and sign in
        A->>D: access.blocked: are the person and the institution active?
        A-->>S: The courses page
    end
```

### Check in with the QR
```mermaid
sequenceDiagram
    participant P as Projector
    participant A as attendance.py
    actor S as Student phone
    participant DB as SQLite
    participant H as hub.py

    loop Every 10 seconds
        P->>A: GET /api/sessions/{id}/qr (lecturer only)
        A-->>P: Link with the lecture and 8 digits
    end
    S->>P: The phone camera reads the QR and opens the link
    Note over S: Signs in first if needed
    S->>A: POST /api/attendance/scan
    A->>DB: Lock, then check the rules in this order
    alt Not enrolled
        A-->>S: Error code
    else Already checked in
        A-->>S: Success with the first time
    else Check-in closed, or old code
        A-->>S: Error code
    else Valid (current or previous code)
        A->>DB: Save the check-in
        A-->>S: You are checked in
        A->>H: Publish
        H-->>P: New check-in count
    end
    Note over S: For each error code the page shows one message and one next step
```

### Count the room and approve
```mermaid
sequenceDiagram
    actor L as Lecturer
    participant A as attendance.py
    participant C as count.py
    participant G as Gemini
    participant DB as SQLite

    L->>A: Close check-in
    A->>DB: Save that check-in is closed
    opt One photo of the whole class, with consent
        L->>C: POST /api/sessions/{id}/photos
        C->>C: Make smaller, remove metadata
        C->>G: One request. Mark every head
        G-->>C: The place of every head
        C->>DB: Count the marks. Save the number, not the photo
        C-->>L: The number and the places, for the dots
    end
    L->>A: POST headcount (typed by the lecturer)
    A-->>L: Compare the headcount with the check-ins
    alt More check-ins than people
        L->>A: Approve anyway (or start again, or count again and compare once more)
    else Equal, or more people than check-ins
        L->>A: Approve
    end
    A->>DB: Save the approval and the class list, end the photo link
    L->>A: Download the Excel report
    A-->>L: All students of the course with their status
```

The status in the report is Present, Absent or Not decided.

### The guided photo
Everything until **Send** happens on the device.

```mermaid
sequenceDiagram
    actor L as Lecturer
    participant W as smartscan.js
    participant K as camera.js
    participant U as guide.js and measure.js
    participant P as detector.js
    participant C as count.py

    L->>W: Take a photo of the class, Start camera
    W->>K: Open the rear camera at its widest view
    loop A few times a second, until the picture is good
        P-->>W: Places of people, never a count
        W->>U: A small grey picture and the places of people
        U-->>W: What is wrong, or that the picture is good
        W-->>L: A red frame with the reason, or a green one
    end
    opt The lecturer does not want to wait
        L->>W: Take the photo anyway
    end
    W->>K: One full picture, and the camera turns off
    W-->>L: Look at the photo
    L->>W: Everyone is in the photo. Send
    W->>C: POST the photo
    C-->>W: The number and the place of every head
    W-->>L: The photo with dots. The lecturer still types the headcount
```

**States of the window:** `intro` → `permission` → `warming` → `scanning` → `captured` → `review` → `submitting` → `result`. In `recovery` the page shows a problem and a way to continue. Every open state can end in `cancelled`, which turns the camera off.

### Import of submissions
```mermaid
sequenceDiagram
    actor L as Lecturer
    participant I as imports.py
    participant H as GitHub
    participant DB as SQLite
    participant R as review.py

    L->>I: POST the Excel file
    I->>I: Find a student and a link in every line
    I-->>L: The lines, and what is wrong with some of them
    loop Every good line, three at a time in the background
        I->>H: Download the repository (only from codeload.github.com)
        H-->>I: A ZIP, up to 50 MB
        alt There is a grade, or the same work is already here
            I->>I: Change nothing
        else The student handed in other work
            I->>DB: Keep it aside, and save the repository as the submission
            I->>R: Review in the background
        else
            I->>DB: Save an ordinary submission
            I->>R: Review in the background
        end
    end
    L->>I: GET the state of the lines, until all are done
```

### Summary of a recording
```mermaid
sequenceDiagram
    actor L as Lecturer
    participant S as SummaryJob
    participant R as recording.py
    participant G as Gemini
    participant DB as SQLite

    L->>S: A video or a YouTube link
    S-->>L: Started. The page asks for the stage
    S->>R: transcribe
    loop Until the end of the recording, up to 6 answers
        R->>G: Write down what is said, from where you stopped
        G-->>R: Paragraphs with times
    end
    S->>DB: Save the transcript, for the lecturer only
    opt A long lecture
        S->>R: facts
        R->>G: Every piece of the transcript: what must a student not miss?
        G-->>R: Dates, points, rules
    end
    S->>R: write
    R->>G: Recording, transcript and text of the slides
    opt The limit of a minute is used
        R->>R: Wait
        R->>G: Transcript and text of the slides only
    end
    G-->>R: A draft
    S->>R: check
    R->>G: Compare the draft with the transcript and the slides
    G-->>R: The corrected summary
    S->>DB: Save, if the lecturer did not write meanwhile
```

### Attendance from home
```mermaid
sequenceDiagram
    actor S as Student at home
    actor L as Lecturer
    participant A as exceptions.py
    participant DB as SQLite

    L->>S: Says 4 digits in the video call
    S->>A: POST /api/sessions/{id}/from-home
    alt Wrong number
        A-->>S: 400, and 429 after five tries
    else Right number
        A->>DB: AttendanceException (home, waiting)
        A-->>S: Your request from home was sent
        A-->>L: Live update: 1 waits for you
        L->>A: POST /api/sessions/{id}/exceptions/decide
        A->>DB: Accepted or declined, and a notification
        A-->>S: The decision
    end
    Note over L,DB: Never part of the comparison with the headcount.<br/>The report says "Home, declared"
```

### Live update and reconnect

```mermaid
sequenceDiagram
    actor L as Lecturer
    participant V as live.py
    participant H as hub.py
    participant DB as SQLite
    actor S as Student phone

    S->>V: Open WebSocket
    V->>DB: Check session and course membership
    V-->>S: "me": my role, checked in
    H-->>S: Full current state
    L->>V: POST slide 5
    V->>DB: Save
    V->>H: Publish
    H->>DB: Read the state once for the whole room
    par To every screen, each with its own sender
        H-->>L: Lecturer view
    and
        H-->>S: Student view
    end
    Note over S: Wi-Fi drops
    L->>V: POST slide 6, then slide 7
    Note over S: Waits 1 to 10 seconds (random) and tries again
    S->>V: Open WebSocket
    V->>DB: Check again
    H-->>S: Full current state, slide 7
```

### Vote, discuss, vote again

```mermaid
sequenceDiagram
    actor L as Lecturer
    participant D as polls.py
    participant DB as SQLite
    actor S as Students

    L->>D: Open a concept question
    D-->>S: Question without results
    S->>D: Vote alone (round 1)
    D->>DB: One vote per student and round
    D-->>L: Results of round 1
    D-->>S: Only the number of voters
    L->>D: Discuss and revote
    D->>DB: Round 2
    Note over S: Talk with a classmate
    S->>D: Vote (round 2)
    L->>D: Close voting
    D-->>S: Both rounds, and the correct answer if the lecturer marked one
```

### A slide that was not understood
```mermaid
sequenceDiagram
    actor S as Students
    participant U as unclear.py
    participant DB as SQLite
    participant G as Gemini
    actor L as Lecturer

    S->>U: "I'm lost" on slide 2, with a note
    U->>DB: SlideFlag, once per student and slide
    U-->>L: Live: how many, and the notes. No names
    opt The student understood after all
        S->>U: "I understand now" takes the mark back
    end
    Note over L: Ends the lecture
    opt Gemini key exists (runs by itself when the lecture ends)
        U->>U: Remove names and emails
        U->>G: Slide texts, numbers, notes and questions
        G-->>U: Up to 6 topics: what was not clear, and an idea to explain it
        U->>U: Keep only slides that exist. Refuse a bad answer
    end
    L->>U: Open "Not understood"
    U->>DB: Read the marked slides and the questions
    U-->>L: The topics, if there are any, and the slides, the hardest first
```

### Practice questions
```mermaid
sequenceDiagram
    actor S as Student
    participant P as practice.py
    participant G as Gemini
    participant DB as SQLite

    S->>P: Choose the source and the kind of questions
    P->>P: Take only slides that the class has seen
    P->>G: Slides and assignment instructions, nothing about the student
    G-->>P: Questions with solutions
    P->>DB: Save, private for this student
    P-->>S: Questions without solutions
    opt Stuck, up to 3 hints
        S->>P: Ask for a hint
        P->>G: The question, its solution, and what the student wrote
        G-->>P: One step in the right direction
        P-->>S: The hint
    end
    S->>P: Answer: choice, code, text or a picture
    alt Choice
        P->>P: Compare with the correct option
        P-->>S: Right or wrong
    else Gemini key exists
        P->>G: Check the answer. The picture is not saved
        P-->>S: Right, partly or wrong, with an explanation
    else No key
        P-->>S: The solution, to compare with the answer
        S->>P: How it went
    end
```

### From a syllabus to a course page

```mermaid
sequenceDiagram
    actor L as Lecturer
    participant P as page.py
    participant G as Gemini
    participant DB as SQLite
    actor S as Students

    L->>P: Syllabus file, or its text
    alt Gemini key exists
        P->>G: The PDF itself, or the text
        G-->>P: Only what is about the course, in sections
    else No key, or a bad answer
        P->>P: Simple rules find headings, weeks and percents
    end
    P->>DB: Draft page
    P-->>L: Sections to read and edit
    L->>P: Publish
    P-->>S: The page and a notification
```

### Homework, approval and revision
A grade that is approved before the due date waits. Everybody gets the grades together when the date passes.

```mermaid
sequenceDiagram
    actor S as Student
    participant H as assignments.py
    participant R as review.py
    participant G as Gemini
    participant A as grading.py
    participant D as deadlines.py
    actor L as Lecturer

    S->>H: Submit files
    H-->>S: Waiting for the lecturer
    opt Gemini key exists
        H->>R: Review it in the background
        R->>R: Remove name and emails from the text
        R->>G: Solve the assignment, without the work (once for each assignment)
        G-->>R: Solution or checks
        loop Two separate times
            R->>G: Review the work beside the solution
            G-->>R: Suggested review and grade
        end
        R-->>L: The one of the main model, and how far the other is
    end
    L->>A: Approve the grade (with the version that was opened), maybe with a checklist for a revision
    alt Student submitted again meanwhile
        A-->>L: 409, look at the new version first
    else The due date has passed
        A-->>S: Grade, review and checklist
    else Before the due date
        A->>A: Keep the grade as a HeldGrade
        A-->>L: Saved, not published yet
        Note over D: Looks every minute
        D->>D: The due date passed: publish_grades
        D-->>S: Grade, review and checklist, to the whole class together
    end
    opt The lecturer asked for a revision
        S->>H: What I changed, and new files
        Note over S,H: The earlier approved grade stays
        H-->>L: Old and new version side by side
        L->>A: Approve the new version
        A-->>S: New grade
    end
```

### Zoom transcript (optional)

```mermaid
sequenceDiagram
    participant Z as Zoom
    participant M as media.py
    participant DB as SQLite
    participant H as hub.py

    Z->>M: POST /api/zoom/webhook (transcript is ready)
    M->>M: Check time (5 minutes) and signature
    alt Wrong signature or old event
        M-->>Z: 401
    else Valid
        M->>DB: Find the lecture of this meeting
        M-->>Z: OK
        M->>Z: Download the transcript, only from Zoom addresses
        Z-->>M: WebVTT text
        M->>M: Remove speaker names, choose key sentences
        M->>DB: Save if the lecture has no transcript yet
        M->>H: Publish
    end
    Note over Z,DB: The same event sent twice changes nothing
```

We tested this flow only with a simulated Zoom.
