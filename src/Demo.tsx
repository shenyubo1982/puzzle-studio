import { useState, type CSSProperties } from "react";

import {
  SlidersHorizontal,
  Layers,
  RotateCcw,
  Copy,
  Check,
  Gift,
  MonitorSmartphone,
  ArrowRight,
} from "lucide-react";
import { PuzzleBoard } from "./components/puzzle/PuzzleBoard";
import { UnlockPieceModal } from "./components/puzzle/UnlockPieceModal";
import { LotteryModal } from "./components/puzzle/LotteryModal";
import { state, type Manifest, type Piece } from "./components/puzzle/model";

const tokens = {
  bg: "#FFF7EC",
  card: "#FFFFFF",
  border: "#F0DFC8",
  accent: "#F47B2B",
  button: "#D95E14",
  gold: "#E8B84B",
  mint: "#9AD1B8",
  stamp: "#B63E22",
  text: "#2E2018",
  secondary: "#7B6659",
  gray: "#B8BEC6",
};
export type Pack = { manifest: Manifest; base: string };
export function Demo({
  pack,
  studio = false,
  title = "萌羊迎客",
  accent = tokens.accent,
}: {
  pack: Pack;
  studio?: boolean;
  title?: string;
  accent?: string;
}) {
  const { manifest: m, base } = pack;
  const all = m.pieces.map((p) => p.id);
  const [lit, set] = useState<number[]>(studio ? [] : [1, 3, 5]),
    [hasDrawn, draw] = useState(false),
    [piece, open] = useState<Piece>(),
    [lottery, show] = useState(false),
    [numbered, num] = useState(true),
    [stamp, seal] = useState(true),
    [view, select] = useState("React 接入代码"),
    [copied, copy] = useState(false);
  const { full } = state(m, lit);
  const next = m.pieces.find((p) => !lit.includes(p.id));
  const reset = (list: number[] = [], done = false) => {
    set(list);
    draw(done);
    open(undefined);
    show(false);
  };
  const unlock = (p: Piece) => !piece && !lottery && open(p);
  const code =
    view === "Design Tokens"
      ? JSON.stringify({ ...tokens, accent }, null, 2)
      : `import { PuzzleBoard } from './components/puzzle/PuzzleBoard'
import manifest from './manifest.json'

export default function Activity() {
  return <PuzzleBoard manifest={manifest} baseUrl="${base}" unlockedIds={[${lit}]} numberedBase={${numbered}} hasDrawn={${hasDrawn}} drawnDisplayMode="${stamp ? "stamp" : "board"}" onPieceClick={id => console.log(id)} />
}`;
  const phone = (
    <div className="stage" style={{ "--accent": accent } as CSSProperties}>
      <div className="phone">
        <div className="status">
          9:41
          <i />▴ ◒ ▰
        </div>
        <small>✦　幸运拼图季　✦</small>
        <h1>{title}</h1>
        <p>
          {hasDrawn
            ? "本期已抽奖 · 美好已收藏"
            : full
              ? "拼图已集齐，快来抽奖吧"
              : "点亮每一块，解锁幸运好礼"}
        </p>
        <div className="frame">
          <PuzzleBoard
            manifest={m}
            baseUrl={base}
            unlockedIds={lit}
            numberedBase={numbered}
            hasDrawn={hasDrawn}
            drawnDisplayMode={stamp ? "stamp" : "board"}
            showCompleteRibbon={false}
            onPieceClick={(id) => unlock(m.pieces.find((p) => p.id === id)!)}
          />
        </div>
        <div className="meter">
          <span>收集进度</span>
          <div>
            <i style={{ width: (lit.length / all.length) * 100 + "%" }} />
          </div>
          <b>
            {lit.length} / {all.length}
          </b>
        </div>
        <button
          className="primary"
          disabled={hasDrawn}
          onClick={() => (next ? unlock(next) : show(true))}
        >
          <Gift />
          {hasDrawn ? "已抽奖" : full ? "去抽奖" : "领取下一块"}
        </button>
        <div className="home" />
        {piece && (
          <UnlockPieceModal
            manifest={m}
            baseUrl={base}
            open
            piece={piece}
            onConfirm={() => reset([...lit, piece.id])}
          />
        )}
        {lottery && (
          <LotteryModal
            open
            manifest={m}
            baseUrl={base}
            hasDrawn={hasDrawn}
            onClose={() => show(false)}
            onFinishDraw={(_, done) => reset(all, done)}
          />
        )}
      </div>
    </div>
  );
  if (studio)
    return (
      <section className="panel">
        <h2>
          <MonitorSmartphone />
          互动预览
          <button className="plain" onClick={() => reset()}>
            <RotateCcw />
            重置
          </button>
        </h2>
        {phone}
        <button onClick={() => reset(all)}>模拟集齐</button>
      </section>
    );
  return (
    <>
      <div className="columns">
        {phone}
        <section className="panel">
          <h2>
            <SlidersHorizontal />
            联调控制台
            <button className="plain" onClick={() => reset()}>
              <RotateCcw />
              重置
            </button>
          </h2>
          <h3>
            拼图块 <small>点击切换亮灭</small>
          </h3>
          <div className="chips">
            {m.pieces.map((p) => (
              <button
                key={p.id}
                aria-pressed={lit.includes(p.id)}
                onClick={() =>
                  reset(
                    lit.includes(p.id)
                      ? lit.filter((i) => i !== p.id)
                      : [...lit, p.id],
                  )
                }
              >
                <img alt="" src={base + p.files.croppedShadowedWebp} />
                {p.name}
                {lit.includes(p.id) && <Check />}
              </button>
            ))}
          </div>
          <div className="row">
            <button
              className="primary"
              disabled={!next || !!piece}
              onClick={() => next && unlock(next)}
            >
              模拟下一块
              <ArrowRight />
            </button>
            <button onClick={() => reset(all)}>全部点亮</button>
            <button
              onClick={() => {
                reset(all);
                show(true);
              }}
            >
              模拟抽奖
            </button>
          </div>
          <div className="row switches">
            {[
              ["显示编号", numbered, () => num(!numbered)],
              ["已抽奖", hasDrawn, () => reset(all, !hasDrawn)],
            ].map(([label, val, fn]) => (
              <button
                key={String(label)}
                role="switch"
                aria-checked={!!val}
                onClick={fn as () => void}
              >
                {String(label)}
                <i />
              </button>
            ))}
            <div className="seg">
              {["整图", "盖章"].map((s, i) => (
                <button
                  key={s}
                  aria-pressed={stamp === !!i}
                  onClick={() => seal(!!i)}
                >
                  {s}
                </button>
              ))}
            </div>
          </div>
          <div className="row">
            {["React 接入代码", "Design Tokens"].map((k) => (
              <button
                key={k}
                aria-pressed={view === k}
                onClick={() => {
                  select(k);
                  copy(false);
                }}
              >
                {k}
              </button>
            ))}
            <button
              onClick={async () => {
                await navigator.clipboard.writeText(code);
                copy(true);
                setTimeout(() => copy(false), 1500);
              }}
            >
              <Copy />
              {copied ? "已复制" : "复制"}
            </button>
          </div>
          <pre>{code}</pre>
        </section>
      </div>
      <h2>
        <Layers />
        五大场景
      </h2>
      <div className="scenes">
        {["初始", "收集中", "解锁弹窗", "已集齐", "抽奖归档"].map((s, i) => (
          <button
            key={s}
            onClick={() => {
              reset(i >= 3 ? all : i ? [1, 3] : [], i === 4);
              if (i === 2) open(m.pieces[1]);
              window.scrollTo({ top: 0, behavior: "smooth" });
            }}
          >
            <div className="thumb">
              <PuzzleBoard
                manifest={m}
                baseUrl={base}
                numberedBase
                unlockedIds={i >= 3 ? all : i ? [1, 3] : []}
                hasDrawn={i === 4}
              />
              {i === 2 && (
                <div className="mini">
                  <img
                    src={base + m.pieces[1].files.croppedShadowedWebp}
                    alt=""
                  />
                  获得新拼图
                </div>
              )}
            </div>
            0{i + 1}　{s}
          </button>
        ))}
      </div>
    </>
  );
}
