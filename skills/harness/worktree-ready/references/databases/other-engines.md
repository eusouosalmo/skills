# Other engines

The same rules ([../contract.md](../contract.md)) on engines with no cheap clone or no database comment. No runtime template implements these yet: write them in the project's runtime, keep every rule, and log the run in this skill's `evals/corrections.md` so a tested adapter can follow.

| Engine | Resource | Clone | Marker |
| --- | --- | --- | --- |
| MySQL, MariaDB | A database per worktree on the shared server | No template clone: build the template once, then `mysqldump` it and load the dump into `<name>_wip`; or run migrations and seed per worktree when they are fast | A one-row metadata table inside the database (`worktree_ready_marker`) |
| SQLite | A file per worktree, inside the worktree or a git-ignored folder | Copy the template file (`<prefix>_tpl_<hash>.sqlite`) to `<name>_wip.sqlite`, then rename | A sidecar file next to it, or a metadata table |
| MongoDB | A database per worktree | `mongodump` the template database and `mongorestore` it under the new name (`--nsFrom`, `--nsTo`); there is no server-side copy | A metadata collection |
| Redis, Valkey | A DB index per worktree: `1 + slot % 15` (index 0 stays with the main checkout) | Nothing to clone: starts empty | The index comes from the slot, so no marker is needed; Redis in cluster mode has no `SELECT` (and some managed plans turn it off), so use a key prefix `<prefix>:wt:<id>:`, which streams and pub/sub channels need too |
| Any engine, as the last resort | A container per worktree: `COMPOSE_PROJECT_NAME=<prefix>_wt_<id>`, no `container_name`, published port from the slot, named volumes per project | Start from a template volume or run migrations and seed | A compose label on the container (`worktree-ready.marker=<marker>`) |

Locks: a server-wide lock where the engine has one (`GET_LOCK` in MySQL); otherwise a lock file in git's common dir (`$(git rev-parse --git-common-dir)/worktree-ready.lock`), which every worktree of the checkout shares.
