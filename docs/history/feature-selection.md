# How the new features were chosen

This page describes round 6, in which we compared 21 ideas. Four were built. Only attendance at home, late or without a phone is still in the site. The others were taken out in [round 9](design-decisions.md#round-9-fewer-things).

> **All the opinions and scores on this page are simulated.** They come from AI agents that played a role. No student, lecturer or grader was asked. The scores helped us to compare ideas and prove nothing about a real class.

## The process
1. **Ideas.** Eight agents (lecturers, students, product people, designers) wrote 24 proposals without seeing each other's work. We merged similar ones and added two from the project owner, which left 21.
2. **First scores.** Seven other agents scored every idea alone: two students, two lecturers, a strict professor, an accessibility specialist and a QA engineer. A veto means "unsafe or cannot be tested honestly".
3. **Second scores.** The best five were rewritten after the objections, and three fresh agents scored them again.

The 100 points: useful every day 25, new 20, effect in a demo 15, easy and accessible 15, feasible and reliable 15, privacy and academic fit 10.

## Ranking after the first scores

| Idea | Average | Result |
|---|---:|---|
| Class task with one shared clock | 83.9 | Final |
| Answers still coming (promises) | 82.9 | Final |
| Attendance at home, late or without a phone | 74.4 | Final |
| While you were away | 73.9 | Final |
| Room check | 72.9 | Final |
| Run of show (owner's idea) | 72.3 | Merged into the class task |
| Sealed answer | 67.1 | Rejected |
| Correction notice | 66.0 | Merged into the promises |
| Help round for labs | 65.3 | Rejected |
| Not the only one | 64.3 | Rejected |
| Next meeting | 62.6 | Rejected |
| The other side | 62.4 | Rejected, 1 veto: in a small vote the writer of a "nameless" reason can be guessed |
| Say it in words | 57.9 | Rejected |
| Loose ends | 57.7 | Rejected |
| Hand-over | 56.0 | Rejected |
| Personal workspace (owner's idea) | 52.9 | Rejected |
| Paper to wall | 49.7 | Rejected, 4 vetoes: handwriting identifies the writer |
| Counted twice | 49.1 | Its "no phone" part was merged into attendance |
| Assistant role | 48.1 | Rejected |
| Voice in the room | 45.6 | Rejected, 5 vetoes: a student who must speak for a stranger may stay silent |
| Trade an explanation | 43.0 | Rejected, 1 veto: classmates would see a student's weak topics |

## Result

| Finalist | Student | Lecturer | Strict grader | Decision |
|---|---:|---:|---:|---|
| Class plan that runs the lecture (before: "Class task with one shared clock") | 82 | 82 | 79 | Built |
| Answers still coming | 82 | 82 | 81 | Built |
| Attendance at home, late or without a phone | 80 | 77 | 74 | Built |
| While you were away | 71 | 63 | 64 | Only a link, "Where to continue" |
| Room check | 73 | 67 | 68 | Rejected |

The owner also ran three simulated panels on a different list. They supported the class plan too, and ranked a digest of changes first. That is why "Where to continue" was built.

**The strongest argument against the feature that stayed:** a friend can send the number that is said in the call. So the report says "Home, declared" and never "verified", the lecturer decides on every request, and people at home are not compared with the headcount.

## Review by simulated users
After the features were built, AI agents used the running pages in different roles. They found real defects, and a serious defect got a [test](../project/testing-strategy.md#bugs-we-found-and-fixed-with-a-test).

**Simulated scores, not a grade.** There is no verified rubric of Ex5. All the scores are of versions from before round 9, and nobody has scored the simpler version yet.

| Role | Review 1 | Review 2 | Review 3 | Night of 24 December |
|---|---|---|---|---|
| Student | 79, 81 | 85 | 87 | 87, 90, 86 |
| Lecturer | 78, 80 | 85 | 88 | 84, 84, 80 |
| QA engineer | 79 | 86 | 83 | – |
| Strict grader | 84 | 89 | 87 | 85, 85, 87 |

On that night other agents scored correctness 91, code design 77–86, Hebrew 83–88, visual design 87–88 and accessibility 81–85.

The scores did not simply rise, because every review looked at other pages and found new defects. These were fixed after the scores were given.
