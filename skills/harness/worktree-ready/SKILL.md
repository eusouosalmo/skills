---
name: worktree-ready
description: Isolates a project's git worktrees so each runs with its own database, ports and browser session and is cleaned up after, by installing setup, check and teardown scripts in the repo. Use when worktrees or parallel agents share one database, port or login, when getting a repo ready for parallel agents, before writing per-worktree setup by hand, or when changing a project's worktree scripts (isolar worktrees, banco e porta por worktree).
metadata:
  status: draft
  internal: true
---

# Worktree-ready

Git gives each worktree its own code and nothing else: the database, the ports, the cookies and the env stay shared. This skill reads a project end to end, agrees a plan with the developer, and installs a **contract** in the project: `setup`, `check` and `teardown` scripts the team owns, tied to no worktree tool, language or database. The rules are the same everywhere and live in [references/contract.md](references/contract.md); each engine's way of applying them is in [references/databases/postgres.md](references/databases/postgres.md) (in use) and [references/databases/other-engines.md](references/databases/other-engines.md); runtime templates in [assets/](assets/README.md) are shortcuts. Read the contract before phase 3.

What is mechanical is a script; you do the judgement. The scripts' output is the evidence: report it, never your impression of it.

Write docs and the PR in the project's documentation language.

## 1. Find the contract

Look for `scripts/worktree/config.env`. When it exists, this run **updates**: read it and the scripts, and every later phase changes what is there instead of recreating it.

Done when you know whether the project has the contract, and its config if it does.

## 2. Analyse

1. Run `python3 scripts/detect.py <project root>` from this skill's folder. It prints JSON and never secret values.
2. Read [references/analysis.md](references/analysis.md) and take every layer of its checklist to an outcome: isolate, already isolated, shared on purpose, limitation, or unknown.
3. Show the developer the **today** diagram from that reference.

Done when every layer has an outcome backed by a file or a `detect` field, and the developer has seen today's diagram.

## 3. Propose and decide

1. Put the open decisions to the developer, each with your recommendation:
   - database strategy, from the engine's adapter page ([postgres.md](references/databases/postgres.md) or [other-engines.md](references/databases/other-engines.md); Postgres: database per worktree from a template, or the schema or container fallback), and why;
   - the scripts' runtime: the project's own (its language and its database driver), starting from a template in [assets/](assets/README.md) only when one matches both;
   - port layout (`WT_PORT_BASE`, block, the names) and where each app reads its port;
   - env source: what the env hook copies, rewrites and drops; secret managers or DB proxies when the project uses them;
   - the router, when there is one, and how its worktree label is aligned;
   - the folder convention: keep the team's; suggest `../<repo>-wt/<name>` only when there is none;
   - adapters for worktree tools (Orca, Claude Code, Conductor): off unless the team asks.
2. Show the **proposed** lifecycle diagram, then write the decisions JSON and show `python3 scripts/plan.py <decisions.json>`: the before -> after table, the limitations and the file list, with a short diff for each changed file.
3. Show the seed matrix as a suggestion.
4. Wait for approval. Write nothing in the project before it.

Done when the developer approved the table and the file list.

## 4. Implement

1. Write the contract in `scripts/worktree/`, in the project's runtime and with its database driver. When a template in [assets/](assets/README.md) matches both, copy it and rewrite its `env` hook for the project's env files; otherwise write `wt`, `lib`, `db` and `env` from [references/contract.md](references/contract.md) and the engine's adapter page ([postgres.md](references/databases/postgres.md), [other-engines.md](references/databases/other-engines.md)). Fill `config.env` with the approved values; `python3 scripts/plan.py --config <project>/scripts/worktree/config.env` must print `config ok`.
2. Expose the verbs through the task runner: `wt:setup`, `wt:check`, `wt:teardown`, `wt:prune`, `wt:template`, and `wt:test` for the rules' tests: every case of [references/test-vectors.json](references/test-vectors.json), in the project's test runner (the templates' `lib.test` files already hold them). `wt:test` runs inside the unit tests and CI, and changes under `scripts/worktree/` trigger CI.
3. Make each app read its port and URLs from the worktree env (framework config, only when the variable is set, so the main checkout runs as before). Which URL uses the worktree host and which uses `localhost`: [references/contract.md](references/contract.md), "Ports and hosts".
4. Apply the other isolations the plan approved: test database suffix (the tests read `WT_ID`), hooks loading the worktree env, the task runner's env filter, cookie domain, the router label (`WT_ROUTER_LABEL_ENV`).
5. Docs: `docs/worktrees.md` (commands, how it works, limitations; text only), a short section in `AGENTS.md` or `CLAUDE.md` telling agents to run `wt:setup` in a new worktree and `wt:teardown` before removing it, and a pointer in the README.

Done when every row of the approved table and every file of the approved list exists, and the rules' tests pass.

## 5. Verify

1. Commit the contract on the branch.
2. Run `python3 scripts/verify.py --project <checkout> --ref <branch> --setup "<wt:setup>" --teardown "<wt:teardown --force>"`. It makes two throwaway worktrees, runs setup in both at once, checks they got different ids, databases and ports, tears both down and checks nothing is left.
3. Start the apps from two worktrees at the same time and request each one's URLs (health endpoint, the web app's page). A failure that also happens on the main checkout before the change is pre-existing: report it to the developer, apart from the contract.

Done when `verify.py` prints `"passed": true` and both worktrees answered on their own URLs, or each failure is reported with its output.

## 6. Deliver

Open a PR in the project. Use a PR-writing skill when one is installed; otherwise the body has the proposed diagram and the before -> after table (the smallest view that makes the point), the `verify.py` checks and the app requests as evidence, and the merge danger: whether it is easy to undo and what it can break. The diagram lives in the PR body only.

Done when the PR is open and its link is with the developer.
