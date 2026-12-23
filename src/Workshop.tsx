import { useState, useEffect } from "react";
import Cropper, { type Area } from "react-easy-crop";
import { Upload, Download, Scissors } from "lucide-react";
import { Demo, type Pack } from "./Demo";
export function Workshop({ demo }: { demo: Pack }) {
  const [image, src] = useState(""),
    [crop, move] = useState({ x: 0, y: 0 }),
    [area, box] = useState<Area>(),
    [zoom, scale] = useState(1),
    [grid, preset] = useState("3×2"),
    [cols, col] = useState("3"),
    [rows, row] = useState("2"),
    [title, name] = useState("萌羊迎客"),
    [drawn, enable] = useState(true),
    [stamp, label] = useState("已抽奖"),
    [top, subtitle] = useState("幸运时刻"),
    [accent, color] = useState("#F47B2B"),
    [pack, result] = useState<Pack>(),
    [busy, wait] = useState(false),
    [error, warn] = useState("");
  useEffect(() => () => URL.revokeObjectURL(image), [image]);
  function file(f?: File) {
    if (!f || !["image/png", "image/jpeg", "image/webp"].includes(f.type))
      return warn("请选择 JPG、PNG 或 WebP");
    warn("");
    result(undefined);
    scale(1);
    move({ x: 0, y: 0 });
    box(undefined);
    src(URL.createObjectURL(f));
  }
  async function generate() {
    if (!area) return;
    wait(true);
    warn("");
    result(undefined);
    try {
      const im = new Image();
      im.src = image;
      await im.decode();
      const c = document.createElement("canvas");
      c.width = c.height = 1200;
      const ctx = c.getContext("2d")!;
      ctx.fillStyle = "white";
      ctx.fillRect(0, 0, 1200, 1200);
      ctx.drawImage(
        im,
        area.x,
        area.y,
        area.width,
        area.height,
        0,
        0,
        1200,
        1200,
      );
      const body = await new Promise<Blob | null>((resolve) =>
        c.toBlob(resolve),
      );
      const res = await fetch(
        "/api/split?" +
          new URLSearchParams({
            cols,
            rows,
            title: title.trim() || "拼图活动",
            stamp: stamp.trim() || "已抽奖",
            top: top.trim() || "幸运时刻",
            accent,
            drawn: drawn ? "1" : "0",
          }),
        { method: "POST", body, headers: { "X-Studio": "1" } },
      );
      const { base, error } = await res.json();
      if (!res.ok) throw Error(error);
      const manifest = await (await fetch(base + "manifest.json")).json();
      result({ manifest, base });
    } catch (e) {
      warn(String(e));
    } finally {
      wait(false);
    }
  }
  return (
    <div className="columns">
      <section className="panel">
        <h2>
          <Scissors />
          原图拆拼图
        </h2>
        <fieldset disabled={busy} onChange={() => result(undefined)}>
          <div
            className="drop"
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              if (!busy) file(e.dataTransfer.files[0]);
            }}
          >
            {image && (
              <div
                className="crop"
                style={{ pointerEvents: busy ? "none" : "auto" }}
              >
                <Cropper
                  image={image}
                  crop={crop}
                  zoom={zoom}
                  aspect={1}
                  onCropChange={move}
                  onZoomChange={scale}
                  onInteractionStart={() => result(undefined)}
                  onCropComplete={(_, a) => box(a)}
                />
              </div>
            )}
            <label>
              <Upload />
              {image ? "更换图片" : "点击选择或拖入 JPG / PNG / WebP"}
              <input
                hidden
                type="file"
                accept="image/jpeg,image/png,image/webp"
                onChange={(e) => file(e.target.files?.[0])}
              />
            </label>
          </div>
          {image && (
            <label>
              缩放
              <input
                type="range"
                min="1"
                max="3"
                step=".01"
                value={zoom}
                onChange={(e) => scale(+e.target.value)}
              />
            </label>
          )}
          <h3>拼图规格 · 列 × 行</h3>
          <div className="row">
            {["3×2", "2×3", "2×2", "3×3", "自定义"].map((k) => (
              <button
                aria-pressed={grid === k}
                key={k}
                onClick={() => {
                  preset(k);
                  result(undefined);
                  if (k.includes("×")) {
                    col(k[0]);
                    row(k[2]);
                  }
                }}
              >
                {k}
              </button>
            ))}
          </div>
          {grid === "自定义" && (
            <div className="row">
              {[cols, rows].map((n, i) => (
                <label key={i}>
                  {i ? "行" : "列"}
                  <select
                    value={n}
                    onChange={(e) => (i ? row : col)(e.target.value)}
                  >
                    {[1, 2, 3, 4, 5].map((v) => (
                      <option key={v}>{v}</option>
                    ))}
                  </select>
                </label>
              ))}
            </div>
          )}
          <label>
            活动标题
            <input
              value={title}
              maxLength={16}
              onChange={(e) => name(e.target.value)}
            />
          </label>
          <div className="row">
            <label>
              抽奖印章
              <input
                type="checkbox"
                checked={drawn}
                onChange={(e) => enable(e.target.checked)}
              />
            </label>
            <label>
              强调色
              <input
                type="color"
                value={accent}
                onChange={(e) => color(e.target.value)}
              />
            </label>
          </div>
          {drawn && (
            <div className="row">
              <label>
                主文案
                <input
                  maxLength={5}
                  value={stamp}
                  onChange={(e) => label(e.target.value)}
                />
              </label>
              <label>
                副文案
                <input
                  maxLength={8}
                  value={top}
                  onChange={(e) => subtitle(e.target.value)}
                />
              </label>
            </div>
          )}
          <button
            className="primary"
            disabled={!area || busy}
            onClick={generate}
          >
            {busy ? "正在生成，请稍候…" : "开始拆图"}
          </button>
        </fieldset>
        {error && <p role="alert">{error}</p>}
        <div className="row">
          {["light.zip", "full.zip", "preview.html"].map((s, i) => (
            <a
              key={s}
              download
              aria-disabled={!pack}
              href={pack && pack.base + s}
            >
              <Download />
              {["轻量 WebP ZIP", "无损 PNG ZIP", "独立 HTML"][i]}
            </a>
          ))}
        </div>
      </section>
      <div>
        <Demo
          key={pack?.base ?? demo.base}
          pack={pack ?? demo}
          studio
          title={title}
          accent={accent}
        />
        {!pack && <p>当前为示例素材，拆图完成后自动更新。</p>}
      </div>
    </div>
  );
}
