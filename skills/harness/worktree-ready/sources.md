# Sources

This skill describes its method in its own words. The research behind it, with every claim's source and confidence, is in the repo's `docs/research/isolamento-de-worktrees.md`.

- **PostgreSQL docs**: `CREATE DATABASE` (https://www.postgresql.org/docs/current/sql-createdatabase.html: `TEMPLATE`, `STRATEGY`, no sessions on the template), template databases (https://www.postgresql.org/docs/current/manage-ag-templatedbs.html: `IS_TEMPLATE`, `ALLOW_CONNECTIONS`), identifiers (https://www.postgresql.org/docs/current/sql-syntax-lexical.html: 63-byte limit, truncation with a NOTICE), advisory locks (https://www.postgresql.org/docs/current/explicit-locking.html#ADVISORY-LOCKS: per database), `DROP DATABASE ... WITH (FORCE)`.
- **RFC 6265**, section 8.5: cookies do not provide isolation by port. Basis for one host per worktree.
- **pgtestdb** (https://github.com/peterldowns/pgtestdb) and **IntegreSQL** (https://github.com/allaboutapps/integresql): templates named by a hash of the migrations, marked done only after building. Ideas only.
- **worktree-pg** (https://github.com/LysCongThanh/worktree-pg): per-worktree Postgres for worktrees with a fingerprinted template, a build lock, atomic rename, comment markers and a `gc`; sticky ports from a registry because hashes collide. Closest prior art; ideas only.
- **Worktree tools' hooks**: Orca (`orca.yaml` `scripts.setup` and `scripts.archive`, https://onorca.dev/docs/migrate-from-conductor), Claude Code (`WorktreeCreate`, `WorktreeRemove`, `.worktreeinclude`, https://code.claude.com/docs/en/hooks), Conductor (`CONDUCTOR_PORT`), Cursor and Codex (no removal hook). Why `prune` runs inside `setup`.
- **portless** (https://portless.sh/configuration): worktree hostnames and `PORTLESS_PREFIX`. The first entry of `references/routers.json`.
- **Agent Skills** (https://agentskills.io/specification) and Anthropic's skill authoring best practices (https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices): format and naming.
