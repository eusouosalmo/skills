# Sources

This skill and its scripts are written from scratch, in their own words and code.

## The score

- It answers a failure seen on 2026-12-23: a score that adds up what a script can see gave 100 to a skill with ten headings and nothing under them, and still 83 when a reader gave its content a 0. So here the points come from reading alone, no score exists until all seven are given, and a ceiling holds down a skill that is blocked or gives nothing to follow. The weights are this repo's choice, not taken from a study.
- The size table comes from measuring `SKILL.md` files on 2026-12-23: 97 published skills had a median of 1,541 words and no paragraph over 60 words, while the ones the author finds too heavy here had 11 to 36 such paragraphs. It was set to match that judgement, so it says what this repo prefers, not what is proven to work better.
- Patterns never block alone: a skill that teaches not to pipe a download into the shell contains the very text a pattern looks for.

## Rules in the script

- **Agent Skills specification**: https://agentskills.io/specification. Limits of `name`, `description` and `compatibility`, name equal to the folder, the list of fields.
- **Skill authoring best practices** (Anthropic): https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices. Reserved words, no XML tags in the description, 500 lines, a table of contents over 100 lines, three scenarios, and most of the points in step 2.
- **Extend Claude with skills** (Claude Code): https://code.claude.com/docs/en/skills. Commands that run on load, `allowed-tools`, `disable-model-invocation`.
- **Evaluating skill output quality**: https://agentskills.io/skill-creation/evaluating-skills. The format of `evals/evals.json`.

## Vetting

- **Agent Skills overview** (Anthropic): https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview. Audit every bundled file of a skill from an untrusted source, and look for actions that do not match its stated purpose.
