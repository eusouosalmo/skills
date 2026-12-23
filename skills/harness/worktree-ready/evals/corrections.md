# Corrections

Real uses of the skill, newest last (format: skill-builder's `references/evals-format.md`).

## 2026-12-03: seed case, a pnpm monorepo with Postgres, done by hand without the skill

- Prompt: "parallel agents run in worktrees of this repo, but every worktree shares one database and the same ports; make each worktree come up with its own and go away clean, without tying the project to a worktree tool" (a pnpm monorepo: Hono API, Vite app, Drizzle migrations, Postgres in compose, Testcontainers for integration tests, no seed).
- What happened: the analysis and the contract were done by hand, agreed in a grilling session, and shipped as a PR in the project. Running it and a two-axis code review found these gaps in the first version:
  1. A fresh worktree could not start: a workspace package the apps import had to be built after install.
  2. `check` read the git upstream; a branch made from `origin/main` tracks `origin/main`, so an unpushed branch looked pushed.
  3. `check` said "branch HEAD" on a detached worktree.
  4. `prune` judged liveness from this clone's `git worktree list` only, and skipped worktrees whose folder was missing: a second clone on the same server, or a moved worktree, would lose its database.
  5. A folder named `wt-template` produced the same comment as the template, and `prune` dropped its database.
  6. `CREATE DATABASE` and `COMMENT` are separate statements: a crash between them left a database no verb could drop or reuse.
  7. `_wip` databases were dropped by name, without a marker.
  8. The template hash covered the whole compose file, so unrelated compose edits rebuilt it.
  9. The rules' tests used a runner the project does not use and ran outside its CI.
  10. The backend dev script crashed under `node --watch`: pre-existing, unrelated to the contract; it was reported apart.
- What should have happened: the contract as it is in `references/contract.md` and `assets/node/`: install and build steps, `check` against `<remote>/<branch>`, markers that carry the checkout, a database cloned under `_wip` and renamed once marked, the hash over migrations plus the server major version, the rules' tests in the project's runner and CI, pre-existing failures told apart.
- Lesson (confirmed by the user): the developer approves the plan before anything is written; cleanup only ever touches what this checkout marked; a fresh worktree must reach a running app, not only a database; the scripts' output is the evidence.
- Scenario: none yet; the smoke run uses this case.

## 2026-12-03: trigger run, open

- Prompt: the six queries of `evals/trigger-queries.json`, 3 runs each, from a real project with worktrees.
- What happened: the three near-misses never loaded the skill (pass), but the three should-trigger queries loaded it in 0 to 33% of runs, across three description variants. The agent starts the task itself instead of reaching for a skill.
- What should have happened: the three should-trigger queries load the skill in most runs.
- Lesson: pending; the description optimizer of skill-creator is the next step, with a bigger query set.

## 2026-12-03: code review of the draft, before the first commit

- Prompt: "lança code review, corrige" (two-axis review: the repo's standards, and the issue's decisions).
- What happened: `detect.py` printed http URL paths (a webhook token) and raw grep lines (a password in a URL); it crashed on a commented `turbo.json`, a malformed `package.json` and a broken symlink; it read only 2-space compose files and resolved the main checkout wrong from a subfolder. `verify.py` broke on paths with spaces, kept quotes in config values, put the database password in argv, and did not check leftover env files or `_wip`. The Node template had a syntax error in `db.mjs` from generalising it, a crash window between renaming a template and marking it, and no router label. `plan.py` did not validate the config.
- What should have happened: scripts that print no secret, survive odd projects, and are run end to end before they ship.
- Lesson (confirmed by the user): every script and the template run end to end on a real project before a commit (`verify.py` on a branch with the template installed); reading is not enough.
- Scenario: none yet; the fixes were checked on a fixture repo and on the seed project.

## 2026-12-03: description optimizer, no better description

- Prompt: "roda o otimizador de descrição da skill" (skill-creator `run_loop`, 20 queries, 60/40 train and held-out split, 3 runs each, 5 iterations, from a real project with worktrees).
- What happened: every iteration scored the same, 6/12 on train and 4/8 held out: only the near-misses passed, with 100% precision and about 17% recall counted per run. The best description is the current one. A longer description listing complaints and tools changed nothing. `run_eval` counts a trigger only when the agent's first tool call loads the skill (a `Skill` call or a `Read` of it); on these tasks the agent explores the repo first (git, ls, reading package.json).
- What should have happened: most should-trigger queries load the skill; since the agent explores before loading anything, the description is not the lever.
- Lesson (pending the user's confirmation): reach the skill through pointers where the work starts (the project's AGENTS.md and a setup skill that names it), not through a longer description.
- Scenario: the 20 queries now live in `evals/trigger-queries.json`. After the run, review swapped one near-miss that shared nothing with the skill (a database migration) for one about worktrees against separate clones.

## 2026-12-03: post-merge review of the seed project's update, two template bugs

- Prompt: "roda code review ... e já aplica as correções" on the seed project's PR that copied this template.
- What happened: a crash between writing the template marker and the rename left `<tpl>_wip` with the template marker, which `template` refused to drop (and `--rebuild` had already dropped the real template); a state env copied from worktree A into B made B's slot count as taken, so A lost its own slot on the next setup.
- What should have happened: a leftover `_wip` with either template marker is ours; only slots a worktree recorded for itself are taken.
- Lesson: every crash point of the build sequence gets traced, not only the one the change targets; slot ownership follows the same id rule as everything else.
- Scenario: none; `takenSlots` has a unit test and a test vector, and the crash path was reproduced against a real server.

## 2026-12-04: second pilot, a Bun monorepo (Astro on Cloudflare Workers, Elysia API, Postgres in compose)

- Prompt: "pode começar no eusouosalmo-web" (the skill run end to end on a second project, approved plan, then implemented, verified and reviewed).
- What happened:
  1. The Node template could not be used: it loads the `pg` driver, and the project uses `Bun.SQL`. The contract had to be ported to TypeScript on Bun by hand (reserved connection for the advisory lock, `unsafe` for DDL).
  2. `detect.py` missed the migrations (deeper than its depth limit) and the site's env file (`.dev.vars`, wrangler's, not `.env*`).
  3. The project's own env parser refused the example env (an OAuth client id must be non-empty): the template build and the worktree's API needed a placeholder.
  4. workerd (the Workers runtime) does not resolve `*.localhost`, so a server-to-server URL with the worktree host returned 503; only the URLs the browser opens can use `<id>.localhost`.
  5. `astro dev` goes to the background when it detects an agent and gives up after 30 s on a cold start; the same happens on the main checkout (pre-existing, reported, not the contract).
  6. Astro's `server` config has no `strictPort`, and Bun does not hand `.env.local` to a Node CLI it runs: the config reads the port file itself.
  7. The test suite already isolated its databases per run (its own template by migrations hash): the checklist outcome "already isolated" held.
- What should have happened: the skill gives the rules and a database adapter apart from any runtime, so a Bun, Python or Go project ports the rules with the test vectors instead of rewriting a Node template; detect walks deep (25 levels, never through a symlinked folder) and reads every env file kind; the analysis says which runtime resolves each URL (done with the split into layers).
- Lesson (confirmed by the user, 2026-12-04): the skill is agnostic of language and database; the fundamentals (id, markers, template by hash, _wip then rename, slots, env hook, check, prune) are the same everywhere, and runtime templates are shortcuts, never the method.
- Scenario: none yet; the next change splits rules, database adapter and runtime templates.

## 2026-12-04: code review of the second pilot, before its PR

- Prompt: the pilot's branch closed by a two-axis code review, as that repo asks.
- What happened: prune matched a worktree's `_wip` leftover by the name's suffix, so a live worktree whose folder ends in `-wip` lost its database on every other worktree's setup; prune also counted an id recorded in a state env copied from another worktree as live, which kept dead databases; setup trusted a copied `WT_TEMPLATE`. The review of this skill's fix then found that building the exact `_wip` name could throw for an id near the 63-byte limit, and that `detect.py` followed symlinked folders into loops.
- What should have happened: a leftover is the exact `_wip` name of the id in its marker, built without the length check; live ids come only from the folders git lists; only this worktree's own state counts; detect never follows a symlinked folder.
- Lesson: every rule that reads a recorded value asks whose value it is (this worktree's own, or a copy).
- Scenario: none; `prunable` has 9 fixed cases in the test vectors.

## 2026-12-04: two projects on one machine wanted the same database port

- Prompt: "registra e muda o bananafi pra 5435" (after another project's compose took host port 5432 and the first pilot's database container was stopped to free it).
- What happened: the first pilot's shared server published the engine's default port (5432). Another project on the same machine started its own database on 5432; the first one had to stop, and its `wt:setup` would have reached the other project's server with the wrong credentials. The second pilot had already moved to 5433 for this reason.
- What should have happened: the analysis flags a stateful service on the engine's default host port, or on a port another compose project publishes, and the plan moves the shared server to a port only this project uses.
- Lesson (confirmed by the user): the shared database server gets a host port unique to the project, never the engine's default.
- Scenario: none; `detect.py` reports `host_port_clashes`.

## 2026-12-04: third pilot, a pnpm monorepo with two databases and a local HTTPS router

- Prompt: "use a skill worktree-ready ... os testes do pre-commit usam banco (test_<pkg>) e precisam de sufixo por worktree; o projeto já usa portless" (a pnpm and Turborepo monorepo: Next.js frontends and Hono backends, a product database and a second database with its own migrations on one Postgres, Caddy in compose as the API load balancer, portless for HTTPS hostnames; the full dev stack was approved, not only the databases).
- What happened:
  1. The project has two databases per checkout on the same server, each with its own migrations. The contract, the Node template and `plan.py --config` assume one `DATABASE_URL`: the template was extended with a list of extra databases (`WT_EXTRA_DATABASES` plus per-prefix keys), which `plan.py` reports as unknown keys.
  2. `detect.py` classified no stateful service: the Postgres service is built from a Dockerfile (`build:` with the image tag in `args`), and `classify` reads `image` only. So `host_port_clashes` stayed empty, while another project's container held 5432 and the shared server could not start. The plan then kept the default port, against the confirmed lesson of the entry above.
  3. `detect.py` said the pre-commit hook does not run tests; it runs the task runner's staged check, which runs the suites against the test databases.
  4. portless 0.15 has no `PORTLESS_PREFIX`: it labels a linked worktree's apps with the last segment of the branch (none on main, master or a detached HEAD) and no setting changes it. `routers.json` names a label env that does not exist.
  5. Ports pinned in the router's per-package config (`appPort`) win over any env: the router injects `PORT` with the fixed value, so each backend had to read a worktree port variable before `PORT`.
  6. One env file feeds every app, so per-app values (each backend's port, each frontend's auth URL default) cannot share one key: per-app `WT_PORT_<NAME>` keys, and the label put in front of the development defaults in code.
  7. A shared parent cookie domain (frontend and API on sibling hosts) is the same for every worktree, so the session cookie name needed the worktree id.
  8. The test suites create their databases themselves, without a marker: teardown drops them by the `__<id>` suffix rule, but prune cannot, so a worktree deleted without teardown leaves them.
  9. The template seed copied rows from the main checkout's database. It must copy only the columns both sides have (the main checkout can be at another migration), as text cast to the target's type (arrays and json survive), and it must be one of the template inputs. Advancing sequences with one statement per column failed on a text column (`COALESCE(MAX(text), 0)`); asking `pg_get_serial_sequence` first fixed it.
  10. `verify.py` makes `--detach` worktrees, which a branch-labelled router refuses (no label); the run needed a setup command that creates a throwaway branch first. Its port check reads any `*_PORT` key: `SMTP_PORT`, copied from the main env, failed it as shared, while the real `WT_PORT_*` keys were never compared.
  11. The first browser login on a worktree failed: the frontends' dev-origin allowlist (Next's `allowedDevOrigins`) held `*.<domain>`, which matches one label only. The main checkout's host (`app.<domain>`) matched; a worktree's (`<label>.app.<domain>`) did not, so Next blocked its dev resources (HMR) and the page never hydrated. `**.<domain>` matches both. A unit test or a request with curl does not show it: only a page that hydrates in a browser does.
  12. Pre-existing, reported apart: the router's proxy had been down for weeks with root-owned state files (needs sudo in a real terminal), and the task runner's strict env mode drops the router's documented bypass variable (`PORTLESS=0`), so the bypass did not work on the main checkout either.
- What should have happened: the contract takes a list of databases per worktree; detect classifies built database services by their Dockerfile or build args and follows git hooks into the task runner; the router entry says when the tool fixes its own label, and the contract then reads that label (`portless get <name>`) instead of writing one; the plan reaches every per-app port and URL through per-app keys, and the analysis checks host allowlists (dev origins, CORS, CSP) against a host one label deeper; verify works with branch-labelled routers and compares only the contract's port keys.
- Lesson (pending the user's confirmation): when a tool already isolates a layer by its own rule (a router labelling worktrees by branch), the contract follows that rule and records it, rather than imposing its own id; and a confirmed lesson in this log is checked against the plan before it is shown, not only against detect's output.
- Scenario: none yet; the pilot's two-worktree run is the candidate: two backends on their slot ports, each worktree's proxy reaching only its own backend, and a browser login on each worktree with both sessions alive side by side.
