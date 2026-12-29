# Corrections

## 2026-12-28: the first plan, a public contest five weeks away (seed case)

- Prompt: after choosing the contest, "como que a gente pode criar algo útil de maneira prática? [...] uma planilha onde a gente teria ali o macro, e aí clicasse, abrisse os assuntos pequenos, referência, o que estudar, o que precisa revisar, marcar o que já foi estudado".
- What happened: the workbook was about to be built right after a sketch. Once built, big topics had a single row, every Portuguese topic linked to the same past paper of the wrong subject, the constitution was linked whole, and the instructions said what to "cut" without saying whether it came back.
- What should have happened: research and a proposal first; big topics in parts that fit an hour; a video, an exact reading and questions for each topic; late topics and topics out of the plan explained apart; a method with a source, tested before delivery.
- Lessons (confirmed by the user, who approved the second version and asked for this skill):
  - Research and show the proposal before building.
  - One row is one sitting; a topic that does not fit becomes parts.
  - Each topic has its own focused material, with the exact stretch. Never the same generic link, never the whole law or book.
  - Say what happens to what is late and to what does not fit, in different words.
  - Ground the method in studies and test the workbook with made-up progress.
- Scenario: `exam-from-notice` holds the shape of the case with an invented contest.

## 2026-12-29: smoke run in fresh sessions (a course, an instrument, a certification)

- Prompts: a 26-lesson recorded course with one hour a day, to be applied in a real repository; "quero aprender violão do zero, tenho um violão de nylon em casa parado. uns 30 min por dia"; a certification by the end of March.
- What happened: with one block a day, a `Revisão` slot ate a whole day and `Recuperação` did not fit, so both plans dropped it; modules in sequence had to become one subject; the texts spoke of right answers and recall for a guitar; videos that could not be opened were marked as checked; the proposal ran to 292 words.
- What should have happened: review as a warm-up and one recovery day; subjects sharing a queue; wording for doing; links that were not tested listed for the student; a proposal of one screen.
- Lessons (not confirmed by the user yet): `warmup_minutes`, `slot`, `recovery_extra`, `practice_kind` and `unverified` in the plan file, and the matching lines in steps 1 to 7.
- Scenario: `course-one-block-a-day` and `instrument-no-deadline`.
