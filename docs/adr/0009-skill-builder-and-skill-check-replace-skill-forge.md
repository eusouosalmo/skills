# skill-builder and skill-check replace skill-forge

eusouosalmo asked for two own skills, one to create skills and one to validate them, instead of installing them.

`skill-forge` tests, logs and promotes, and went from the seed case straight to writing. A second skill for the same request would compete with it, so `skill-builder` takes over all of `skill-forge`, its log and its scenarios included, and adds a short brief and a design before the first line. ADRs 0007 and 0008 still hold, read with the new name.

`skill-check` is separate because it answers another request (is this skill good, is it safe) and because whoever writes a skill should not be the only one judging it. Its score comes from reading, not from format, and it requires no fixed sections. Its `sources.md` says why.

## Consequences

- `skill-forge` leaves the plugin, a breaking change for whoever installed it. Its successor is a `draft` until it passes branch C, so until then the plugin has no skill that creates skills.
- `skill-builder` calls `skill-check` by name (ADR 0002) and falls back to Anthropic's checklist without it.
- The research notes and older ADRs keep the old name, as a record.
