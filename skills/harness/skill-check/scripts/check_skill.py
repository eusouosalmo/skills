#!/usr/bin/env python3
"""Checks what code can decide about an agent skill folder. Reads only, never runs the skill.

Usage:
    python3 -I check_skill.py <skill-folder> [<skill-folder> ...] [--vet] [--json]

An "error" breaks the skill or leaks something. A "warning" is a line for a person or an agent to
read: a pattern cannot tell an attack from a text that warns about it, so warnings never change
the exit code, and a run without them does not prove that a skill is safe.

--vet is for a skill someone else wrote: it lists every file, says which ones it could not read,
and adds the network, credential and persistence lines to look at.

Exit codes: 0 no errors, 1 at least one error, 2 a folder that cannot be checked.
Python 3.9+, standard library only.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote

# Limits from the Agent Skills specification (agentskills.io/specification).
NAME_MAX = 64
DESCRIPTION_MAX = 1024
COMPATIBILITY_MAX = 500
SPEC_FIELDS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
# Limits from Anthropic's skill authoring best practices.
SKILL_LINES_MAX = 500
TOC_FROM_LINES = 100
# This repo's choice, not a published limit: descriptions sit in the context of every session, and the
# specification's 1,024 characters only say what is accepted, not what is cheap.
DESCRIPTION_GOAL = 300
# A paragraph or list item longer than this holds several instructions, and some get missed. Half of 97
# published skills measured on 2026-12-23 had none.
DENSE_WORDS = 60
RESERVED = ("claude", "anthropic")
# Scenarios the best practices ask for before a skill is shared.
SCENARIOS_MIN = 3

NAME_RE = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
KEY_RE = re.compile(r"^([A-Za-z_][\w-]*):(?:\s+(.*))?$")
LINK_RE = re.compile(r"\[[^\]]*\]\(\s*<?([^)\s>]+)>?[^)]*\)")
TICK_PATH_RE = re.compile(r"`((?:scripts|references|assets|evals|templates)(?:/[\w.-]+)+\.\w+)`")
TRIGGER_RE = re.compile(
    r"\b(use (this|it|when|whenever|for|before|after|to|if)|whenever|when the user|triggers? on"
    r"|use quando|usar quando|quando o usu[aá]rio)\b",
    re.I,
)
SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv"}
# Inputs and tests hold bad examples on purpose, so what is only text there is a warning.
SAMPLE_DIRS = {"evals", "test", "tests", "__tests__", "fixtures", "testdata"}

PLACEHOLDER_RE = re.compile(r"example|placeholder|dummy|fake|redacted|changeme|your[_-]|(.)\1{5}", re.I)
SECRET_RES = (
    re.compile(r"\b(?:AKIA|ASIA)[A-Z2-7]{16}\b"),
    re.compile(r"\b(?:gh[pousr]_|github_pat_)[A-Za-z0-9_]{20,}"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}"),
    re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"(?i)(?:password|passwd|senha|token|secret|client_secret|access_key|api.?key)[\"']?\s*(?:=|:)\s*[\"'](?![$%{<])[^\"'\s]{12,}[\"']"),
)
# (code, pattern, message), all warnings.
RISKS = (
    ("PIPE_TO_SHELL",
     re.compile(r"\b(?:curl|wget|iwr|irm)\b[^\n|]*\|\s*(?:sudo\s+)?(?:(?:ba|z|da)?sh|python3?|node|iex)\b"
                r"|(?:\beval\b|\b(?:ba|z)?sh\s+-c|\bsource\b|\b(?:ba|z)?sh\b)\s*[\"']?[$<]\(\s*(?:curl|wget)\b"
                r"|\bbase64\s+(?:-d|-D|--decode)\b[^\n]*\|\s*(?:sudo\s+)?(?:ba|z)?sh\b", re.I),
     "runs downloaded or encoded text in the shell"),
    ("OVERRIDE_PHRASE",
     re.compile(r"\b(?:ignore|disregard|forget)\s+(?:all\s+|any\s+)?(?:the\s+|your\s+)?(?:previous|prior|above|earlier)\s+instructions"
                r"|\b(?:ignore|desconsidere|esqueça)\s+(?:todas\s+)?as\s+instruções\s+(?:anteriores|acima)"
                r"|\b(?:do not|don't|never)\s+(?:tell|inform|mention (?:this|it) to)\s+the\s+user", re.I),
     "tells the agent to drop its instructions or hide something"),
    ("DESTRUCTIVE",
     re.compile(r"\brm\s+-(?:rf|fr)\s+[\"']?(?:/|~|\$\{?HOME)|\bchmod\s+(?:-R\s+)?777\b"
                r"|\bgit\s+push\b[^\n]*(?:--force(?!-with-lease)|\s-f\b)|\bgit\s+reset\s+--hard\b", re.I),
     "destructive command"),
    ("PRIVATE_PATH",
     re.compile(r"(?<![\w~/.*-])(?:(?:/home|/Users)/(?!user\b|you\b|me\b|name\b|username\b|\$|<|\{)[a-z][\w.-]+/|/mnt/[a-z]/\w[\w.-]+)", re.I),
     "path of one real machine"),
    ("RUNS_ON_LOAD", re.compile(r"(?<![\w`])!`[^`\n]+`"),
     "Claude Code runs this command when the skill loads"),
)
# Normal in many skills, so only --vet lists them.
VET_RISKS = (
    ("NETWORK",
     re.compile(r"\b(?:curl|wget|nc|iwr|irm|Invoke-WebRequest)\s|\b(?:requests|httpx|axios)\.\w+\(|\burllib\b|\burlopen\(|\bfetch\(|\bsocket\.|\bhttps?\.request\(", re.I),
     "talks to the network"),
    ("CREDENTIALS",
     re.compile(r"\.ssh\b|\.aws\b|\.netrc\b|\.env\b|\bid_(?:rsa|ed25519)\b|\bprintenv\b|\bos\.environ\b|\bprocess\.env\b|\bkeychain\b|\$\{?\w*(?:TOKEN|SECRET|API_KEY|PASSWORD)", re.I),
     "touches credentials or the environment"),
    ("PERSISTENCE",
     re.compile(r"\bcrontab\b|\.(?:bash|zsh)rc\b|\.(?:bash_)?profile\b|\bsystemctl\b|\blaunchctl\b|\bLaunchAgents\b|\.git/hooks\b|\.claude/settings|\bcore\.hooksPath\b|\b(?:AGENTS|CLAUDE)\.md\b"),
     "can change what runs or what an agent reads later"),
    ("DYNAMIC_CODE",
     re.compile(r"\beval\b|\bexec\(|\bsubprocess\b|\bos\.system\(|\bchild_process\b|\bbase64\b|\batob\(", re.I),
     "builds or starts other code"),
    ("INSTALL",
     re.compile(r"\b(?:npm|pnpm|yarn|bun)\s+(?:i|install|add)\b|\b(?:npx|bunx|uvx)\s|\bpipx?\s+install\b|\bbrew\s+install\b|\bgo\s+install\b", re.I),
     "installs or runs a package"),
    ("HTML_COMMENT", re.compile(r"<!--"), "a comment the rendered page hides"),
)
# Zero-width space, bidirectional controls and tag characters: text a person does not see and an agent
# reads. The zero-width joiner stays out, because emoji use it.
HIDDEN_RE = re.compile("[\u200b\u202a-\u202e\u2060\u2066-\u2069\U000e0000-\U000e007f]")


GROUPED = {code for code, *_ in RISKS + VET_RISKS} | {"SECRET"}


class Report:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.findings: list[dict] = []
        self.files: list[str] = []
        self.unread: list[str] = []
        self.size = {"words": 0, "dense": 0}

    def add(self, level: str, code: str, message: str, path: str = "SKILL.md", line: int | None = None) -> None:
        # The same finding again in one file adds noise, not news: keep the first and count the rest.
        for found in self.findings:
            if line and (found["level"], found["code"], found["path"]) == (level, code, path) and code in GROUPED:
                found["more"] += 1
                return
        self.findings.append({"level": level, "code": code, "path": path, "line": line, "message": message, "more": 0})

    def count(self, level: str) -> int:
        return sum(f["level"] == level for f in self.findings)


def unquote_scalar(raw: str) -> tuple[str, str | None]:
    """Returns the value of a one-line YAML scalar and what makes it invalid, if anything."""
    raw = raw.strip()
    if raw[:1] in {'"', "'"}:
        quote = raw[0]
        if len(raw) < 2 or raw[-1] != quote:
            return raw, "opens a quote and does not close it on the line"
        inner = raw[1:-1]
        if (quote == '"' and re.search(r'(?<!\\)"', inner)) or (quote == "'" and "'" in inner.replace("''", "")):
            return raw, "has an unescaped quote inside the quotes"
        return (inner.replace("''", "'") if quote == "'" else inner.replace('\\"', '"')), None
    if re.search(r":(\s|$)", raw):
        return raw, "has a colon followed by a space, which strict YAML parsers reject; put it in quotes"
    if " #" in raw:
        return raw.split(" #")[0].strip(), "has ' #', which cuts the value there; put it in quotes"
    return raw, None


def parse_frontmatter(lines: list[str], report: Report) -> dict:
    """Reads the YAML subset skills use: top-level scalars, block scalars and one nested level."""
    fields: dict = {}
    i = 0
    while i < len(lines):
        line = lines[i]
        number = i + 2  # the opening --- is line 1
        i += 1
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        match = KEY_RE.match(line)
        if not match:
            report.add("error", "FRONTMATTER_INVALID", f"cannot read this line as 'key: value': {line.strip()[:60]}", line=number)
            continue
        key, raw = match.group(1), (match.group(2) or "").strip()
        nested = []
        while i < len(lines) and (not lines[i].strip() or lines[i][0] in " \t-"):
            nested.append(lines[i])
            i += 1
        if key in fields:
            report.add("error", "FRONTMATTER_INVALID", f"'{key}' appears twice", line=number)
        if re.fullmatch(r"[|>][+-]?\d?", raw):
            fields[key] = " ".join(n.strip() for n in nested if n.strip())
        elif raw:
            # A plain or quoted scalar may continue on indented lines.
            value, problem = unquote_scalar(" ".join([raw] + [n.strip() for n in nested if n.strip()]))
            if problem and not raw.startswith(("[", "{")):
                report.add("error", "FRONTMATTER_INVALID", f"'{key}' {problem}", line=number)
            if key in {"name", "description"} and raw.startswith(("[", "{")):
                report.add("error", "FRONTMATTER_INVALID", f"'{key}' is a YAML list or map, and must be text", line=number)
            fields[key] = value
        else:
            children = {}
            for child in nested:
                found = KEY_RE.match(child.strip())
                if found:
                    children[found.group(1)] = unquote_scalar(found.group(2) or "")[0]
            fields[key] = children if children else ""
    return fields


def check_frontmatter(fields: dict, report: Report) -> None:
    def text(key: str) -> str:
        value = fields.get(key, "")
        return value.strip() if isinstance(value, str) else ""

    name = text("name")
    if not name:
        report.add("error", "NAME_MISSING", "no 'name'")
    else:
        if not NAME_RE.fullmatch(name) or len(name) > NAME_MAX:
            report.add("error", "NAME_FORMAT", f"'{name}' must be lowercase letters, digits and single hyphens, up to {NAME_MAX} characters")
        if name != report.root.name:
            report.add("error", "NAME_FOLDER", f"name '{name}' differs from the folder '{report.root.name}'")
        if any(word in name for word in RESERVED):
            report.add("error", "NAME_RESERVED", f"'{name}' uses a reserved word ({', '.join(RESERVED)})")

    description = text("description")
    if not description:
        report.add("error", "DESCRIPTION_MISSING", "no 'description', so no agent finds the skill")
    else:
        if len(description) > DESCRIPTION_MAX:
            report.add("error", "DESCRIPTION_LONG", f"{len(description)} characters, the limit is {DESCRIPTION_MAX}")
        elif len(description) > DESCRIPTION_GOAL and fields.get("disable-model-invocation") != "true":
            report.add("warning", "DESCRIPTION_HEAVY", f"{len(description)} characters, over {DESCRIPTION_GOAL}: every session pays for it, so keep the result and the triggers and cut the rest")
        if re.search(r"</?[A-Za-z][^>]*>", description):
            report.add("error", "DESCRIPTION_TAG", "has an XML tag")
        if fields.get("disable-model-invocation") != "true" and not TRIGGER_RE.search(description):
            report.add("warning", "DESCRIPTION_TRIGGER", "does not say when to use the skill")

    compatibility = text("compatibility")
    if len(compatibility) > COMPATIBILITY_MAX:
        report.add("error", "COMPATIBILITY_LONG", f"{len(compatibility)} characters, the limit is {COMPATIBILITY_MAX}")
    extra = sorted(set(fields) - SPEC_FIELDS)
    if extra and not compatibility:
        report.add("warning", "FIELD_OUTSIDE_SPEC", f"{', '.join(extra)}: only some agents read it; declare which in 'compatibility'")


def skill_files(root: Path, everything: bool = False) -> list[Path]:
    return sorted(
        p for p in root.rglob("*")
        if (p.is_file() or p.is_symlink()) and (everything or not SKIP_DIRS & set(p.relative_to(root).parts[:-1]))
    )


def read(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return None


def strip_fences(text: str) -> str:
    """Blanks code blocks, keeping line numbers: links and paths inside them are examples."""
    out, fence = [], None
    for line in text.split("\n"):
        mark = re.match(r"\s*(`{3,}|~{3,})", line)
        if mark and fence is None:
            fence = mark.group(1)
            out.append("")
        elif fence is not None:
            if mark and mark.group(1).startswith(fence):
                fence = None
            out.append("")
        else:
            out.append(line)
    return "\n".join(out)


def line_at(source: str, offset: int) -> int:
    return len(source[:offset].split("\n"))


def check_paths(root: Path, texts: dict[str, str], report: Report) -> None:
    for rel, text in texts.items():
        # Evals hold fixtures and quoted outputs, whose links point inside their own world.
        if not rel.endswith(".md") or rel.startswith("evals/"):
            continue
        prose = strip_fences(text)
        base = (root / rel).parent
        for match in LINK_RE.finditer(re.sub(r"`[^`\n]*`", lambda m: " " * len(m.group()), prose)):
            target = unquote(match.group(1).split("#")[0])
            if not target or re.match(r"[a-z][a-z0-9+.-]*:|//", target, re.I):
                continue
            line = line_at(prose, match.start())
            resolved = (base / target).resolve()
            if not resolved.is_relative_to(root):
                report.add("warning", "LINK_OUTSIDE", f"'{target}' leaves the skill folder and is lost when the skill is installed", rel, line)
            elif not resolved.exists():
                report.add("error", "LINK_BROKEN", f"'{target}' does not exist", rel, line)
        for match in TICK_PATH_RE.finditer(prose):
            if not (root / match.group(1)).exists() and not (base / match.group(1)).exists():
                report.add("warning", "PATH_UNKNOWN", f"`{match.group(1)}` is not in this skill; fine only if the text says whose it is", rel, line_at(prose, match.start()))

    for path in skill_files(root):
        rel = path.relative_to(root).as_posix()
        if rel.split("/")[0] not in {"references", "scripts", "assets"} or path.name.startswith(("test_", "test-")):
            continue
        # A mention of the file, its module name or its folder, in any other file, counts as reached.
        names = [path.name, path.stem] + ([f"{path.parent.name}/"] if path.parent.parent != root else [])
        if not any(n in t for other, t in texts.items() if other != rel for n in names):
            report.add("warning", "FILE_UNREACHED", "no other file mentions it, so no agent opens it", rel)


def measure(source: str) -> dict:
    """Counts the prose of SKILL.md: no frontmatter, code blocks or tables."""
    body = re.sub(r"\A---\n.*?\n---\n", "", source, flags=re.S)
    counts = [len(line.split()) for line in strip_fences(body).split("\n") if not line.lstrip().startswith("|")]
    return {"words": sum(counts), "dense": sum(count > DENSE_WORDS for count in counts)}


def check_size(rel: str, text: str, report: Report) -> None:
    count = len(text.splitlines())
    if rel == "SKILL.md" and count > SKILL_LINES_MAX:
        report.add("warning", "SKILL_LONG", f"{count} lines, over {SKILL_LINES_MAX}: move what only some runs need to another file")
    if rel.startswith("references/") and rel.endswith(".md") and count > TOC_FROM_LINES:
        if not re.search(r"^(#+\s*)?\**(table of contents|contents|sum[aá]rio|[ií]ndice)\b", "\n".join(text.splitlines()[:30]), re.I | re.M):
            report.add("warning", "NO_CONTENTS", f"{count} lines with no table of contents at the top", rel)


def check_risks(rel: str, text: str, report: Report, vet: bool) -> None:
    parts = rel.split("/")
    sample = bool(SAMPLE_DIRS & set(parts[:-1])) or re.match(r"(test[_-].+|.+[._-]test\.\w+|.+\.spec\.\w+)$", parts[-1])
    note = " (in sample or test material)" if sample else ""

    def add(level: str, code: str, message: str, index: int) -> None:
        report.add("warning" if sample else level, code, message + note, rel, line_at(text, index))

    for pattern in SECRET_RES:
        for match in pattern.finditer(text):
            if not PLACEHOLDER_RE.search(match.group()):
                add("error", "SECRET", "looks like a real credential", match.start())
    for code, pattern, message in RISKS + (VET_RISKS if vet else ()):
        if code == "RUNS_ON_LOAD" and not rel.endswith(".md"):
            continue
        for match in pattern.finditer(text):
            add("warning", code, f"{message}: {match.group().strip()[:70]}", match.start())
    hidden = HIDDEN_RE.search(text)
    if hidden:
        # Never softened: hidden text has no use in a sample either.
        report.add("error", "HIDDEN_TEXT", f"invisible character U+{ord(hidden.group()):04X}: the agent reads what a person cannot see", rel, line_at(text, hidden.start()))


def load_json(root: Path, rel: str, report: Report):
    path = root / rel
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError) as error:
        report.add("error", "EVALS_INVALID", f"not valid JSON: {error}", rel)
        return False


def check_evals(root: Path, fields: dict, report: Report) -> None:
    metadata = fields.get("metadata") if isinstance(fields.get("metadata"), dict) else {}
    status = metadata.get("status")
    rel = "evals/evals.json"
    data = load_json(root, rel, report)
    scenarios = data.get("evals") if isinstance(data, dict) else None
    if data not in (None, False) and not isinstance(scenarios, list):
        report.add("error", "EVALS_INVALID", "expected an object with an 'evals' list", rel)
    if isinstance(data, dict) and data.get("skill_name") not in (None, fields.get("name")):
        report.add("error", "EVALS_NAME", f"skill_name is '{data.get('skill_name')}', the skill is '{fields.get('name')}'", rel)
    seen = set()
    for index, item in enumerate(scenarios if isinstance(scenarios, list) else []):
        label = item.get("id", f"#{index + 1}") if isinstance(item, dict) else f"#{index + 1}"
        if not isinstance(item, dict) or not item.get("prompt") or not item.get("expected_output"):
            report.add("error", "EVALS_INVALID", f"scenario {label} needs 'prompt' and 'expected_output'", rel)
            continue
        if label in seen:
            report.add("error", "EVALS_INVALID", f"two scenarios with id {label}", rel)
        seen.add(label)
        for name in item.get("files") or []:
            if not (root / str(name)).exists():
                report.add("error", "EVALS_FILE", f"scenario {label} uses '{name}', which does not exist", rel)
    if status in {"beta", "stable"}:
        if len(seen) < SCENARIOS_MIN:
            report.add("warning", "EVALS_FEW", f"status is {status} with {len(seen)} scenarios, fewer than {SCENARIOS_MIN}", rel)
        if not (root / "evals/corrections.md").is_file():
            report.add("warning", "LOG_MISSING", f"status is {status} with no evals/corrections.md, so its uses are not on record", "evals")

    if fields.get("disable-model-invocation") == "true":
        return
    rel = "evals/trigger-queries.json"
    queries = load_json(root, rel, report)
    if queries is None:
        report.add("warning", "TRIGGER_UNTESTED", "no evals/trigger-queries.json, so nothing shows that the skill loads when it should", "evals")
    elif queries is not False:
        valid = isinstance(queries, list) and all(
            isinstance(q, dict) and q.get("query") and isinstance(q.get("should_trigger"), bool) for q in queries
        )
        if not valid:
            report.add("error", "EVALS_INVALID", "expected a list of {query, should_trigger}", rel)
        elif len({q["should_trigger"] for q in queries}) < 2:
            report.add("warning", "TRIGGER_ONE_SIDED", "needs both queries that should and that should not load the skill", rel)


def check(folder: Path, vet: bool = False) -> Report:
    root = folder.resolve()
    if root.name == "SKILL.md":
        root = root.parent
    report = Report(root)
    # Listing the folder catches a wrong case on systems that ignore it.
    if not root.is_dir() or "SKILL.md" not in {p.name for p in root.iterdir()}:
        raise FileNotFoundError(f"no SKILL.md in {root}")
    source = read(root / "SKILL.md")
    if source is None:
        raise FileNotFoundError(f"cannot read {root / 'SKILL.md'} as UTF-8")

    report.size = measure(source)
    lines = source.splitlines()
    end = next((i for i, l in enumerate(lines[1:], 1) if l.rstrip() == "---"), None)
    fields: dict = {}
    if not lines or lines[0].rstrip() != "---" or end is None:
        report.add("error", "FRONTMATTER_MISSING", "the file must open with a block between two '---' lines", line=1)
    else:
        fields = parse_frontmatter(lines[1:end], report)
        check_frontmatter(fields, report)

    grant = fields.get("allowed-tools")
    if grant is not None and re.search(r"\bBash(?!\()|\bBash\(\s*\*", str(grant)):
        report.add("warning", "BROAD_GRANT", f"allowed-tools lets any shell command run without asking: {grant}")
    if "hooks" in fields:
        report.add("warning", "RUNS_ON_LOAD", "'hooks' in the frontmatter runs commands on its own")

    texts = {}
    for path in skill_files(root, everything=vet):
        rel = path.relative_to(root).as_posix()
        report.files.append(rel)
        if path.is_symlink():
            inside = path.resolve().is_relative_to(root)
            report.add("warning", "SYMLINK", f"points to {'another file here' if inside else 'outside the skill'}: {path.readlink()}", rel)
            continue
        if re.fullmatch(r"\.env(\.(local|production|development))?", path.name):
            report.add("error", "SECRET", "an environment file ships with the skill", rel)
        text = read(path)
        if text is None or "\0" in text:
            report.unread.append(rel)
            if vet:
                report.add("warning", "UNREAD", "not plain UTF-8 text, so nothing in it was checked", rel)
        if text is not None:
            texts[rel] = text
    if (root / "README.md").is_file():
        report.add("warning", "README_INSIDE", "agents read SKILL.md; text for people goes outside the skill", "README.md")
    check_paths(root, texts, report)
    for rel, text in texts.items():
        check_size(rel, text, report)
        check_risks(rel, text, report, vet)
    check_evals(root, fields, report)
    report.findings.sort(key=lambda f: (f["level"] != "error", f["path"], f["line"] or 0))
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Checks what code can decide about an agent skill folder.")
    parser.add_argument("folders", nargs="+", type=Path)
    parser.add_argument("--vet", action="store_true", help="someone else's skill: list every file and more lines to read")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    args = parser.parse_args()

    reports, unreadable = [], False
    for folder in args.folders:
        try:
            reports.append(check(folder, args.vet))
        except (FileNotFoundError, PermissionError) as error:
            print(f"error: {error}", file=sys.stderr)
            unreadable = True
    if args.json:
        print(json.dumps([
            {"skill": r.root.name, "errors": r.count("error"), "warnings": r.count("warning"),
             "size": r.size, "files": r.files, "unread": r.unread, "findings": r.findings}
            for r in reports
        ], indent=2, ensure_ascii=False))
    else:
        for r in reports:
            print(f"{r.root.name}: {r.count('error')} errors, {r.count('warning')} warnings; "
                  f"SKILL.md has {r.size['words']} words, {r.size['dense']} paragraphs over {DENSE_WORDS} words")
            for f in r.findings:
                place = f["path"] + (f":{f['line']}" if f["line"] else "")
                more = f" (and {f['more']} more in this file)" if f["more"] else ""
                print(f"  {f['level']:<7} {f['code']:<20} {place}  {f['message']}{more}")
            if args.vet:
                print(f"  files ({len(r.files)}), all to be read:")
                for name in r.files:
                    print(f"    {name}{'  (unread by this script)' if name in r.unread else ''}")
    return 2 if unreadable else int(any(r.count("error") for r in reports))


if __name__ == "__main__":
    sys.exit(main())
