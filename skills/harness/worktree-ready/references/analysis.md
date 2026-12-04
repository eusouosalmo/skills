# Analysis and proposal

How phases 2 and 3 read a project and show it to the developer.

## Checklist

Go through every layer below, starting from `scripts/detect.py`'s JSON, then reading the files it points at. Each layer ends as one of: **isolate** (it becomes a row of the before -> after table), **already isolated** (say how), **shared on purpose** (stateless), or **limitation** (shown, not fixed).

| Layer | Where to look | Isolate how |
| --- | --- | --- |
| Databases | `stateful_services`, `connection_urls`, migrations | Database per worktree from a template; schema or container fallback ([contract.md](contract.md)) |
| Cache, queues, search, object storage | `stateful_services`, URLs with `redis://`, `amqp://` and the like | Redis index or key prefix; container per worktree for the rest |
| App ports | `ports`, `localhost_urls`, framework defaults (Vite 5173, Next 3000, Django 8000, Rails 3000) | Slot ports, written where the framework reads them |
| Cross-app URLs | `localhost_urls` (API URL in the frontend env, CORS origins, auth base URL) | Rewritten in the worktree env, by the host rule in [contract.md](contract.md) "Ports and hosts" |
| Runtime and driver | `runtimes`, `db_drivers` | The scripts' language and driver, a phase 3 decision |
| Browser session | `cookie_keys`, auth config (cookie domain, cookie prefix) | `<host>.localhost`; drop any cookie domain in the worktree env |
| Local router | `routers.known`, `routers.named_host_hints` | Let it place its apps; align its worktree label |
| Database port shared across projects | `host_port_clashes` | The shared server moves to a host port only this project uses (the engine's default, such as 5432, is taken by whichever project starts first); the env examples, docs and fallbacks follow |
| Fixed container names and ports | `fixed_names_and_ports` | Shared server stays fixed and owned by the main checkout; per-worktree containers lose `container_name` |
| Test databases | `tests` | Suffix per worktree, or already isolated by Testcontainers |
| Git hooks that hit a database | `git_hooks.runs_tests` plus what those tests connect to | Hook loads the worktree env |
| Task runner env filter | `env_filters` | Pass the `WT_*` and rewritten keys through |
| Singletons in the database | advisory locks, leader election, cron locks (grep) | Isolated once databases are |
| Env sources | `main_checkout_env_files` (untracked), secret managers, DB proxies | Env hook copies from the main checkout; the project-specific source goes in the hook |
| Fresh-worktree cost | install, codegen, packages built before the apps import them | `WT_INSTALL`, `WT_BUILD` |
| Seed and data states | `seed_files`, entities and enums of the schema | Matrix of states x seed coverage, as a suggestion |
| External callbacks | `external_callback_keys` (OAuth client, webhooks, bot tokens) | Limitation: fixed URLs at the provider |
| Existing worktree tooling | `worktree_adapters`, `git.worktree_parents` | Kept; offered adapters stay off by default |

Done when every layer has its outcome and every outcome names the file or the `detect` field it rests on. A layer `detect` did not recognise but the files show (a new router, a queue it does not know) is marked **unknown** and logged as a correction of this skill.

## Showing it

Pick the smallest view that makes the point clear, in the chat, never in a repo file. ASCII and box drawing, which every terminal renders.

**Today** (phase 2): who shares what.

```text
 main + 7 worktrees ---+--> Postgres :5432  shop_dev     (one database for all)
                       +--> API :3000                    (second `dev` fails: port in use)
                       +--> cookie on localhost          (ports do not separate cookies)
                       +--> gotenberg :3100              (stateless, fine to share)
 integration tests -------> Testcontainers per run       (already isolated)
```

**Proposed** (phase 3): the lifecycle with the project's own resources, then the before -> after table and the file list from `scripts/plan.py`.

```text
 wt:setup                                       wt:teardown
   prune -> shared Postgres :5432                 check (dirty? unpushed? no PR? -> refuse)
   shop_tpl_<hash> (built once, under lock)       drop shop_wt_<id> (marker must match)
   clone -> shop_wt_<id> + marker                 delete the env files setup wrote
   ports from slot, env with <id>.localhost
```

**Seed matrix** (suggestion only, never a gate): one row per state a screen can be in, with whether the seed covers it.

```text
 state                         seed covers
 user without workspace        no
 workspace with transactions   no
 recurring entry due today     no
```

When the seed comes from a remote source the team runs rarely, show the matrix and move on.
