# The worktree contract

What a project gets, whatever its language or database: the verbs, the rules behind them and the config. Three layers:

- **Rules** (this file and [test-vectors.json](test-vectors.json)): ids, names, markers, the `_wip` lifecycle, ports, env, check, prune. The same in every project; a port reproduces every vector.
- **Database adapter** ([databases/](databases/)): how one engine makes, clones, marks, locks and drops a worktree's resource. [postgres.md](databases/postgres.md) is the one in use; [other-engines.md](databases/other-engines.md) maps the same rules to MySQL, SQLite, MongoDB, Redis and a container per worktree.
- **Runtime templates** ([../assets/README.md](../assets/README.md)): the rules plus the Postgres adapter, ready for Node and for Bun. A shortcut only: any other runtime writes the scripts from the rules and the adapter.

## Verbs

Exposed through the project's task runner with a `wt:` prefix (`pnpm wt:setup`, `make wt-setup`, `poe wt-setup`).

| Verb | Does | Refuses when |
| --- | --- | --- |
| `setup` | Install and build, start the shared server, prune, ensure the template, clone the worktree's resource, pick ports, write the worktree env. Safe to run again. | Run in the main checkout; another worktree has the same id; a database with the worktree's name carries another marker. |
| `check` | Says whether the worktree can go. | Uncommitted changes; detached HEAD; branch never pushed to `<remote>/<branch>`; commits not pushed there; no PR for the branch (any state); `gh` missing. It fails closed. |
| `teardown` | `check` (skipped by `--force`), drop the worktree's marked resources, delete the files the env hook wrote. | `check` fails. |
| `prune` | Drop what this checkout marked for worktrees git no longer lists (ids from the listed folders, never from a recorded `WT_ID`, which may be copied), templates no live worktree records, and `_wip` leftovers matched by their exact name. Its own verb, so cleanup runs without a worktree to tear down. | Nothing: it only drops marked databases. |
| `template` | Ensure the current template; `--rebuild` makes it again. | |
| `test` | Runs the rules' fixed cases in the project's test runner, inside its unit tests and CI. | |

`setup` runs `prune` first, so cleanup happens even when nobody runs `teardown`: Cursor and Codex delete worktrees without a hook, Claude Code skips `WorktreeRemove` for subagent worktrees, Orca runs its archive hook only with `--run-hooks`, and git has no removal hook.

## Identity

- **Worktree id** from the folder name: lowercase, drop `WT_FOLDER_PREFIX`, every run of characters outside `a-z0-9` becomes `-`, trim `-`, prefix `w` when it starts with a digit. Over 30 characters: the first 21 (trailing `-` trimmed), `-`, then 8 hex of sha256(folder name). `host` keeps the `-` (DNS label); `id` swaps them for `_` (SQL).
- The folder, not the branch: a branch can change inside a worktree.
- **Twins**: setup refuses when another linked worktree's folder gives the same id. A recorded `WT_ID` that differs from the folder's id means the env file was copied from another worktree: setup says so and rewrites it. The check runs inside the server lock.
- **Checkout key**: 8 hex of sha256(real path of the main checkout). Two clones of one repo on one database server never share a key.

## Resources and markers

A **resource** is what the adapter makes per worktree: a database, a schema, a SQLite file, a container. Each one carries a **marker** the adapter can write and read back (a database comment in Postgres; the adapter says how for the others).

| Thing | Name | Marker |
| --- | --- | --- |
| Worktree resource | `<prefix>_wt_<id>` | `worktree-ready:<prefix>:<checkout>:<id>` |
| Template | `<prefix>_tpl_<16 hex>` | `worktree-ready:<prefix>:template` |
| Work in progress | `<name>_wip` | the final marker (template: `worktree-ready:<prefix>:template-wip`) |

- Teardown and prune drop only resources whose marker they parse, and prune only this checkout's worktree resources. A resource without a marker is never dropped, except a `_wip` with this worktree's exact name during its own setup (a crash came between create and mark).
- A worktree whose id ends in `_wip` is not a leftover: a leftover is the exact `<prefix>_wt_<id>_wip` of the id in its marker.
- Names respect the engine's length limit (its adapter page says which); every generated name is checked against it.

## Template and clone

The engine-free lifecycle; each adapter says how it does each step.

- **Inputs**: the files in `WT_TEMPLATE_INPUTS` (migrations, seed scripts) plus the server's major version, hashed together (path and content, order-free) into 16 hex.
- **Build**, under the lock: drop a leftover `<tpl>_wip` (with either template marker), make it with the work-in-progress marker, run `WT_MIGRATE` then `WT_SEED` against it, write the template marker, rename it to `<tpl>`, then make it read-only for everyone in the adapter's way. Each crash point leaves something the next run handles: a marked `_wip` it drops, or a template not yet read-only, which setup drops and rebuilds.
- **Clone**, under the lock: copy the template to `<name>_wip`, write the marker, rename to `<name>`. A crash leaves at most a marked `_wip`.
- **Stale**: when the worktree's resource exists and its recorded `WT_TEMPLATE` differs from the current one (or is missing, or comes from a state env copied from another worktree, whose `WT_ID` differs from the folder's id), setup runs `WT_MIGRATE` on it and says so. It never rebuilds a template on its own when the seed is expensive: `template --rebuild` is explicit.
- **Lock**: one server-wide lock per prefix, taken by every verb that writes, so parallel setups never race.

## Ports and hosts

- **Slot**: start at `int(sha256(id)[0:8], 16) % WT_PORT_SLOTS`, skip slots other worktrees recorded and slots with any busy port, wrap around. A recorded slot is kept while its `WT_ID` matches; a slot recorded in a state env copied from another worktree (its `WT_ID` differs from its folder's id) is not counted as taken. A hash alone collides: about 35% for 30 worktrees in 1000 blocks.
- **Ports**: `WT_PORT_BASE + slot * WT_PORT_BLOCK + i`, one per name in `WT_PORT_NAMES`, all below 32768 (the Linux ephemeral range starts there).
- **Hosts**: what the browser opens is `http://<host>.localhost:<port>`; what one server calls on another is `http://localhost:<port>`, because some runtimes (workerd) do not resolve `*.localhost`. Browsers resolve `*.localhost` to loopback, and a cookie without `Domain` stays on its host, so the browser's host keeps sessions apart. Ports alone do not separate cookies (RFC 6265, section 8.5). Any `COOKIE_DOMAIN`-style setting is removed in the worktree env.
- **Router**: when a local router places an app (see [routers.json](routers.json)), that app gets no port name in `WT_PORT_NAMES`; `WT_ROUTER_LABEL_ENV` (portless: `PORTLESS_PREFIX`) is written to the state env with the worktree host, instead of editing the team's router config. Apps with fixed ports behind the router still get slot ports.
- `CONDUCTOR_PORT`, when set, is the block of 10 Conductor already reserved: a project that uses Conductor takes it as its ports instead of a slot (not in the templates yet).

## Env

- The **env hook** (`env.mjs` or `env.ts` in the templates) is the team's: it receives the main checkout, the worktree, the host, the ports, the database URL and the state, writes the worktree's env files, and exports `writtenFiles` for teardown.
- Default: copy the main checkout's env files (secrets included; secret managers and DB proxies are handled here, per project) and rewrite only the isolated keys. Where the framework has a local override file with higher priority (Vite's `.env.development.local`), write there.
- **State** recorded in `WT_STATE_ENV`: `WT_ID`, `WT_SLOT`, `WT_TEMPLATE`.
- A task runner that filters env (turbo strict mode) must pass the `WT_*` keys and any new key through.

## Other stateful resources

- **Test databases** with fixed names get the worktree id as a suffix, read from `WT_ID`: `<name>__<id>`, within the engine's name limit. Frameworks that add `_N` per test worker keep the id in the base name, before their suffix. Teardown drops them. Suites already isolated per run (Testcontainers, a template per run) stay as they are.
- Caches, queues and other engines: [databases/other-engines.md](databases/other-engines.md).

## Config keys (`scripts/worktree/config.env`)

| Key | Meaning |
| --- | --- |
| `WT_PREFIX` | Prefix of every resource |
| `WT_FOLDER_PREFIX` | Part of the folder name left out of the id |
| `WT_DB_ADMIN_ENV` | Main checkout env files, in order, whose `DATABASE_URL` (or the engine's equivalent) reaches the shared server |
| `WT_DB_START` | Starts the shared server, run from the main checkout |
| `WT_TEMPLATE_INPUTS` | Files and folders hashed into the template name |
| `WT_MIGRATE`, `WT_SEED` | Run against `$DATABASE_URL`; empty seed means none |
| `WT_PORT_BASE`, `WT_PORT_SLOTS`, `WT_PORT_BLOCK`, `WT_PORT_NAMES` | Port layout |
| `WT_INSTALL`, `WT_BUILD` | Make a fresh worktree runnable (dependencies, packages the apps import built) |
| `WT_STATE_ENV` | Worktree env file holding the state |
| `WT_NODE_DEPS_DIR` | Node template only: folder whose `node_modules` has the `pg` driver |
| `WT_REMOTE` | Remote `check` compares against (default `origin`) |
| `WT_ROUTER_LABEL_ENV` | Env key a local router reads as the worktree label; empty without a router |

Every value the scripts need lives here; the scripts hold none of them. `python3 scripts/plan.py --config <file>` checks the keys and the port range.

Known limits of this draft: the main checkout is found as the parent of git's common dir, so bare repos and separate git dirs are out; `setup` runs only in linked worktrees, so a fresh clone still onboards with the project's own steps; the test database suffix and the engines other than Postgres are applied per project, not in the templates.
