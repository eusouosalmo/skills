#!/usr/bin/env python3
"""Facts a project gives about running several git worktrees at once, as JSON.

Usage: python3 detect.py [project-root]

Read-only. Prints variable names and the host, port and database of connection URLs,
never secret values. What it cannot recognise is left for the agent to read.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

SKIP_DIRS = {"node_modules", ".git", "dist", "build", ".next", ".turbo", ".venv", "venv", "__pycache__", "vendor", "coverage"}
MAX_DEPTH = 25  # a guard only; symlinked folders are never followed
SKILL_DIR = Path(__file__).resolve().parent.parent


def walk(root, depth=0):
    if depth > MAX_DEPTH:
        return
    try:
        entries = sorted(root.iterdir())
    except OSError:
        return
    for entry in entries:
        if entry.is_symlink() and (entry.is_dir() or not entry.exists()):
            continue  # a symlinked folder can loop back into the tree; a dangling link has nothing
        if entry.is_dir():
            if entry.name not in SKIP_DIRS and not entry.name.startswith(".claude"):
                yield from walk(entry, depth + 1)
        elif entry.is_file():
            yield entry


def read(path):
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def load_json(path):
    """JSON or JSONC (turbo.json allows comments); {} when it does not parse."""
    text = re.sub(r"^\s*//.*$", "", read(path), flags=re.M)
    try:
        data = json.loads(text or "{}")
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


SECRET_KEY = re.compile(r"(secret|token|password|passwd|pwd|key|auth|credential|private)", re.I)


def redact(line):
    """A line safe to print: URL credentials and values of secret-looking keys masked."""
    line = re.sub(r"://[^/@\s'\"]+@", "://***@", line)
    line = re.sub(r"([\"']?[A-Za-z0-9_.-]*(?:secret|token|password|passwd|pwd|key|auth|credential|private)[A-Za-z0-9_.-]*[\"']?\s*[:=]\s*)[^,}\s]+", r"\1***", line, flags=re.I)
    return line


def git(root, *args):
    r = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def rel(root, path):
    return str(path.relative_to(root))


# ---------- git and worktrees ----------

def git_facts(root):
    top = git(root, "rev-parse", "--show-toplevel")
    if not top:
        return {"is_repo": False}
    common = git(root, "rev-parse", "--path-format=absolute", "--git-common-dir")
    main_root = str(Path(common).resolve().parent)
    worktrees = []
    for block in (git(root, "worktree", "list", "--porcelain") or "").split("\n\n"):
        m = re.search(r"^worktree (.+)$", block, re.M)
        if not m:
            continue
        b = re.search(r"^branch refs/heads/(.+)$", block, re.M)
        worktrees.append({
            "path": m.group(1),
            "folder": Path(m.group(1)).name,
            "branch": b.group(1) if b else None,
            "exists": Path(m.group(1)).exists(),
            "is_main": str(Path(m.group(1)).resolve()) == main_root,
        })
    return {
        "is_repo": True,
        "main_root": main_root,
        "is_main_checkout": str(Path(top).resolve()) == main_root,
        "default_remote": "origin" if git(root, "remote", "get-url", "origin") else None,
        "worktrees": worktrees,
        "worktree_parents": sorted({str(Path(w["path"]).parent) for w in worktrees if not w["is_main"]}),
    }


# ---------- task runner and runtime ----------

def task_runner(root):
    found = []
    pkg = root / "package.json"
    if pkg.exists():
        data = load_json(pkg)
        manager = (data.get("packageManager") or "").split("@")[0]
        if not manager:
            for lock, name in (("pnpm-lock.yaml", "pnpm"), ("yarn.lock", "yarn"), ("bun.lockb", "bun"), ("bun.lock", "bun"), ("package-lock.json", "npm")):
                if (root / lock).exists():
                    manager = name
                    break
        found.append({"kind": "package.json", "manager": manager or "npm", "scripts": sorted((data.get("scripts") or {}).keys())})
    for name, kind in (("Makefile", "make"), ("justfile", "just"), ("Justfile", "just"), ("Taskfile.yml", "task")):
        if (root / name).exists():
            targets = re.findall(r"^([A-Za-z0-9_.:-]+):(?!=)", read(root / name), re.M)
            found.append({"kind": kind, "targets": sorted(set(targets))[:60]})
    pyproject = root / "pyproject.toml"
    if pyproject.exists():
        text = read(pyproject)
        found.append({"kind": "pyproject", "poe": "[tool.poe" in text, "uv": (root / "uv.lock").exists(), "poetry": "[tool.poetry" in text})
    if (root / "bin").is_dir():
        found.append({"kind": "bin", "files": sorted(p.name for p in (root / "bin").iterdir())[:30]})
    return found


DRIVERS = {
    "pg": "postgres", "postgres": "postgres", "@neondatabase/serverless": "postgres", "pg-promise": "postgres",
    "mysql2": "mysql", "mysql": "mysql", "mariadb": "mysql", "better-sqlite3": "sqlite", "sqlite3": "sqlite",
    "@libsql/client": "sqlite", "mongodb": "mongodb", "mongoose": "mongodb", "ioredis": "redis", "redis": "redis",
    "psycopg": "postgres", "psycopg2": "postgres", "psycopg2-binary": "postgres", "asyncpg": "postgres",
    "pymysql": "mysql", "mysqlclient": "mysql", "pymongo": "mongodb",
}


GO_DRIVERS = {
    "github.com/jackc/pgx": "postgres", "github.com/lib/pq": "postgres", "github.com/go-sql-driver/mysql": "mysql",
    "github.com/mattn/go-sqlite3": "sqlite", "modernc.org/sqlite": "sqlite", "go.mongodb.org/mongo-driver": "mongodb",
    "github.com/redis/go-redis": "redis",
}
RUBY_DRIVERS = {"pg": "postgres", "mysql2": "mysql", "sqlite3": "sqlite", "mongoid": "mongodb", "mongo": "mongodb", "redis": "redis"}


def url_engine(root):
    """The engine a project's DATABASE_URL names, from its env files: what a multi-engine driver talks to."""
    for env in env_facts(root):
        info = env["connection_urls"].get("DATABASE_URL")
        if info:
            scheme = info["scheme"]
            return "postgres" if scheme.startswith("postgres") else "mysql" if scheme in ("mysql", "mariadb") else scheme
    return None


def db_drivers(root):
    """Database drivers the code depends on, across workspaces and languages: picks the template or the port."""
    found = set()
    for path in walk(root):
        if path.name == "package.json":
            pkg = load_json(path)
            for dep in {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}:
                if dep in DRIVERS:
                    found.add((dep, DRIVERS[dep], rel(root, path)))
        elif path.name in ("pyproject.toml", "requirements.txt"):
            # Dependencies are quoted strings in pyproject.toml and line starts in requirements.txt.
            pattern = r"[\"']([A-Za-z0-9_.-]+)" if path.name == "pyproject.toml" else r"^\s*([A-Za-z0-9_.-]+)"
            for dep in re.findall(pattern, read(path), re.M):
                if dep.lower() in DRIVERS:
                    found.add((dep.lower(), DRIVERS[dep.lower()], rel(root, path)))
        elif path.name == "go.mod":
            for module, engine in GO_DRIVERS.items():
                if module in read(path):
                    found.add((module, engine, rel(root, path)))
        elif path.name == "Gemfile":
            for gem in re.findall(r"^\s*gem\s+[\"']([A-Za-z0-9_.-]+)", read(path), re.M):
                if gem in RUBY_DRIVERS:
                    found.add((gem, RUBY_DRIVERS[gem], rel(root, path)))
    bun_sql = r"import\s*\{[^}]*\bSQL\b[^}]*\}\s*from\s*[\"']bun[\"']|\bnew SQL\(|\bBun\.sql\b"
    if grep_files(root, {".ts", ".js", ".mjs"}, bun_sql, 1):
        # Bun.SQL speaks Postgres, MySQL and SQLite: the DATABASE_URL scheme says which.
        found.add(("Bun.SQL", url_engine(root) or "unknown (check DATABASE_URL)", "code"))
    return [{"driver": d, "engine": e, "where": w} for d, e, w in sorted(found)]


def runtimes(root):
    out = {}
    if any(p.name in ("bun.lock", "bun.lockb", "bunfig.toml") for p in walk(root)):
        out["bun"] = True
    if (root / "package.json").exists():
        out["node"] = read(root / ".nvmrc").strip() or read(root / ".node-version").strip() or True
    if (root / "pyproject.toml").exists() or (root / "requirements.txt").exists():
        out["python"] = read(root / ".python-version").strip() or True
    for name, rt in (("Gemfile", "ruby"), ("go.mod", "go"), ("Cargo.toml", "rust"), ("composer.json", "php"), ("mix.exs", "elixir")):
        if (root / name).exists():
            out[rt] = True
    return out


# ---------- compose ----------

def compose_files(root):
    names = re.compile(r"^(docker-)?compose(\.[\w-]+)?\.ya?ml$")
    return [p for p in walk(root) if names.match(p.name)]


def parse_compose(text):
    """Small line parser: services with image, container_name, ports, volumes, labels.
    Works with any indentation width: levels come from the first lines under each block."""
    services, named_volumes = {}, []
    top = current = section = None
    service_indent = key_indent = None
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        indent = len(line) - len(line.lstrip())
        stripped = line.strip()
        if indent == 0:
            top = stripped.split(":")[0]
            current, service_indent, key_indent = None, None, None
            continue
        if top == "volumes" and stripped.endswith(":") and (service_indent is None or indent == service_indent):
            service_indent = indent
            named_volumes.append(stripped[:-1])
            continue
        if top != "services":
            continue
        if service_indent is None:
            service_indent = indent
        if indent == service_indent and stripped.endswith(":"):
            current = stripped[:-1].strip("'\"")
            services[current] = {"image": None, "build": False, "container_name": None, "ports": [], "volumes": [], "labels": []}
            section, key_indent = None, None
            continue
        if current is None or indent <= service_indent:
            continue
        if key_indent is None:
            key_indent = indent
        m = re.match(r"([\w-]+):\s*(.*)$", stripped)
        if indent == key_indent and m:
            key, value = m.group(1), m.group(2).strip().strip("'\"")
            section = key
            if key == "image":
                services[current]["image"] = value
            elif key == "build":
                services[current]["build"] = True
            elif key == "container_name":
                services[current]["container_name"] = value
            continue
        if stripped.startswith("- ") and section in ("ports", "volumes", "labels"):
            services[current][section].append(stripped[2:].strip().strip("'\""))
        elif section == "labels" and m:
            services[current]["labels"].append(f"{m.group(1)}={m.group(2)}")
    return services, named_volumes


def compose_facts(root):
    out = []
    for path in compose_files(root):
        text = read(path)
        services, volumes = parse_compose(text)
        name = re.search(r"^name:\s*(\S+)", text, re.M)
        out.append({"file": rel(root, path), "project_name": name.group(1) if name else None, "services": services, "named_volumes": volumes})
    return out


def printable_compose(compose):
    """Compose facts without labels and volume sources, which can carry credentials."""
    return [
        {**c, "services": {n: {k: v for k, v in svc.items() if k not in ("labels",)} for n, svc in c["services"].items()}}
        for c in compose
    ]


STATEFUL = {
    "postgres": "postgres", "postgis": "postgres", "pgvector": "postgres", "timescale": "postgres",
    "mysql": "mysql", "mariadb": "mysql", "mongo": "mongodb", "redis": "redis", "valkey": "redis",
    "rabbitmq": "rabbitmq", "kafka": "kafka", "minio": "s3", "localstack": "aws", "elasticsearch": "search",
    "opensearch": "search", "meilisearch": "search", "nats": "nats", "fake-gcs": "gcs", "azurite": "azure-storage",
}


ADMIN_UIS = ("express", "admin", "commander", "insight", "ui", "exporter")


def classify(image):
    image = (image or "").lower()
    if any(word in re.split(r"[/:_-]", image) for word in ADMIN_UIS):
        return None
    for key, kind in STATEFUL.items():
        if key in image:
            return kind
    return None


# ---------- env ----------

URL_SCHEMES = re.compile(r"^(postgres(ql)?|mysql|mariadb|mongodb(\+srv)?|redis|rediss|amqp|nats|https?)://", re.I)


def describe_url(value):
    m = re.match(r"^(?P<scheme>[\w+]+)://(?:[^@/]*@)?(?P<host>[^:/?]+)?(?::(?P<port>\d+))?(?:/(?P<path>[^?]*))?", value)
    if not m:
        return None
    scheme = m.group("scheme").lower()
    info = {"scheme": scheme, "host": m.group("host"), "port": m.group("port")}
    if not scheme.startswith("http"):
        # Database name or index only; an http path can carry a token (webhook URLs).
        info["database"] = (m.group("path") or "").split("/")[0] or None
    return info


ENV_FILE = re.compile(r"^(\.env.*|.*\.env|\.dev\.vars.*)$")


def env_files(root):
    """Every env file kind: dotenv (.env*, *.env, direnv's .envrc among them) and wrangler (.dev.vars*)."""
    return [p for p in walk(root) if ENV_FILE.match(p.name)]


def env_facts(root):
    files = []
    for path in env_files(root):
        keys, urls, ports, cookies, callbacks, localhost = [], {}, {}, [], [], []
        for line in read(path).splitlines():
            m = re.match(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$", line)
            if not m:
                continue
            key, value = m.group(1), m.group(2).strip().strip("'\"")
            keys.append(key)
            if URL_SCHEMES.match(value):
                info = describe_url(value)
                if info:
                    urls[key] = info
                    if info["host"] in ("localhost", "127.0.0.1", "0.0.0.0"):
                        localhost.append(key)
            if re.search(r"(^|_)PORT$", key) and value.isdigit():
                ports[key] = int(value)
            if "COOKIE" in key or "SESSION_DOMAIN" in key:
                cookies.append(key)
            if re.search(r"OAUTH|CALLBACK|REDIRECT|WEBHOOK|CLIENT_ID|_BOT_TOKEN", key):
                callbacks.append(key)
        files.append({
            "file": rel(root, path),
            "tracked": git(root, "ls-files", "--error-unmatch", rel(root, path)) is not None,
            "keys": len(keys),
            "connection_urls": urls,
            "ports": ports,
            "localhost_urls": localhost,
            "cookie_keys": cookies,
            "external_callback_keys": callbacks,
        })
    return files


# ---------- code-level signals ----------

def grep_files(root, suffixes, pattern, limit=20):
    rx = re.compile(pattern)
    hits = []
    for path in walk(root):
        if path.suffix in suffixes and path.stat().st_size < 400_000:
            for n, line in enumerate(read(path).splitlines(), 1):
                if rx.search(line):
                    hits.append(f"{rel(root, path)}:{n}: {redact(line.strip())[:160]}")
                    if len(hits) >= limit:
                        return hits
    return hits


CODE = {".ts", ".tsx", ".js", ".mjs", ".cjs", ".py", ".rb", ".go", ".php", ".ex", ".exs", ".java", ".kt", ".json", ".toml", ".yml", ".yaml", ".sh"}


def migrations(root):
    signals = {
        "drizzle": ["drizzle.config.ts", "drizzle.config.js"],
        "prisma": ["schema.prisma"],
        "alembic": ["alembic.ini"],
        "django": ["manage.py"],
        "rails": ["bin/rails"],
        "knex": ["knexfile.js", "knexfile.ts"],
        "typeorm": ["ormconfig.json", "ormconfig.ts"],
        "mikro-orm": ["mikro-orm.config.ts"],
        "flyway": ["flyway.conf"],
        "goose/sqlx/dbmate": ["dbmate.yml"],
    }
    found = []
    files = list(walk(root))
    for tool, names in signals.items():
        for path in files:
            if any(rel(root, path).endswith(n) for n in names):
                found.append({"tool": tool, "file": rel(root, path)})
    dirs = sorted({rel(root, p.parent) for p in files if "migrations" in p.parts and p.suffix in (".sql", ".ts", ".js", ".py", ".rb")})
    return {"tools": found, "migration_dirs": dirs[:10]}


def tests(root):
    return {
        "testcontainers": grep_files(root, CODE, r"testcontainers", 5),
        "global_setup": grep_files(root, {".ts", ".js", ".mjs", ".cjs"}, r"globalSetup", 10),
        "fixed_test_db_names": grep_files(root, CODE, r"['\"][A-Za-z0-9_]*_test['\"]|['\"]test_[A-Za-z0-9_]+['\"]", 10),
        "pytest_django": grep_files(root, {".ini", ".toml", ".cfg"}, r"pytest-django|DJANGO_SETTINGS_MODULE", 5),
    }


def git_hooks(root):
    out = []
    husky = root / ".husky"
    if husky.is_dir():
        for p in sorted(husky.iterdir()):
            if p.is_file() and not p.name.startswith("_"):
                text = read(p)
                out.append({"tool": "husky", "hook": p.name, "runs_tests": bool(re.search(r"\btest\b|vitest|jest|pytest|rspec", text))})
    for name, tool in (("lefthook.yml", "lefthook"), (".pre-commit-config.yaml", "pre-commit")):
        if (root / name).exists():
            text = read(root / name)
            out.append({"tool": tool, "file": name, "runs_tests": bool(re.search(r"\btest\b|vitest|jest|pytest|rspec", text))})
    return out


def env_filters(root):
    turbo = root / "turbo.json"
    if not turbo.exists():
        return None
    data = load_json(turbo)
    return {"tool": "turbo", "envMode": data.get("envMode", "strict"), "globalEnv": data.get("globalEnv", []), "globalPassThroughEnv": data.get("globalPassThroughEnv", [])}


def routers(root, compose):
    spec = json.loads(read(SKILL_DIR / "references" / "routers.json"))["routers"]
    pkg = load_json(root / "package.json") if (root / "package.json").exists() else {}
    deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
    scripts = " ".join((pkg.get("scripts") or {}).values())
    images = [s.get("image") or "" for c in compose for s in c["services"].values()]
    labels = [l for c in compose for s in c["services"].values() for l in s["labels"]]
    found = []
    for r in spec:
        why = []
        why += [f for f in r.get("files", []) if (root / f).exists()]
        why += [f"package.json key {k}" for k in r.get("package_json_keys", []) if k in pkg]
        why += [f"dependency {d}" for d in r.get("dependencies", []) if d in deps]
        why += [f"script matches {p}" for p in r.get("script_patterns", []) if re.search(p, scripts)]
        why += [f"compose image {i}" for i in images for x in r.get("compose_images", []) if x in i]
        why += [f"compose label {l}" for l in labels for p in r.get("compose_label_patterns", []) if re.search(p, l)]
        if why:
            found.append({"name": r["name"], "evidence": why, "label_env": r.get("label_env")})
    hostnames = grep_files(root, {".json", ".yml", ".yaml", ".ts", ".js", ".env"}, r"https?://[a-z0-9.-]+\.(localhost|test)\b|\b[a-z0-9-]+\.localhost\b", 5)
    return {"known": found, "named_host_hints": hostnames}


def adapters(root):
    names = ["orca.yaml", ".worktreeinclude", "conductor.json", ".cursor/worktrees.json", ".claude/settings.json"]
    out = {n: (root / n).exists() for n in names}
    settings = root / ".claude" / "settings.json"
    if settings.exists():
        text = read(settings)
        out["claude_worktree_hooks"] = [h for h in ("WorktreeCreate", "WorktreeRemove") if h in text]
    return out


def main_env(root):
    top = git(root, "rev-parse", "--show-toplevel")
    common = git(root, "rev-parse", "--path-format=absolute", "--git-common-dir")
    if not top or not common:
        return None
    main_root = Path(common).resolve().parent
    if main_root == Path(top).resolve():
        return None
    return [f for f in env_facts(main_root) if not f["tracked"]]


DEFAULT_DB_PORTS = {5432: "postgres", 3306: "mysql", 27017: "mongodb", 6379: "redis"}


def host_port_clashes(root, stateful, compose):
    """Host ports of the project's stateful services that another project on this machine also wants:
    an engine's default port (any project may bind it) or a port a container from another compose
    project publishes right now."""
    # Compose names a project after the folder of its file unless the file sets `name:`; the main
    # checkout's folder counts too, since a worktree's shared server is started from there.
    common = git(root, "rev-parse", "--path-format=absolute", "--git-common-dir")
    roots = {root} | ({Path(common).resolve().parent} if common else set())
    own = {c["project_name"] for c in compose if c["project_name"]}
    own |= {(r / c["file"]).parent.name for r in roots for c in compose}
    others = {}
    r = subprocess.run(
        ["docker", "ps", "-a", "--format", '{{.Names}}|{{.Ports}}|{{.Label "com.docker.compose.project"}}'],
        capture_output=True, text=True,
    )
    for line in r.stdout.splitlines() if r.returncode == 0 else []:
        name, ports, owner = (line.split("|") + ["", ""])[:3]
        if owner and owner not in own:
            for port in re.findall(r":(\d+)->", ports):
                others.setdefault(int(port), set()).add(name)
    clashes = []
    for service in stateful:
        for mapping in service["ports"]:
            m = re.match(r"^(?:[\d.]+:)?(\d+):\d+", mapping)
            if not m:
                continue
            port = int(m.group(1))
            reasons = []
            if port in DEFAULT_DB_PORTS:
                reasons.append(f"default port of {DEFAULT_DB_PORTS[port]}: other projects on the machine may bind it")
            if port in others:
                reasons.append(f"also published by: {', '.join(sorted(others[port]))}")
            if reasons:
                clashes.append({"service": service["service"], "host_port": port, "why": reasons})
    return clashes


def main():
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    compose = compose_facts(root)
    stateful = [
        {"file": c["file"], "service": name, "kind": classify(s["image"]), "image": s["image"],
         "container_name": s["container_name"], "ports": s["ports"]}
        for c in compose for name, s in c["services"].items() if classify(s["image"])
    ]
    fixed = [
        {"file": c["file"], "service": name, "container_name": s["container_name"],
         "published_ports": [p for p in s["ports"] if re.match(r"^[\d.:]*\d+:\d+", p)]}
        for c in compose for name, s in c["services"].items()
        if s["container_name"] or any(re.match(r"^[\d.:]*\d+:\d+", p) for p in s["ports"])
    ]
    seeds = sorted(rel(root, p) for p in walk(root) if re.search(r"seed", p.name, re.I) and p.suffix in CODE | {".sql"})[:15]
    contract = root / "scripts" / "worktree" / "config.env"
    report = {
        "root": str(root),
        "git": git_facts(root),
        "task_runners": task_runner(root),
        "runtimes": runtimes(root),
        "db_drivers": db_drivers(root),
        "compose": printable_compose(compose),
        "stateful_services": stateful,
        "fixed_names_and_ports": fixed,
        "host_port_clashes": host_port_clashes(root, stateful, compose),
        "env_files": env_facts(root),
        # Untracked env files live in the main checkout only; a worktree starts with the examples.
        "main_checkout_env_files": main_env(root),
        "env_filters": env_filters(root),
        "migrations": migrations(root),
        "seed_files": seeds,
        "tests": tests(root),
        "git_hooks": git_hooks(root),
        "routers": routers(root, compose),
        "worktree_adapters": adapters(root),
        "contract": {"exists": contract.exists(), "config": rel(root, contract) if contract.exists() else None},
    }
    json.dump(report, sys.stdout, indent=2, ensure_ascii=False)
    print()


if __name__ == "__main__":
    main()
