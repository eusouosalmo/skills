# Corrections

## 2026-11-10: experimenting before creating blocked new skills

- Prompt: the author wanted skills for a software factory (agents triggered by issue, alert or clock) and the plan had to start with a two-week baseline and a design session only to produce the observed failure the skill demanded.
- What happened: the six eval-first steps (observed failure, three scenarios, baseline, then the first line) made the experiment so large that the skills were never started. The repo's history showed improvements came from corrections in use and reference gaps, not from the evals.
- What should have happened: a draft born from one or two real runs, improved from each correction, with the full baseline at promotion.
- Lesson (confirmed by the author): rigour grows with the status; evals accumulate from use instead of gating the first draft.
- Scenario: ids 1, 2 and 6 rewritten or added for the phased method.

## 2026-12-03: rewrite as a thin layer over skill-creator (issue #123)

- Prompt: rewrite the mechanics of branches A, B and C to delegate to Anthropic's skill-creator, keeping the process (branch C, since it rewrites most of the skill).
- What happened: the full run of the six scenarios, old version against new, showed no behaviour lost, but two scenarios graded the right behaviour as a fail. In scenario 2 the fixture skill already asked for pt-BR output, so no baseline reproduced the English hashtags, and the run that edited the skill before its baseline scored higher than the one that stopped and asked. In scenario 1 the first assertion demanded a seed case even when asking for one and stopping was the right path.
- What should have happened: scenarios whose baseline actually fails, and assertions that pass the expected output.
- Lesson (confirmed by the user): the assertions were the bug (branch B step 6); the fixture now carries the English example tags that cause the failure and the prompt that produced it.
- Second finding, from rerunning scenario 2: following `skill-creator`, the run launched the baseline alongside the edit, so the skill changed before the baseline proved the scenario. Lesson (confirmed by the user): branch B step 4 waits for the baseline's grade before SKILL.md is touched, where `skill-creator` launches everything at once.
- Scenario: ids 1 and 2 fixed; scenario 1 also asserts that the answer asks for a real case.

## 2026-12-23: from skill-forge to skill-builder

- Prompt: the author asked for two skills of their own, one to create and one to validate, replacing `skill-forge` if needed. The entries above are from `skill-forge`.
- What happened: `skill-forge` had the gates, the runs and the log, and went from the seed case straight to writing, with nothing on where content goes, what happens when a step fails, or what the user means by a good result.
- What should have happened: a short design between the gates and the first line, filled from what is already known.
- Lesson (not confirmed yet): the brief and the design are proposals to correct, never an interview.
- Scenario: none yet; the smoke run of this change is a branch A run.
