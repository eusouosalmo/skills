---
name: study-plan
description: Builds a study workbook for an exam, course, skill or project, with focused material per block, spaced reviews and a way back after a delay. Use when the user wants to study or learn something over time (plano de estudo, cronograma, planilha de estudo) or to redo such a plan.
compatibility: scripts/study_plan.py needs Python 3.9+ and openpyxl; its tests need LibreOffice.
metadata:
  status: draft
  internal: true
---

# Building study plans

The result is a workbook the student opens every day: the tab **Hoje** says what to do now, with the material of each block, and everything else feeds it. Write the workbook, the proposal and the messages in pt-BR unless the user writes in another language.

Two people may be involved: the **user** who asks and the **student** who studies. Everything in the workbook speaks to the student.

A **block** is one sitting (60 minutes by default) and one row. A **subject** is a line of study with its own place in the week. A **topic** belongs to a subject, takes one or more blocks (its parts), and is what gets reviewed. The **Reserve** is the list of topics that only enter if time is left over.

Pick the branch:

- **New plan**: steps 1 to 7.
- **Change a plan in use**: step 8.

## 1. Understand the goal

You need: the goal and how the student will know it was reached; the deadline, or none; days of the week and time per day; what the student already knows; fixed dates (days off, enrolment, classes); and where the workbook will live (Google Sheets or an Excel file).

Take what the conversation, files and connected tools already say. Before the proposal, ask only for what would send you to the wrong source or the wrong shape: the goal itself, or the time available. Everything else is an assumption, listed in the proposal for the user to correct: starting level, 60 minute blocks, a pass mark of 7, Google Sheets when a Google Drive tool is available.

When the user gives a window instead of an exam date, propose the date: early enough for the result to come out and a second try to fit, if the exam allows one. It goes at the top of the proposal.

## 2. Find what defines the content

Every topic has to come from a source the user could check, never from what a course on this "usually" covers. The kind of goal decides the source and what takes the place of the exam:

| Goal | The content comes from | Priority comes from | Checkpoint |
|---|---|---|---|
| Exam, public contest or certification | The official notice or exam guide, read at its own address: syllabus, weights, dates, current version | Weight of each section times the student's gap (weight alone when the gap is unknown) | Past papers of the same board, or the official practice exam, timed |
| Course | The lesson list with durations | Course order, then what the goal uses most | Each module applied to real work |
| Practical skill (instrument, language, tool) | A recognised curriculum or level description: a graded syllabus, the CEFR levels, a known course's order | What the goal's real task needs first | A performance with a pass criterion, recorded or shown to someone |
| Project | The parts the finished thing needs | What unblocks the next part | A working delivery |

For anything without an exam, write the **deliverables** first: two to five things the student will make or do, each with a date and a "pronto quando" that someone else could check. Then keep only the topics a deliverable needs. Projects teach best when the student also gets explanation and correction, so each deliverable still has blocks that teach before it.

If the source cannot be opened, say so and ask the user for it. A portal's summary of a notice can carry wrong weights.

## 3. Propose before building

Research first, make a rough cut of the topics to know if they fit (step 4 does it properly), then show a proposal and stop. Building before the user has seen the shape wastes the work, and a "go ahead" given before the proposal is not an answer to it. If the request itself carries the yes to build without a stop, put the choices that shaped the plan in the delivery message instead.

The proposal fits on one phone screen, about 180 words, with no table:

- the subjects, with how many blocks each, and the total against the time available;
- what a week looks like;
- what goes to the Reserve and why;
- the checkpoints;
- the assumptions, and what you could not confirm;
- one question: build it like this?

Read [sources.md](sources.md) when the user asks what the method is based on, or when a topic does not fit the default rhythm.

## 4. Cut it into blocks

1. Cut each topic until one block holds learning **and** practice: about 40% of the time to learn, 40% to practise without looking, 20% to correct. For a practical skill, about a third to learn and half to do. A topic that needs more becomes parts, each with its own name and material. The test: could the student finish this row and know it is finished?
2. Lay out the week, by the number of blocks a day:
   - **Two or more**: one `Revisão` slot first on most study days, the subjects by priority, and one or two `Recuperação` slots on the last study day of the week. A mixed practice slot per week helps when problem types get confused with each other.
   - **One**: no `Revisão` slot. Start each day with 5 to 10 minutes of review (`warmup_minutes`) and shorten the block by that much. Keep one day a week for `Recuperação`, or every missed day leaves the rest of the plan late. With an hour a day, two blocks of 30 minutes also work when the topics are small.
   - **Order matters** (modules of a course, a chord before the song that uses it): put the subjects in one queue with the same `slot`, and set `recovery_extra` to `ahead`, so that a free `Recuperação` moves the plan forward instead of pulling the Reserve too early.
3. Compare blocks with slots. What does not fit goes to the Reserve in order of entry, lowest priority last. With plenty of free slots, bring topics back from the Reserve or end earlier; do not fill time for its own sake.
   Only the subject slots count here: `Recuperação` is slack.
4. With a deadline, leave about the last tenth of the time (a week in a two-month plan) for review and checkpoints, not for new topics. A mock exam longer than a day's time gets a longer day of its own; if there is none, split it over two days and time each half.

## 5. Find material for each block

Each block gets material for **that** topic: something to learn from (a video, a reading or both) and a practice with a way to correct it. This step takes the most time and decides whether the plan gets used.

- **Point to the stretch.** "Arts. 5 a 11", "págs. 31 a 34", "de 2:10 a 14:00". Never a whole book, law, playlist or documentation site.
- **Each topic its own link.** The same generic page in many rows leaves the student with nowhere to learn. A past paper is practice, never the place to learn the topic.
- **Open every link** before writing it down and note the date in `checked`. For a video, confirm its title, channel, length and that it is still up; replace it if it is private or gone. A search result does not count as opened. When only the page around it opens (video sites often refuse automated access), keep it and say so in `unverified`: the workbook then lists it for the student.
- **Material only the user can open** (a paid course, a class): use its name and duration with `no_url` (an average when the list only gives the total of a group; say so), take the practice from the lesson's title, and say that the lesson's own exercise wins.
- **In the student's language and level**, free first. Say when a site asks for an account.
- **When there is nothing good**, say so in the row (`no_url` names the book, the class or the exercise to do) and tell the user. An honest gap beats a filler link.
- For a practical skill, practice means doing the thing, with a criterion: "tocar os 4 acordes em 60 bpm, 3 vezes seguidas sem parar".

With many topics, split the search among subagents by subject and give each one these rules. They return the `parts` in the format of the plan file.

## 6. Build and test

1. Write `plan.json` following [references/plan-format.md](references/plan-format.md).
2. `python3 scripts/study_plan.py check plan.json` catches generic or repeated links, material that was not opened, blocks too big and subjects that do not fit. Fix the plan, not the message: an invented `checked` date passes the check and fails the student.
3. `python3 scripts/study_plan.py build plan.json <name>.xlsx`
4. `python3 scripts/study_plan.py test plan.json <name>.xlsx` fills copies with made-up progress (a normal day, days missed, a low score, everything on schedule) and compares the tabs with the rules. The delivered file stays clean.
5. Look at the tabs once as pictures (LibreOffice to PDF to PNG) for cut or crowded text.

If the script cannot run here, build the same tabs by hand with the tools available, and test the same scenarios by typing and clearing data.

## 7. Deliver

- **Excel file**: hand over the `.xlsx`.
- **Google Sheets**: upload the `.xlsx` with conversion to a Google spreadsheet, in the user's own Drive. Then find the id of the tab `Assuntos` (its `sheetId`) and write it in `Ajustes!B12`: this turns the "Assuntos, linha N" notes in Hoje into links. Read Hoje back and confirm there is no `#REF!`, `#NAME?` or `#ERROR!`.

Share it with someone only when the user asks for that person. Then tell the user, in a few lines: where it is, how the student starts, what is in the Reserve, and what you did not check (watching the lessons in full, how it looks on a phone, a rule you could not confirm). Keep it under 120 words: the rest is in Como usar. End by asking whether it was clear to use: the first version is a proposal too.

## 8. Change a plan in use

The student may have been filling it in, so read the current workbook first. Never start from the file you made.

1. For Google Sheets, export the current file to `.xlsx`.
2. Change `plan.json`. Keep the names of topics and parts that already have progress: progress is matched by name.
3. `check`, then `build plan.json new.xlsx --keep current.xlsx --from <today>`. It copies the dates, scores, reviews, notes, errors and checkpoints, and gives new dates to what is not done yet. Every line that starts with `NOT KEPT` is progress that found no match: fix the name, or tell the user.
4. Run `test`, then put the new version in the same file, so the student's link keeps working. When the tools cannot replace the contents, change the cells in place; if that is not possible either, deliver a new file and say that the old link is out of date.

When the student is behind, do not squeeze the same plan into fewer days. Recount blocks and slots, move the lowest priority to the Reserve, and say what left.

What the user corrects here is worth keeping: if it would come back in another plan, offer to add it to this skill.
