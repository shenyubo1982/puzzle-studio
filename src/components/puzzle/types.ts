export interface PuzzlePieceMeta {
  id: number;
  code: string;
  name: string;
  description: string;
  grid: {
    row: number;
    col: number;
  };
  cellCenter: {
    x: number;
    y: number;
  };
  bbox: {
    x: number;
    y: number;
    width: number;
    height: number;
  };
  bboxPercent: {
    left: number;
    top: number;
    width: number;
    height: number;
  };
  files: {
    alignedLayerPng?: string;
    alignedLayerWebp: string;
    croppedShadowedPng?: string;
    croppedShadowedWebp: string;
    croppedFlatPng?: string;
    singleLitMapPng?: string;
    singleLitMapWebp?: string;
  };
  svgClipPath: string;
}

export interface PuzzleManifest {
  schemaVersion: string;
  title: string;
  canvas: {
    width: number;
    height: number;
    cornerRadius: number;
  };
  grid: {
    columns: number;
    rows: number;
    totalPieces: number;
  };
  designTokens: {
    bgPage: string;
    bgCard: string;
    brandOrange: string;
    brandOrangeDark?: string;
    brandGold: string;
    brandMint?: string;
    stampCrimson?: string;
    textPrimary: string;
    textSecondary: string;
    unlitGray: string;
    borderWarm: string;
  };
  boards: {
    emptyGray?: string;
    emptyGrayWebp: string;
    emptyGrayNumbered?: string;
    emptyGrayNumberedWebp: string;
    complete?: string;
    completeWebp?: string;
    complete6of6?: string;
    complete6of6Webp?: string;
    drawnCompleted?: string;
    drawnCompletedWebp?: string;
  };
  uiAssets: {
    lockBadge?: string;
    glowSunburst: string;
    completeBadge: string;
    drawnStampSvg?: string;
    drawnStampPng?: string;
    drawnStampWebp?: string;
  };
  pieces: PuzzlePieceMeta[];
}

export function resolveAssetUrl(baseUrl: string, relPath?: string): string {
  if (!relPath) return "";
  if (/^(https?:|data:|blob:|\/)/.test(relPath)) return relPath;
  const cleanBase = baseUrl.replace(/\/+$/, "");
  return `${cleanBase}/${relPath.replace(/^\/+/, "")}`;
}

export function getCompleteBoardUrl(
  manifest: PuzzleManifest,
  baseUrl: string,
): string {
  return resolveAssetUrl(
    baseUrl,
    manifest.boards.completeWebp ||
      Object.entries(manifest.boards).find(([key]) =>
        /^complete[0-9]+of[0-9]+Webp$/.test(key),
      )?.[1] ||
      manifest.boards.complete ||
      Object.entries(manifest.boards).find(([key]) =>
        /^complete[0-9]+of[0-9]+$/.test(key),
      )?.[1],
  );
}

export function getDrawnBoardUrl(
  manifest: PuzzleManifest,
  baseUrl: string,
): string {
  return resolveAssetUrl(
    baseUrl,
    manifest.boards.drawnCompletedWebp || manifest.boards.drawnCompleted,
  );
}
