import React from "react";
import {
  getCompleteBoardUrl,
  getDrawnBoardUrl,
  resolveAssetUrl,
  type PuzzleManifest,
} from "./types";
import "./puzzle.css";

export interface PuzzleBoardProps {
  manifest: PuzzleManifest;
  baseUrl: string;
  unlockedIds: number[];
  hasDrawn?: boolean;
  numberedBase?: boolean;
  /** 'board' swaps in board_drawn.webp; 'stamp' overlays stamp_drawn.webp with slam animation */
  drawnDisplayMode?: "board" | "stamp";
  showCompleteRibbon?: boolean;
  interactive?: boolean;
  onPieceClick?: (pieceId: number) => void;
  className?: string;
}

export const PuzzleBoard: React.FC<PuzzleBoardProps> = ({
  manifest,
  baseUrl,
  unlockedIds,
  hasDrawn = false,
  numberedBase = false,
  drawnDisplayMode = "board",
  showCompleteRibbon = false,
  interactive = true,
  onPieceClick,
  className = "",
}) => {
  const total = manifest.pieces.length;
  const unlockedSet = new Set(unlockedIds);
  const isComplete =
    total > 0 && manifest.pieces.every((p) => unlockedSet.has(p.id));
  const drawnBoardUrl = getDrawnBoardUrl(manifest, baseUrl);
  const stampUrl = resolveAssetUrl(
    baseUrl,
    manifest.uiAssets.drawnStampWebp || manifest.uiAssets.drawnStampSvg,
  );
  if (!drawnBoardUrl) drawnDisplayMode = "stamp";
  else if (!stampUrl) drawnDisplayMode = "board";
  const isDrawnActive =
    isComplete && hasDrawn && Boolean(drawnBoardUrl || stampUrl);

  const baseBoardUrl = resolveAssetUrl(
    baseUrl,
    numberedBase
      ? manifest.boards.emptyGrayNumberedWebp
      : manifest.boards.emptyGrayWebp,
  );
  const completeBoardUrl = getCompleteBoardUrl(manifest, baseUrl);
  const ribbonUrl = resolveAssetUrl(baseUrl, manifest.uiAssets.completeBadge);

  const frameClass = [
    "pzb-frame",
    isComplete && !isDrawnActive ? "is-complete" : "",
    isDrawnActive ? "is-drawn" : "",
    className,
  ]
    .filter(Boolean)
    .join(" ");

  return (
    <div className={frameClass}>
      <div className="pzb-stage">
        {/* 1. 底层全灰底图 (z=1) */}
        <img
          className="pzb-abs"
          src={baseBoardUrl}
          alt="拼图全灰底图"
          style={{ zIndex: 1 }}
        />

        {/* 2. 点亮碎片叠层 (z=10) */}
        {manifest.pieces.map((piece) => {
          const lit = unlockedSet.has(piece.id);
          return (
            <img
              key={piece.id}
              className={`pzb-abs pzb-layer ${lit ? "lit" : ""}`}
              src={resolveAssetUrl(baseUrl, piece.files.alignedLayerWebp)}
              alt={`拼图块 ${piece.id} ${piece.name}`}
            />
          );
        })}

        {/* 3. 集齐无缝完整图 (z=30) */}
        <img
          className={`pzb-abs pzb-complete ${
            isComplete && (!isDrawnActive || drawnDisplayMode === "stamp")
              ? "show"
              : ""
          } ${isDrawnActive && drawnDisplayMode === "stamp" ? "softened" : ""}`}
          src={completeBoardUrl}
          alt="拼图全部点亮"
        />

        {/* 4a. 已抽奖整图模式 (z=35) */}
        {drawnBoardUrl && (
          <img
            className={`pzb-abs pzb-drawn ${isDrawnActive && drawnDisplayMode === "board" ? "show" : ""}`}
            src={drawnBoardUrl}
            alt="拼图已抽奖"
          />
        )}

        {/* 4b. 已抽奖独立印章盖章动效模式 (z=35) */}
        {isDrawnActive && drawnDisplayMode === "stamp" && stampUrl && (
          <img className="pzb-stamp-overlay" src={stampUrl} alt="已抽奖印章" />
        )}

        {/* 集齐待抽奖底部丝带 */}
        {showCompleteRibbon && ribbonUrl && (
          <img
            className={`pzb-complete-ribbon ${isComplete && !isDrawnActive ? "show" : ""}`}
            src={ribbonUrl}
            alt="拼图全部点亮"
          />
        )}

        {/* 5. 精确 SVG 凹凸点击热区 (z=40) */}
        {interactive && !isComplete && onPieceClick && (
          <svg
            className="pzb-hit-svg"
            viewBox={`0 0 ${manifest.canvas.width} ${manifest.canvas.height}`}
            aria-label="拼图交互区域"
          >
            {manifest.pieces
              .filter((p) => !unlockedSet.has(p.id))
              .map((piece) => (
                <path
                  key={piece.id}
                  d={piece.svgClipPath}
                  className="pzb-hit-path"
                  role="button"
                  tabIndex={0}
                  aria-label={piece.name}
                  onKeyDown={(e) => {
                    if (["Enter", " "].includes(e.key)) {
                      e.preventDefault();
                      onPieceClick(piece.id);
                    }
                  }}
                  onClick={() => onPieceClick(piece.id)}
                >
                  <title>{`#${piece.id} ${piece.name}`}</title>
                </path>
              ))}
          </svg>
        )}
      </div>
    </div>
  );
};
