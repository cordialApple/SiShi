# Proxy learning lab

Start: [notebook](Proxy_Learning.ipynb) → [findings](FINDINGS.md) → [query hypotheses](proxy_queries.json).

24 targets, 96 candidates, small learned CNN. No FFT features. Variable-length directional proxy lists; masked mean pooling allows repeated characters and directions. This pilot exercises lengths 1–3 and four directions. Labels are authored hypotheses, not human gold.

Scaled follow-up: [SCALED_FINDINGS.md](SCALED_FINDINGS.md), code `scaled_benchmark.py`, outputs `results_scaled/`. Automatic Make Me a Hanzi corpus, 4,000 candidates, held-out target and component-family slices, target-ID control. Run `python -m experiments.scaled_benchmark --phase sweep` (see file for `--phase benchmark|tune|analyze`).

Pixels vs frozen BERT on the same queries and pool: [SCALED_BERT_FINDINGS.md](SCALED_BERT_FINDINGS.md), code `scaled_bert.py`, outputs `results_scaled_bert/`. Run `python -m experiments.scaled_bert --matched-epochs 120 --max-epochs 120` (final config).

## Run

From repository root, PowerShell:

```powershell
$env:PYTHONUTF8 = '1'
uv sync --group dev --group experiment
uv run --group experiment python -m experiments.proxy_lab
uv run --group experiment python -m experiments.analyze
```

Default run uses installed Windows fonts: `NotoSansSC-VF.ttf`, `simhei.ttf`, `NotoSerifSC-VF.ttf`. Supply `--font-directory PATH` when located elsewhere; matching names and SHA-256 hashes needed to reproduce saved scores. Different files define a new font experiment. No fonts bundled.

This session used isolated `.venv-experiment` because existing `.venv` files had access restrictions:

```powershell
$env:UV_PROJECT_ENVIRONMENT = '.venv-experiment'
.tools/uv/uv.exe sync --python .venv/Scripts/python.exe --group dev --group experiment --link-mode copy
$env:PYTHONUTF8 = '1'
.venv-experiment/Scripts/python.exe -m experiments.proxy_lab
.venv-experiment/Scripts/python.exe -m experiments.analyze
```

`uv` is standard executable; `.tools/uv/uv.exe` is this workspace's local copy. Analysis requires checkpoints/render cache from training. Full sweep: four variants × three seeds × 100 epochs. Change `--epochs`, `--seeds` or `--output` for separate exploratory runs. Preserve `results/` when comparing a new protocol; training commands overwrite their selected output files.

## Files

- `proxy_lab.py`: corpus splits, deterministic rendering, CNN, ranking loss, training and evaluation.
- `analyze.py`: paired target-bootstrap comparisons, post-run alias controls, figures and summary.
- `Proxy_Learning.ipynb`: small reader for dataset, model, curves and rankings; no hidden training execution.
- `results/manifest.json`: exact records, candidates, fonts and run configuration.
- `results/{model}-{seed}.json`: complete training trace and final rankings.
- `results/summary.csv`, `effects.json`: aggregate metrics and paired intervals.
- Local `.pt` files: checkpoint state dictionaries and render cache; Git-ignored.

## Verify

```powershell
uv run --group experiment ruff check .
uv run --group experiment ruff format --check .
uv run --group experiment mypy
uv run --group experiment python -m pytest --cov=sishi --cov=experiments
```

Experiment tests skip when optional PyTorch group absent; rendering integration skips when pilot fonts absent. On recorded machine both were installed and exercised. Production package keeps its existing 90% coverage floor; experiment coverage also included in verification. PyTorch's untyped library calls are excluded from mypy's untyped-call check; project functions remain typed.
