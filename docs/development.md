# Development

Requires Python 3.12 to 3.14 and [uv](https://docs.astral.sh/uv/getting-started/installation/).

## Checks

```powershell
uv sync --group dev
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run pytest --cov
```

Machine learning dependencies are in the optional `experiment` group.

## Web app without Docker

```powershell
uv venv .venv-app --python 3.12
uv pip install --python .venv-app -r requirements-app.txt
.venv-app\Scripts\python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

The trained model ships in `app/model/`. Nothing trains at runtime.

## API

- `GET /api/health` returns `{"status":"ok","model":"cnn-visual-seed19","candidates":4000}`.
- `POST /api/search` takes
  `{"clues":[{"glyph":"木","position":"left"},{"glyph":"寸","position":"right"}],"k":10}`: 1 to 4
  clues, one character each, `k` from 1 to 50. Results include pinyin, definition, and decomposition.
- `GET /api/examples` returns the demo clue sets.

## Font

Rankings depend on the font. The server tries `SISHI_FONT_PATH`, then
`C:/Windows/Fonts/NotoSansSC-VF.ttf`, then `/usr/share/fonts/sishi/NotoSansSC-VF.ttf`.

The Docker build downloads Noto Sans SC from `google/fonts` (commit `2894aab`, sha256
`a3041811…af0da`). It is not byte-identical to the Windows copy used in training, so rankings may
differ slightly from the reported results.

## Rebuild the extension

After changing `app/model` or `app/static`:

```powershell
.venv\Scripts\python -m scripts.build_extension
uv run --no-sync --with playwright==1.65.3 python -m scripts.check_extension
```

The check compares 306 queries with the Python engine. Expect 0 top-10 mismatches, then reload the
extension in `chrome://extensions`.
