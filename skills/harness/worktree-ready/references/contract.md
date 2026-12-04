# The worktree contract

What a project gets: the verbs, the rules behind them and the config. `assets/node/` implements all of it for a Node project; a port to another runtime keeps every rule here and reproduces every case in [test-vectors.json](test-vectors.json).

## Verbs

Exposed through the project's task runner with a `wt:` prefix (`pnpm wt:setup`, `make wt-setup`, `poe wt-setup`).

| Verb | Does | Refuses when |
| --- | --- | --- |
| `setup` | Install and build, start the shared server, prune, ensure the template, clone the worktree database, pick ports, write the worktree env. Safe to run again. | Run in the main checkout; another worktree has the same id; a database with the worktree's name carries another marker. |
| `check` | Says whether the worktree can go. | Uncommitted changes; detached HEAD; branch never pushed to `<remote>/<branch>`; commits not pushed there; no PR for the branch (any state); `gh` missing. It fails closed. |
| `teardown` | `check` (skipped by `--force`), drop the worktree's marked databases, delete the files the env hook wrote. | `check` fails. |
| `prune` | Drop what this checkout marked for worktrees git no longer lists (ids from the listed folders, never from a recorded `WT_ID`, which may be copied), templates no live worktree records, and `_wip` leftovers matched by their exact name. Its own verb, so cleanup runs without a worktree to tear down. | Nothing: it only drops marked databases. |
| `template` | Ensure the current template; `--rebuild` makes it again. | |
| `test` | Runs the rules' fixed cases in the project's test runner, inside its unit tests and CI. | |

`setup` runs `prune` first, so cleanup happens even when nobody runs `teardown`: Cursor and Codex delete worktrees without a hook, Claude Code skips `WorktreeRemove` for subagent worktrees, Orca runs its archive hook only with `--run-hooks`, and git has no removal hook.

## Identity

- **Worktree id** from the folder name: lowercase, drop `WT_FOLDER_PREFIX`, every run of characters outside `a-z0-9` becomes `-`, trim `-`, prefix `w` when it starts with a digit. Over 30 characters: the first 21 (trailing `-` trimmed), `-`, then 8 hex of sha256(folder name). `host` keeps the `-` (DNS label); `id` swaps them for `_` (SQL).
- The folder, not the branch: a branch can change inside a worktree.
- **Twins**: setup refuses when another linked worktree's folder gives the same id. A recorded `WT_ID` that differs from the folder's id means the env file was copied from another worktree: setup says so and rewrites it. The check runs inside the server lock.
- **Checkout key**: 8 hex of sha256(real path of the main checkout). Two clones of one repo on one database server never share a key.

## Names and markers

| Thing | Name | Marker (database comment) |
| --- | --- | --- |
| Worktree database | `<prefix>_wt_<id>` | `worktree-ready:<prefix>:<checkout>:<id>` |
| Template | `<prefix>_tpl_<16 hex>` | `worktree-ready:<prefix>:template` |
| Work in progress | `<name>_wip` | the final marker (template: `worktree-ready:<prefix>:template-wip`) |

- Every generated name is checked to fit 63 bytes: Postgres truncates longer identifiers with only a NOTICE, so two long names could become one database.
- A clone does not copy the comment, GRANTs or `ALTER DATABASE SET`: the marker is written after every create.
- A worktree whose id ends in `_wip` is not a leftover: a leftover is the exact `<prefix>_wt_<id>_wip` of the id in its marker.
- Teardown and prune drop only databases whose marker they parse, and prune only this checkout's worktree databases. A database without a marker is never dropped, except a `_wip` with this worktree's exact name during its own setup (a crash came between create and comment).

## Template

- **Inputs**: the files in `WT_TEMPLATE_INPUTS` (migrations, seed scripts) plus the server's major version, hashed together (path and content, order-free) into 16 hex.
- **Build**, under the lock: drop a leftover `<tpl>_wip`, create it with the work-in-progress marker, run `WT_MIGRATE` then `WT_SEED` with `DATABASE_URL` pointing at it, write the template marker, rename to `<tpl>`, set `IS_TEMPLATE true ALLOW_CONNECTIONS false`. A crash leaves either a marked `_wip` (with either template marker, so `template` and `setup` both drop it) or a template not yet flagged, which setup drops and rebuilds. Nobody can connect to a finished template, so an open session never blocks a clone (Postgres refuses `CREATE DATABASE ... TEMPLATE` while any session is connected to the template).
- **Clone**, under the lock: `CREATE DATABASE <name>_wip TEMPLATE <tpl>`, write the marker, rename to `<name>`. A crash leaves at most a marked `_wip`.
- **Stale**: when the worktree database exists and its recorded `WT_TEMPLATE` differs from the current one (or is missing, or comes from a state env copied from another worktree, whose `WT_ID` differs from the folder's id), setup runs `WT_MIGRATE` on it and says so. It never rebuilds a template on its own when the seed is expensive: `template --rebuild` is explicit.
- **Lock**: `pg_advisory_lock(hashtext('worktree-ready:<prefix>'))` on the maintenance database `postgres`, taken by every verb that writes. Advisory locks are per database, so every caller must use the same one.
- Keep the default `WAL_LOG` clone strategy; `FILE_COPY` costs two checkpoints per clone.

## Ports and hosts

- **Slot**: start at `int(sha256(id)[0:8], 16) % WT_PORT_SLOTS`, skip slots other worktrees recorded and slots with any busy port, wrap around. A recorded slot is kept while its `WT_ID` matches; a slot recorded in a state env copied from another worktree (its `WT_ID` differs from its folder's id) is not counted as taken. A hash alone collides: about 35% for 30 worktrees in 1000 blocks.
- **Ports**: `WT_PORT_BASE + slot * WT_PORT_BLOCK + i`, one per name in `WT_PORT_NAMES`, all below 32768 (the Linux ephemeral range starts there).
- **Host**: the app is opened at `http://<host>.localhost:<port>`. Browsers resolve `*.localhost` to loopback, and a cookie without `Domain` stays on its host, so sessions stay apart. Ports alone do not separate cookies (RFC 6265, section 8.5). Any `COOKIE_DOMAIN`-style setting is removed in the worktree env.
- **Router**: when a local router places an app (see [routers.json](routers.json)), that app gets no port name in `WT_PORT_NAMES`; `WT_ROUTER_LABEL_ENV` (portless: `PORTLESS_PREFIX`) is written to the state env with the worktree host, instead of editing the team's router config. Apps with fixed ports behind the router still get slot ports.
- `CONDUCTOR_PORT`, when set, is the block of 10 Conductor already reserved: a project that uses Conductor takes it as its ports instead of a slot (not in the Node template yet).

## Env

- The **env hook** (`env.mjs` in the Node template) is the team's: it receives the main checkout, the worktree, the host, the ports, the database URL and the state, writes the worktree's env files, and exports `writtenFiles` for teardown.
- Default: copy the main checkout's env files (secrets included; secret managers and DB proxies are handled here, per project) and rewrite only the isolated keys. Where the framework has a local override file with higher priority (Vite's `.env.development.local`), write there.
- **State** recorded in `WT_STATE_ENV`: `WT_ID`, `WT_SLOT`, `WT_TEMPLATE`.
- A task runner that filters env (turbo strict mode) must pass the `WT_*` keys and any new key through.

## Other stateful resources

- **Test databases** with fixed names get the worktree id as a suffix, read from `WT_ID`: `<name>__<id>`, checked against 63 bytes. Frameworks that add `_N` per test worker keep the id in the base name, before their suffix. Teardown drops them. Testcontainers-based suites are already isolated: leave them.
- **Schema per worktree** (no `CREATE DATABASE` permission and an ORM that takes the schema from env): schema `wt_<id>`; no clone exists, so setup runs migrations and seed each time (slower setup, lighter at runtime); extensions stay per database.
- **Container per worktree** (per-server needs, or an engine without a cheap clone such as MySQL or MongoDB): `COMPOSE_PROJECT_NAME=<prefix>_wt_<id>`, no `container_name`, published port from the slot, volumes named per project, removed by teardown.
- **Redis**: DB index from the slot (`1 + slot % 15`, index 0 stays with the main checkout); managed or cluster Redis has no `SELECT`, so fall back to a key prefix. Streams and pub/sub channels need the prefix too.

## Config keys (`scripts/worktree/config.env`)

| Key | Meaning |
| --- | --- |
| `WT_PREFIX` | Prefix of every resource |
| `WT_FOLDER_PREFIX` | Part of the folder name left out of the id |
| `WT_DB_ADMIN_ENV` | Main checkout env files, in order, with the shared server's `DATABASE_URL` |
| `WT_DB_START` | Starts the shared server, run from the main checkout |
| `WT_TEMPLATE_INPUTS` | Files and folders hashed into the template name |
| `WT_MIGRATE`, `WT_SEED` | Run against `$DATABASE_URL`; empty seed means none |
| `WT_PORT_BASE`, `WT_PORT_SLOTS`, `WT_PORT_BLOCK`, `WT_PORT_NAMES` | Port layout |
| `WT_INSTALL`, `WT_BUILD` | Make a fresh worktree runnable (dependencies, packages the apps import built) |
| `WT_STATE_ENV` | Worktree env file holding the state |
| `WT_NODE_DEPS_DIR` | Node only: folder whose `node_modules` has the driver |
| `WT_REMOTE` | Remote `check` compares against (default `origin`) |
| `WT_ROUTER_LABEL_ENV` | Env key a local router reads as the worktree label; empty without a router |

Every value the scripts need lives here; the scripts hold none of them. `python3 scripts/plan.py --config <file>` checks the keys and the port range.

Known limits of this draft: the main checkout is found as the parent of git's common dir, so bare repos and separate git dirs are out; `setup` runs only in linked worktrees, so a fresh clone still onboards with the project's own steps; the test database suffix and Redis are applied per project, not in the Node template.
