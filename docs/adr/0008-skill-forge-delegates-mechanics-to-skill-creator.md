# skill-forge delegates the eval mechanics to skill-creator

`skill-forge` described by hand how to run a skill with and without itself, grade, show outputs side by side and tune the description. Anthropic's `skill-creator` does the same with its own tools: a grader agent, an aggregated benchmark with variance, an HTML viewer that collects the user's verdicts, blind comparison and a description optimizer with a held-out set. Keeping both meant maintaining the mechanics twice. `skill-creator` has none of what makes `skill-forge` worth keeping, and that part is in use (18 skills follow its statuses): the gates, the seed case, the correction log with confirmed lessons, regression scenarios, edits by delta, the statuses with promotion criteria, and pruning.

So `skill-forge` stays and becomes a thin layer: each step that runs something names the `skill-creator` section to follow, and `skill-forge`'s rules win where the two differ (no assertions in the smoke run, a correction's baseline graded before the skill is edited, position-swapped judging, the "Does X. Use when Y." description). Without `skill-creator`, the same steps run by hand from the agentskills.io guide.

No skill's `evals/evals.json` changes. No `skill-creator` script reads that file: the agent reads it and writes the workspace files the scripts do read. `trigger-queries.json` already has the format of its trigger eval set. What changed is the workspace, which now follows the layout and `grading.json` field names (`expectations`) that its aggregator and viewer read by path. Decided in issue #123.

## Consequences

- `skill-forge` depends on a skill outside this repo for its best path. The fallback to the agentskills.io guide keeps it working in agents that cannot install `skill-creator`.
- A `skill-creator` update can move the paths its scripts read. `references/evals-format.md` records the ones checked, so a broken viewer points there first.
- Promotion gains a description optimization run, with a trigger set of the size `skill-creator` asks for.
