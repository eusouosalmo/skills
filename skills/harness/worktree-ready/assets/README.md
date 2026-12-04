# Runtime templates

The contract's rules plus the Postgres adapter, ready to copy into `scripts/worktree/`. A shortcut: pick one only when the project already runs that runtime and that driver.

| Template | Runtime | Driver | Tests |
| --- | --- | --- | --- |
| `node/` | Node (ES modules) | `pg`, resolved from `WT_NODE_DEPS_DIR` | `lib.test.mjs` on `node:test` |
| `bun/` | Bun (TypeScript) | `Bun.SQL` | `lib.test.ts` on `bun:test` |

Each has `wt` (the verbs), `lib` (pure rules), `db` (the Postgres adapter), `env` (the project's hook: an example to rewrite) and `config.env` (example values to replace).

Any other runtime, driver or engine (Python, Go, Ruby, MySQL, SQLite...): write the same pieces in the project's runtime from [../references/contract.md](../references/contract.md) and the engine's page in [../references/databases/](../references/databases/), and make its tests reproduce every case of [../references/test-vectors.json](../references/test-vectors.json).
