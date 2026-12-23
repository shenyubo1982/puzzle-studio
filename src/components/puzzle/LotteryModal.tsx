import React, { useState } from "react";
import { resolveAssetUrl, type PuzzleManifest } from "./types";
import "./puzzle.css";

export interface LotteryModalProps {
  open: boolean;
  hasDrawn?: boolean;
  manifest: PuzzleManifest;
  baseUrl: string;
  onFinishDraw: (prizeName: string, hasDrawn: true) => void;
  onClose: () => void;
}

const DEMO_PRIZES = [
  "限定萌羊迎客周边礼盒",
  "88 元品牌无门槛礼券",
  "上海外滩联名咖啡兑换券",
];

export const LotteryModal: React.FC<LotteryModalProps> = ({
  open,
  hasDrawn,
  manifest,
  baseUrl,
  onFinishDraw,
  onClose,
}) => {
  const [drawing, setDrawing] = useState(false);
  const [prize, setPrize] = useState<string | null>(null);

  if (hasDrawn || !open) return null;

  const glowUrl = resolveAssetUrl(baseUrl, manifest.uiAssets.glowSunburst);

  const handleDraw = () => {
    setDrawing(true);
    window.setTimeout(() => {
      const picked =
        DEMO_PRIZES[Math.floor(Math.random() * DEMO_PRIZES.length)];
      setDrawing(false);
      setPrize(picked);
    }, 650);
  };

  const handleConfirmPrize = () => {
    const won = prize || DEMO_PRIZES[0];
    setPrize(null);
    onFinishDraw(won, true);
  };

  return (
    <div className="pzm-backdrop" role="dialog" aria-modal="true">
      <div className="pzm-card">
        <div className="pzm-kicker">
          {prize
            ? "★ 恭喜中奖 · 本期拼图已完成 ★"
            : "★ 集齐全部拼图 · 获 1 次抽奖机会 ★"}
        </div>
        <h3 className="pzm-title">{prize ? prize : "立即开启集齐好礼"}</h3>
        <p className="pzm-desc">
          {prize
            ? "点击确认后，当前拼图将自动盖章标记为「已抽奖」状态"
            : "每人每期拼图集齐后享 1 次专属抽奖机会"}
        </p>

        <div className="pzm-glow-stage" style={{ height: 150, width: 150 }}>
          <img className="pzm-glow-bg" src={glowUrl} alt="" />
          <div
            style={{
              position: "relative",
              zIndex: 2,
              fontSize: 54,
              lineHeight: 1,
              transform: drawing ? "scale(1.16) rotate(10deg)" : "scale(1)",
              transition: "transform 0.25s ease",
            }}
          >
            {prize ? "🎉" : "🎁"}
          </div>
        </div>

        {!prize ? (
          <button
            className="pzm-cta"
            type="button"
            disabled={drawing}
            onClick={handleDraw}
          >
            {drawing ? "正在开奖..." : "点击抽奖（剩余 1 次）"}
          </button>
        ) : (
          <button
            className="pzm-cta"
            type="button"
            onClick={handleConfirmPrize}
          >
            收下奖品并标记已抽奖
          </button>
        )}

        {!prize && !drawing && (
          <button className="pzm-secondary" type="button" onClick={onClose}>
            暂不抽奖
          </button>
        )}
      </div>
    </div>
  );
};
