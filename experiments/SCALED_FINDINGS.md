# Scaled benchmark: visual resemblance vs target memorisation

Completed 2026-11-11. **Automatic structural benchmark, not human-judged relevance.** Labels come from Make Me a Hanzi decompositions. A proxy query swaps one component for a *sibling* character that has the same component in the same position. That label is a structural hypothesis ("shared component at same position looks alike"), not a perception judgment.

## Answer

Yes, on this benchmark. The visual model retrieves never-trained targets from 4,000 candidates. The target-ID control cannot. Values are means over 3 seeds; chance Hit@1 is 0.025%.

| Slice | Visual Hit@1 | Visual MRR | ID-control Hit@1 | Visual − ID, MRR [95% target bootstrap] | Visual − ID, Hit@1 |
|---|---:|---:|---:|---:|---:|
| New target, canonical | 75.2% | 0.835 | 0.0% | +0.832 [+0.808, +0.856] | +0.752 [+0.720, +0.784] |
| New target, proxy | 67.9% | 0.782 | 0.0% | +0.775 [+0.754, +0.796] | +0.674 [+0.647, +0.699] |
| New family, canonical | 42.8% | 0.565 | 0.0% | +0.562 [+0.532, +0.592] | +0.428 [+0.396, +0.461] |
| New family, proxy | 50.7% | 0.646 | 0.0% | +0.620 [+0.596, +0.643] | +0.485 [+0.459, +0.511] |

The contrast itself is weak evidence. A held-out target has no trained ID embedding, so an ID control sits at chance on new targets by construction. The informative number is the visual model's absolute score on targets whose glyphs never entered training. Shuffling query glyph images drops visual new-target proxy Hit@1 from 67.9% to 0.1%, so the score depends on the clue images.

**Fairness.** Hyperparameters were tuned on `visual` only. `hard` received 3 extra validation-only configurations after it collapsed. `no_direction` and `target_id` were not tuned. `no_direction` did not train properly (see below), so the visual − no_direction gap measures a failed optimisation, not the value of direction.

![Hit@1 by slice](results_scaled/comparison.png)

## Setup

- **Corpus.** 7,646 entries with `⿰`/`⿱` and two single known components. 7,451 render in all three fonts (target and both components). A deterministic cap keeps **4,000 candidates** (3,075 left/right, 925 top/bottom). All 4,000 are in every evaluation index.
- **Held-out families H.** 28 (component, direction) pairs, drawn round-robin from frequency bins 2–3, 4–9, 10–29 and 30–120 targets. Family sizes range from 2 to 82 targets. 533 targets (13.3%) contain an H pair. No training or validation target contains an H pair, and no training query uses one.
- **Target split** (non-family targets, stratified by layout): train 2,427 / validation 346 / test 694.
- **Queries.** Each training target contributes its canonical pair, each single clue, and sibling proxies (at most 2 per target slot, siblings drawn only from train targets). 20% of train proxy edges are held out, leaving 13,015 training queries. Evaluation uses two-clue queries only.
- **Evaluation filters** (counts in manifest):
  - Targets whose own glyph appears as a training query input are dropped: 20 validation, 56 test, 35 family.
  - Test and validation targets with a component never seen in training are dropped: 239 test, 128 validation.
  - Queries whose exact pair set equals a training query are dropped: 9.
  - Held-out edges whose (sibling, target) pair occurs in training at another slot are dropped: 1.
- **Model.** The pilot `Retriever` is unchanged. Minibatches have 1,024 queries. Each step re-encodes all 3,414 training glyphs in one of the two training fonts, alternating by epoch. Loss is the pilot's. Positives are all train targets with an identical query signature. Negatives are drawn only from train targets.
- **Checkpoint.** Best validation MRR, except `target_id`, which uses the final epoch. Its validation targets have untrained IDs, so its validation MRR is noise.
- **Ambiguity.** Structurally consistent candidates per evaluated query: the candidate has each clue's component, or for a sibling clue the shared component, at that position. Means are 1.000–1.012 per slice; 98.8–100% of queries have exactly one consistent candidate. Values are in manifest `ambiguity`.

| Slice | Queries | Targets |
|---|---:|---:|
| seen_target_new_edge | 1,431 | 1,128 |
| new_target_canonical | 398 | 398 |
| new_target_proxy | 1,510 | 399 |
| new_target_proxy_font (Serif) | 1,510 | 399 |
| new_family_canonical | 498 | 498 |
| new_family_proxy | 1,681 | 498 |
| validation (canonical + proxy) | 944 | 198 |

## Tuning (seed 7, validation MRR only)

| Variant | lr | negatives | hard fraction | warm-up epochs | Validation MRR |
|---|---:|---:|---:|---:|---:|
| visual | 0.003 | 12 | – | – | 0.386 |
| visual | 0.01 | 12 | – | – | 0.414 |
| visual | 0.01 | 48 | – | – | 0.663 |
| visual | 0.01 | 128 | – | – | 0.699 |
| visual | 0.02 | 128 | – | – | 0.251 |
| **visual** | **0.01** | **256** | – | – | **0.767** |
| hard | 0.01 | 256 | **0.25** | 0 | **0.823** |
| hard | 0.01 | 256 | 0.125 | 0 | 0.575 |
| hard | 0.01 | 256 | 0.5 | 3 | 0.784 |

All runs used batch 1,024, 27 epochs, temperature 0.1 and Adam. Frozen for the sweep: lr 0.01, 256 negatives; `hard` uses 64 hard + 192 random negatives. Every configuration was still improving at epoch 27, so the models are under-trained. One more configuration (visual, lr 0.03, 12 negatives) was aborted after a few seconds and never scored.

## Full results

Means over seeds 7/19/43, with the seed range for Hit@1 in brackets. Full table with Hit@5, Hit@10 and median rank: [summary.csv](results_scaled/summary.csv). All intervals: [effects.json](results_scaled/effects.json).

| Slice | Visual Hit@1 | Hard Hit@1 | No-dir Hit@1 | Target-ID Hit@1 | Visual MRR | Hard MRR | No-dir MRR | Target-ID MRR |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| validation | 68.6% (65.1–70.9) | 52.1% (23.5–73.0) | 3.5% (0.1–7.5) | 0.0% | 0.792 | 0.643 | 0.077 | 0.002 |
| seen_target_new_edge | 66.7% (64.4–68.1) | 49.0% (21.9–70.0) | 1.8% (0.1–3.9) | 8.9% (0.0–13.8) | 0.776 | 0.609 | 0.052 | 0.156 |
| new_target_canonical | 75.2% (74.9–75.9) | 55.2% (29.6–77.9) | 9.0% (0.0–21.1) | 0.0% | 0.835 | 0.670 | 0.159 | 0.002 |
| new_target_proxy | 67.9% (66.0–69.3) | 50.4% (21.3–71.5) | 2.0% (0.1–4.6) | 0.0% | 0.782 | 0.627 | 0.058 | 0.002 |
| new_family_canonical | 42.8% (42.4–43.6) | 31.2% (15.1–43.8) | 2.7% (0.0–6.4) | 0.0% | 0.565 | 0.439 | 0.071 | 0.002 |
| new_family_proxy | 50.7% (46.1–56.9) | 38.0% (19.6–52.1) | 1.3% (0.1–2.9) | 0.0% | 0.646 | 0.513 | 0.044 | 0.002 |
| new_target_proxy_font | 56.7% (51.7–60.7) | 40.8% (18.4–57.4) | 1.7% (0.3–3.8) | 0.0% | 0.698 | 0.544 | 0.049 | 0.002 |
| new_family_canonical_strict | 54.3% (54.0–54.9) | 39.1% (21.0–56.7) | 5.8% (0.0–13.4) | 0.0% | 0.698 | 0.523 | 0.130 | 0.002 |
| new_family_proxy_strict | 56.5% (51.6–62.7) | 44.5% (25.2–61.2) | 1.5% (0.2–3.0) | 0.0% | 0.716 | 0.587 | 0.054 | 0.002 |
| new_target_proxy_shuffled (control) | 0.1% | 0.0% | 0.0% | 0.0% | 0.003 | 0.003 | 0.002 | 0.002 |

- **Families are harder than new targets.** New-family canonical MRR is 0.565, against 0.835 for new-target canonical. Visual Hit@10 is 80.1% / 88.2% on family canonical / proxy, and 95.0–96.5% on Sans new-target slices.
- **"Strict" family subset.** This is a post-hoc breakdown of the same queries. It keeps the 10 of 28 H components whose glyph never appears in training in any position and is not a training target. Scores are *higher* there: MRR 0.698, against 0.565 for all families. The other 18 H glyphs do appear in training, at a different position. For example, `阝` on the left and on the right is the same glyph with a different meaning, and `日`, `目` and `女` appear in other slots. A likely explanation is confusion between characters that share a glyph at different positions. This was not tested further.
- **Held-out Serif font.** New-target proxy MRR falls from 0.782 to 0.698. Query and candidates are both rendered in Serif.
- **Seen target, new edge.** Target-ID seeds 7 and 19 reach 13.1% / 13.8% Hit@1; seed 43 failed to train (final loss 4.29, Hit@1 0.0%). Visual reaches 66.7%. Unlike the pilot, memorising target IDs does not match visual retrieval here.

## Hard negatives and direction

**Earlier collapse.** In the first sweep, `hard` (128 hard + 128 random negatives) sat at chance on every slice, including validation. The diagnosis:

- **Loss.** Loss went to 4.80 at epoch 1 and stayed flat. It never went NaN or diverged. Checkpoints were selected at epochs 22/21/27, with validation MRR ≤ 0.006.
- **Mechanism, from a 12-step replay.** At initialisation, candidate vectors are almost identical (mean cosine 0.999). With half the negatives hard-mined, they become exactly identical (cosine 1.000) within 2 steps. 61% of encoder features go permanently zero and the gradient norm falls to 0.01, so training stalls. Visual with random negatives leaves this state (cosine 0.978 by step 9).
- **False-negative hypothesis: rejected.** Positives already include every train target with an identical signature. Every train target contributes its single clues, so single clues are fully grouped. Among 2,000 sampled training queries, only 1 had any structurally consistent candidate left among allowed negatives. Its share of mined top-128 negatives was 0.0004% (visual-7 checkpoint) and 0% (hard-7 checkpoint and fresh init). The positive set was therefore not changed.

**After the fix.** With 25% hard negatives, `hard` trains in all three seeds, but escape from the plateau is late and seed-dependent: final validation MRR is 0.823 / 0.390 / 0.716. Hard − visual is negative on every slice; for example, new-target proxy MRR is −0.155 [−0.170, −0.140] and new-family proxy MRR is −0.129 [−0.145, −0.113]. All hard runs were still rising at epoch 27. This reflects how late hard escapes the plateau within a fixed 27-epoch budget. It is **not** evidence that hard negatives produce worse rankings at convergence.

**`no_direction` did not train properly.** It shows the same 4.80 plateau. Seed 7 left it only at epoch ~25 (final validation MRR 0.009), and seeds 19 and 43 reached only 0.155 and 0.067. It was not given extra configurations. The visual − no_direction gap (for example +0.720 MRR on new-target proxy) cannot be attributed to direction binding.

## Leakage checks

These were run because 75% Hit@1 on unseen targets over 4,000 candidates is high.

- **Query path.** The query tower receives only the features of the query's input glyphs (components or siblings); the target index never enters it. Tests assert that no evaluated query contains its own target glyph.
- **Proxy-shuffle control** (query glyph features permuted, seed 701, as in the pilot): visual new-target proxy Hit@1 is 0.1%, MRR 0.003.
- **Training exposure.** No validation, test or family target is a training query target, a training sibling, a column in the training mask, or a training query input glyph (0 in each case). No H pair occurs in any training query or any train/validation target (0).
- **Near-duplicate images.** For every evaluated new target, the nearest training-target image (L2, Sans render) is never an exact duplicate, and none is within L2 1.0. Median distances are 7.3 (test) and 8.2 (family).
- **Duplicate decompositions.** 14 candidates share an identical decomposition with another candidate. 5 of them are evaluated new targets; a query counts as an error when the twin ranks first.
- **Reproducibility.** The visual runs from the earlier sweep and from this sweep match exactly (same loss and validation MRR at every epoch). Rebuilding `benchmark.json` from scratch is byte-identical.

Nothing found explains the score other than the model mapping component images plus directions onto the composite glyph image. That is close to the rendering rule itself: canonical queries show the target's own parts.

## What this does NOT show

- **Not human resemblance.** Sibling proxies share an exact component. Real users type looser look-alikes such as `美/top`. Human-judged queries remain untested at scale.
- **No conclusion on hard negatives or direction** (see above).
- **The ID-control gap is near-tautological** on new targets.
- **Limited coverage.** The pool is capped at 4,000 of 7,451 eligible characters. Only `⿰`/`⿱` two-part characters are included: no enclosures and no deeper IDS trees.
- **Under-trained.** The best epoch is the final epoch for every visual and hard run.
- **Interval scope.** Intervals resample targets after averaging each target's queries and seeds (10,000 resamples, seed 812). They are conditional on split seed 2026, three model seeds and one capped pool, and are not multiplicity-corrected.
- **Untrained encoder only; no raw-pixel baseline.** Epoch-0 visual models (random weights) score 0.0% Hit@1 and MRR 0.001–0.003 on validation for seeds 7/19/43, against 65.1–70.9% and 0.767–0.812 after training (run JSON `history`). Performance is learned, not a property of the random architecture. No raw-pixel overlap baseline was run, so how far a hand-built component-overlap score would get is unknown.

## Superseded run

[summary_prefix.csv](results_scaled/summary_prefix.csv) records the first sweep. In that sweep, `hard` used 50% hard negatives and collapsed. It was superseded because the hard variant had not trained, and because one held-out edge shared a (sibling, target) pair with training. Its visual, no_direction and target_id rows match this sweep, apart from that one dropped query. In the first sweep, target_id was initially checkpointed by validation MRR (epochs 4/9/1); it was re-run with final-epoch selection before the prefix summary was written.

## Runtime and artifacts

The final 12-run sweep took 1,342.5 s on CPU with 6 threads. Training throughput was 3,416–3,669 examples/s across variants. The earlier sweep took 2,478.9 s on the same machine; throughput was lower then, and the cause was not established. Preparation (parsing, glyph check, cached render) took 5.9 s.

Environment: Python 3.14.0, PyTorch 2.14.0+cpu, MLflow 3.16.1. The MLflow experiment `sishi-scaled-benchmark-v1` is stored in `artifacts/mlflow/study.db`. Tuning and sweep runs each have their own parent, and every variant × seed is a nested run with per-epoch loss and validation MRR.

- [benchmark.json](results_scaled/benchmark.json): candidates, splits, H, and every query with its slice and consistent-candidate count, plus source and font sha256. Reusable for other model families.
- [manifest.json](results_scaled/manifest.json): config, tuning log, counts, exclusions, ambiguity, environment, timings and code hashes.
- `results_scaled/runs/{variant}-{seed}.json`: training history, plus per-query rank and top-10.
- Code: [scaled_benchmark.py](scaled_benchmark.py). Tests: `tests/test_scaled_benchmark.py`.

`code_sha256` in the manifest and run files matches `scaled_benchmark.py` at commit `6ee65be`, the code that produced these results. A later refactor (helper reuse, hoisted lookups) changed the file hash only: a rebuilt `benchmark.json` and a 3-epoch, 4-variant, seed-7 run (losses, validation metrics, per-query ranks and top-10) were byte-identical before and after. The full sweep was not rerun on the refactored code.
