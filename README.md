# SiShi

SiShi retrieves Han characters from typed visual proxies and spatial relations. Typed characters are exact inputs, but may describe visually similar regions rather than canonical components.

## Demo

**Live: <https://cordialapple.github.io/SiShi/>** (runs fully in the browser, no server).

Can't recall a character? Describe it with characters you *can* type that look like its parts, and say where each part sits. Here 恒 on the left and 青 on the right find 情.

![SiShi finding 情 from clues 恒 (left) and 青 (right)](docs/demo/sishi_screenshot.png)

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
