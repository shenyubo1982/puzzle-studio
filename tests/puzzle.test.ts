import test from "node:test";
import assert from "node:assert/strict";
import { state, type Manifest } from "../src/components/puzzle/model";
import { getCompleteBoardUrl } from "../src/components/puzzle/types";
import { readFileSync, existsSync } from "node:fs";
const m: Manifest = JSON.parse(
  readFileSync("public/demo-puzzle/manifest.json", "utf8"),
);
test("数字命名与通用整图", () => {
  assert.match(getCompleteBoardUrl(m, "/demo/"), /board_6_complete.webp$/);
  assert.equal(
    getCompleteBoardUrl(
      { ...m, boards: { ...m.boards, completeWebp: "full.webp" } },
      "/demo",
    ),
    "/demo/full.webp",
  );
});
test("任意组合、重复或越界不能提前抽奖", () => {
  const s = state(m, [3, 1, 3, 0, 8, 2], true);
  assert.deepEqual(
    s.pieces.map((p) => p.id),
    [1, 2, 3],
  );
  assert.equal(s.drawn, false);
});
test("集齐后可归档", () => assert.ok(state(m, [6, 5, 4, 3, 2, 1], true).drawn));
test("图层与热区完整", () => {
  for (const p of m.pieces) {
    assert.match(p.svgClipPath, /^M/);
    for (const f of [p.files.alignedLayerWebp, p.files.croppedShadowedWebp])
      assert.ok(existsSync("public/demo-puzzle/" + f));
  }
});
