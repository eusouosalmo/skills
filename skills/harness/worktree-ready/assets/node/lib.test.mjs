// Fixed cases for the worktree contract's rules. Run: node --test scripts/worktree/lib.test.mjs
// Ported to another runtime, the same cases come from the skill's references/test-vectors.json.
import assert from 'node:assert/strict';
import { test } from 'node:test'; // or the project's test runner (vitest, jest): same API
import {
  checkoutKey,
  databaseName,
  inputsHash,
  parseEnv,
  parseMarker,
  pickSlot,
  prunable,
  setEnv,
  slotPorts,
  startSlot,
  takenSlots,
  templateMarker,
  templateName,
  templateWipMarker,
  withDatabase,
  worktreeId,
  worktreeMarker,
} from './lib.mjs';

test('worktreeId strips the folder prefix and normalises', () => {
  assert.deepEqual(worktreeId('wt-f5-filtro', 'wt-'), { host: 'f5-filtro', id: 'f5_filtro' });
  assert.deepEqual(worktreeId('WT_Notes Importação', 'wt-'), {
    host: 'wt-notes-importa-o',
    id: 'wt_notes_importa_o',
  });
  assert.deepEqual(worktreeId('app.wt-PROJ-205', 'app.wt-'), { host: 'proj-205', id: 'proj_205' });
});

test('worktreeId never starts with a digit and caps long names with a hash', () => {
  assert.equal(worktreeId('wt-123', 'wt-').host, 'w123');
  const long = worktreeId('wt-research-competitor-imports-exports-v2', 'wt-');
  assert.equal(long.host.length, 30);
  assert.match(long.host, /^research-competitor-i-[0-9a-f]{8}$/);
  assert.notEqual(long.host, worktreeId('wt-research-competitor-imports-exports-v3', 'wt-').host);
});

test('worktreeId refuses a name with nothing left', () => {
  assert.throws(() => worktreeId('wt-', 'wt-'));
});

test('database and template names, with the 63-byte limit', () => {
  assert.equal(databaseName('shop', 'f5_filtro'), 'shop_wt_f5_filtro');
  assert.equal(templateName('shop', '0123456789abcdef'), 'shop_tpl_0123456789abcdef');
  assert.throws(() => databaseName('x'.repeat(50), 'y'.repeat(20)));
});

test('markers say who made a database', () => {
  assert.equal(templateMarker('shop'), 'worktree-ready:shop:template');
  assert.equal(templateWipMarker('shop'), 'worktree-ready:shop:template-wip');
  assert.equal(worktreeMarker('shop', 'a1b2c3d4', 'f5_filtro'), 'worktree-ready:shop:a1b2c3d4:f5_filtro');
  const marker = worktreeMarker('shop', 'a1b2c3d4', 'f5_filtro');
  assert.deepEqual(parseMarker('shop', marker), {
    kind: 'worktree',
    checkout: 'a1b2c3d4',
    id: 'f5_filtro',
  });
  assert.deepEqual(parseMarker('shop', templateMarker('shop')), { kind: 'template' });
  assert.deepEqual(parseMarker('shop', templateWipMarker('shop')), {
    kind: 'template-wip',
  });
  assert.equal(parseMarker('shop', 'something else'), null);
  assert.equal(parseMarker('shop', null), null);
  assert.equal(parseMarker('shop', worktreeMarker('other', 'a1b2c3d4', 'x')), null);
});

test('a worktree named template is never read as a template', () => {
  const { id } = worktreeId('wt-template', 'wt-');
  assert.equal(
    parseMarker('shop', worktreeMarker('shop', 'a1b2c3d4', id)).kind,
    'worktree'
  );
});

test('checkoutKey separates clones', () => {
  assert.match(checkoutKey('/home/u/dev/app'), /^[0-9a-f]{8}$/);
  assert.notEqual(checkoutKey('/home/u/dev/app'), checkoutKey('/home/u/dev/app-2'));
});

test('inputsHash ignores order and changes with content', () => {
  const a = { path: 'm/0001.sql', content: 'create table a();' };
  const b = { path: 'm/0002.sql', content: 'create table b();' };
  assert.equal(inputsHash([a, b]), inputsHash([b, a]));
  assert.equal(inputsHash([a, b]).length, 16);
  assert.notEqual(inputsHash([a, b]), inputsHash([a, { ...b, content: 'create table c();' }]));
  assert.match(inputsHash([a]), /^[0-9a-f]{16}$/);
});

test('startSlot is stable', () => {
  assert.equal(startSlot('f5_filtro', 50), startSlot('f5_filtro', 50));
  assert.ok(startSlot('f5_filtro', 50) < 50);
});

test('pickSlot skips taken and busy slots, wrapping around', async () => {
  const start = startSlot('f5_filtro', 5);
  const next = (start + 1) % 5;
  const after = (start + 2) % 5;
  const slot = await pickSlot({
    id: 'f5_filtro',
    slots: 5,
    taken: new Set([start]),
    isFree: async (s) => s !== next,
  });
  assert.equal(slot, after);
  await assert.rejects(
    pickSlot({ id: 'x', slots: 2, taken: new Set(), isFree: async () => false })
  );
});

test('takenSlots ignores a slot recorded by a copied state env', () => {
  const taken = takenSlots([
    { id: 'a', state: { WT_ID: 'a', WT_SLOT: '3' } },
    { id: 'b', state: { WT_ID: 'a', WT_SLOT: '3' } },
    { id: 'c', state: { WT_ID: 'c', WT_SLOT: '0' } },
    { id: 'd', state: {} },
  ]);
  assert.deepEqual([...taken].sort(), [0, 3]);
});

test('prunable: exact _wip names, this checkout only, live ids from folders', () => {
  const base = { prefix: 'shop', checkout: 'a1b2c3d4', liveIds: new Set(['feature_wip', 'feature']), keepTemplates: new Set(['shop_tpl_1']) };
  const db = (name, comment) => ({ ...base, database: { name, comment } });
  const mark = (id, checkout = 'a1b2c3d4') => worktreeMarker('shop', checkout, id);
  assert.equal(prunable(db('shop_wt_feature_wip', mark('feature_wip'))), false);
  assert.equal(prunable(db('shop_wt_feature_wip', mark('feature'))), true);
  assert.equal(prunable(db('shop_wt_gone', mark('gone'))), true);
  assert.equal(prunable(db('shop_wt_gone', mark('gone', 'ffffffff'))), false);
  assert.equal(prunable(db('shop_dev', null)), false);
  assert.equal(prunable(db('shop_tpl_1', templateMarker('shop'))), false);
  assert.equal(prunable(db('shop_tpl_0', templateMarker('shop'))), true);
  assert.equal(prunable(db('shop_tpl_1_wip', templateWipMarker('shop'))), true);
  // An id near the 63-byte limit (a database from an older version) never makes prune throw.
  const long = 'x'.repeat(60);
  assert.equal(prunable(db(`shop_wt_${long}`, mark(long))), true);
});

test('slotPorts gives one port per name and stays below the ephemeral range', () => {
  assert.deepEqual(slotPorts(6, 4010, 10, ['backend', 'frontend']), {
    backend: 4070,
    frontend: 4071,
  });
  assert.throws(() => slotPorts(3000, 4010, 10, ['backend']));
});

test('parseEnv reads values, quotes and comments', () => {
  assert.deepEqual(parseEnv('# c\nA=1\nexport B="two words"\nC=3 # note\n\nD='), {
    A: '1',
    B: 'two words',
    C: '3',
    D: '',
  });
});

test('setEnv replaces in place, removes null keys and appends new ones', () => {
  const before = '# head\nPORT=3000\nCOOKIE_DOMAIN=localhost\nSECRET=x\n';
  assert.equal(
    setEnv(before, { PORT: '4070', COOKIE_DOMAIN: null, WT_ID: 'f5_filtro' }),
    '# head\nPORT=4070\nSECRET=x\n\n# worktree (written by scripts/worktree)\nWT_ID=f5_filtro\n'
  );
  const again = setEnv(setEnv(before, { WT_ID: 'a' }), { WT_ID: 'b' });
  assert.equal(parseEnv(again).WT_ID, 'b');
  assert.equal(again.match(/WT_ID/g).length, 1);
});

test('withDatabase keeps server and credentials', () => {
  assert.equal(
    withDatabase('postgresql://u:p@localhost:5432/shop_dev', 'postgres'),
    'postgresql://u:p@localhost:5432/postgres'
  );
});
