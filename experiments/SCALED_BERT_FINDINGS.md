# Scaled benchmark: glyph pixels vs frozen BERT embeddings

Completed 2026-11-11. This uses the same automatic structural benchmark as [SCALED_FINDINGS.md](SCALED_FINDINGS.md) (`results_scaled/benchmark.json`, unchanged), restricted to characters that frozen Chinese BERT can represent. Every model below is ranked over **the same 2,914-candidate pool on the same queries**. Chance Hit@1 is 0.034%. Every trained variant uses the **same 120-epoch cap (720 optimiser steps)**. Values are means over seeds 7/19/43 unless marked deterministic.

## Answer

On unseen targets, frozen BERT input-token embeddings retrieve almost nothing; rendered pixels retrieve most targets. The setup is a matched architecture, matched (covered) training data and a matched budget.

| Slice (covered) | Queries | CNN covered Hit@1 / MRR | BERT frozen Hit@1 / MRR | CNN − BERT, MRR [95% target bootstrap] | CNN − BERT, Hit@1 |
|---|---:|---:|---:|---:|---:|
| New target, canonical | 146 | 79.0% / 0.860 | 0.2% / 0.013 | +0.847 [+0.812, +0.879] | +0.788 [+0.737, +0.836] |
| New target, proxy | 579 | 70.1% / 0.798 | 0.1% / 0.006 | +0.783 [+0.755, +0.808] | +0.688 [+0.652, +0.724] |
| New family, canonical | 145 | 51.0% / 0.644 | 0.0% / 0.006 | +0.638 [+0.594, +0.682] | +0.510 [+0.455, +0.566] |
| New family, proxy | 616 | 49.9% / 0.634 | 0.1% / 0.005 | +0.622 [+0.592, +0.651] | +0.489 [+0.454, +0.524] |

`bert_frozen` optimises: its loss falls from 4.87 to about 0.20. But its validation MRR peaks at 0.014–0.027, at epochs 30, 17 and 8, and declines afterwards. It fits the training targets and does not transfer to new ones. The CNN retrained on covered data matches the published CNN's covered-pool scores within seed ranges on new-target slices. It sits below them on new-family proxy (49.9% vs 57.4% Hit@1).

![Hit@1 by slice](results_scaled_bert/comparison.png)

## Training budget (why the earlier 27-epoch CNN was superseded)

The first sweep capped `cnn_pixels_covered` at 27 epochs (the published CNN config) and let `bert_frozen` use 60. Covered training has 5,919 queries, which is 6 steps per epoch, so the CNN got 162 steps. The published CNN got 351 steps (13 per epoch × 27). The covered CNN's validation curve was still rising at the cap, and new-target proxy Hit@1 was 15.0%. That figure measured an unequal budget, so it was superseded.

All trained variants were rerun with a shared cap of 60. Every CNN seed then selected epoch 59, so the curve was still rising. All variants were rerun again at a shared cap of 120. The cap was chosen from validation curves only; no test slice was consulted. The log is in [budget_log.json](results_scaled_bert/budget_log.json). The superseded summaries are kept as [summary_27epochs.csv](results_scaled_bert/summary_27epochs.csv) and [summary_60epochs.csv](results_scaled_bert/summary_60epochs.csv), with full per-run outputs under `superseded_27epochs/` and `superseded_60epochs/` (local only; git-ignored for size).

| Variant | Epoch cap | Selected epoch (seeds 7/19/43) | Steps/epoch | Optimiser steps at cap | Covered new-target proxy Hit@1 |
|---|---:|---|---:|---:|---:|
| cnn_pixels (published checkpoints, all training queries) | 27 | 27 / 27 / 27 | 13 | 351 | 71.7% |
| cnn_pixels_covered, superseded | 27 | 25 / 27 / 25 | 6 | 162 | 15.0% |
| cnn_pixels_covered, superseded | 60 | 59 / 59 / 59 | 6 | 360 | 56.4% |
| **cnn_pixels_covered** | **120** | **108 / 115 / 119** | 6 | 720 | **70.1%** |
| bert_frozen | 120 | 30 / 17 / 8 | 6 | 720 | 0.1% |
| bert_shuffled | 120 | 17 / 12 / 18 | 6 | 720 | 0.0% |
| bert_random | 120 | 23 / 0 / 12 | 6 | 720 | 0.1% |

BERT selected epochs are identical at caps of 60 and 120, so the BERT results did not change with the longer cap. At 120 the CNN still selects late epochs in 2 of 3 seeds (115, 119), so it is near, but not clearly at, convergence. No cap beyond 120 was run.

## Coverage loss ([coverage.json](results_scaled_bert/coverage.json))

The rule: a candidate is kept if its own character is a single-character BERT token. A query is kept if its target is kept and every clue glyph has a token.

- **Candidates:** 4,000 → 2,914. By split: train 2,427 → 1,781, validation 346 → 241, test 694 → 507, family 533 → 385.
- **Training queries:** 13,015 → 5,919, covering 1,678 targets. Drop reasons: clue only 3,674; target only 2,178; both 1,244.
- **Evaluation queries before → after:**

| Slice | Queries | Targets |
|---|---:|---:|
| validation | 944 → 349 | 198 → 118 |
| seen_target_new_edge | 1,431 → 598 | 1,128 → 528 |
| new_target_canonical | 398 → 146 | 398 → 146 |
| new_target_proxy (and _font) | 1,510 → 579 | 399 → 265 |
| new_family_canonical | 498 → 145 | 498 → 145 |
| new_family_proxy | 1,681 → 616 | 498 → 307 |
| new_family_canonical_strict | 224 → 17 | 224 → 17 |
| new_family_proxy_strict | 805 → 221 | 224 → 126 |

- **Lost components:** 254 component glyphs have no token, including almost every bound radical form. Benchmark candidates containing each: `氵` 246, `扌` 185, `亻` 144, `钅` 118, `阝` 96, `讠` 85, `忄` 82, `纟` 81, `⺮` 79, `釒` 69, `糹` 57, `犭` 46. Every query that uses one as a clue is gone.
- 1,441 of the 2,914 covered candidates still contain at least one token-less component. This matters only for `bert_slot_raw`.
- The strict family-canonical slice has 17 queries; treat it as anecdote.

## Representations

Every trained variant shares one training path: `scaled_benchmark.trainRun`, used unchanged. That fixes the query head, direction embedding, candidate head and loss. Negatives are 256 random draws from covered train targets, batches are 1,024 queries, the learning rate is 0.01, and checkpoints are chosen by best covered-validation MRR. Only the glyph feature provider is swapped.

- `cnn_pixels`: the published `visual-{seed}.pt` checkpoints, trained on all training queries, re-ranked over the covered pool for continuity. Reloading them reproduces the published full-pool validation MRR exactly (0.7672 / 0.8115 / 0.7982).
- `cnn_pixels_covered`: the same CNN retrained on covered training queries only, with the published config except for the matched 120-epoch cap. It was not retuned.
- `bert_frozen`: frozen 768-d `word_embeddings` row → `Linear(768, 64)` + ReLU → same heads. The candidate tower sees only the target character's own row. A runtime check perturbed every other row and confirmed the candidate vector was unchanged; it passed for all 9 BERT runs.
- `bert_shuffled`: rows permuted across characters (seed 5011). `bert_random`: Gaussian with the table's per-dimension mean and std (seed 5012). Both use `bert_frozen`'s config.
- `bert_slot_raw`: no training. **Oracle-structure baseline, not a peer.** Each candidate is represented by its ground-truth decomposition slots as BERT vectors. The score is the mean cosine between each clue and the candidate's slot at that direction (`embedding_study.score_queries`). A missing direction or a token-less component contributes cosine 0. Canonical queries are exact symbolic matches by construction, so only its proxy slices are informative.
- `pixel_compose`: no learning. Each clue's 32×32 render is area-resized into the half its direction names: 16×32 for left/right, 32×16 for top/bottom. The halves are combined by pixel-wise max, and candidates are ranked by cosine to their own renders. The held-out-font slice renders both sides in Serif.

## Tuning (`bert_frozen`, seed 7, covered validation MRR only)

| lr | negatives | max epochs | Best val MRR | Selected epoch | Final loss |
|---:|---:|---:|---:|---:|---:|
| 0.01 | 256 | 27 | 0.0259 | 26 | 0.519 |
| **0.01** | **256** | **60** | **0.0269** | **30** | **0.268** |
| 0.003 | 256 | 60 | 0.0159 | 12 | 0.246 |
| 0.03 | 256 | 60 | 0.0169 | 55 | 0.400 |
| 0.01 | 512 | 60 | 0.0201 | 15 | 0.436 |
| 0.01 | 128 | 60 | 0.0230 | 13 | 0.162 |

The grid was fixed in code before any run. The best configuration (lr 0.01, 256 negatives) was then run at the matched cap of 120. Every configuration reached validation MRR of only 0.016–0.027, so the choice between them is noise.

## Full results (covered pool, Hit@1 / MRR)

The full table, with Hit@5, Hit@10, median rank and seed ranges, is in [summary.csv](results_scaled_bert/summary.csv). Deterministic variants are a single run.

| Slice | n | cnn_pixels (published ckpt) | cnn_pixels_covered | bert_frozen | bert_shuffled | bert_random | pixel_compose | bert_slot_raw (oracle) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| validation | 349 | 71.5% / 0.818 | 70.8% / 0.809 | 0.9% / 0.020 | 0.3% / 0.007 | 0.5% / 0.009 | 4.3% / 0.087 | 43.8% / 0.577 |
| seen_target_new_edge | 598 | 69.0% / 0.790 | 77.0% / 0.852 | 20.1% / 0.276 | 7.5% / 0.136 | 9.9% / 0.142 | 4.3% / 0.084 | 44.0% / 0.596 |
| new_target_canonical | 146 | 77.4% / 0.837 | 79.0% / 0.860 | 0.2% / 0.013 | 0.0% / 0.003 | 0.0% / 0.002 | 10.3% / 0.187 | 100% / 1.000 |
| new_target_proxy | 579 | 71.7% / 0.807 | 70.1% / 0.798 | 0.1% / 0.006 | 0.0% / 0.003 | 0.1% / 0.003 | 5.2% / 0.093 | 29.4% / 0.469 |
| new_family_canonical | 145 | 50.1% / 0.644 | 51.0% / 0.644 | 0.0% / 0.006 | 0.0% / 0.002 | 0.0% / 0.002 | 15.2% / 0.257 | 100% / 1.000 |
| new_family_proxy | 616 | 57.4% / 0.700 | 49.9% / 0.634 | 0.1% / 0.005 | 0.1% / 0.003 | 0.0% / 0.002 | 4.9% / 0.095 | 43.5% / 0.586 |
| new_target_proxy_font | 579 | 61.7% / 0.736 | 57.8% / 0.707 | 0.1% / 0.006 | 0.0% / 0.003 | 0.1% / 0.003 | 4.3% / 0.081 | 29.4% / 0.469 |
| new_family_canonical_strict | 17 | 49.0% / 0.611 | 43.1% / 0.573 | 0.0% / 0.018 | 0.0% / 0.002 | 0.0% / 0.001 | 35.3% / 0.416 | 100% / 1.000 |
| new_family_proxy_strict | 221 | 63.7% / 0.764 | 56.1% / 0.699 | 0.2% / 0.008 | 0.0% / 0.001 | 0.0% / 0.002 | 2.7% / 0.075 | 30.8% / 0.539 |

BERT representations do not depend on font, so their `_font` rows equal `new_target_proxy` by construction. The covered CNN's seed range is wide on small slices. For example, new-family canonical Hit@1 is 39.3–63.4%, and strict family canonical is 29.4–70.6%.

## Controls and contrasts ([effects.json](results_scaled_bert/effects.json))

- **Seen target, new edge is solvable by memorising targets.** Every target in this slice is a training target. Any model with a trainable per-target candidate vector can therefore score above chance there without reading the clue's content. `bert_random` has no pretrained content and still reaches 9.9% Hit@1 (seed range 0.0–27.6%); `bert_shuffled` reaches 7.5%. `bert_frozen` reaches 20.1%, which is above both controls: frozen − random MRR is +0.140 [+0.122, +0.158]. In the superseded 27-epoch sweep, `bert_frozen` beat the under-trained CNN on this slice (20.1% vs 13.6%). At the matched budget, the CNN gets 77.0% Hit@1 / 0.852 MRR, and CNN − BERT is +0.566 MRR [+0.541, +0.590].
- **Shuffled and random BERT are at chance on unseen targets.** They score ≤0.1% Hit@1 and MRR 0.001–0.004 on every new-target and new-family slice. For comparison, a uniform random ranking over 2,914 candidates has expected MRR of about 0.003 (computed, not in the output files). Leakage checks, none of which found anything:
  - The inductive masks are unchanged from `trainRun`, and a test covers the restricted case.
  - The candidate-tower isolation check passed.
  - Query-feature shuffle: `bert_random` new-target proxy Hit@1 is 0.1%.
- **`bert_frozen` − `bert_random` on new targets** is tiny but sometimes nonzero. MRR differences: canonical +0.011 [+0.005, +0.018], proxy +0.003 [+0.001, +0.006], family canonical +0.003 [+0.000, +0.008], family proxy +0.001 [−0.000, +0.003]. Hit@1 differences are ≤0.002. `bert_frozen` − `bert_shuffled` is similar. Pretrained content carries a trace of compositional signal, far below anything usable.
- **`cnn_pixels_covered` − `pixel_compose`** (MRR): new-target proxy +0.696 [+0.656, +0.733], new-family proxy +0.543 [+0.510, +0.576], new-family canonical +0.387 [+0.321, +0.456]. On the 17-query strict family-canonical slice the difference is +0.157 [−0.061, +0.371].
- **`pixel_compose` on the full 4,000-candidate benchmark** (deterministic) vs the published visual CNN (means of 3 seeds, from [SCALED_FINDINGS.md](SCALED_FINDINGS.md)):

| Slice (full pool) | pixel_compose Hit@1 / MRR | published visual Hit@1 / MRR |
|---|---:|---:|
| new_target_canonical | 9.3% / 0.159 | 75.2% / 0.835 |
| new_target_proxy | 5.5% / 0.091 | 67.9% / 0.782 |
| new_family_canonical | 8.0% / 0.141 | 42.8% / 0.565 |
| new_family_proxy | 4.6% / 0.084 | 50.7% / 0.646 |
| new_target_proxy_font | 2.8% / 0.059 | 56.7% / 0.698 |

  A fixed half-canvas overlap rule accounts for only a small part of the trained CNN's score.
- **`bert_slot_raw` proxy slices** (oracle structure): 29.4% Hit@1 on new-target proxy and 43.5% on new-family proxy. When given the true decomposition of every candidate, BERT similarity between a sibling and the component it shares recovers about a third of proxies. That is a statement about BERT neighbourhoods plus oracle structure, not a retrieval system.

## Did each trained variant train?

From run `history` ([manifest](results_scaled_bert/manifest.json) `training_diagnostics`):

| Variant (120 cap) | Epoch-0 val MRR | Epoch-1 loss | Final loss | Selected val MRR | Final-epoch val MRR |
|---|---|---|---|---|---|
| cnn_pixels_covered | 0.0015 / 0.0029 / 0.0024 | 4.77 / 4.71 / 4.72 | 0.751 / 0.598 / 0.518 | 0.809 / 0.789 / 0.831 | 0.771 / 0.739 / 0.795 |
| bert_frozen | 0.0015 / 0.0016 / 0.0031 | 4.87 / 4.82 / 4.87 | 0.198 / 0.202 / 0.218 | 0.027 / 0.018 / 0.014 | 0.016 / 0.006 / 0.004 |
| bert_shuffled | 0.0024 / 0.0022 / 0.0029 | 4.88 / 4.91 / 4.91 | 0.235 / 0.238 / 0.241 | 0.007 / 0.009 / 0.005 | 0.004 / 0.003 / 0.002 |
| bert_random | 0.0023 / 0.0078 / 0.0030 | 4.80 / 4.82 / 4.81 | 0.226 / 0.224 / 0.209 | 0.005 / 0.008 / 0.014 | 0.004 / 0.002 / 0.006 |

- **CNN:** trains in all seeds, with no plateau collapse.
- **BERT variants:** optimisation works, but validation never rises meaningfully above chance. This is overfitting to training targets, not a failed optimiser.
- **`bert_random` seed 19:** selected epoch 0, the untrained model.

## Limits; what this does NOT show

- **The covered pool is a harder and less representative pool for both models.** It removes almost every bound radical (`氵 扌 亻 钅 阝 讠 忄 纟 …`), 27% of candidates and about 60% of evaluation queries. What remains is characters built from free-standing characters. Covered-pool numbers should not be read as the CNN's general performance; the full-pool numbers are in [SCALED_FINDINGS.md](SCALED_FINDINGS.md). The comparison also says nothing about `氵`/`亻`-type clues, which BERT cannot express at all.
- **Frozen input-token embeddings only.** No contextual BERT states, no fine-tuning, no glyph-aware language model (for example ChineseBERT's glyph encoder). The adapter is one linear layer.
- **The CNN is near, but not clearly at, convergence at 120 epochs.** Two of three seeds select epochs 115 and 119. The BERT gap is not budget-limited: BERT validation peaks by epoch 30 and then declines.
- **Same structural labels as the parent benchmark.** Proxies share an exact component, so this is not human resemblance.
- **Intervals** resample targets after averaging each target's queries and seeds (10,000 resamples, seed 812). They are conditional on one split, three seeds and fixed provider seeds, and are not multiplicity-corrected. Deterministic variants contribute one run.
- **`pixel_compose` is one hand rule** (half canvas, area resize, max). Other compositions were not tried.

## Runtime, code versions and artifacts

The final study (tuning, cap-120 sweep, baselines) took 970.4 s on CPU with 6 threads: tuning 102.3 s, trained runs 859.5 s, untrained baselines 3.2 s, preparation 1.5 s. Training throughput was 4,803–4,862 examples/s for `cnn_pixels_covered` and 24,515–25,887 examples/s for the BERT variants. Environment: Python 3.14.0, PyTorch 2.14.0+cpu, MLflow 3.16.1, safetensors 0.8.0.

MLflow experiment `sishi-scaled-bert-v1` (`artifacts/mlflow/study.db`) has one parent run (`scaled-bert`) per sweep: cap 27, 60 and 120. Each parent has nested runs for every tuning config, seed and baseline, with per-epoch loss and validation MRR. Parent run IDs are in `budget_log.json`.

**Code hashes.**
- Every file in `results_scaled_bert/` and `results_scaled_bert/superseded_60epochs/` was produced by `scaled_bert.py` with sha256 `6e5ccc99…`, the committed version.
- `results_scaled_bert/superseded_27epochs/` was produced by `fe7ff065…`. That version differed only in two ways. First, it had no `--matched-epochs` option: the CNN was fixed at 27 epochs and BERT used its tuned 60. Second, it lacked the budget fields in `training_diagnostics`, `matched_epoch_cap` in the manifest, and one phrase in `tuning_rule`. A 2-epoch smoke run gave byte-identical `summary.csv` and `effects.json` under both versions.

**Artifacts.**
- [coverage.json](results_scaled_bert/coverage.json): pool and slice counts before and after the coverage filter, drop reasons, lost components.
- [manifest.json](results_scaled_bert/manifest.json): configs, tuning log with per-epoch curves, training and budget diagnostics, isolation check, timings, environment, BERT source manifest, benchmark sha256, and code sha256 of `scaled_bert.py` and every file it imports.
- [budget_log.json](results_scaled_bert/budget_log.json): the 27 → 60 → 120 cap decisions, with per-run selected epochs and parent run IDs.
- [summary.csv](results_scaled_bert/summary.csv) (`pool` column; `pixel_compose_full_pool` is the 4,000-candidate run) and [effects.json](results_scaled_bert/effects.json).
- `runs/{variant}-{seed|fixed}.json`: per-query rank, top-10 and training history.
- Code: [scaled_bert.py](scaled_bert.py), run with `python -m experiments.scaled_bert --matched-epochs 120 --max-epochs 120`. Tests: `tests/test_scaled_bert.py`. Retrained checkpoints and logs are in `artifacts/scaled-bert/` (git-ignored); checkpoints there are from the cap-120 run.
