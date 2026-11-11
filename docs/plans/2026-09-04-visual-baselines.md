# Visual Baselines Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Add tested Gaussian-noise and FFT primitives for future proxy-glyph matching experiments.

**Architecture:** Represent rendered glyph regions as two-dimensional unit-ink arrays. Keep augmentation separate from descriptors, provide a compact low-frequency FFT magnitude descriptor for candidate generation, and provide FFT cross-correlation for translation-tolerant comparison.

**Tech Stack:** Python 3.14, NumPy, pytest

---

### Task 1: Add the numerical dependency

**Files:**
- Modify: `pyproject.toml`
- Modify: `uv.lock`

**Step 1:** Declare NumPy as the only runtime dependency.

**Step 2:** Sync the locked environment.

### Task 2: Specify behavior with failing tests

**Files:**
- Create: `tests/vision/test_noise.py`
- Create: `tests/vision/test_frequency.py`

**Step 1:** Test deterministic bounded Gaussian perturbation and invalid inputs.

**Step 2:** Test normalized FFT descriptors, translation behavior, cross-correlation, and invalid inputs.

**Step 3:** Run the focused tests and verify failure because the vision modules do not exist.

### Task 3: Implement the primitives

**Files:**
- Create: `src/sishi/vision/__init__.py`
- Create: `src/sishi/vision/_images.py`
- Create: `src/sishi/vision/noise.py`
- Create: `src/sishi/vision/frequency.py`

**Step 1:** Validate the shared unit-ink image contract.

**Step 2:** Implement clipped additive Gaussian noise with injectable randomness.

**Step 3:** Implement the magnitude descriptor and FFT cross-correlation.

**Step 4:** Run focused and full quality gates.

### Task 4: Record intended use

**Files:**
- Create: `docs/research/visual-baselines.md`
- Modify: `README.md`

**Step 1:** Document training-only noise, clean evaluation, FFT limitations, and follow-up baselines.

