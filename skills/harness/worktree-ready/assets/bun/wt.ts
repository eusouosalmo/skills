// Worktree contract: setup | check | teardown | prune | template. See docs/worktrees.md.
// Rules: the worktree-ready skill's contract (references/contract.md), ported to Bun.

import { execFileSync, spawnSync } from "node:child_process";
import { existsSync, readdirSync, readFileSync, realpathSync, rmSync, statSync } from "node:fs";
import { createServer } from "node:net";
import { basename, dirname, join, relative, resolve } from "node:path";
import { type Db, withAdmin } from "./db";
import { writeEnv, writtenFiles } from "./env";
import {
  checkoutKey,
  databaseName,
  inputsHash,
  type InputFile,
  parseEnv,
  parseMarker,
  pickSlot,
  prunable,
  slotPorts,
  takenSlots,
  templateMarker,
  templateName,
  templateWipMarker,
  wipName,
  withDatabase,
  worktreeId,
  worktreeMarker,
} from "./lib";

const [verb, ...args] = process.argv.slice(2);
const flag = (name: string): boolean => args.includes(name);

const log = (msg: string): void => console.log(`[wt] ${msg}`);
function fail(msg: string): never {
  console.error(`[wt] ${msg}`);
  process.exit(1);
}

const git = (...a: string[]): string =>
  execFileSync("git", a, { encoding: "utf8", stdio: ["ignore", "pipe", "pipe"] }).trim();
const samePath = (a: string, b: string): boolean =>
  resolve(a) === resolve(b) ||
  (existsSync(a) && existsSync(b) && realpathSync(a) === realpathSync(b));

function run(command: string, options: { cwd?: string; env?: Record<string, string> } = {}): void {
  const r = spawnSync(command, {
    cwd: options.cwd ?? wtRoot,
    env: { ...process.env, ...options.env },
    shell: true,
    stdio: "inherit",
  });
  if (r.status !== 0) fail(`command failed (${r.status}): ${command}`);
}

// ---------- context ----------

const wtRoot = git("rev-parse", "--show-toplevel");
const mainRoot = dirname(git("rev-parse", "--path-format=absolute", "--git-common-dir"));
const isMain = samePath(wtRoot, mainRoot);
const checkout = checkoutKey(realpathSync(mainRoot));

const raw = parseEnv(readFileSync(join(wtRoot, "scripts/worktree/config.env"), "utf8"));
const words = (v: string | undefined): string[] => (v ?? "").split(/\s+/).filter(Boolean);
const required = (key: string): string =>
  raw[key] || fail(`scripts/worktree/config.env has no ${key}`);
const config = {
  prefix: required("WT_PREFIX"),
  folderPrefix: raw.WT_FOLDER_PREFIX ?? "",
  adminEnvFiles: words(raw.WT_DB_ADMIN_ENV),
  startServer: required("WT_DB_START"),
  templateInputs: words(raw.WT_TEMPLATE_INPUTS),
  migrate: required("WT_MIGRATE"),
  seed: raw.WT_SEED,
  install: raw.WT_INSTALL,
  build: raw.WT_BUILD,
  stateEnv: required("WT_STATE_ENV"),
  remote: raw.WT_REMOTE || "origin",
  routerLabelEnv: raw.WT_ROUTER_LABEL_ENV,
  ports: {
    base: Number(required("WT_PORT_BASE")),
    slots: Number(required("WT_PORT_SLOTS")),
    block: Number(required("WT_PORT_BLOCK")),
    names: words(raw.WT_PORT_NAMES),
  },
};

type Linked = { path: string; id: string; state: Record<string, string> };

const idOf = (path: string) => worktreeId(basename(path), config.folderPrefix);
const stateOf = (path: string): Record<string, string> => {
  const file = join(path, config.stateEnv);
  return existsSync(file) ? parseEnv(readFileSync(file, "utf8")) : {};
};

/** Every linked worktree git knows about, folders that are missing right now included. */
function linkedWorktrees(): Linked[] {
  return git("worktree", "list", "--porcelain")
    .split("\n\n")
    .map((block) => block.match(/^worktree (.+)$/m)?.[1])
    .filter((path): path is string => Boolean(path) && !samePath(path as string, mainRoot))
    .map((path) => ({ path, id: idOf(path).id, state: stateOf(path) }));
}

function adminUrl(): string {
  for (const rel of config.adminEnvFiles) {
    const file = join(mainRoot, rel);
    const url = existsSync(file) ? parseEnv(readFileSync(file, "utf8")).DATABASE_URL : undefined;
    if (url) return withDatabase(url, "postgres");
  }
  return fail(`no DATABASE_URL in ${config.adminEnvFiles.join(" or ")} of the main checkout`);
}

const admin = <T>(fn: (db: Db) => Promise<T>): Promise<T> =>
  withAdmin(
    {
      url: adminUrl(),
      lockKey: `worktree-ready:${config.prefix}`,
      startServer: () => {
        log("starting the shared database server");
        run(config.startServer, { cwd: mainRoot });
      },
    },
    fn,
  ).catch((error: Error) => fail(error.message));

// ---------- template ----------

function templateInputs(): InputFile[] {
  const files: InputFile[] = [];
  const walk = (abs: string): void => {
    if (statSync(abs).isDirectory()) for (const name of readdirSync(abs)) walk(join(abs, name));
    else files.push({ path: relative(wtRoot, abs), content: readFileSync(abs) });
  };
  for (const rel of config.templateInputs) walk(join(wtRoot, rel));
  return files;
}

/** Name of the template for this code and this server's major version. */
async function currentTemplate(db: Db): Promise<string> {
  const major = String(Math.floor(Number(await db.serverVersion()) / 10000));
  const hash = inputsHash([...templateInputs(), { path: "<postgres major>", content: major }]);
  return templateName(config.prefix, hash);
}

/** Drops a leftover _wip only when the contract made it (or a crash came before its marker). */
async function dropLeftover(db: Db, name: string, markers: string[]): Promise<void> {
  const leftover = await db.find(name);
  if (!leftover) return;
  if (leftover.comment && !markers.includes(leftover.comment)) {
    fail(`${name} exists but was not created by this contract`);
  }
  await db.drop(name);
}

async function ensureTemplate(db: Db, options: { rebuild?: boolean } = {}): Promise<string> {
  const tpl = await currentTemplate(db);
  const existing = await db.find(tpl);
  if (existing && parseMarker(config.prefix, existing.comment)?.kind !== "template") {
    fail(`${tpl} exists but was not created by this contract`);
  }
  if (existing && existing.isTemplate && !options.rebuild) return tpl;
  if (existing) await db.drop(tpl);

  const wip = wipName(tpl);
  log(`building template ${tpl}`);
  // A crash after the final marker leaves the _wip with the template marker: also ours.
  await dropLeftover(db, wip, [templateWipMarker(config.prefix), templateMarker(config.prefix)]);
  await db.create(wip, { marker: templateWipMarker(config.prefix) });
  const env = { DATABASE_URL: withDatabase(adminUrl(), wip) };
  run(config.migrate, { env });
  if (config.seed) run(config.seed, { env });
  // Final marker before the rename: a crash in between leaves a marked database prune can drop.
  await db.setMarker(wip, templateMarker(config.prefix));
  await db.rename(wip, tpl);
  await db.markTemplate(tpl);
  return tpl;
}

// ---------- prune ----------

/** Drops what this checkout made for worktrees that are gone, plus templates nobody records. */
async function prune(db: Db): Promise<void> {
  const live = linkedWorktrees();
  // Ids come from the folders git lists: a recorded WT_ID may be copied from another worktree.
  const liveIds = new Set(live.map((w) => w.id));
  const keepTemplates = new Set(
    [await currentTemplate(db), ...live.map((w) => w.state.WT_TEMPLATE)].filter((x): x is string =>
      Boolean(x),
    ),
  );
  const dropped: string[] = [];
  for (const database of await db.list()) {
    if (prunable({ prefix: config.prefix, checkout, liveIds, keepTemplates, database })) {
      await db.drop(database.name);
      dropped.push(database.name);
    }
  }
  log(dropped.length ? `pruned ${dropped.join(", ")}` : "nothing to prune");
}

// ---------- ports ----------

function portFree(port: number): Promise<boolean> {
  return new Promise((done) => {
    const server = createServer();
    server.once("error", () => done(false));
    server.listen(port, () => server.close(() => done(true)));
  });
}

async function choosePorts(id: string, others: Linked[], state: Record<string, string>) {
  const { base, slots, block, names } = config.ports;
  const taken = takenSlots(others);
  const recorded = state.WT_ID === id && state.WT_SLOT !== undefined ? Number(state.WT_SLOT) : null;
  const slot =
    recorded !== null && !taken.has(recorded)
      ? recorded
      : await pickSlot({
          id,
          slots,
          taken,
          isFree: async (s) => {
            for (const port of Object.values(slotPorts(s, base, block, names))) {
              if (!(await portFree(port))) return false;
            }
            return true;
          },
        });
  return { slot, ports: slotPorts(slot, base, block, names) };
}

// ---------- verbs ----------

async function setup(): Promise<void> {
  if (isMain) fail("setup runs in a linked worktree; the main checkout keeps its own env");
  const { id, host } = idOf(wtRoot);
  const others = linkedWorktrees().filter((w) => !samePath(w.path, wtRoot));

  if (!flag("--skip-install")) {
    if (config.install) run(config.install);
    if (config.build) run(config.build);
  }

  const name = databaseName(config.prefix, id);
  const marker = worktreeMarker(config.prefix, checkout, id);
  const state = stateOf(wtRoot);
  // A state env copied from another worktree records that worktree's template, not this one's.
  const recorded = state.WT_ID === id ? state : {};
  const tpl = await admin(async (db) => {
    // Inside the lock, so two setups of same-id folders cannot race past it.
    const twin = others.find((w) => w.id === id);
    if (twin) fail(`worktree ${twin.path} has the same id "${id}"; rename one of the folders`);
    if (state.WT_ID && state.WT_ID !== id) {
      log(
        `${config.stateEnv} records id "${state.WT_ID}" (copied from another worktree?): rewriting it`,
      );
    }

    await prune(db);
    const current = await ensureTemplate(db);
    const existing = await db.find(name);
    if (existing && existing.comment !== marker)
      fail(`database ${name} exists but was not created for this worktree`);
    if (!existing) {
      log(`creating ${name} from ${current}`);
      // Cloned under a _wip name and renamed once marked, so a crash never leaves an unmarked database.
      const wip = wipName(name);
      await dropLeftover(db, wip, [marker]);
      await db.create(wip, { template: current, marker });
      await db.rename(wip, name);
    } else if (recorded.WT_TEMPLATE !== current) {
      log(`${name} was made from another template: applying the missing migrations`);
      run(config.migrate, { env: { DATABASE_URL: withDatabase(adminUrl(), name) } });
    }
    return current;
  });

  const { slot, ports } = await choosePorts(id, others, state);
  const urls = writeEnv({
    mainRoot,
    wtRoot,
    host,
    ports,
    databaseUrl: withDatabase(adminUrl(), name),
    state: {
      WT_ID: id,
      WT_SLOT: String(slot),
      WT_TEMPLATE: tpl,
      ...(config.routerLabelEnv ? { [config.routerLabelEnv]: host } : {}),
    },
  });
  log(`ready: database ${name}, api ${urls.api}, site ${urls.web}`);
}

function checkReasons(): string[] {
  const reasons: string[] = [];
  if (git("status", "--porcelain")) reasons.push("uncommitted changes");
  const branch = git("rev-parse", "--abbrev-ref", "HEAD");
  if (branch === "HEAD") {
    reasons.push("detached HEAD: commits here belong to no branch");
    return reasons;
  }
  // Compare with the branch's own remote copy: a branch made from origin/main tracks origin/main.
  const remote = `${config.remote}/${branch}`;
  let pushed = true;
  try {
    git("rev-parse", "--verify", "--quiet", `refs/remotes/${remote}`);
  } catch {
    pushed = false;
    reasons.push(`branch ${branch} was never pushed`);
  }
  if (pushed && Number(git("rev-list", "--count", `${remote}..HEAD`)) > 0) {
    reasons.push(`branch ${branch} has commits not pushed to ${remote}`);
  }
  const pr = spawnSync(
    "gh",
    ["pr", "list", "--head", branch, "--state", "all", "--json", "number"],
    {
      cwd: wtRoot,
      encoding: "utf8",
    },
  );
  if (pr.status !== 0) reasons.push("could not ask GitHub for a PR (gh missing or not logged in)");
  else if ((JSON.parse(pr.stdout) as unknown[]).length === 0)
    reasons.push(`branch ${branch} has no PR`);
  return reasons;
}

function check(): void {
  if (isMain) fail("check runs in a linked worktree");
  const reasons = checkReasons();
  if (reasons.length) fail(`not safe to remove:\n  - ${reasons.join("\n  - ")}`);
  log("safe to remove: committed, pushed, PR exists");
}

async function teardown(): Promise<void> {
  if (isMain) fail("teardown runs in a linked worktree");
  if (!flag("--force")) {
    const reasons = checkReasons();
    if (reasons.length)
      fail(`not safe to remove (use --force to discard):\n  - ${reasons.join("\n  - ")}`);
  }
  const { id } = idOf(wtRoot);
  const name = databaseName(config.prefix, id);
  const marker = worktreeMarker(config.prefix, checkout, id);
  await admin(async (db) => {
    for (const candidate of [name, wipName(name)]) {
      const existing = await db.find(candidate);
      if (existing && existing.comment === marker) {
        await db.drop(candidate);
        log(`dropped ${candidate}`);
      }
    }
  });
  for (const rel of writtenFiles) rmSync(join(wtRoot, rel), { force: true });
  log("teardown done; remove the worktree with: git worktree remove <path>");
}

async function template(): Promise<void> {
  const tpl = await admin((db) => ensureTemplate(db, { rebuild: flag("--rebuild") }));
  log(`template ready: ${tpl}`);
}

const verbs: Record<string, () => Promise<void> | void> = {
  setup,
  check,
  teardown,
  prune: () => admin(prune),
  template,
};
const chosen = verb ? verbs[verb] : undefined;
if (!chosen)
  fail(
    `usage: bun scripts/worktree/wt.ts <${Object.keys(verbs).join("|")}> [--force] [--rebuild] [--skip-install]`,
  );
await chosen();
