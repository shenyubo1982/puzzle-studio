import React from "react";
import {
  resolveAssetUrl,
  type PuzzleManifest,
  type PuzzlePieceMeta,
} from "./types";
import "./puzzle.css";

export interface UnlockPieceModalProps {
  open: boolean;
  piece: PuzzlePieceMeta | null;
  manifest: PuzzleManifest;
  baseUrl: string;
  onConfirm: (pieceId: number) => void;
  onClose?: () => void;
}

export const UnlockPieceModal: React.FC<UnlockPieceModalProps> = ({
  open,
  piece,
  manifest,
  baseUrl,
  onConfirm,
  onClose,
}) => {
  if (!open || !piece) return null;

  const glowUrl = resolveAssetUrl(baseUrl, manifest.uiAssets.glowSunburst);
  const pieceUrl = resolveAssetUrl(baseUrl, piece.files.croppedShadowedWebp);

  return (
    <div className="pzm-backdrop" role="dialog" aria-modal="true">
      <div className="pzm-card">
        <div className="pzm-kicker">✦ 恭喜获得新拼图碎片 ✦</div>
        <h3 className="pzm-title">
          {piece.id}号 · {piece.name}
        </h3>
        <p className="pzm-desc">{piece.description}</p>
        <div className="pzm-glow-stage">
          <img className="pzm-glow-bg" src={glowUrl} alt="" />
          <img className="pzm-piece-img" src={pieceUrl} alt={piece.name} />
        </div>
        <button
          className="pzm-cta"
          type="button"
          onClick={() => onConfirm(piece.id)}
        >
          收下并点亮第 {piece.id} 格
        </button>
        {onClose && (
          <button className="pzm-secondary" type="button" onClick={onClose}>
            稍后再看
          </button>
        )}
      </div>
    </div>
  );
};
