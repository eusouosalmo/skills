# Evals format

A skill's `evals/` folder grows with it: a draft has `corrections.md` and `trigger-queries.json`; scenarios join `evals.json` as corrections come in; a promotion runs them all.

## Contents

- [evals/corrections.md](#evalscorrectionsmd)
- [evals/evals.json](#evalsevalsjson)
- [evals/trigger-queries.json](#evalstrigger-queriesjson)
- [How skill-creator reads these files](#how-skill-creator-reads-these-files)
- [Workspace](#workspace)
- [One run](#one-run)
- [grading.json](#gradingjson)

## evals/corrections.md

The skill's log of real uses, newest last. One entry per use that taught something, plus one line per clean use, so a promotion can count both.

```markdown
## 2026-11-10: hashtags came out in English

- Prompt: "faz a legenda do reel da urna, pro Instagram"
- What happened: the five hashtags were English words.
- What should have happened: hashtags in pt-BR, the language of the caption.
- Lesson (confirmed by the user): hashtags follow the caption's language.
- Scenario: added as id 6.

## 2026-11-12: clean use

- Prompt: "legenda do reel sobre DNS, LinkedIn". No correction.
```

Write each entry in the words of the case, but keep out what the repo forbids publishing (private paths, work data, other people's names): the log ships with the skill.

## evals/evals.json

One file per skill, inside the skill folder, in the agentskills.io format plus two fields: `setup` and `human_feedback`.

```json
{
  "skill_name": "exporting-invoices",
  "evals": [
    {
      "id": 1,
      "name": "export-month-to-csv",
      "prompt": "exporta as notas de setembro pra planilha que o contador pediu",
      "setup": "Run from a copy of evals/files/billing with the sample database loaded.",
      "files": ["evals/files/billing"],
      "expected_output": "A CSV with one row per September invoice, amounts in cents, in the column order the accountant template uses.",
      "assertions": [
        "The output is a CSV file with the template's header row",
        "Every September invoice in the sample database appears once",
        "Amounts are integers in cents"
      ],
      "human_feedback": ""
    }
  ]
}
```

- `prompt`: what a user would actually type, in their language, with real paths and context.
- `setup` (optional): how to prepare the environment before the run, when the files alone are not enough.
- `files` (optional): input files under `evals/files/`. Name a fixture skill's main file `SKILL.fixture.md`, so installers and link scripts do not pick it up as a real skill.
- `assertions`: objective statements checked with evidence from the output: format, size, language, file order, content rules. Write them after seeing the baseline run, and keep the ones that tell the two runs apart.
- `human_feedback`: the user's verdict on the latest run with the skill. An empty string means the output was good. Style lives here, never in an assertion.

## evals/trigger-queries.json

Only for model-invoked skills: 3 prompts that should trigger the skill and 3 near-misses that share its keywords but ask for something else.

```json
[
  { "query": "exporta as notas de setembro pro contador", "should_trigger": true },
  { "query": "importa o extrato do banco pro sistema de notas", "should_trigger": false }
]
```

A query passes when the agent loads the skill exactly when `should_trigger` is true. Run it on the model in use, from a project that has what the query refers to: a query about fixing an existing skill needs that skill in the project, or the agent spends the run looking for it and never loads this one.

## How skill-creator reads these files

No `skill-creator` script reads `evals/evals.json`: the agent reads it and writes one `eval_metadata.json` per scenario in the workspace. So the extra fields cost nothing, and the agent carries them over by hand:

- `assertions` is the agentskills.io name; `skill-creator`'s schema calls the same list `expectations`. Copy it into `eval_metadata.json` as `assertions`.
- `setup`: prepare the run's project root as it says before spawning the run, and tell the run where that root is.
- `human_feedback`: the viewer saves the user's verdicts to `feedback.json`; copy each one into its scenario.

`evals/trigger-queries.json` already has the format of `skill-creator`'s trigger eval set: pass it to `scripts/run_eval.py` and `scripts/run_loop.py` with `--eval-set`.

## Workspace

Run outputs go to `<skill-name>-workspace/` next to the skill folder, or in the repo's scratch folder, outside version control. Only `evals/` is committed. Follow `skill-creator`'s layout, because its aggregator and viewer read it by path:

```
<skill-name>-workspace/
  skill-snapshot/                 # when changing a skill: copy of the current version
  iteration-1/
    eval-<name>/
      eval_metadata.json          # eval_id, eval_name, prompt, assertions
      with_skill/
        eval_metadata.json        # same file again: the viewer looks here
        run-1/
          outputs/                # the run's files, plus report.md
          grading.json
          timing.json
      without_skill/              # or old_skill/ when changing a skill
        run-1/ ...
    benchmark.json                # from scripts.aggregate_benchmark
```

Three details break the tools silently, checked against `skill-creator` on 2026-12-03: the aggregator only counts runs inside a `run-<n>/` folder; the viewer only shows a run that has an `outputs/` folder; and the viewer looks for `eval_metadata.json` only in the run folder and its parent, so without the copy in each configuration folder it shows "(No prompt found)".

## One run

Each run is a fresh subagent (or a separate session when there are no subagents), so nothing from the authoring conversation leaks in. On top of `skill-creator`'s run prompt, give it:

- the project root to work in, prepared as `setup` says;
- sandbox rules: stay inside the root, no commits, the user is away (write down the questions you would ask, then continue or stop where you would wait);
- the report to save as `outputs/report.md`: actions in order, files created in order, questions, final content of the files.

## grading.json

Written by `skill-creator`'s grader (`agents/grader.md`). The list is `expectations`, each item with `text`, `passed` and `evidence`; the viewer reads those exact names.

```json
{
  "expectations": [
    { "text": "Amounts are integers in cents", "passed": false, "evidence": "Row 3 has 1234.5" }
  ],
  "summary": { "passed": 2, "failed": 1, "total": 3, "pass_rate": 0.67 }
}
```

A PASS needs evidence quoted from the output or the report. An assertion with no evidence either way is a FAIL.
