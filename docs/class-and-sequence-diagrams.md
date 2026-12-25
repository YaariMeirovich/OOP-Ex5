# Class & Sequence Diagrams

## 1. Class diagram
The tables are in `backend/core/models/`, one file for each subject. A table also holds the rules of its own state: a `Session` knows when check-in may open again, a `Poll` when a second vote may start, and a `ClassPart` when it may still be changed. Three classes are not tables: `RoomCheck`, `RotatingCode`, and `PartKind` with one class for each kind of part. The lecturer can change the kind of a part before it starts, so the kind is an object beside the row and not a subclass of the table. `LostSignals` is not a table: it is kept in memory only (`backend/classroom/lost_signals.py`). Children are deleted with their parent. One student has at most one `AttendanceRecord`, one `AttendanceException` and one `LectureVisit` in a lecture, and one `PartSignal` in a part. The eleven newest tables were added without changing an old one, so a database of an earlier version still opens.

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
    class SlidePulse {
        +int id
        +int session_id
        +int slide
        +int peak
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
        +str explanation
        +int plan_item_id
        +votes_in(number)
        +before_and_after()
        +start_second_vote()
        +require_vote(option, round)
        +after_press(chosen, option, wanted)
        +close()
    }
    class LostSignals {
        <<in memory only>>
        +mark(session_id, email, lost)
        +count(session_id)
        +is_lost(session_id, email)
        +settle(session_id, clear)
    }
    class SlideCheck {
        +int poll_id
        +int lost
        +datetime explained_at
        +str decision
        +datetime decided_at
        +explain()
        +decide(decision)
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
    class Prep {
        +int id
        +str course_id
        +str goal
        +str resource_url
        +json topics
        +bool is_open
        +int session_id
        +datetime created_at
    }
    class PrepResponse {
        +int id
        +int prep_id
        +str student_email
        +json needs
    }
    class Note {
        +int id
        +int session_id
        +str student_email
        +int slide
        +str text
        +bool bookmark
        +int version
        +datetime updated_at
    }
    class PracticeAttempt {
        +int id
        +int poll_id
        +str student_email
        +int first_option
        +int last_option
        +int tries
        +bool solved
        +bool revealed
    }
    class QuestionRetry {
        +int id
        +int poll_id
        +str student_email
        +int last_option
        +int tries
        +bool solved
        +bool revealed
    }
    class SlideLook {
        +int id
        +int session_id
        +str student_email
        +int slide
        +list cleared
        +list before
        +int version
    }
    class SlideRequest {
        +int id
        +int session_id
        +str student_email
        +int slide
        +datetime created_at
    }
    class PlanItem {
        +int id
        +str course_id
        +str kind
        +str source_id
        +int session_id
        +int slide
        +str label
        +bool done
        +datetime covered_at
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
        +str feedback
        +bool final_grade_approved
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
    class Promise {
        +int id
        +str course_id
        +int session_id
        +int post_id
        +str text
        +str status
        +str answer
        +datetime created_at
        +datetime closed_at
    }
    class PromiseWait {
        +int id
        +int promise_id
        +str student_email
    }
    class ClassPart {
        +int id
        +str course_id
        +int session_id
        +int position
        +str kind
        +str title
        +int minutes
        +json options
        +int correct_option
        +str status
        +datetime started_at
        +datetime ended_at
        +datetime clock_ends
        +int slide
        +int poll_id
        +int moved_from
        +end()
        +start()
        +end()
        +leave_out()
        +move_to_next_class(position)
    }
    class PartTopic {
        +int part_id
        +int plan_item_id
    }
    class PartSignal {
        +int id
        +int part_id
        +str student_email
        +str state
    }
    class LectureVisit {
        +int id
        +int session_id
        +str student_email
        +json slides
        +datetime seen_at
        +datetime since
        +bool summary_seen
        +bool finished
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
    class PartKind {
        +bool has_clock
        +bool takes_signals
        +start(db, part, user)
        +stop(part)
        +extend(part)
        +require_vote_allowed()
    }
    class TimedPart
    class Task
    class Break
    class Question
    PartKind <|-- TimedPart
    TimedPart <|-- Task
    TimedPart <|-- Break
    PartKind <|-- Question
    ClassPart ..> PartKind : kind
    Session ..> RoomCheck : approve_attendance
    RotatingCode ..> Session : lecture_id
    Course "1" *-- "*" Session : sessions
    Course "1" *-- "*" Assignment : assignments
    Course "1" *-- "*" StudentCourse : students
    Course "1" *-- "*" Notification : notifications
    Course "1" *-- "*" JoinRequest : join_requests
    Course "1" *-- "*" Prep : preps
    Course "1" *-- "*" PlanItem : plan_items
    Session "1" *-- "*" AttendanceRecord : attendance_records
    Session "1" *-- "*" Poll : polls
    Session "1" *-- "*" ForumPost : forum_posts
    Session "1" *-- "*" SlidePulse : slide_pulses
    Session "1" *-- "*" Note : notes
    Session "1" *-- "0..1" ClassList : class_list
    Session "1" *-- "*" AttendanceException : exceptions
    Session "1" *-- "*" LectureVisit : visits
    Session "0..1" *-- "*" ClassPart : parts
    ClassPart "1" *-- "*" PartSignal : signals
    ClassPart "1" *-- "0..1" PartTopic : topic
    PartTopic "*" --> "1" PlanItem : plan_item_id
    ClassPart "*" --> "0..1" Poll : poll_id
    Course "1" *-- "*" ClassPart : parts
    Course "1" *-- "*" Promise : promises
    ForumPost "1" *-- "0..1" Promise : promise
    Promise "1" *-- "*" PromiseWait : waits
    ForumPost "1" *-- "*" ForumReply : replies
    ForumPost "1" *-- "*" QuestionSupport : supports
    Poll "1" *-- "*" PracticeAttempt : practice_attempts
    Poll "1" *-- "*" QuestionRetry : retries
    Session "1" *-- "*" SlideLook : looks
    Session "1" *-- "*" SlideRequest : requests
    Poll "1" *-- "*" PollVote : votes
    Poll "1" *-- "0..1" SlideCheck : slide_check
    Poll "1" *-- "*" PollComment : comments
    Prep "1" *-- "*" PrepResponse : responses
    Assignment "1" *-- "*" Submission : submissions
    PlanItem "0..1" <-- "*" Poll : plan_item_id
    Session "0..1" <-- "*" Prep : session_id
    Session "0..1" <-- "*" PlanItem : session_id
```

A filled diamond means "belongs to and is deleted with". A plain arrow is an optional link that becomes empty when the other side is deleted.

**People are linked by email, not by a foreign key:** `User.email` is the value in `student_email`, `lecturer_email`, `author_email` and `recipient_email`. A person who left the course therefore stays in an old attendance report.

**Rules that the database itself enforces:**
| Table | Unique together | Why |
|---|---|---|
| `User` | email | One account for each person |
| `Member` | email | A person from the membership files. Not active means no sign-in |
| `MailCount` | day | One counter for the daily limit of emails |
| `Course` | course_id | The ID that students type |
| `StudentCourse`, `JoinRequest` | student, course | One enrollment and one request |
| `AttendanceRecord` | lecture, student | One check-in, even with two quick scans |
| `PollVote` | poll, round, student, option | The first and second vote are separate |
| `SlideCheck` | poll | One check for a vote. Numbers only, no person |
| `QuestionSupport` | question, student | "Me too" counts once |
| `SlidePulse` | lecture, slide | One number, no person and no time |
| `PrepResponse` | preparation, student | One answer that can be changed |
| `Note` | lecture, student, slide | One private note for each slide |
| `PracticeAttempt` | poll, student | The first answer is kept, later tries are counted |
| `QuestionRetry` | poll, student | A class question tried again alone, never in a class total |
| `SlideLook` | lecture, student, slide | What the student marked as clear in "Worth another look" |
| `PartTopic` | class part | The topic of the plan that the part was made from |
| `SlideRequest` | lecture, student, slide | One request to go over a slide in class |
| `AttendanceException` | lecture, student | At home, late or without a phone: one entry, one decision |
| `PartSignal` | part, student | "I'm done", "Need more time" or "I'm stuck", and it can change |
| `Promise` | question | A question is promised once |
| `PromiseWait` | promise, student | "I'm waiting too" counts once |
| `LectureVisit` | lecture, student | The slides that this student opened |
| `PlanItem` | course, kind, source | The same topic is not added twice |
| `Submission` | assignment, student | One current version. Earlier approved ones are in `history` |

**Main functions:**
| Area | Functions |
|---|---|
| Identity | `auth.identify`, `auth.current_user`, `roster.import_csv`, `mail.send_code`, `limits.count_and_check` |
| Who may enter | `members.compare`, `members.apply`, `members.blocked`, `invites.is_open`, `sandbox.check_action` |
| Permissions | `common.member_course`, `common.lecturer_course`, `common.lecture_for_member`, `common.lecture_for_lecturer` |
| QR and attendance | `RotatingCode.at`, `RotatingCode.accepts`, `RoomCheck.status`, `Session.approve_attendance` |
| Class plan | `PartKind.start`, `PartKind.stop`, `runner.finish`, `runner.signal_totals`, `runner.live_view` |
| Promised answers | `promises.views`, `promises.waiting`, `promises.open_again` |
| Home, late, no phone | `exceptions.call_number`, `exceptions.receipt`, `exceptions.lecturer_view` |
| Where to continue | `resume.for_course`, `resume.reached` |
| Worth another look | `another_look.reasons`, `another_look.decide`, `another_look.my_retry`, `another_look.ask_in_class`, `evidence.add_requests`, `topic_visibility.shown_places` |
| Photo estimate | `count.prepare`, `count.ask_gemini`, `count.summarize` |
| Live | `live.snapshot`, `hub.publish`, `hub.kick` |
| Polls | `discussion.poll_view`, `discussion.student_safe`, `Poll.start_second_vote`, `Session.require_no_vote` |
| Slide check | `slide_check.open_check`, `slide_check.decide`, `discussion.check_view`, `planning.bring_back`, `planning.take_off` |
| Homework | `review.review_once`, `assignments.student_view`, `assignments.set_grade` |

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
    O -- yes --> S2[Session in the closed test course]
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

### Run a part of the class plan
```mermaid
sequenceDiagram
    actor L as Lecturer
    participant R as runner.py
    participant DB as SQLite
    participant H as hub.py
    actor S as Phones and projector

    L->>R: POST /parts/{id}/start
    R->>DB: Lock. End the part before, start this one, save when the clock ends
    R->>H: The lecture changed
    H-->>S: State with the task and the seconds left
    Note over S: Each screen counts down by itself,<br/>so a wrong clock on a phone does not matter
    S->>R: POST /parts/{id}/signal {state: "stuck"}
    H-->>L: Totals, only from 3 students
    L->>R: POST /sessions/{id}/close
    R->>DB: Parts that were not reached become drafts of the next class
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
    V-->>S: "me": my role, checked in, lost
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
    opt Practice after class
        L->>D: Add to practice with an explanation
    end
```

### Check a slide that many do not understand

```mermaid
sequenceDiagram
    actor S as Students
    participant V as live.py
    participant C as slide_check.py
    participant D as discussion.py
    participant P as planning.py
    actor L as Lecturer

    S->>V: "I'm lost" on slide 2
    V-->>L: From 3 students: "Check this slide"
    L->>C: Question about slide 2, with the correct answer
    C->>D: Open a concept question
    S->>D: First vote
    D-->>L: Split of the votes (students see only the number of voters)
    L->>C: Close the vote and explain
    Note over S: Nobody can vote, and the answer stays hidden
    L->>D: Open the second vote
    S->>D: Second vote
    L->>D: Close
    D-->>S: Both votes and the correct answer
    Note over L: Without voters, or with "Finish without a second vote", the question closes after the first vote
    alt Clear now
        L->>C: decide(clear)
        C->>P: Take the topic of this slide off the plan, if it waited there
    else Bring back next class
        L->>C: decide(next)
        C->>P: Add slide 2 to the plan of the next class
    end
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

### One topic, from one lecture to the next

```mermaid
sequenceDiagram
    actor S as Students
    participant P as planning.py
    participant DB as SQLite
    actor L as Lecturer

    Note over S,L: Lecture 1 ended
    L->>P: Open the course page
    P->>DB: Questions, polls, lost slides, preparation, practice
    P-->>L: Suggested topics with their numbers, no names
    L->>P: Add to the plan in own words
    L->>P: Use in the next preparation
    P-->>S: Goal, link and topics
    S->>P: I need help with this topic
    P-->>L: Totals, only from 3 answers up
    Note over S,L: Lecture 2 starts and closes the preparation
    P-->>L: Open topics during the lecture
    L->>P: Ask a concept question about the topic
    P-->>L: Result next to the topic
    L->>P: Covered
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
