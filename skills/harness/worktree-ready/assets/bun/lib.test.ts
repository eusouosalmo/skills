// Fixed cases of the worktree contract's rules: references/test-vectors.json, so these
// scripts compute the same names, markers, hashes and slots as every other port of the contract.
import { describe, expect, test } from "bun:test";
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
} from "./lib";

describe("worktreeId", () => {
  test.each([
    ["wt-f5-filtro", "wt-", "f5-filtro", "f5_filtro"],
    ["WT_Notes Importação", "wt-", "wt-notes-importa-o", "wt_notes_importa_o"],
    ["app.wt-PROJ-205", "app.wt-", "proj-205", "proj_205"],
    ["wt-123", "wt-", "w123", "w123"],
    [
      "wt-research-competitor-imports-exports-v2",
      "wt-",
      "research-competitor-i-d1ec74b5",
      "research_competitor_i_d1ec74b5",
    ],
    ["feature/login", "", "feature-login", "feature_login"],
  ])("%s", (folder, prefix, host, id) => {
    expect(worktreeId(folder, prefix)).toEqual({ host, id });
  });

  test("refuses a name with nothing left", () => {
    expect(() => worktreeId("wt-", "wt-")).toThrow();
  });
});

test("database and template names, with the 63-byte limit", () => {
  expect(databaseName("shop", "f5_filtro")).toBe("shop_wt_f5_filtro");
  expect(templateName("shop", "0123456789abcdef")).toBe("shop_tpl_0123456789abcdef");
  expect(() => databaseName("x".repeat(50), "y".repeat(20))).toThrow("longer than 63 bytes");
});

test("checkoutKey separates clones", () => {
  expect(checkoutKey("/home/u/dev/shop")).toBe("1a5293be");
  expect(checkoutKey("/home/u/dev/shop-2")).toBe("306d5088");
});

test("markers say who made a database", () => {
  expect(templateMarker("shop")).toBe("worktree-ready:shop:template");
  expect(templateWipMarker("shop")).toBe("worktree-ready:shop:template-wip");
  expect(worktreeMarker("shop", "a1b2c3d4", "f5_filtro")).toBe(
    "worktree-ready:shop:a1b2c3d4:f5_filtro",
  );
  expect(parseMarker("shop", "worktree-ready:shop:a1b2c3d4:f5_filtro")).toEqual({
    kind: "worktree",
    checkout: "a1b2c3d4",
    id: "f5_filtro",
  });
  expect(parseMarker("shop", templateMarker("shop"))).toEqual({ kind: "template" });
  expect(parseMarker("shop", templateWipMarker("shop"))).toEqual({ kind: "template-wip" });
  expect(parseMarker("shop", "something else")).toBeNull();
  expect(parseMarker("shop", null)).toBeNull();
  expect(parseMarker("shop", worktreeMarker("other", "a1b2c3d4", "x"))).toBeNull();
  // A worktree named "template" is never read as the template.
  expect(parseMarker("shop", worktreeMarker("shop", "a1b2c3d4", "template"))?.kind).toBe(
    "worktree",
  );
});

test("inputsHash ignores order and changes with content", () => {
  const files = [
    { path: "m/0001.sql", content: "create table a();" },
    { path: "m/0002.sql", content: "create table b();" },
    { path: "<postgres major>", content: "16" },
  ];
  expect(inputsHash(files)).toBe("6506bb8fac5d22e6");
  expect(inputsHash([...files].reverse())).toBe("6506bb8fac5d22e6");
  expect(inputsHash([...files.slice(0, 2), { path: "<postgres major>", content: "17" }])).not.toBe(
    "6506bb8fac5d22e6",
  );
});

test("slots: start, taken, busy, ports", async () => {
  expect(startSlot("f5_filtro", 50)).toBe(12);
  expect(startSlot("verify_b", 50)).toBe(10);
  expect(startSlot("worktree_isolation", 50)).toBe(41);
  expect(
    await pickSlot({
      id: "f5_filtro",
      slots: 5,
      taken: new Set([2]),
      isFree: async (s) => s !== 3,
    }),
  ).toBe(4);
  await expect(
    pickSlot({ id: "x", slots: 2, taken: new Set(), isFree: async () => false }),
  ).rejects.toThrow();
  expect(slotPorts(6, 4010, 10, ["backend", "frontend"])).toEqual({
    backend: 4070,
    frontend: 4071,
  });
  expect(() => slotPorts(3000, 4010, 10, ["backend"])).toThrow();
});

test("takenSlots ignores a slot recorded by a copied state env", () => {
  const taken = takenSlots([
    { id: "a", state: { WT_ID: "a", WT_SLOT: "3" } },
    { id: "b", state: { WT_ID: "a", WT_SLOT: "3" } },
    { id: "c", state: { WT_ID: "c", WT_SLOT: "0" } },
    { id: "d", state: {} },
  ]);
  expect([...taken].sort()).toEqual([0, 3]);
});

test("parseEnv reads values, quotes and comments", () => {
  expect(parseEnv('# c\nA=1\nexport B="two words"\nC=3 # note\n\nD=')).toEqual({
    A: "1",
    B: "two words",
    C: "3",
    D: "",
  });
});

test("setEnv replaces in place, removes null keys and appends new ones", () => {
  const before = "# head\nPORT=3000\nCOOKIE_DOMAIN=localhost\nSECRET=x\n";
  expect(setEnv(before, { PORT: "4070", COOKIE_DOMAIN: null, WT_ID: "f5_filtro" })).toBe(
    "# head\nPORT=4070\nSECRET=x\n\n# worktree (written by scripts/worktree)\nWT_ID=f5_filtro\n",
  );
  const again = setEnv(setEnv(before, { WT_ID: "a" }), { WT_ID: "b" });
  expect(parseEnv(again).WT_ID).toBe("b");
  expect(again.match(/WT_ID/g)?.length).toBe(1);
});

test("withDatabase keeps server and credentials", () => {
  expect(withDatabase("postgres://u:p@localhost:5432/shop_dev", "postgres")).toBe(
    "postgres://u:p@localhost:5432/postgres",
  );
});

test("prunable: the test vectors' cases", () => {
  const base = {
    prefix: "shop",
    checkout: "a1b2c3d4",
    liveIds: new Set(["feature_wip", "feature"]),
    keepTemplates: new Set(["shop_tpl_1"]),
  };
  const long = "x".repeat(60);
  const cases: [string, string | null, boolean][] = [
    ["shop_wt_feature_wip", worktreeMarker("shop", "a1b2c3d4", "feature_wip"), false],
    ["shop_wt_feature_wip", worktreeMarker("shop", "a1b2c3d4", "feature"), true],
    ["shop_wt_gone", worktreeMarker("shop", "a1b2c3d4", "gone"), true],
    ["shop_wt_gone", worktreeMarker("shop", "ffffffff", "gone"), false],
    ["shop_dev", null, false],
    ["shop_tpl_1", templateMarker("shop"), false],
    ["shop_tpl_0", templateMarker("shop"), true],
    ["shop_tpl_1_wip", templateWipMarker("shop"), true],
    // An id near the 63-byte limit (a database from an older version) never makes prune throw.
    [`shop_wt_${long}`, worktreeMarker("shop", "a1b2c3d4", long), true],
  ];
  for (const [name, comment, out] of cases) {
    expect(prunable({ ...base, database: { name, comment } })).toBe(out);
  }
});
