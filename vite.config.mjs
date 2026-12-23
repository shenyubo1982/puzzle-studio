import { execFile } from "node:child_process";
import { randomUUID } from "node:crypto";
import { promisify } from "node:util";
import { mkdir, writeFile, readFile, rename } from "node:fs/promises";
import { existsSync } from "node:fs";
const python = existsSync(".venv/bin/python") ? ".venv/bin/python" : "python3";
let busy = false;
export default {
  server: {
    host: "127.0.0.1",
    cors: false,
    watch: { ignored: ["**/.jobs/**", "**/.venv/**"] },
    fs: {
      deny: [
        "**/.jobs/**",
        "**/.venv/**",
        ".env",
        ".env.*",
        "*.{crt,pem}",
        "**/.git/**",
      ],
    },
  },
  plugins: [
    {
      name: "studio",
      configureServer(server) {
        server.middlewares.use("/api", async (req, res) => {
          const url = new URL(req.url, "http://localhost"),
            path = url.pathname;
          res.setHeader("X-Content-Type-Options", "nosniff");
          const reply = (code, data) => {
            res.writeHead(code, { "Content-Type": "application/json" });
            res.end(JSON.stringify(data));
          };
          if (
            req.headers.origin &&
            req.headers.origin !== "http://" + req.headers.host
          )
            return reply(403, {});
          if (
            req.method === "GET" &&
            /^\/[a-f0-9-]{36}\/(manifest\.json|(?:light|full)\.zip|preview\.html|assets\/[a-zA-Z0-9_/]+\.(webp|svg|png))$/.test(
              path,
            )
          ) {
            try {
              const data = await readFile(".jobs" + path);
              const ext = path.split(".").pop();
              if (["html", "zip"].includes(ext))
                res.setHeader(
                  "Content-Disposition",
                  'attachment; filename="' + path.split("/").pop() + '"',
                );
              res.setHeader(
                "Content-Type",
                {
                  html: "text/html",
                  zip: "application/zip",
                  webp: "image/webp",
                  svg: "image/svg+xml",
                  png: "image/png",
                  json: "application/json",
                }[ext],
              );
              res.end(data);
            } catch {
              reply(404, {});
            }
            return;
          }
          if (
            req.method !== "POST" ||
            path !== "/split" ||
            req.headers["x-studio"] !== "1"
          )
            return reply(400, {});
          if (busy) return reply(409, { error: "正在处理另一张图" });
          busy = true;
          try {
            const options = Object.fromEntries(url.searchParams),
              {
                cols = "3",
                rows = "2",
                title = "萌羊迎客",
                stamp = "已抽奖",
                top = "幸运时刻",
                accent = "#F47B2B",
                drawn,
              } = options;
            if (
              ![cols, rows].every((n) => /^[1-5]$/.test(n)) ||
              !/^#[\da-f]{6}$/i.test(accent) ||
              ![title, stamp, top].every((s) =>
                /^[\p{L}\p{N} ‌·，。！、～_-]{1,32}$/u.test(s),
              )
            )
              throw Error("参数无效");
            let chunks = [],
              size = 0;
            for await (const chunk of req) {
              size += chunk.length;
              if (size > 20971520) throw Error("图片超过20MB");
              chunks.push(chunk);
            }
            const id = randomUUID(),
              dir = ".jobs/" + id;
            await mkdir(dir, { recursive: true });
            await writeFile(dir + "/input", Buffer.concat(chunks));
            const run = promisify(execFile);
            await run(
              python,
              [
                "-c",
                'from PIL import Image; im=Image.open("input"); assert im.format in ("JPEG","PNG","WEBP") and im.width*im.height<=40000000; im.verify()',
              ],
              { cwd: dir },
            );
            await run(
              python,
              [
                "scripts/split_puzzle.py",
                "--image",
                dir + "/input",
                "--out",
                dir,
                "--cols",
                cols,
                "--rows",
                rows,
                "--title=" + title,
                "--accent",
                accent,
                "--stamp-text=" + stamp,
                "--stamp-top=" + top,
                ...(drawn === "0" ? ["--no-drawn"] : []),
              ],
              { timeout: 300000 },
            );
            for (const [src, dst] of Object.entries({
              "交付包/assets": "assets",
              "交付包/manifest.json": "manifest.json",
              "完整交付包-全量版.zip": "full.zip",
              "完整交付包-轻量WebP版.zip": "light.zip",
              "研发交付单-在线分享版.html": "preview.html",
            }))
              await rename(dir + "/" + src, dir + "/" + dst);
            reply(200, { base: "/api/" + id + "/" });
          } catch (e) {
            console.error(e.message);
            reply(422, {
              error:
                "请检查图片、标题和印章文字，仅支持中英文、数字及常用中文标点。",
            });
          } finally {
            busy = false;
          }
        });
      },
    },
  ],
};
