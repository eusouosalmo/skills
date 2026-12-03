#!/usr/bin/env python3
"""Renders the proposal's before -> after table and file list, and validates the contract config.

Usage:
  python3 plan.py decisions.json            # the proposal, in Markdown
  python3 plan.py --config config.env       # validates a scripts/worktree/config.env

decisions.json:
{
  "sample_worktree": "wt-f5-filtro",
  "resources": [
    {"name": "database", "main": "localhost:5432/shop_dev", "worktree": "localhost:5432/shop_wt_f5_filtro"},
    {"name": "gotenberg", "main": ":3100", "worktree": "= shared (stateless)"}
  ],
  "limitations": ["OAuth callback URLs are fixed at the provider"],
  "files": [
    {"path": "scripts/worktree/wt.mjs", "change": "+", "summary": "the contract's verbs"},
    {"path": "frontend/vite.config.ts", "change": "~", "summary": "port from env",
     "diff": ["+ server: worktreePort ? { port: worktreePort, strictPort: true } : undefined,"]}
  ]
}

The diagrams of today and of the lifecycle are drawn by the agent next to this output.
"""

import json
import re
import sys

REQUIRED = {
    "WT_PREFIX", "WT_DB_ADMIN_ENV", "WT_DB_START", "WT_TEMPLATE_INPUTS", "WT_MIGRATE",
    "WT_PORT_BASE", "WT_PORT_SLOTS", "WT_PORT_BLOCK", "WT_PORT_NAMES", "WT_STATE_ENV",
}
OPTIONAL = {
    "WT_FOLDER_PREFIX", "WT_SEED", "WT_INSTALL", "WT_BUILD", "WT_NODE_DEPS_DIR", "WT_REMOTE",
    "WT_ROUTER_LABEL_ENV",
}


def cell(text):
    return str(text).replace("|", "\\|")


def validate_config(path):
    values = {}
    for line in open(path, encoding="utf-8"):
        m = re.match(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$", line)
        if m:
            values[m.group(1)] = m.group(2).strip("'\"")
    problems = [f"missing {k}" for k in sorted(REQUIRED - values.keys())]
    problems += [f"unknown key {k}" for k in sorted(values.keys() - REQUIRED - OPTIONAL)]
    if values.get("WT_PREFIX") and not re.fullmatch(r"[a-z][a-z0-9_]*", values["WT_PREFIX"]):
        problems.append("WT_PREFIX must be lowercase a-z, 0-9 and _, starting with a letter")
    numbers = {k: values.get(k, "") for k in ("WT_PORT_BASE", "WT_PORT_SLOTS", "WT_PORT_BLOCK")}
    if all(v.isdigit() for v in numbers.values()):
        base, slots, block = (int(numbers[k]) for k in ("WT_PORT_BASE", "WT_PORT_SLOTS", "WT_PORT_BLOCK"))
        names = values.get("WT_PORT_NAMES", "").split()
        if len(names) > block:
            problems.append(f"{len(names)} port names do not fit a block of {block}")
        if base + (slots - 1) * block + block > 32768:
            problems.append("the port range enters the ephemeral range (32768 and up)")
        if base < 1024:
            problems.append("WT_PORT_BASE is a privileged port")
    else:
        problems += [f"{k} is not a number" for k, v in numbers.items() if v and not v.isdigit()]
    return problems


def render(decisions):
    sample = decisions.get("sample_worktree", "worktree")
    out = [f"| resource | main checkout (today) | worktree `{cell(sample)}` (proposed) |", "| --- | --- | --- |"]
    for resource in decisions["resources"]:
        out.append(f"| {cell(resource['name'])} | {cell(resource['main'])} | {cell(resource['worktree'])} |")
    if decisions.get("limitations"):
        out += ["", "Limitations, shown and not fixed:"]
        out += [f"- {cell(x)}" for x in decisions["limitations"]]
    files = decisions.get("files") or []
    if files:
        width = max(len(f["path"]) for f in files)
        out += ["", "```text"]
        for f in files:
            out.append(f"{f['change']} {f['path'].ljust(width)}  {f.get('summary', '')}".rstrip())
            out += [f"    {line}" for line in f.get("diff", [])]
        out.append("```")
    return "\n".join(out)


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--config":
        problems = validate_config(sys.argv[2])
        print("\n".join(problems) if problems else "config ok")
        sys.exit(1 if problems else 0)
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    with open(sys.argv[1], encoding="utf-8") as f:
        print(render(json.load(f)))


if __name__ == "__main__":
    main()
