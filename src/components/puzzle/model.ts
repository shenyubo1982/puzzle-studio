import type { PuzzleManifest as Manifest } from "./types";
export type {
  PuzzleManifest as Manifest,
  PuzzlePieceMeta as Piece,
} from "./types";
export function state(m: Manifest, ids: number[], hasDrawn = false) {
  const pieces = m.pieces.filter((p) => ids.includes(p.id)),
    full = pieces.length === m.pieces.length && pieces.length > 0;

  return { pieces, full, drawn: full && hasDrawn };
}
