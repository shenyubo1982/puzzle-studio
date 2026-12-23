# 拼图工坊 Puzzle Studio

在本机用萌羊示例调试收集、解锁、抽奖和归档，也可以将自己的图片拆成可复用的素材。无数据库，无需密钥。

## 安装和启动

推荐 macOS、Node.js 22.12+、Python 3.10–3.13（含 venv、pip）。需中文字体，Linux 推荐 Noto Sans CJK。首次安装需要网络。

```sh
cd puzzle-studio
npm install && npm run dev
```

打开终端显示的本机地址，默认 http://127.0.0.1:5173 。Vite 同时启动前端与 API。启动脚本检查 NumPy、Pillow 与 WebP 支持，缺少时在项目内创建 .venv 安装 requirements.txt。已有 Python 环境版本过旧时可手动运行以下命令再启动。

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
npm run dev
```

## 两个入口

1. 演示页默认点亮 1、3、5。点灰色碎片或领取下一块，确认后点亮。全部集齐后抽奖并确认奖品，控制台可切换归档整图或独立落印。下方五个缩略图可切换场景。复制接入代码前先把素材包的 manifest.json 放到使用代码的同一目录。
2. 工作台选择或拖入 JPG、PNG、WebP，移动裁剪框内图片或缩放，选择列 × 行，填写标题与印章，再点开始拆图。默认展示示例，生成完成后自动切换到新拼图。更改参数需重新生成。轻量 ZIP 适合前端，完整 ZIP 含无损 PNG 和 WebP，HTML 可独立离线打开。

界面使用 1200 × 1200 正方形画布，透明区域填白。自定义每轴 1–5 格。标题和印章建议用中英文、数字及常用中文标点。生成耗时随格数和机器性能变化，一次处理一张。API 接收不超过 20 MiB、4000 万像素的原图，客户端会先裁剪再上传。

## 目录

- src/studio.tsx、Demo.tsx、Workshop.tsx、style.css 为入口、联调页、工作台和样式。
- src/components/puzzle/ 含组件、样式、类型与状态函数，可整体复制，不依赖工作台。
- public/demo-puzzle/ 含萌羊原图、WebP、SVG 与原始 manifest。示例仅使用 WebP 和 SVG，manifest 内的 PNG 路径需要完整素材包。
- vite.config.mjs 提供本地拆图和下载接口。scripts/split_puzzle.py 是唯一切图引擎。
- tests/ 是单测。scripts/verify.mjs 检查浏览器交互和下载，scripts/release.py 生成发布包。

## React 最小复用

复制组件目录到目标项目 src/components/puzzle，将素材包中 assets 与 manifest.json 放到 public/demo-puzzle。以下代码放到 src/Activity.tsx。

```tsx
import { useEffect, useState } from 'react'
import { PuzzleBoard, UnlockPieceModal, LotteryModal } from './components/puzzle'
import type { PuzzleManifest, PuzzlePieceMeta } from './components/puzzle/types'

const baseUrl = '/demo-puzzle/'
export default function Activity() {
  const [manifest, load] = useState<PuzzleManifest>()
  const [ids, set] = useState<number[]>([])
  const [piece, select] = useState<PuzzlePieceMeta>()
  const [hasDrawn, draw] = useState(false)
  const [open, show] = useState(false)
  useEffect(() => {
    fetch(baseUrl + 'manifest.json').then(r => r.json()).then(load)
  }, [])
  if (!manifest) return null
  const props = { manifest, baseUrl }
  return <>
    <PuzzleBoard {...props} unlockedIds={ids} hasDrawn={hasDrawn}
      numberedBase drawnDisplayMode="stamp"
      onPieceClick={id => select(manifest.pieces.find(p => p.id === id))} />
    {piece && <UnlockPieceModal {...props} open piece={piece}
      onConfirm={id => { set([...ids, id]); select(undefined) }} />}
    {ids.length === manifest.pieces.length && !hasDrawn &&
      <button onClick={() => show(true)}>去抽奖</button>}
    {open && <LotteryModal {...props} open hasDrawn={hasDrawn}
      onClose={() => show(false)}
      onFinishDraw={(_, done) => { draw(done); show(false) }} />}
  </>
}
```

抽奖为前端模拟，刷新后重置。真实活动需由业务服务校验资格、持久化进度并保证发奖幂等。

## CLI 拆图

```sh
PY=python3
if [ -x .venv/bin/python ]; then PY=.venv/bin/python; fi
"$PY" scripts/split_puzzle.py --image public/demo-puzzle/source.jpg --out .puzzle-jobs/sample --cols 3 --rows 2 --title 萌羊迎客 --stamp-text 已抽奖 --stamp-top 幸运时刻 --accent '#F47B2B'
"$PY" scripts/split_puzzle.py --help
```

## 验收与打包

```sh
npm run build
npm test
# 保持 npm run dev 运行，另开终端，需要本机 Google Chrome
npm run verify
npm run release
```

端口变化时设置 STUDIO_URL。验证脚本通过 POST /api/split 上传原图，请求头 X-Studio 为 1，请求体为原图字节，返回 base。该目录下的 light.zip、full.zip、preview.html 对应三种下载。静态 dist 和 npm run preview 仅支持组件演示，拆图需 npm run dev。

上传及生成物留在本机 .jobs 下，CLI 输出在 .puzzle-jobs 下，均不自动清理。请留意磁盘空间与图片隐私，仅限可信本机使用。发布脚本只收录源码、示例、配置、锁文件、测试和本说明，默认在上级目录创建 puzzle-studio-release.zip。若已有同名文件会停止，避免覆盖。

