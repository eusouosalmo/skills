#!/usr/bin/env node
// Worktree contract: setup | check | teardown | prune | template. See docs/worktrees.md.

import { execFileSync, spawnSync } from 'node:child_process';
import { existsSync, readdirSync, readFileSync, realpathSync, rmSync, statSync } from 'node:fs';
import { createServer } from 'node:net';
import { basename, dirname, join, relative, resolve } from 'node:path';
import { withAdmin } from './db.mjs';
import { writeEnv, writtenFiles } from './env.mjs';
import {
  checkoutKey,
  databaseName,
  inputsHash,
  parseEnv,
  parseMarker,
  pickSlot,
  slotPorts,
  takenSlots,
  templateMarker,
  templateName,
  templateWipMarker,
  wipName,
  withDatabase,
  worktreeId,
  worktreeMarker,
} from './lib.mjs';

const [verb, ...args] = process.argv.slice(2);
const flag = (name) => args.includes(name);

const log = (msg) => console.log(`[wt] ${msg}`);
function fail(msg) {
  console.error(`[wt] ${msg}`);
  process.exit(1);
}

const git = (...a) =>
  execFileSync('git', a, { encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] }).trim();
const samePath = (a, b) =>
  resolve(a) === resolve(b) ||
  (existsSync(a) && existsSync(b) && realpathSync(a) === realpathSync(b));

function run(command, { cwd = wtRoot, env = {} } = {}) {
  const r = spawnSync(command, {
    cwd,
    env: { ...process.env, ...env },
    shell: true,
    stdio: 'inherit',
  });
  if (r.status !== 0) fail(`command failed (${r.status}): ${command}`);
}

// ---------- context ----------

const wtRoot = git('rev-parse', '--show-toplevel');
const mainRoot = dirname(git('rev-parse', '--path-format=absolute', '--git-common-dir'));
const isMain = samePath(wtRoot, mainRoot);
const checkout = checkoutKey(realpathSync(mainRoot));

const raw = parseEnv(readFileSync(join(wtRoot, 'scripts/worktree/config.env'), 'utf8'));
const words = (v) => (v ?? '').split(/\s+/).filter(Boolean);
const config = {
  prefix: raw.WT_PREFIX,
  folderPrefix: raw.WT_FOLDER_PREFIX ?? '',
  adminEnvFiles: words(raw.WT_DB_ADMIN_ENV),
  startServer: raw.WT_DB_START,
  templateInputs: words(raw.WT_TEMPLATE_INPUTS),
  migrate: raw.WT_MIGRATE,
  seed: raw.WT_SEED,
  install: raw.WT_INSTALL,
  build: raw.WT_BUILD,
  stateEnv: raw.WT_STATE_ENV,
  depsDir: raw.WT_NODE_DEPS_DIR || '.',
  remote: raw.WT_REMOTE || 'origin',
  routerLabelEnv: raw.WT_ROUTER_LABEL_ENV,
  ports: {
    base: Number(raw.WT_PORT_BASE),
    slots: Number(raw.WT_PORT_SLOTS),
    block: Number(raw.WT_PORT_BLOCK),
    names: words(raw.WT_PORT_NAMES),
  },
};

const idOf = (path) => worktreeId(basename(path), config.folderPrefix);
const stateOf = (path) => {
  const file = join(path, config.stateEnv);
  return existsSync(file) ? parseEnv(readFileSync(file, 'utf8')) : {};
};

/** Every linked worktree git knows about, folders that are missing right now included. */
function linkedWorktrees() {
  return git('worktree', 'list', '--porcelain')
    .split('\n\n')
    .map((block) => block.match(/^worktree (.+)$/m)?.[1])
    .filter((path) => path && !samePath(path, mainRoot))
    .map((path) => ({ path, id: idOf(path).id, state: stateOf(path) }));
}

function adminUrl() {
  for (const rel of config.adminEnvFiles) {
    const file = join(mainRoot, rel);
    const url = existsSync(file) && parseEnv(readFileSync(file, 'utf8')).DATABASE_URL;
    if (url) return withDatabase(url, 'postgres');
  }
  fail(`no DATABASE_URL in ${config.adminEnvFiles.join(' or ')} of the main checkout`);
}

const admin = (fn) =>
  withAdmin(
    {
      depsDir: join(wtRoot, config.depsDir),
      url: adminUrl(),
      lockKey: `worktree-ready:${config.prefix}`,
      startServer: () => {
        log('starting the shared database server');
        run(config.startServer, { cwd: mainRoot });
      },
    },
    fn
  ).catch((error) => fail(error.message));

// ---------- template ----------

function templateInputs() {
  const files = [];
  const walk = (abs) => {
    if (statSync(abs).isDirectory()) for (const name of readdirSync(abs)) walk(join(abs, name));
    else files.push({ path: relative(wtRoot, abs), content: readFileSync(abs) });
  };
  for (const rel of config.templateInputs) walk(join(wtRoot, rel));
  return files;
}

/** Name of the template for this code and this server's major version. */
async function currentTemplate(db) {
  const major = String(Math.floor(Number(await db.serverVersion()) / 10000));
  const hash = inputsHash([...templateInputs(), { path: '<postgres major>', content: major }]);
  return templateName(config.prefix, hash);
}

/** Drops a leftover _wip only when the contract made it (or a crash came before its marker). */
async function dropLeftover(db, name, markers) {
  const leftover = await db.find(name);
  if (!leftover) return;
  if (leftover.comment && !markers.includes(leftover.comment)) {
    fail(`${name} exists but was not created by this contract`);
  }
  await db.drop(name);
}

async function ensureTemplate(db, { rebuild = false } = {}) {
  const tpl = await currentTemplate(db);
  const existing = await db.find(tpl);
  if (existing && parseMarker(config.prefix, existing.comment)?.kind !== 'template') {
    fail(`${tpl} exists but was not created by this contract`);
  }
  if (existing && existing.isTemplate && !rebuild) return tpl;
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
async function prune(db) {
  const live = linkedWorktrees();
  const liveIds = new Set(live.flatMap((w) => [w.id, w.state.WT_ID].filter(Boolean)));
  const keep = new Set([await currentTemplate(db), ...live.map((w) => w.state.WT_TEMPLATE)]);
  const dropped = [];
  for (const d of await db.list()) {
    const m = parseMarker(config.prefix, d.comment);
    const ours = m?.kind === 'worktree' && m.checkout === checkout;
    // We hold the server-wide lock, so any _wip left is from a run that died.
    const gone =
      (ours && (!liveIds.has(m.id) || d.name.endsWith('_wip'))) ||
      (m?.kind === 'template' && !keep.has(d.name)) ||
      m?.kind === 'template-wip';
    if (gone) {
      await db.drop(d.name);
      dropped.push(d.name);
    }
  }
  log(dropped.length ? `pruned ${dropped.join(', ')}` : 'nothing to prune');
}

// ---------- ports ----------

function portFree(port) {
  return new Promise((done) => {
    const server = createServer();
    server.once('error', () => done(false));
    server.listen(port, () => server.close(() => done(true)));
  });
}

async function choosePorts(id, others, state) {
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

async function setup() {
  if (isMain) fail('setup runs in a linked worktree; the main checkout keeps its own env');
  const { id, host } = idOf(wtRoot);
  const others = linkedWorktrees().filter((w) => !samePath(w.path, wtRoot));

  if (!flag('--skip-install')) {
    if (config.install) run(config.install);
    if (config.build) run(config.build);
  }

  const name = databaseName(config.prefix, id);
  const marker = worktreeMarker(config.prefix, checkout, id);
  const state = stateOf(wtRoot);
  const tpl = await admin(async (db) => {
    // Inside the lock, so two setups of same-id folders cannot race past it.
    const twin = others.find((w) => w.id === id);
    if (twin) fail(`worktree ${twin.path} has the same id "${id}"; rename one of the folders`);
    if (state.WT_ID && state.WT_ID !== id) {
      log(
        `${config.stateEnv} records id "${state.WT_ID}" (copied from another worktree?): rewriting it`
      );
    }

    await prune(db);
    const current = await ensureTemplate(db);
    const existing = await db.find(name);
    if (existing && existing.comment !== marker) {
      fail(`database ${name} exists but was not created for this worktree`);
    }
    if (!existing) {
      log(`creating ${name} from ${current}`);
      // Cloned under a _wip name and renamed once marked, so a crash never leaves an unmarked database.
      const wip = wipName(name);
      await dropLeftover(db, wip, [marker]);
      await db.create(wip, { template: current, marker });
      await db.rename(wip, name);
    } else if (state.WT_TEMPLATE !== current) {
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
      // A local router's worktree label (portless: PORTLESS_PREFIX) follows the worktree id.
      ...(config.routerLabelEnv ? { [config.routerLabelEnv]: host } : {}),
    },
  });
  log(`ready: database ${name}, api ${urls.api}, web ${urls.web}`);
}

function checkReasons() {
  const reasons = [];
  if (git('status', '--porcelain')) reasons.push('uncommitted changes');
  const branch = git('rev-parse', '--abbrev-ref', 'HEAD');
  if (branch === 'HEAD') {
    reasons.push('detached HEAD: commits here belong to no branch');
    return reasons;
  }
  // Compare with the branch's own remote copy: a branch made from origin/main tracks origin/main.
  const remote = `${config.remote}/${branch}`;
  let pushed = true;
  try {
    git('rev-parse', '--verify', '--quiet', `refs/remotes/${remote}`);
  } catch {
    pushed = false;
    reasons.push(`branch ${branch} was never pushed`);
  }
  if (pushed && Number(git('rev-list', '--count', `${remote}..HEAD`)) > 0) {
    reasons.push(`branch ${branch} has commits not pushed to ${remote}`);
  }
  const pr = spawnSync(
    'gh',
    ['pr', 'list', '--head', branch, '--state', 'all', '--json', 'number'],
    {
      cwd: wtRoot,
      encoding: 'utf8',
    }
  );
  if (pr.status !== 0) reasons.push('could not ask GitHub for a PR (gh missing or not logged in)');
  else if (JSON.parse(pr.stdout).length === 0) reasons.push(`branch ${branch} has no PR`);
  return reasons;
}

function check() {
  if (isMain) fail('check runs in a linked worktree');
  const reasons = checkReasons();
  if (reasons.length) fail(`not safe to remove:\n  - ${reasons.join('\n  - ')}`);
  log('safe to remove: committed, pushed, PR exists');
}

async function teardown() {
  if (isMain) fail('teardown runs in a linked worktree');
  if (!flag('--force')) {
    const reasons = checkReasons();
    if (reasons.length) {
      fail(`not safe to remove (use --force to discard):\n  - ${reasons.join('\n  - ')}`);
    }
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
  log('teardown done; remove the worktree with: git worktree remove <path>');
}

async function template() {
  const tpl = await admin((db) => ensureTemplate(db, { rebuild: flag('--rebuild') }));
  log(`template ready: ${tpl}`);
}

const verbs = { setup, check, teardown, prune: () => admin(prune), template };
if (!verbs[verb]) {
  fail(`usage: wt.mjs <${Object.keys(verbs).join('|')}> [--force] [--rebuild] [--skip-install]`);
}
await verbs[verb]();
