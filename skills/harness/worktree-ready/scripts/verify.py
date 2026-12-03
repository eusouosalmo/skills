#!/usr/bin/env python3
"""Proves a project's worktree contract: two worktrees side by side, then nothing left behind.

Usage:
  python3 verify.py --project <checkout> --setup "<cmd>" --teardown "<cmd>" [--ref HEAD]

Run it after the contract is committed on the branch: it makes two throwaway worktrees of
--ref next to the main checkout, runs setup in both at once, checks they got different ids,
databases and ports, tears both down and checks no database, _wip or env file is left. The
teardown command must skip the safety check (e.g. "pnpm wt:teardown --force"): the throwaway
worktrees have no branch. Needs psql on PATH for the database checks. Prints a JSON report;
exit code 1 on a failure.
"""

import argparse
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import unquote, urlparse

ENV_LINE = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$")


def run(cmd, cwd, check=True):
    result = subprocess.run(cmd, cwd=cwd, shell=True, capture_output=True, text=True)
    if check and result.returncode != 0:
        raise RuntimeError(f"{cmd} failed in {cwd}:\n{result.stdout[-2000:]}\n{result.stderr[-2000:]}")
    return result


def parse_env_text(text):
    """Same reading as the contract's parseEnv: quotes dropped, trailing comments dropped."""
    values = {}
    for line in text.splitlines():
        m = ENV_LINE.match(line)
        if not m:
            continue
        value = m.group(2)
        if re.match(r"^(['\"]).*\1$", value):
            value = value[1:-1]
        else:
            value = re.sub(r"\s+#.*$", "", value)
        values[m.group(1)] = value
    return values


def parse_env(path):
    return parse_env_text(path.read_text()) if path.exists() else {}


def admin_url(main_root, config):
    for rel in config.get("WT_DB_ADMIN_ENV", "").split():
        url = parse_env(main_root / rel).get("DATABASE_URL")
        if url:
            return url
    raise RuntimeError("no DATABASE_URL in WT_DB_ADMIN_ENV of the main checkout")


def databases(url):
    """{name: comment} of every database, or None without psql. The password goes by env, not argv."""
    if not shutil.which("psql"):
        return None
    u = urlparse(url)
    env = {
        **os.environ,
        "PGHOST": u.hostname or "localhost",
        "PGPORT": str(u.port or 5432),
        "PGUSER": unquote(u.username or ""),
        "PGPASSWORD": unquote(u.password or ""),
        "PGDATABASE": "postgres",
    }
    result = subprocess.run(
        ["psql", "-Atc", "SELECT datname || '|' || coalesce(shobj_description(oid,'pg_database'),'') FROM pg_database"],
        capture_output=True, text=True, env=env,
    )
    if result.returncode != 0:
        raise RuntimeError(f"psql failed: {result.stderr.strip()}")
    return dict(line.split("|", 1) for line in result.stdout.splitlines() if "|" in line)


def leftover_env_files(tree):
    """Untracked env files still in the worktree (the env hook's output) after teardown."""
    out = run("git ls-files --others --ignored --exclude-standard", tree, check=False).stdout.split()
    return [f for f in out if re.search(r"(^|/)\.env", f) and "node_modules/" not in f]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    ap.add_argument("--setup", required=True)
    ap.add_argument("--teardown", required=True)
    ap.add_argument("--ref", default="HEAD")
    args = ap.parse_args()

    project = Path(args.project).resolve()
    checks = []

    def record(name, ok, detail=""):
        checks.append({"check": name, "passed": bool(ok), "detail": detail})

    trees = []
    try:
        common = run("git rev-parse --path-format=absolute --git-common-dir", project).stdout.strip()
        main_root = Path(common).resolve().parent
        # The contract under test is the one committed at --ref.
        shown = run(f"git show {shlex.quote(args.ref)}:scripts/worktree/config.env", project, check=False)
        if shown.returncode != 0:
            raise RuntimeError(f"no scripts/worktree/config.env at {args.ref}")
        config = parse_env_text(shown.stdout)
        prefix = config["WT_PREFIX"]
        state_env = config.get("WT_STATE_ENV", ".env")
        folder_prefix = config.get("WT_FOLDER_PREFIX", "")
        checkout = hashlib.sha256(str(main_root.resolve()).encode()).hexdigest()[:8]
        url = admin_url(main_root, config)

        trees = [main_root.parent / f"{folder_prefix}verify-a", main_root.parent / f"{folder_prefix}verify-b"]
        for tree in trees:
            if tree.exists():
                trees = []
                raise RuntimeError(f"{tree} already exists; remove it first")
        for tree in trees:
            run(f"git worktree add --detach {shlex.quote(str(tree))} {shlex.quote(args.ref)}", project)

        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(lambda tree: run(args.setup, tree, check=False), trees))
        for tree, result in zip(trees, results):
            record(f"setup in {tree.name}", result.returncode == 0, (result.stdout + result.stderr)[-600:])

        states = [parse_env(tree / state_env) for tree in trees]
        ids = [state.get("WT_ID") for state in states]
        record("each worktree recorded its id", all(ids), str(ids))
        record("ids differ", len(set(ids)) == 2, str(ids))
        db_urls = [re.sub(r"://[^@]*@", "://***@", state.get("DATABASE_URL", "")) for state in states]
        record("database URLs differ", len(set(db_urls)) == 2, str(db_urls))
        ports = [sorted(v for k, v in state.items() if k == "PORT" or k.endswith("_PORT")) for state in states]
        slots = [state.get("WT_SLOT") for state in states]
        record("port slots differ", None not in slots and len(set(slots)) == 2, str(slots))
        shared_ports = set(ports[0]) & set(ports[1])
        record("ports in the state env differ", not shared_ports, f"{ports}; shared: {sorted(shared_ports)}")

        markers = {i: f"worktree-ready:{prefix}:{checkout}:{i}" for i in ids if i}
        dbs = databases(url)
        if dbs is None:
            record("databases listed", False, "psql not on PATH: database checks skipped")
        else:
            for i, marker in markers.items():
                owned = [name for name, comment in dbs.items() if comment == marker]
                record(f"one database for {i} with its marker", len(owned) == 1, str(owned))
            record("no _wip left after setup", not [n for n in dbs if n.endswith("_wip")], "")

        for tree in trees:
            result = run(args.teardown, tree, check=False)
            record(f"teardown in {tree.name}", result.returncode == 0, (result.stdout + result.stderr)[-400:])
            left = leftover_env_files(tree)
            record(f"env files removed in {tree.name}", not left, str(left))

        dbs = databases(url)
        if dbs is not None:
            left = [name for name, comment in dbs.items() if comment in markers.values()]
            record("no database left for the throwaway worktrees", not left, str(left))
            record("no _wip left after teardown", not [n for n in dbs if n.endswith("_wip")], "")
    except Exception as error:  # report what broke instead of a traceback
        record("verify ran to the end", False, str(error))
    finally:
        for tree in trees:
            if tree.exists():
                run(f"git worktree remove --force {shlex.quote(str(tree))}", project, check=False)

    ok = all(c["passed"] for c in checks)
    json.dump({"passed": ok, "checks": checks}, sys.stdout, indent=2)
    print()
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
