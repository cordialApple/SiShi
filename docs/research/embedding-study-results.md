# Embedding Study Results

2026-09-21. Full protocol: `experiments/EMBEDDING_STUDY.md`.
54 configurations: three seeds, three representations, four layout methods, two retrieval methods.
60 epochs per learned configuration. All results below from frozen Chinese BERT input-token
vectors, not contextual sentence embeddings or a glyph-aware language model.

## Answers To Three Questions

### 1. Is structural information present?

**Evidence yes, modestly and for outer-layout labels.** Held-out balanced accuracy:

| Representation / classifier | Balanced accuracy, mean +/- seed SD |
| --- | --- |
| BERT / raw cosine 5-NN | 40.44% +/- 1.56 |
| BERT / linear probe | 45.28% +/- 1.63 |
| BERT / small MLP | 46.31% +/- 0.38 |
| Shuffled BERT identities / MLP | 34.69% +/- 0.33 |
| Random IDs / MLP | 33.50% +/- 0.94 |
| BERT / shuffled-label linear probe | 33.96% +/- 1.26 |

Three-class balanced chance baseline: 33.33%. Pretrained table exposes label-related signal
beyond arbitrary character IDs. Does not prove it represents human visual resemblance:
semantic/component correlations can also predict layout. Shared families cross the character
split, and pretraining exposure is uncontrolled.

### 2. Can a small mapping extract it?

**Yes for this layout task, with limited performance.** MLP macro-F1: 0.4644 +/- 0.0057 versus
raw cosine 5-NN 0.4041 +/- 0.0207. Linear probe balanced accuracy improves, but its macro-F1
0.3913 is below raw 5-NN; metric choice matters. None is reliable enough for a hard candidate
filter. A misclassified layout must not remove the intended target.

Training can overfit strongly: seed-7 BERT MLP training loss falls from 1.1088 to 0.0151.
Low training loss is not evidence of strong held-out performance. Checkpoints selected by
validation macro-F1, not final epoch or test results.

### 3. Does ordinary embedding distance already solve proxy resemblance?

**Not reliably in this experiment.** Five held-out alternate-proxy queries, 3,256 candidates:

| Representation / retrieval | Mean Hit@10 | Mean MRR |
| --- | --- | --- |
| BERT / raw cosine | 0.0% | 0.0006 |
| BERT / learned projection | 46.7% | 0.2140 |
| Shuffled BERT / learned projection | 26.7% | 0.1602 |
| Random IDs / learned projection | 46.7% | 0.1780 |

Projection improves this tiny alias slice, but random-ID features match its Hit@10. Evidence
does not establish that pretrained semantics drives the gain. Supervised proxy associations
and exact component identity can explain much of it. Five targets are not enough to resolve
the MRR difference confidently. Three seeds do not turn five targets into 15 independent samples.

Base test queries happen to match canonical slots exactly. All representations get MRR 1.0
there, including random vectors. That result checks symbolic matching and direction plumbing,
not general fuzzy retrieval. Direction reversal sharply lowers original-target rank; this
demonstrates sensitivity, not correctness on reversed queries.

## Original User Example

`美/top + 工/bottom -> 差`, unseen query but seen training target:

- Raw BERT rank: **2**.
- Learned BERT ranks, seeds 7/19/43: **302 / 5 / 1,427**.

Small supervised adapter damages a useful raw relationship in two seeds. This is a concrete
regression, not a successful retrieval model. A validation slice of only three targets failed
to protect this behavior. Do not select a seed after seeing this diagnostic.

## Post-Training Challenge

`大/top + 心/bottom -> 态`, newly supplied after first suite completed:

- Raw BERT rank: **30**.
- Learned BERT ranks, seeds 7/19/43: **24 / 10 / 38**.
- Exact control `太/top + 心/bottom -> 态`: rank **1** across all representations/variants.

Again, exact composition is easy while proxy matching remains unreliable. User-provided LLM
conversations are motivating anecdotes, not reproduced baseline measurements. No fair claim
of beating those systems can be made without fixed prompts, versions, decoding settings,
candidate coverage, and repeated independent queries.

Additional user examples, evaluated without retraining:

- `下/top + 心/bottom -> 忑`: rank 1 for all tested representations/variants.
- Approved `日/top + 木/bottom -> 桌`: raw BERT rank 106; learned ranks 152/96/45.
- `么/top + Ⅱ/left + 天/bottom -> 唉`: unsupported proxy token `Ⅱ` in this frozen feature table.
- `月/left + 没/right -> 股`: target excluded by component-vocabulary coverage.
- Approved `人/top_left + 人/top_right + 土/bottom -> 坐`: unsupported diagonal directions.
- Approved `口/top + 大/bottom -> 央`: target excluded by component-vocabulary coverage.

Only Luna suggestions 1/5/8 were approved; corrections preserved verbatim. Current challenge
file contains nine records including exact controls, five scoreable and four unsupported.
Latest challenge run: `5ec88bf79ddc47b29f609052ffe5136c`. Post-hoc targets are not guaranteed
absent from sampled training negatives; distinguish absence of positive query labels from
complete absence of training exposure. All are present in the static corpus where covered.

## Coverage Is A First-Class Failure

- Dataset: 9,574 characters. BERT token coverage: 6,978. Layout sample: 6,939.
- Fully covered candidate component descriptors: **3,256**, only about 34% of source corpus.
- Missing component tokens include 亻 and 氵; not mapped to shared `[UNK]` or silently
  converted to 人 and 水. Such normalization would be a separate, labeled experiment.
- Four original pilot targets excluded: 善, 休, 体, 沐.
- Retrieval has 12 training targets, three validation targets, five test targets. Sixty
  training queries are variants, not sixty independent target characters.
- All synthetic aliases remain hypotheses. User-confirmed examples are separately labeled.

Four positional slots are deliberately crude. A slot holds one supplied IDS leaf, not an
arbitrary visual region. Nested proxies and whole-character-to-part resemblance can fail
even with good embedding vectors. These results concern this explicit-component baseline.

## Systems Decisions

Exact scoring currently suffices for this corpus size. Warm projected score-plus-top-10
latencies are low, but exclude projection, network, startup, parsing, and serving concurrency.
Shared-machine activity affects timings. No sub-30ms end-to-end p99 claim.

Do not build ANN, custom C++ HNSW, ONNX/TensorRT serving, or a canvas-first extension around
this representation yet. Preserve typed directional input. Next useful work is broader
user-approved examples, token/region coverage, and comparison against visual representations.
Keep raw and learned branches as separate baselines; no production model selected.

## Audit

Initial numeric suite: `5f0952af8fd34d17820a5c2e33e0feca`.
Final trace-verified suite: `90d15a528b7b4ed18499cf84b681c259`.
All non-timing metrics match the initial suite exactly; no training/protocol tuning between runs.
Verified 54 finished child runs, 36 learned runs with 60 train-loss points each, and 74 stored
traces successfully read back from MLflow. Full test suite passed before latest approved-fixture
addition; its focused regression test also passes.
MLflow metric histories and artifacts verified. Initial trace spans failed under inherited
OTLP configuration; fixed with explicit destination, process-local endpoint isolation, and
stored-trace preflight. Same protocol rerun with actual spans; old runs retained for provenance.

Artifacts include source/model checksums, lockfile, splits, candidate slots, checkpoints,
per-query top-10 and tie ranges, confusion matrices, losses, metrics, and local timing samples
summarized as percentiles. No timestamps or traces backfilled for the earlier suite.
