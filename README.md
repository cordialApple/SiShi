# SiShi

SiShi retrieves Han characters from typed visual proxies and spatial relations. Typed characters are exact inputs, but may describe visually similar regions rather than canonical components.

## Demo

**Live: <https://cordialapple.github.io/SiShi/>** (runs fully in the browser, no server).

Can't recall a character? Describe it with characters you *can* type that look like its parts, and say where each part sits. Here 恒 on the left and 青 on the right find 情.

![SiShi finding 情 from clues 恒 (left) and 青 (right)](docs/demo/sishi_screenshot.png)

Clues can be proxies: 恒 on the left stands in for 忄, 码 on the right stands in for 马.

Try these (all held out of training, all rank #1):

| Find | Clues | Score |
| --- | --- | --- |
| 村 village | 木 left + 寸 right | 0.927 |
| 妈 mom | 女 left + 码 right | 0.926 |
| 情 feeling | 恒 left + 青 right | 0.966 |
| 眼 eye | 目 left + 根 right | 0.933 |
| 泉 spring | 白 top + 泵 bottom | 0.904 |
| 震 quake | 雨 top + 辰 bottom | 0.918 |

![SiShi demo: 木 left + 寸 right finds 村, then 恒 + 青 finds 情, then 雨 + 辰 finds 震](docs/demo/sishi_demo.gif)

Full walkthrough with narration: [sishi_demo.mp4](docs/demo/sishi_demo.mp4).
Run it: [web app](#run-the-web-app) (Docker) or [Chrome extension](#chrome-extension-offline) (offline).

## Requirements

- Python 3.12 through 3.14
- [uv](https://docs.astral.sh/uv/getting-started/installation/)

## Setup

```powershell
uv sync --group dev
```

## Verify

```powershell
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run pytest --cov
```

ML dependencies stay in optional `experiment` group.

## Learned Retrieval Experiments

Start with [proxy learning lab](experiments/README.md) and [findings](experiments/FINDINGS.md).
Small CNN learns rankings from directional proxy lists; 24 targets, 96 candidates,
four model variants, three seeds. Includes held-out proxy edges, pair combinations,
targets and font, with full ranking traces. Pilot hypotheses only; no human accuracy claim.

## Visual Baselines

Earlier isolated NumPy Gaussian/FFT utilities remain in `sishi.vision`. Learned experiments do not use them. Their intended use and limitations are recorded in [the visual baseline notes](docs/research/visual-baselines.md).

## Run the web app

Browser UI + FastAPI backend serving trained CNN retriever (`visual` variant, seed 19, best
validation MRR 0.8115). Describe uncopyable Han character by clues: character you can type plus
where it sits in target (top/bottom/left/right). Model ranks 4000 candidate glyphs by cosine.
Weights + candidate list ship in `app/model/`; no training at runtime.

### Docker (recommended)

```powershell
docker build -t sishi:demo .
docker run --rm -p 8000:8000 sishi:demo
```

Or `docker compose up --build`. Open <http://localhost:8000>.

Image: `python:3.12-slim`, CPU-only torch, non-root user, healthcheck on `/api/health`.
Only `app/` and `requirements-app.txt` enter build context.

### Local (no Docker)

```powershell
uv venv .venv-app --python 3.12
uv pip install --python .venv-app -r requirements-app.txt
.venv-app\Scripts\python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

### API

- `GET /api/health` → `{"status":"ok","model":"cnn-visual-seed19","candidates":4000}`
- `POST /api/search` body `{"clues":[{"glyph":"木","position":"left"},{"glyph":"寸","position":"right"}],"k":10}`
  (1-4 clues, one character each, `k` 1-50) → ranked `results` with pinyin, definition, decomposition.
- `GET /api/examples` → demo clue sets.

### Font

Model reads rendered glyph images, so font matters. Server uses `SISHI_FONT_PATH`, else
`C:/Windows/Fonts/NotoSansSC-VF.ttf`, else `/usr/share/fonts/sishi/NotoSansSC-VF.ttf`.
Docker build downloads Noto Sans SC variable font from `google/fonts` (pinned commit
`2894aab`, sha256 `a3041811…af0da` checked at build). That file is not byte-identical to the
Windows-installed `NotoSansSC-VF.ttf` used in training, so rankings in container may differ
slightly from local runs and from reported benchmark numbers.

## Chrome extension (offline)

`extension/` = SiShi as Chrome side panel. No server, no Docker, no network. Same UI as web app.

Install:

1. Chrome → `chrome://extensions` → turn on **Developer mode**.
2. **Load unpacked** → pick `extension/` folder.
3. Pin SiShi, click icon (or `Alt+Shift+S`) → side panel opens.

How it runs: CNN encoder outputs for all 28,045 renderable CJK glyphs (radicals, Ext A, URO,
compat) and the 4,000 candidate vectors are precomputed with the training font. The query
head (direction embedding + MLP), mean pooling and cosine ranking run live in JS (`engine.js`).
`engine.js` serves `app.js`'s `/api/*` calls in-page, so frontend stays shared verbatim.

After retraining or changing `app/model` or `app/static`, rebuild and recheck parity:

```powershell
.venv\Scripts\python -m scripts.build_extension
uv run --no-sync --with playwright==1.65.3 python -m scripts.check_extension
```

Check loads extension in headless Chromium, runs 306 queries, compares against Python engine
(expect 0 top-10 mismatches). Then hit reload on `chrome://extensions`.
