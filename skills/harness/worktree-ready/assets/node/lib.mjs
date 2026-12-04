// Pure rules of the worktree contract: names, hashes, port slots, env files.
// No I/O here, so every rule is covered by lib.test.mjs with fixed cases.

import { createHash } from 'node:crypto';

const PG_NAME_MAX_BYTES = 63;
const HOST_MAX = 30;

const sha256 = (text) => createHash('sha256').update(text).digest('hex');

/**
 * Turns a worktree folder name into the id used in resource names.
 * `host` is the DNS-safe form (a-z, 0-9, -), `id` the SQL-safe form (a-z, 0-9, _).
 */
export function worktreeId(folderName, folderPrefix = '') {
  let base = folderName.toLowerCase();
  if (folderPrefix && base.startsWith(folderPrefix.toLowerCase())) {
    base = base.slice(folderPrefix.length);
  }
  let host = base
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/-+/g, '-')
    .replace(/^-|-$/g, '');
  if (!host) throw new Error(`cannot derive a worktree id from "${folderName}"`);
  if (/^[0-9]/.test(host)) host = `w${host}`;
  if (host.length > HOST_MAX) {
    const head = host.slice(0, HOST_MAX - 9).replace(/-+$/, '');
    host = `${head}-${sha256(folderName).slice(0, 8)}`;
  }
  return { host, id: host.replace(/-/g, '_') };
}

function checkPgName(name) {
  if (Buffer.byteLength(name, 'utf8') > PG_NAME_MAX_BYTES) {
    throw new Error(`database name "${name}" is longer than ${PG_NAME_MAX_BYTES} bytes`);
  }
  return name;
}

export const databaseName = (prefix, id) => checkPgName(`${prefix}_wt_${id}`);
export const templateName = (prefix, hash) => checkPgName(`${prefix}_tpl_${hash}`);
export const wipName = (template) => checkPgName(`${template}_wip`);
/** Short key of a checkout (its main folder), so two clones on one server never touch each other. */
export const checkoutKey = (mainRoot) => sha256(mainRoot).slice(0, 8);

/**
 * Markers written as the database comment. Every database the contract creates gets one, and
 * teardown and prune only drop databases whose marker they can read.
 * Templates are content-addressed, so any checkout may reuse them.
 */
export const templateMarker = (prefix) => `worktree-ready:${prefix}:template`;
export const templateWipMarker = (prefix) => `worktree-ready:${prefix}:template-wip`;
export const worktreeMarker = (prefix, checkout, id) =>
  `worktree-ready:${prefix}:${checkout}:${id}`;

/** What a marker says: null when the contract did not create the database. */
export function parseMarker(prefix, comment) {
  const head = `worktree-ready:${prefix}:`;
  if (!comment || !comment.startsWith(head)) return null;
  const rest = comment.slice(head.length).split(':');
  if (rest.length === 1 && rest[0] === 'template') return { kind: 'template' };
  if (rest.length === 1 && rest[0] === 'template-wip') return { kind: 'template-wip' };
  if (rest.length === 2 && rest[0] && rest[1])
    return { kind: 'worktree', checkout: rest[0], id: rest[1] };
  return null;
}

/**
 * Whether prune drops a database: this checkout's worktree databases whose worktree git no
 * longer lists, this checkout's worktree `_wip` leftovers, templates no live worktree records
 * and every template `_wip`. Prune holds the server-wide lock, so any `_wip` left is from a
 * run that died.
 */
export function prunable({ prefix, checkout, liveIds, keepTemplates, database }) {
  const m = parseMarker(prefix, database.comment);
  if (m?.kind === 'template-wip') return true;
  if (m?.kind === 'template') return !keepTemplates.has(database.name);
  if (m?.kind !== 'worktree' || m.checkout !== checkout) return false;
  // Compare with the exact _wip name: a worktree whose id ends in "_wip" is not a leftover.
  // Built unchecked: an id near the length limit must not make prune throw.
  return !liveIds.has(m.id) || database.name === `${prefix}_wt_${m.id}_wip`;
}

/**
 * Hash of everything that defines the template's content.
 * `files` is a list of { path, content }; order does not matter.
 */
export function inputsHash(files) {
  const h = createHash('sha256');
  for (const f of [...files].sort((a, b) => (a.path < b.path ? -1 : a.path > b.path ? 1 : 0))) {
    h.update(f.path).update('\0').update(f.content).update('\0');
  }
  return h.digest('hex').slice(0, 16);
}

/**
 * Slots other worktrees recorded for themselves. A state env copied from another worktree
 * (`WT_ID` differs from the folder's id) records someone else's slot, so it does not count.
 * `worktrees` is a list of { id, state }.
 */
export const takenSlots = (worktrees) =>
  new Set(
    worktrees
      .filter((w) => w.state.WT_ID === w.id && w.state.WT_SLOT !== undefined)
      .map((w) => Number(w.state.WT_SLOT))
  );

export const startSlot = (id, slots) => parseInt(sha256(id).slice(0, 8), 16) % slots;

/**
 * First slot from the id's hash that no other worktree recorded and whose ports are free.
 * `isFree(slot)` is injected so the probe stays testable.
 */
export async function pickSlot({ id, slots, taken, isFree }) {
  const start = startSlot(id, slots);
  for (let i = 0; i < slots; i++) {
    const slot = (start + i) % slots;
    if (taken.has(slot)) continue;
    if (await isFree(slot)) return slot;
  }
  throw new Error(`no free port slot left (${slots} slots)`);
}

export function slotPorts(slot, base, block, names) {
  const ports = {};
  names.forEach((name, i) => {
    ports[name] = base + slot * block + i;
  });
  const last = base + slot * block + names.length - 1;
  if (last >= 32768) throw new Error(`port ${last} would enter the ephemeral range`);
  return ports;
}

/** KEY=value lines; comments and blank lines are ignored, surrounding quotes dropped. */
export function parseEnv(text) {
  const out = {};
  for (const line of text.split('\n')) {
    const m = line.match(/^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$/);
    if (!m) continue;
    let value = m[2].trim();
    if (/^(['"]).*\1$/.test(value)) value = value.slice(1, -1);
    else value = value.replace(/\s+#.*$/, '');
    out[m[1]] = value;
  }
  return out;
}

/**
 * Rewrites keys in an env file, keeping order and comments.
 * A value of null removes the key; keys not present are appended under a marker.
 */
export function setEnv(text, updates) {
  const pending = new Map(Object.entries(updates));
  const lines = text.split('\n').flatMap((line) => {
    const m = line.match(/^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=/);
    if (!m || !pending.has(m[1])) return [line];
    const value = pending.get(m[1]);
    pending.delete(m[1]);
    return value === null ? [] : [`${m[1]}=${value}`];
  });
  const added = [...pending].filter(([, v]) => v !== null);
  while (lines.length && lines[lines.length - 1] === '') lines.pop();
  if (added.length) {
    lines.push('', '# worktree (written by scripts/worktree)');
    for (const [k, v] of added) lines.push(`${k}=${v}`);
  }
  return `${lines.join('\n')}\n`;
}

/** Same server and credentials, another database. */
export function withDatabase(url, database) {
  const u = new URL(url);
  u.pathname = `/${database}`;
  return u.toString();
}
