# Accuracy of the AI

## Homework review
On 30 and 31 December 2026, on the live site, with test accounts and with work and recordings that we wrote ourselves, so we knew every mistake in them. "Before" is one review of the whole work. "Now" is two reviews beside an independent solution (FR-142). Each number is the grade that the AI suggested and the lecturer sees.

| Work | What we expect | Before | Now, light model | Now, main model |
|---|---:|---:|---:|---:|
| Correct program | 100 | 100, 100, 100 | 100 | not run |
| Correct large program | 100 | 100, 100, 100 | 100, 100 | did not answer in time |
| Program with 6 planted faults | about 61 | 66, 71 | 69, 66 | 62 |
| Correct mathematics | 100 | 100, 100, 100 | 100, 100 | 100 |
| Mathematics with small mistakes | about 68 | 88, 88, 90 | 72, 66 | 67 |
| Mathematics with wrong answers | about 35 | 80, 84, 84 | 50, 58 | 42 |
| Mathematics, answers without the way | about 40 | 84, 40, 40 | 32, 32, 38 | did not answer |
| Large program with 4 functions that give wrong results | about 60 | 100, 100, 100 | **100, 100** | 60, 78, 60 |

- **The main model found all four wrong functions in each of three runs. The light model found none.** The lecturer sees which model wrote, and a warning when the two are far apart.
- **The free plan of Google gives the main model 20 requests a day for the whole site.** So it writes one review for each work, and the light model writes the solution and the second review. After about 20 works in a day, or when Google is busy, the light model writes both. We learned about this limit on 30 December, and do not know which model wrote the reviews of "Before".
- The code is still not run, and the lecturer is told so.
- The work is ours and there is little of it. This is not a measurement of a real class.

## Summary of a recording
Three recordings with computer voices, on the free plan.

| Recording | Before | Now |
|---|---|---|
| Hebrew, 4 minutes | Written in English. 4 details missing | In Hebrew, with clean headings and the 4 details. One term that the lecturer invented is wrong, because the transcript already heard it wrong |
| English, 4 minutes | Right facts. Our instructions in the headings | Right facts, clean headings. That an invented term will be in the exam is missing |
| English, 67 minutes | A full transcript and no summary | A summary after a wait of a minute, with 9 of the 10 planted announcements and rules. Written again from the transcript it kept only half of them. After we made it read the transcript in pieces: 10 and 9 |

- The first long summary held code that nobody said, from the memory of the model. Now such code is removed when the summary was written without the recording. The rule compares words, so it can miss some.
- In both short recordings a sentence that was covered by noise is not in the summary, and nothing says so.

## One trial with the real Gemini
This was before the changes of 30 December. The questions about counting, summaries and homework are different now.

On 25 December 2026, on the live site, with test accounts and material that we entered ourselves.

| What | Result |
|---|---|
| Syllabus: a scanned Hebrew PDF | The goal, 4 weeks, grade parts, book and office hour were on the course page. A parking notice and two advertisements were left out. About 32 seconds |
| Counting people: 6 public photos from the COCO dataset | People marked in the dataset → count: 13 → 13, 12 → 13, 11 → 15, 11 → 11, 9 → 9, 9 → 9. Up to about 90 seconds each |
| Practice: 3 questions from slides about stacks | 2 choice questions and 1 open question, all about the slides |
| Checking the open answer "I don't know" | "Not yet", with a hint and without the solution |
| Topics from 2 notes and 1 question | 1 topic, linked to the right slide |

On 28 December we also tried the practice chat on the live site (5 answers, 1 to 6 seconds each), 3 new questions (28 seconds) and 2 hints (6 and 8 seconds).

This shows that the connection works. It is not a measure of accuracy: the photos were not of our classroom, and each room had one angle. Notebook photos were not tried with the real service.
