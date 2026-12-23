import { chromium } from "playwright";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
const host = process.env.STUDIO_URL || "http://127.0.0.1:5173";
const browser = await chromium.launch({ channel: "chrome" });
try {
  for (const width of [1440, 390]) {
    const page = await browser.newPage({ viewport: { width, height: 844 } });
    page.setDefaultTimeout(6000);
    page.on("pageerror", (e) => console.error(e.message));
    await page.goto(host);
    const check = async (tab) => {
      await page.locator(".phone:visible").waitFor();
      const info = await page.evaluate(() => ({
        width: document.documentElement.scrollWidth,
        small: [...document.querySelectorAll("button,.pzb-hit-path,a")]
          .filter((el) => {
            const r = el.getBoundingClientRect();
            return r.width && (r.width < 43.99 || r.height < 43.99);
          })
          .map((el) => el.outerHTML.slice(0, 48)),
      }));
      console.log(width, tab, info);
      assert.equal(info.width, width);
      assert.deepEqual(info.small, []);
    };
    await check("demo");
    await page.locator(".pzb-hit-path:visible").first().click();
    await page.locator(".pzm-cta").click();
    assert.equal(
      await page.locator(".phone:visible .pzb-layer.lit").count(),
      4,
    );
    await page.getByText("全部点亮", { exact: true }).click();
    await page.getByText("去抽奖", { exact: true }).click();
    await page.locator(".pzm-cta").click();
    await page.getByText("收下奖品并标记已抽奖").click();
    await page.locator(".pzb-stamp-overlay").waitFor();
    await page.getByText("整图", { exact: true }).click();
    await page.locator(".phone .pzb-drawn.show").waitFor();
    await page.locator("nav button").last().click();
    await check("studio");
    await page
      .locator("input[type=file]")
      .setInputFiles("public/demo-puzzle/source.jpg");
    await page.locator(".crop img").waitFor();
    if (width === 390 && !process.env.RESULT_BASE) {
      await page.getByText("2×2", { exact: true }).click();
      await page.getByText("开始拆图", { exact: true }).click();
      await page
        .locator("a[download][href]")
        .first()
        .waitFor({ timeout: 190000 });
      await page.waitForFunction(
        () =>
          document.querySelectorAll(".columns .panel .phone .pzb-hit-path")
            .length === 4,
      );
      await check("2x2 cropped");
    }
    await page.close();
  }
  const base =
    process.env.RESULT_BASE ||
    (await (async () => {
      const r = await fetch(host + "/api/split", {
        method: "POST",
        headers: { "X-Studio": "1" },
        body: readFileSync("public/demo-puzzle/source.jpg"),
      });
      console.log("POST /api/split", r.status);
      assert.equal(r.status, 200);
      return (await r.json()).base;
    })());
  for (const f of ["light.zip", "full.zip", "preview.html"]) {
    const res = await fetch(host + base + f);
    assert.equal(res.status, 200);
    const data = Buffer.from(await res.arrayBuffer());
    if (f.endsWith("zip"))
      execFileSync(
        "python3",
        [
          "-c",
          `import sys,zipfile,io,json
z=zipfile.ZipFile(io.BytesIO(sys.stdin.buffer.read()))
assert z.testzip() is None
names=z.namelist()
m=json.loads(z.read(next(n for n in names if n.endswith('manifest.json'))))
assert len(m['pieces'])==6
assert any(n.endswith('layer_piece_01.${f === "light.zip" ? "webp" : "png"}') for n in names)`,
        ],
        { input: data },
      );
    else {
      const page = await browser.newPage();

      await page.context().setOffline(true);
      await page.setContent(data.toString());
      assert.ok(
        await page.evaluate(() =>
          Array.from(document.images).some(
            (i) => i.naturalWidth > 0 && i.src.startsWith("data:"),
          ),
        ),
      );
    }
    console.log("GET", f, res.status, data.length, "OK");
  }
} finally {
  await browser.close();
}
