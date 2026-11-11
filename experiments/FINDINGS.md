# First proxy-learning experiments

Completed 2026-09-05. **Small learning laboratory, not product validation.** Labels are author-proposed visual hypotheses, not human judgments. No external training corpus, pretrained model, FFT descriptor, or IDS matcher used.

## Six answers

| Question | Finding | Training implication |
|---|---|---|
| Can direction embeddings distinguish `美-top` from `美-bottom`? | They produce different rankings; correct meaning remains unreliable. Visual model prefers top for `差` in 2/3 seeds; hard-negative model only 1/3. Direction-blind model produces identical results. | Keep direction binding. Add direct same-proxy, different-position supervision and reversed-layout distractors. |
| Can multiple proxy pairs combine usefully? | Yes within this pilot. Visual MRR rises **0.586 → 0.705**; Hit@5 **94.4% → 100%** on seen queries. Held-out combinations also work. | Preserve pair lists; evaluate missing clues separately. |
| Does adding a misleading pair hurt ranking? | Yes. Visual MRR falls **0.705 → 0.615**, though Hit@5 stays 100%. Hard-negative MRR falls **0.981 → 0.596**. | Top-five alone hides damage. Test noisy-query training and confidence-aware pooling next. |
| Do hard negatives improve top five? | No measured Hit@5 gain on held-out proxy edges: both **98.1%**. Ordering improves: Hit@1 **46.3% → 77.8%**, MRR **0.669 → 0.867**. | Keep hard mining as candidate for next stage; validate gains in larger, harder pools. |
| Visual resemblance or memorized target IDs? | Some visual transfer, substantial memorization risk. Target-ID control still reaches **92.6%** on held-out proxy edges. Novel-target Hit@5: visual **22.2%**, hard **33.3%**, ID **0%**; only three novel targets. | Current evidence cannot establish robust resemblance learning. Novel-target and alias-only tests must gate progress. |
| Untrained proxy-target combination? | Yes for held-out edges to known targets: **98.1%** Hit@5. Recombining individually seen edges: **100%** across 16 unseen pair sets. This does not imply unseen-target success. | Keep distinct edge, combination, target and font splits. |

MRR averages reciprocal target rank: rank 1 contributes 1; rank 2 contributes 0.5. All percentages average three seeds. One intended target per record; ambiguous alternatives still count against that intended target at evaluation.

![Learned retrieval comparisons](results/comparison.png)

## Setup

- **24 targets, 96 candidates.** 18 training targets, three validation targets (`羔 杰 林`), three test targets (`杜 杠 材`). Remaining candidates are distractors. Candidate inventory and order saved in [manifest](results/manifest.json).
- **72 training records.** Per target: first clue alone, second clue alone, second-clue alias alone, original two-clue query. Two training fonts alternate by epoch.
- **18 held-out proxy edges.** First-clue alias never paired with its target during training, alone or in a longer query. Some glyphs occur in other roles; `美` is a candidate distractor but never a training query proxy. This is not a completely unseen-glyph test.
- **16 held-out combinations.** Both constituent edges seen individually; their complete pair set absent from training globally. Exclude two pair sets that reproduce another target's training query (`休/体`).
- **Three novel targets.** Their glyph features receive no loss contribution: neither positive nor negative candidate during training. All their test proxy glyphs occur in training queries. Targets remain in the 96-candidate evaluation index.
- **Fonts:** installed `NotoSansSC-VF.ttf` and `simhei.ttf` for training; `NotoSerifSC-VF.ttf` held out. Use default font axes, 80px rendering, ink crop preserving aspect ratio, 28px maximum ink extent, 32px canvas, float32 ink in [0,1]. Font SHA-256 hashes saved. No font binaries copied into repo.
- **Model:** shared two-layer CNN (8/16 channels, ReLU, average pooling), 64-dimensional glyph features, learned 8-dimensional direction embeddings, nonlinear query head, masked mean over pairs, 32-dimensional normalized query/candidate vectors. Shared encoder has no BatchNorm or cross-example normalization. Candidate tower receives whole rendered glyph. No proxy IDs or target IDs enter visual scoring.
- **Training:** Adam, learning rate 0.003, temperature 0.1, full 72-record batch, 100 epochs, seeds 7/19/43. Fixed final checkpoint; no validation/test checkpoint selection. Each query gets 12 distinct negatives. Hard variant uses six highest-scoring eligible negatives plus six random; random variant uses 12 random. Same architecture, initial seed, training records, epochs and fonts.
- **Ambiguity:** identical training query signatures share all known positive targets. Loss is negative log probability mass assigned to that positive set among sampled negatives. No exact-signature positive used as negative. Unknown semantic relevance among other candidates remains unannotated.
- **Controls:** `no_direction` zeroes direction features; `target_id` replaces candidate image tower output with a learned target lookup while retaining visual query encoder. ID control has extra candidate parameters; an architectural diagnostic, not a matched parameter-budget winner comparison.

Initial training/evaluation sweep completed in **35.7 seconds** on CPU with two PyTorch threads, excluding installation and later diagnostics. Timing is one run observation, not a latency benchmark; verification replay duration is stored in manifest. Environment: Python 3.14.0, PyTorch 2.14.0+cpu, NumPy 2.5.2, Pillow 12.3.0. Dependency versions locked in repository lockfile.

## Detailed observations

### Direction matters; `美` semantics remain unstable

On 18 original two-clue queries, visual target score exceeds its direction-reversed version for **15/18 targets in every seed**. Hard-negative model achieves **18/18 in every seed**. Direction-blind model cannot distinguish reversal; its two-clue Hit@5 is still 100%. High Hit@5 therefore does not establish correct spatial reasoning.

For `差`, changing only `美` direction gives:

| Model | Seed 7 top / bottom rank | Seed 19 | Seed 43 |
|---|---|---|---|
| Visual/random | 4 / 5 | 4 / 2 | 7 / 8 |
| Visual/hard | 11 / 1 | 56 / 11 | 8 / 56 |
| No direction | 10 / 10 | 5 / 5 | 9 / 9 |

This single-clue proxy was never trained as query input. Different outputs prove sensitivity, not semantic correctness. For ordinary layout reversal, original queries are seen and reversed queries are a stress test; this is not a fully held-out spatial benchmark.

### Combining clues helps, but easy anchors explain part of success

`美-top + 工-bottom → 差` was absent from training. Visual/random ranks `差` **2, 2, 1**; visual/hard ranks **1, 1, 1**. For hard seed 7, complete top five: **差 忠 羞 恙 羔**. Target-ID control also ranks `差` first for all three seeds, so this example alone cannot validate visual candidate generalization.

Post-run diagnostic probes, with checkpoints unchanged:

| Query form | Visual Hit@5 | Visual MRR | Hard Hit@5 | Hard MRR |
|---|---:|---:|---:|---:|
| Held-out alias + correct anchor | 98.1% | 0.669 | 98.1% | 0.867 |
| Alias alone | 87.0% | 0.488 | 74.1% | 0.608 |
| Correct anchor alone | 88.9% | 0.580 | 98.1% | 0.721 |
| `火` substituted for alias, anchor retained | 72.2% | 0.477 | 81.5% | 0.496 |

Visual alias-plus-anchor improves MRR by 0.090 over anchor alone. Hard model already gets 98.1% Hit@5 from anchors alone, although adding the alias improves MRR. Uniform pooling uses useful clues but offers no learned trust mechanism for misleading inputs. The `火` substitution is an algorithmic corruption probe, not human-judged irrelevance.

### Hard negatives sharpen familiar discrimination; novel-target failures persist

Held-out edge MRR improves 0.198 with hard mining; held-out combination MRR improves 0.200. Hit@5 is saturated. Mean-pooling damage from misleading clues is larger after hard mining. That tradeoff matters before adopting the loss unchanged.

Novel-target details:

| Target | Visual/random ranks, seeds 7 / 19 / 43 | Visual/hard ranks |
|---|---|---|
| 杜 | 10 / 27 / 10 | 72 / 58 / 57 |
| 杠 | 45 / 55 / 29 | 87 / 80 / 61 |
| 材 | 5 / 5 / 6 | 2 / 2 / 2 |

Hard model's entire novel-target top-five gain comes from `材`, visually close to trained `村`. It badly worsens `杜` and `杠`. Three related left/right targets cannot estimate broad zero-shot performance. Expanding from this result directly to 30,000 candidates would be premature.

Held-out Serif font: visual edge Hit@5 **98.1% → 96.3%**, MRR **0.669 → 0.612**. Useful limited font transfer; same-font query and candidate change together. Mixed-font query/candidate retrieval remains untested.

Shuffling proxy image assignments with directions preserved drops visual edge Hit@5 to **55.6%**, MRR to **0.300**. Pixels matter, but this alone cannot distinguish perceptual generalization from learned image identity. Candidate-shuffle rankings are also retained in raw results.

## Uncertainty and limits

Paired 95% bootstrap intervals resample **targets**, after averaging each target's effect across seeds; 10,000 resamples, seed 812. Seeds and font variants are not independent human observations. Intervals are conditional on this hand-selected pilot and three model seeds, not population confidence or multiplicity-corrected tests.

| Contrast | Mean MRR change | Target-bootstrap interval |
|---|---:|---:|
| Two clues minus first clue | +0.119 | [+0.019, +0.225] |
| Misleading third clue minus two clues | −0.091 | [−0.159, −0.027] |
| Hard minus random, held-out edge | +0.198 | [+0.085, +0.295] |
| Hard minus random, held-out combination | +0.200 | [+0.111, +0.292] |
| Held-out alias + anchor minus anchor alone | +0.090 | [+0.009, +0.180] |
| Visual minus IDs, novel target | +0.060 | [−0.030, +0.152] |

Full seed ranges: [summary.csv](results/summary.csv). All contrasts: [effects.json](results/effects.json). Main single/multiple comparisons reuse trained queries; alias/combination/target/font slices carry stronger holdout evidence. Wrong-clue stress queries are derived from seen queries. Three-seed and three-target limits remain severe. Labels reflect this experiment author's hypotheses, not independent human perception. No credible product-accuracy claim follows.

![Learning curves](results/learning.png)

## Next training stages

1. **Fix data before scaling model.** Build independently judged query pairs with alias-only, anchor-only, both, wrong clue, and direction-swap versions. Include `美` above/below regions across several targets; collect graded resemblance and plausible alternative targets. Keep human test labels untouched by synthetic generation.
2. **Expand compositional holdout.** Next pilot: several hundred targets across top/bottom, left/right and enclosures. Hold out target families and proxy-target edges before font augmentation. Keep a full candidate index, but explicitly distinguish inductive training (no unseen-target negatives) from any transductive experiment.
3. **Keep this CNN as baseline.** Test one change at a time: pair dropout/noisy-clue training, confidence-weighted pooling, then local candidate-region matching. Require improvements on alias-only and unseen-target slices, not merely familiar two-clue Hit@5.
4. **Retain random/hard comparison.** Match negative count and training budget. Include direction-confusable candidates and filter judged alternative positives. Track novel-target regressions (`杜`, `杠`) alongside MRR gains.
5. **Increase candidate pool in stages.** 96 → 1,000 → intended 30,000, with unchanged human test protocol. Report Hit@1/5/10, MRR, candidate coverage and latency at every stage. Reassess top-five gains when ceiling disappears.

No final-product model trained or claimed ready. Left untried: human labels, unknown-position/enclosure directions, explicit confidence, local-region attention, mixed-font matching, large candidate inventories, calibrated confidence and multiple-positive human relevance metrics.

## Artifacts and reference

Verification: all 12 model/seed runs replayed with identical epoch histories, query scores, ranks and complete candidate orderings in the recorded environment. Replay took 82.6 seconds. All 27 tests passed; combined production/experiment branch-aware coverage 97.00%. Ruff lint/format, mypy and dependency-lock checks passed. Notebook's five code cells executed and matched saved outputs. Simplifier cleanup preserved experiment behavior.

Start with [Proxy_Learning.ipynb](Proxy_Learning.ipynb). Implementation: [proxy_lab.py](proxy_lab.py); analysis: [analyze.py](analyze.py); labels: [proxy_queries.json](proxy_queries.json). Each model/seed JSON contains all epoch probe rankings and per-query final ranks/top-five/full rankings. Local `.pt` files retain checkpoints and rendered tensors; ignored by Git and regenerated by commands in [README](README.md).

Style adapted from [AI-Journal-Club/First_data_challenge](https://github.com/AI-Journal-Club/First_data_challenge): small explicit PyTorch model, short notebook, observable training, plots, findings and untried next steps. No code or data copied. Deterministic run/environment logging follows [PyTorch reproducibility guidance](https://docs.pytorch.org/docs/stable/notes/randomness.html); exact reproducibility across hardware/releases remains outside this pilot's evidence.
