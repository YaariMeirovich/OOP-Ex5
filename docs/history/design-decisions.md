# Design decisions

How the project got from Ex2 to its present form: what we wanted, what we decided and what we learned. The result is in [What changed since Ex2](changes-from-ex2.md).

> **Who gave the opinions?** The designers, lecturers, students, graders and test users on this page were AI agents (Claude) that played a role. We did not survey real people. Their scores helped us to choose and are not research.

## Rounds 1 and 2: a better lecture
**Wanted:** to fix what was missing in the Ex2 lecture.

**Decided:** agents proposed 16 ideas, and two graders scored each one. We built confirmed answers ("Got it" / "Still unclear"), check-in errors with one next step, a vote in two rounds, "Me too", and a record of the slides where the class was lost.

**Learned:** the reviewers disagreed about the last one, because it saves what a student pressed in one moment. But without it, a hard slide looked fine when nobody wrote about it. So the lecturer sees a number and never a name. At first, numbers below 3 students were hidden. Today they are shown, and the [SRS](../project/srs.md#4-privacy-what-is-kept) explains the risk in a small class.

## Round 3: a learning loop
**Wanted:** one idea that connects everything: the topic that the class finds hard, from preparation to the plan for the next class.

**Decided:** two challengers attacked the plan before the code was written. Three of the answers are still in the product:
- Slides that were not shown yet are refused by the server.
- Every photo shows the whole room, and the counts are never added.
- We write "names are not shown", not "anonymous".

**Learned:** the loop was built and tested, but it gave the lecturer many small jobs. Most of it was taken out in round 9.

## Rounds 4 and 5: reviews and a light look
**Wanted:** to know if the product is safe, correct and enough for a final project.

**Decided:** the projector became a separate window without personal data, because one click on the lecturer's page could show names to the class. The light look became the default, because dark ink on white is easier to read in a bright room. We did not measure this.

**Learned:** the ideas were enough. A new visitor could not see them in an empty course, so the demo now opens with two finished lectures.

## Round 6: four connected features
**Wanted:** features that are useful every day.

**Decided:** 21 ideas were scored, and four were built: a class plan, promised answers, "Where to continue", and attendance at home, late or without a phone. The details are in [How the new features were chosen](feature-selection.md).

**Learned:** only the attendance feature stayed. It solved a real problem: the report was wrong for people who could not scan.

## Round 7: a new identity
**Wanted:** a look with its own character.

**Decided:** of three directions, simulated users chose "The Lit Room". The site is one lecture hall: the slide hangs on a blue wall, light green means "now", and apricot means "this was hard or needs an answer". Every state has one main action.

## Round 8: from a hard slide to the next class
**Wanted:** a way to act when many students are lost.

**Decided:** we built a slide check with a second vote, a private list of unclear slides, and a request that reached the next class.

**Learned:** these were several ways to say one thing. All three were taken out in round 9.

## Round 9: fewer things
**Wanted:** a site that a new user understands. After round 8 the project owner opened it as a new user and could not follow it.

**Decided:** on 25 December we went back to the main points.

| Taken out | Why |
|---|---|
| Class plan, preparation of topics, planning the next class | A second job for the lecturer |
| Slide check, private list, requests, promised answers | "I'm lost" with a note and one page after class replaced them |
| Private notes, "Where to continue", next steps, timeline, heatmap | They hid the slides and the questions |
| Looking back at slides during class | The whole class looks at the same slide |

| Added | Why |
|---|---|
| A note on an unclear slide, and topics after class | The lecturer learns **what** was not clear |
| Practice from the slides and assignments | The earlier practice had only questions that the class had already seen |
| Course page, joining by email | Every course needs them |
| Tabs that show one thing at a time | A new user needs no guide |
| Poll results only after voting | Whoever sees the percentages first tends to follow them |
| A lecture prepared before class, with slides and polls only | Uploading in front of the class takes time |

**Learned:** the simulated reviewers scored features one by one. They did not show us what a new user sees when all of them are on the screen. Nobody has scored the simpler version yet.

## Round 10: an administrator
**Wanted:** to manage people from any browser. Until then this needed files and a command.

**Decided:**
- The administrator is an address in the server settings, not a role, so nobody can become one through the site.
- The portal has its own session. An open lecturer session never opens the list of people.
- People are disabled and never deleted, so grades and attendance stay correct.
- An import shows a preview and only adds, so a wrong file cannot remove a class.

## Round 11: SmartScan
**Wanted:** help with taking good photos for the estimate.

**Decided:**
- The first photo shows the whole class and is the one counted. The others only show who was hidden. Adding parts of the class would count people twice.
- The scan takes the photos by itself. The first version asked before every photo, and that was more work than ordinary photos.
- The lecturer confirms that everybody is in the first photo, because the detector misses small and distant people.
- The live picture stays on the device, and photos leave only after **Send**. We rejected MediaPipe, which [sends usage data to Google](../smartscan/model.md#what-was-chosen).

**Learned:** it is still not known if the estimate is better. It has to be [measured in real rooms](../smartscan/evaluation.md).

## Round 12: what our lecturer said
A real lecturer looked at the project, and these are the first opinions here that are not of an AI agent.

**Wanted:** a much simpler photo of the class, submissions from an Excel file with links to repositories, and more accuracy in summaries, reviews and the photo.

**Decided:**
- One photo instead of four. The four stops, the zoom and the map were taken out. What stayed is the check of the picture: a red frame with a reason, and a green one.
- Gemini marks heads and does not say a number, so a person can check it.
- The import has no fixed form. A lecturer already has a table, and should not have to change it.
- When the lecturer imports a work and the student hands in too, the two are compared. The same content: whoever was first stays. Other content: the one of the lecturer counts, in both orders. The other one is kept on the server. When the lecturer was first, the student sees that this work is the one that will be graded. When the student was first, nobody is told. The price: that student does not know that another work counts.
- Accuracy comes from checks that do not trust the AI: a summary is compared with a transcript, and quotes are looked for by our own code.
- No training of a model now. [Why, and what a dataset is good for](../smartscan/evaluation.md#two-models-and-what-a-dataset-does-for-each).

**Measured afterwards:** the [reviews and the summaries](../project/ai-accuracy.md), with our own examples. The count of a real class from a photo was not measured.

## Rejected ideas

| Idea | Why not |
|---|---|
| Show a question on the board without a name | Somebody must check public text during class |
| Ask without showing a name | One forgotten place in the code would show it |
| Exit ticket at the end of a lecture | Repeats "I'm lost" |
| Catch-up page for absent students | The same content on another page |
| Slide as readable text | Hebrew text from a PDF can come out in the wrong order |
| Phone as a remote for the lecturer | A second control screen |
| Saving actions offline | Old votes could arrive late, and private data would stay on phones |
| Practice list before the exam | Only a filter over the practice questions |

## What we do not claim
- **Learning:** a change between two votes describes answers, not knowledge.
- **Accuracy of Gemini:** [one small trial](../project/ai-accuracy.md#one-trial-with-the-real-gemini) is not a measurement.
- **Better counting:** we did not measure the photo count, before the change or after it.
- **Presence:** a QR code can be shared for up to 20 seconds, so the lecturer's count is the check.

## Next steps
1. Try the site with a real class, with permission, real accounts and HTTPS.
2. Measure the photo count [with a dataset](../smartscan/evaluation.md), and try the guided photo on real phones, by the [list of checks](../smartscan/how-it-works.md#check-on-a-real-phone).
3. Support several server processes, and one administrator for each institution.
