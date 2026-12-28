# Class & Sequence Diagrams

## 1. Class diagram
The tables are in `backend/core/models/`, one file for each subject. A table also holds the rules of its own state: a `Session` knows when check-in may open again, and a `Poll` when a second vote may start. Two classes are not tables: `RoomCheck` and `RotatingCode`. Children are deleted with their parent. One student has at most one `AttendanceRecord` and one `AttendanceException` in a lecture, one `SlideFlag` for a slide, and one `PracticeAnswer` for a question. New features add tables and never change an old one, so a database of an earlier version still opens. Tables of features that were taken out stay unused in such a database.

```mermaid
classDiagram
    direction LR
    class User {
        +int id
        +str email
        +str name
        +str role
    }
    class Member {
        +str email
        +str role
        +bool active
        +datetime changed_at
    }
    class MailCount {
        +int day
        +int sent
        +int to_new
    }
    class LoginChallenge {
        +str email
        +bytes digest
        +int issued
        +int attempts
    }
    class Institution {
        +int id
        +str name
        +str name_key
        +str english_name
        +str short_name
        +bool active
        +datetime created_at
        +datetime updated_at
    }
    class ManagedAccount {
        +int user_id
        +int institution_id
        +bool active
        +datetime added_at
        +datetime changed_at
    }
    class AdminSession {
        +str digest
        +str email
        +int expires
    }
    class AdminAction {
        +int id
        +datetime at
        +str actor
        +str action
        +int user_id
        +int institution_id
        +str detail
    }
    class LoginSession {
        +str id
        +str email
        +int expires
    }
    class Course {
        +int id
        +str course_id
        +str title
        +str description
        +str lecturer_email
    }
    class StudentCourse {
        +int id
        +str student_email
        +str course_id
    }
    class JoinRequest {
        +int id
        +str student_email
        +str course_id
        +bool declined
        +datetime created_at
    }
    class Session {
        +int id
        +str course_id
        +str title
        +bool is_active
        +datetime started_at
        +datetime ended_at
        +bool attendance_open
        +int attendance_round
        +str photo_token
        +json photo_counts
        +datetime photo_counted_at
        +int headcount
        +datetime approved_at
        +bool approved_with_discrepancy
        +int slide
        +int slide_count
        +int max_slide
        +str zoom_url
        +str zoom_meeting_id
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
        +int id
        +int session_id
        +str student_email
        +str student_name
        +datetime timestamp
    }
    class ForumPost {
        +int id
        +int session_id
        +str student_email
        +str student_name
        +str message
        +int slide
        +str asker_status
        +datetime created_at
    }
    class ForumReply {
        +int id
        +int post_id
        +str author_email
        +str author_name
        +str message
        +datetime created_at
    }
    class QuestionSupport {
        +int id
        +int post_id
        +str student_email
    }
    class Poll {
        +int id
        +int session_id
        +str question
        +json options
        +bool allow_multiple
        +bool is_active
        +datetime closes_at
        +bool is_concept
        +int correct_option
        +int round
        +int slide
        +bool in_practice
        +votes_in(number)
        +before_and_after()
        +start_second_vote()
        +require_vote(option, round)
        +after_press(chosen, option, wanted)
        +close()
    }
    class PollVote {
        +int id
        +int poll_id
        +int round
        +str student_email
        +int option
    }
    class PollComment {
        +int id
        +int poll_id
        +str email
        +str author_name
        +str message
        +datetime created_at
    }
    class Assignment {
        +int id
        +str course_id
        +str title
        +str description
        +str due_date
        +str rubric
        +str reference_name
        +str reference_path
        +str reference_text
        +str reference_note
        +str comparison_report
        +datetime comparison_at
    }
    class Submission {
        +int id
        +int assignment_id
        +str student_email
        +str filename
        +str stored_path
        +str extracted_text
        +str extraction_note
        +datetime submitted_at
        +str ai_status
        +str ai_error
        +str llm_review
        +str llm_grade
        +bool final_grade_approved
        +str feedback
        +json revision
        +json history
    }
    class Notification {
        +int id
        +str recipient_email
        +str course_id
        +str kind
        +str title
        +str message
        +str target_type
        +int target_id
        +datetime created_at
        +datetime read_at
    }
    class ClassList {
        +int session_id
        +json people
        +datetime saved_at
    }
    class AttendanceException {
        +int id
        +int session_id
        +str student_email
        +str student_name
        +str kind
        +str status
        +datetime created_at
        +datetime decided_at
    }
    class CourseInvite {
        +int id
        +str email
        +str course_id
        +datetime created_at
    }
    class CourseLink {
        +int id
        +str course_id
        +str token
        +datetime created_at
    }
    class CoursePage {
        +str course_id
        +json sections
        +bool published
        +bool by_ai
        +str file_name
        +str stored_path
        +datetime updated_at
    }
    class PracticeAnswer {
        +int id
        +int question_id
        +str student_email
        +int option
        +str text
        +str result
        +bool opened
        +str feedback
        +datetime updated_at
    }
    class PracticeHint {
        +int id
        +int question_id
        +str student_email
        +str text
    }
    class TutorMessage {
        +int id
        +str course_id
        +str student_email
        +bool by_ai
        +str text
        +datetime created_at
    }
    class PracticeQuestion {
        +int id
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
        +datetime created_at
        +of_kind(kind) type
        +extra_fields(item) dict
        +answer_for(email) PracticeAnswer
    }
    class ChoiceQuestion {
        +has_option(option) bool
        +result_of(option) str
    }
    class CodeQuestion
    class TextQuestion
    class MathQuestion
    class UnderstoodSlide {
        +int id
        +int session_id
        +str student_email
        +int slide
        +bool understood
    }
    class SlideFlag {
        +int id
        +int session_id
        +str student_email
        +int slide
        +str note
        +datetime created_at
    }
    class UnclearReport {
        +int session_id
        +str overview
        +json topics
        +datetime created_at
    }
    class RoomCheck {
        +int scanned
        +int people
        +int no_phone
        +int late
        +status
        +message
    }
    class RotatingCode {
        +int lecture_id
        +at(moment)
        +accepts(code, moment)
    }
    class LectureDraft {
        +int id
        +str course_id
        +str title
        +int slide_count
        +datetime created_at
        +int session_id
        +require_not_started()
    }
    class DraftPoll {
        +int id
        +int draft_id
        +str question
        +json options
        +bool allow_multiple
        +bool is_concept
        +int correct_option
    }
    User "1" -- "0..1" ManagedAccount : managed in the portal
    Institution "0..1" -- "*" ManagedAccount : people
    AdminAction "*" --> "0..1" User : about
    AdminAction "*" --> "0..1" Institution : about
    Course "1" *-- "*" Session : sessions
    Course "1" *-- "*" LectureDraft : drafts
    LectureDraft "1" *-- "*" DraftPoll : polls
    Session "1" *-- "0..1" LectureDraft : draft
    Course "1" *-- "*" Assignment : assignments
    Course "1" *-- "*" StudentCourse : students
    Course "1" *-- "*" Notification : notifications
    Course "1" *-- "*" JoinRequest : join_requests
    Course "1" *-- "*" CourseInvite : invites
    Course "1" *-- "0..1" CourseLink : link
    Course "1" *-- "*" PracticeQuestion : practice_questions
    Course "1" *-- "*" TutorMessage : tutor_messages
    Course "1" *-- "0..1" CoursePage : page
    Session "1" *-- "*" AttendanceRecord : attendance_records
    Session "1" *-- "*" Poll : polls
    Session "1" *-- "*" ForumPost : forum_posts
    Session "1" *-- "*" SlideFlag : flags
    Session "1" *-- "*" UnderstoodSlide : understood
    Session "1" *-- "0..1" UnclearReport : unclear_report
    Session "1" *-- "0..1" ClassList : class_list
    Session "1" *-- "*" AttendanceException : exceptions
    ForumPost "1" *-- "*" ForumReply : replies
    ForumPost "1" *-- "*" QuestionSupport : supports
    Poll "1" *-- "*" PollVote : votes
    Poll "1" *-- "*" PollComment : comments
    Assignment "1" *-- "*" Submission : submissions
    PracticeQuestion "1" *-- "*" PracticeAnswer : answers
    PracticeQuestion "1" *-- "*" PracticeHint : hints
    PracticeQuestion <|-- ChoiceQuestion
    PracticeQuestion <|-- CodeQuestion
    PracticeQuestion <|-- TextQuestion
    PracticeQuestion <|-- MathQuestion
    Session ..> RoomCheck : approve_attendance
    RotatingCode ..> Session : lecture_id
    PracticeQuestion "*" --> "0..1" Session : session_id
```

A filled diamond means "belongs to and is deleted with". A plain arrow is an optional link that becomes empty when the other side is deleted.

**A lecture in preparation is not a `Session`.** It is a `LectureDraft`, so nothing that students open, count or search ever meets it. Starting it makes a `Session`, and opening a `DraftPoll` makes a `Poll`.

**People are linked by email, not by a foreign key:** `User.email` is the value in `student_email`, `lecturer_email`, `author_email` and `recipient_email`. A person who left the course therefore stays in an old attendance report.

**Rules that the database itself enforces:**
| Table | Unique together | Why |
|---|---|---|
| `User` | email | One account for each person |
| `Member` | email | A person from the membership files. Not active means no sign-in |
| `ManagedAccount` | user | One institution for a person. No row: the portal never touched this account |
| `Institution` | name_key | The name without case, spaces and signs, so the same institution is not added twice |
| `MailCount` | day | One counter for the daily limit of emails |
| `Course` | course_id | The ID that students type |
| `StudentCourse`, `JoinRequest` | student, course | One enrollment and one request |
| `AttendanceRecord` | lecture, student | One check-in, even with two quick scans |
| `PollVote` | poll, round, student, option | The first and second vote are separate |
| `SlideFlag` | lecture, student, slide | "I'm lost" counts once, and the note can change |
| `UnderstoodSlide` | lecture, student, slide | The last word of a student about a marked slide |
| `PracticeAnswer` | question, student | The last answer of a student |
| `CoursePage`, `UnclearReport` | course, lecture | One page for a course, and one report for a lecture |
| `CourseInvite` | course, email | An email waits once for its first sign-in |
| `CourseLink` | course | One invitation link at a time. Its token is also unique |
| `QuestionSupport` | question, student | "Me too" counts once |
| `AttendanceException` | lecture, student | At home, late or without a phone: one entry, one decision |
| `Submission` | assignment, student | One current version. Earlier approved ones are in `history` |

**Main functions:**
| Area | Functions |
|---|---|
| Identity | `auth.identify`, `auth.current_user`, `roster.import_csv`, `mail.send_code`, `limits.count_and_check` |
| Who may enter | `access.blocked`, `access.may_join`, `members.compare`, `members.apply`, `invites.is_open`, `sandbox.check_room` |
| Admin portal | `administrator.open_session`, `guard.require_admin`, `guard.record`, `users.assign`, `transfer.look`, `transfer.confirm` |
| Permissions | `common.member_course`, `common.lecturer_course`, `common.lecture_for_member`, `common.lecture_for_lecturer` |
| QR and attendance | `RotatingCode.at`, `RotatingCode.accepts`, `RoomCheck.status`, `Session.approve_attendance` |
| Home, late, no phone | `exceptions.call_number`, `exceptions.receipt`, `exceptions.lecturer_view` |
| What was not understood | `unclear.mark_slide`, `unclear.picture`, `unclear.write_report` |
| Practice | `PracticeQuestion.of_kind`, `practice.stuck_slides`, `practice.mark_topic`, `practice.practice`, `practice.shown`, `practice.sources`, `practice.question_view` |
| Chat with the AI | `tutor.background_of`, `tutor.ask_gemini`, `tutor.view` |
| Course page | `page.sections_from`, `page.with_kinds`, `page.page_view` |
| Photo estimate | `pictures.from_upload`, `count.ask_gemini`, `count.summarize` |
| SmartScan (in the browser) | `ScanMeasure.stats`, `ScanMeasure.shift`, `ScanMeasure.parallax`, `createScanGuide().see`, `createScanCamera().still`, `createPersonDetector().detect`, `SmartScan.open` |
| Live | `live.snapshot`, `hub.publish`, `hub.kick` |
| Polls | `discussion.poll_view`, `discussion.student_safe`, `Poll.start_second_vote`, `Session.require_no_vote` |
| Homework | `review.review_once`, `assignments.student_view`, `assignments.set_grade`, `overview.assignment_progress` |

## 2. Sequence diagrams

### Sign in with a one-time code

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant A as auth.py
    participant DB as SQLite
    participant M as Email server

    U->>B: Enter email
    B->>A: POST /api/auth/request-otp
    A->>A: One request per minute for this email
    alt Email is in the roster
        A->>DB: Save keyed hash of the code
        A-)M: Send the code (after the answer)
    end
    A-->>B: Same answer for every email
    Note over A,B: In demo mode the answer also contains the code
    U->>B: Enter code
    B->>A: POST /api/auth/verify-otp
    A->>DB: Lock, check hash, 5 minutes, 5 tries
    alt Code is correct
        A->>DB: Delete the code, save the login
        A-->>B: Signed session cookie (HttpOnly)
    else Wrong or expired
        A->>DB: Count the wrong try
        A-->>B: 401 Invalid or expired code
    end
```

### Other ways to sign in

```mermaid
flowchart TB
    A[Email] --> B{In the lists or already known?}
    B -- "switched off" --> X[Same answer, no email]
    B -- yes --> C{Daily limit left?}
    B -- no --> D{Open student sign-up?}
    D -- no --> X
    D -- yes --> E{Half of the daily limit left?}
    E -- no --> X
    E -- yes --> M[Email a code]
    C -- yes --> M
    M --> S[Correct code: session. A new person becomes a student without a course]
    T[Test account] --> O{Open to everybody?}
    O -- yes --> S2[Session. Test accounts and real people never share a course]
    O -- no --> P[Private invite code] --> S2
```

### Update the people of the institution

```mermaid
sequenceDiagram
    actor M as Manager
    participant T as tools/members.py
    participant S as sync.py on the server
    participant D as Database
    M->>T: members preview --site
    T->>S: both lists + secret key
    S->>S: check the key, then read the lists
    S->>D: compare, change nothing
    S-->>M: who is added, changed or switched off
    M->>T: members apply --site
    T->>S: both lists + digest of the preview
    alt The people changed since the preview, or most would be removed
        S-->>M: refused, nothing changed
    else
        S->>D: apply everything in one transaction
        S->>S: close the open screens of removed people
    end
```

### The administrator signs in and adds a person

```mermaid
sequenceDiagram
    actor M as Administrator
    participant A as auth.py
    participant P as backend/admin
    participant D as Database
    actor S as New student
    M->>A: email, then the code from the email
    A->>D: check the code, as for everybody
    A->>A: is this the address of SUPER_ADMIN_EMAIL?
    A->>D: save a hash of a new secret, for 8 hours
    A-->>M: a cookie that the browser sends only to /api/admin
    M->>P: name, email, role, institution
    P->>D: is there such a sign-in, and is it still the same administrator?
    alt Not the administrator
        P-->>M: 401 or 403
    else
        P->>D: one transaction: User, ManagedAccount and AdminAction
        P-->>M: saved
        S->>A: asks for a code and signs in
        A->>D: access.blocked: is the person active, and the institution?
        A-->>S: the courses page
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
        P->>A: GET /api/sessions/ID/qr (lecturer only)
        A-->>P: Link with the lecture and 8 digits
    end
    S->>P: Phone camera reads the QR and opens the link
    Note over S: Signs in first if needed
    S->>A: POST /api/attendance/scan
    A->>DB: Lock, then check the rules
    alt Not enrolled, closed, or old code
        A-->>S: Error code, one message and one next step
    else Already checked in
        A-->>S: Success with the first time
    else Valid (current or previous code)
        A->>DB: Save the check-in
        A-->>S: You are checked in
        A->>H: publish
        H-->>P: New check-in count
    end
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
    A->>DB: Close check-in
    opt 1 to 3 photos of the same whole room, with consent
        L->>C: POST photos
        C->>C: Make smaller, remove metadata
        C->>G: Count each photo separately
        G-->>C: For example 28, 31, 30
        C->>DB: Save the counts, not the photos
        C-->>L: Counts, median and range (never a sum)
    end
    L->>A: POST headcount (typed by the lecturer)
    A-->>L: Compare headcount with check-ins
    alt More check-ins than people
        L->>A: Restart, count again, or approve the difference
    else Match, or more people than check-ins
        L->>A: Approve
    end
    A->>DB: Save approval, end the photo link
    L->>A: Download Excel or CSV
    A-->>L: All course students, Present or Absent
```

### SmartScan
Everything until **Send** happens on the device.

```mermaid
sequenceDiagram
    actor L as Lecturer
    participant W as smartscan.js
    participant K as camera.js
    participant U as guide.js and measure.js
    participant P as detector.js
    participant C as count.py

    L->>W: Smart scan, Start camera
    W->>K: Open the rear camera
    loop A few times in a second
        W->>U: Small grey picture, and where people are
        P-->>W: Places of people, never a count
        U-->>W: One instruction
        W-->>L: For example "Hold steady"
    end
    loop Middle, left, right, back rows
        U-->>W: Take a photo now
        W->>K: One full picture
        W-->>L: Where to go next
        opt Before the back rows
            W->>K: Move closer
        end
    end
    W->>K: Turn the camera off
    W-->>L: Look at the photos
    L->>W: Everyone is in the first photo. Send
    W->>C: POST photos and what each one shows
    C-->>W: One number (never a sum)
    W-->>L: The estimate. The headcount is still typed by the lecturer
```

**States of the window:** `intro` → `permission` → `warming` → `scanning` ⇄ `captured` → `review` → `submitting` → `result`. `recovery` is a problem with a way on. Every state can end in `cancelled`, which turns the camera off. A step that is not in the table `NEXT` is ignored, so a late answer or a second tap changes nothing.

### Attendance from home
```mermaid
sequenceDiagram
    actor S as Student at home
    actor L as Lecturer
    participant A as exceptions.py
    participant DB as SQLite

    L->>S: Says 4 digits in the video call
    S->>A: POST /sessions/{id}/from-home {number}
    alt wrong number
        A-->>S: 400, and 429 after five tries
    else right number
        A->>DB: AttendanceException (home, waiting)
        A-->>S: "Your request from home was sent"
        A-->>L: Live update: 1 waits for you
        L->>A: POST /exceptions/decide {ids, accept}
        A->>DB: accepted or declined, and a notification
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
    V->>H: publish
    H->>DB: Read once for the whole room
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
    participant D as discussion.py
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
    D-->>S: Both rounds and the correct answer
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
    S->>U: The same press again takes it back
    L->>U: End the lecture
    U->>DB: Marked slides and questions, the hardest first
    U-->>L: What was not understood, by slide
    opt Gemini key exists
        U->>U: Remove names and emails
        U->>G: Slide texts, numbers, notes and questions
        G-->>U: Up to 6 topics: what was not clear, and an idea to explain it
        U->>U: Keep only slides that exist. A bad answer is refused
        U-->>L: Topics above the slides
    end
```

### Practice questions

```mermaid
sequenceDiagram
    actor S as Student
    participant P as practice.py
    participant G as Gemini
    participant DB as SQLite

    S->>P: Choose a lecture, an assignment or the whole course, and a kind
    P->>P: Take only slides that the class has seen
    P->>G: The material, without names
    G-->>P: Questions with solutions
    P->>DB: Private for this student
    P-->>S: Questions without solutions
    opt Stuck
        S->>P: Ask for a hint
        P->>G: The question, its solution, and what the student wrote
        G-->>P: One step in the right direction
    end
    S->>P: Answer: choice, code, text or a picture
    alt Choice
        P->>P: Compare with the correct option
    else Gemini key exists
        P->>G: Check the answer. The picture is not saved
    else No key
        P-->>S: Compare with the solution yourself
    end
    P-->>S: Right, partly or wrong, and the solution when it may be shown
```

### From a syllabus to a course page

```mermaid
sequenceDiagram
    actor L as Lecturer
    participant P as page.py
    participant G as Gemini
    participant DB as SQLite
    actor S as Students

    L->>P: Syllabus file or text
    alt Gemini key exists
        P->>G: The PDF itself, or the text
        G-->>P: Only what is about the course, in sections
    else No key, or a bad answer
        P->>P: Simple rules find headings, weeks and percents
    end
    P->>DB: Draft page
    P-->>L: Read, edit, publish
    L->>P: Publish
    P-->>S: The page and a notification
```

### Homework, approval and revision

```mermaid
sequenceDiagram
    actor S as Student
    participant H as assignments.py
    participant G as Gemini
    actor L as Lecturer

    S->>H: Submit files
    H-->>S: Waiting for the lecturer
    opt Gemini key exists
        H->>H: Remove name and emails from the text
        H->>G: Ask for a review
        G-->>H: Suggested review and grade
        H-->>L: Visible only to the lecturer
    end
    L->>H: Approve the grade (with the version that was opened)
    alt Student submitted again meanwhile
        H-->>L: 409, look at the new version first
    else Same version
        H-->>S: Grade and review
        opt Ask for a revision
            H-->>S: Checklist of up to 5 items
            S->>H: What I changed, and new files
            Note over S,H: The earlier approved grade stays
            H-->>L: Old and new version side by side
            L->>H: Approve the new version
            H-->>S: New grade
        end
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
        M->>H: publish
    end
    Note over Z,DB: The same event sent twice changes nothing
```

We tested this flow only with a simulated Zoom.
