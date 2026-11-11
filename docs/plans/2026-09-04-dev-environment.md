# SiShi Development Environment Implementation Plan

**Goal:** Create a reproducible Python development environment before adding SiShi data or modeling code.

**Architecture:** Use a small `src`-layout Python package managed by `uv`. Keep runtime dependencies empty until the retrieval baseline defines them, while placing test, lint, formatting, type-checking, and coverage tools in a development dependency group.

**Tech Stack:** Python 3.14, uv, pytest, Ruff, mypy, coverage.py

---

### Task 1: Define the environment

**Files:**
- Create: `pyproject.toml`
- Create: `.python-version`
- Create: `.editorconfig`
- Create: `.gitignore`
- Create: `README.md`

**Step 1:** Define package metadata and the development dependency group.

**Step 2:** Pin the local interpreter and editor conventions.

**Step 3:** Document setup and verification commands.

### Task 2: Add the package shell with TDD

**Files:**
- Create: `tests/test_package.py`
- Create: `src/sishi/__init__.py`
- Create: `src/sishi/py.typed`

**Step 1:** Write an import and version metadata test.

**Step 2:** Run the test and verify it fails because `sishi` does not exist.

**Step 3:** Add the minimal package shell.

**Step 4:** Run the test and verify it passes.

### Task 3: Lock and verify

**Files:**
- Create: `uv.lock`

**Step 1:** Install `uv` using its official Windows distribution.

**Step 2:** Run `uv sync --group dev` to create the environment and lockfile.

**Step 3:** Run Ruff, mypy, and pytest with coverage.
