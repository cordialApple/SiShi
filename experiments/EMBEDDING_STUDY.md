# Embedding Evidence Study

Typed character/direction lists, not image or handwriting input. Each experiment has its own
MLflow run and immutable run-specific output directory. Existing proxy-lab results untouched.

## Questions

1. Does one pretrained character representation expose outer-layout information?
2. Can linear or nonlinear probes extract it on held-out characters?
3. Does raw cosine similarity support directional proxy retrieval, and does a learned projection help?

Positive probes provide evidence of recoverable information; negative probes cannot prove
information absent. Results concern frozen Chinese BERT **input-token embeddings**, not contextual
hidden states, sentence embeddings, every semantic embedding, or ChineseBERT's glyph encoder.

## Run

From SiShi root, PowerShell:

```powershell
$env:UV_PROJECT_ENVIRONMENT = '.venv-experiment'
.tools/uv/uv.exe sync --group dev --group experiment --group tracking --link-mode copy
.venv-experiment/Scripts/python.exe -m experiments.embedding_study `
  --source data/raw/makemeahanzi/bddc96d41bef78427ed0e034e9f7e31d71fd1b92 `
  --model-dir data/models/bert-base-chinese/8f23c25b06e129b6c986331a13d8d025a92cf0ea
.venv-experiment/Scripts/python.exe -m mlflow ui `
  --backend-store-uri sqlite:///artifacts/mlflow/study.db --host 127.0.0.1 --port 5010
```

Defaults: seeds 7/19/43, 60 epochs, deterministic CPU execution, four PyTorch threads.
Use `--epochs 2 --seeds 7 --output artifacts/embedding-smoke` for smoke tests, not conclusions.
Use `--tracking-uri` to explicitly select another store; default stays local.

Sources already downloaded in this workspace. On a new machine, retrieve `dictionary.txt`,
`graphics.txt`, `README.md`, `COPYING` from the exact Make Me a Hanzi commit and `vocab.txt`,
`config.json`, `model.safetensors`, `README.md` from the exact model revision below. Each directory
needs `manifest.json` with source ID, revision/commit, and `files` entries containing `name`,
`bytes`, and `sha256`. Run rejects checksum mismatches. Retain original licenses.

- [Pinned Make Me a Hanzi](https://github.com/skishore/makemeahanzi/tree/bddc96d41bef78427ed0e034e9f7e31d71fd1b92)
- [Pinned Chinese BERT](https://huggingface.co/google-bert/bert-base-chinese/tree/8f23c25b06e129b6c986331a13d8d025a92cf0ea)
- [MLflow tracking](https://mlflow.org/docs/latest/ml/tracking/tracking-api/)

## Protocol

Layout labels: left-right, top-bottom, other known outer layout. Third class is not "hybrid";
enclosing and overlapping layouts are included there. Unknown/atomic roots excluded. Stratified
70/15/15 character split per seed. Standardization fitted on training only. Weighted training
cross-entropy; validation macro-F1 selects epoch; test evaluated afterward. Raw 5-neighbor cosine
classifier has no learned projection. Shuffled training labels provide a negative control.

Representations: pretrained BERT input vectors, same vectors shuffled across character IDs,
and independent Gaussian random vectors of identical dimensionality. Random controls retain
symbolic identity: they are not expected to fail exact component matching.

Retrieval uses four slots per candidate. Each slot selects a known IDS leaf by extreme mean
stroke-median position. Direct two-leaf left-right/top-bottom IDS overrides its corresponding
axis. For other layouts, centroid extremes are a heuristic, not linguistic ground truth or
arbitrary region segmentation. Unknown or out-of-vocabulary components exclude a candidate.
No shared `[UNK]` vector; no silent radical-equivalence normalization.

Query score: mean cosine similarity between each proxy vector and candidate's selected direction
slot. Any positive number of pairs supported; pilot training covers lengths 1-3. Direction
ablation averages across four slots. Raw and projected scores use same descriptor policy.
This isolates representation effects within that policy, not within unrestricted visual search.

Training queries reuse existing authored hypotheses. Five variants per training target: base
pair, each single clue, second-proxy substitution, and three clues combining base and substitute.
First-proxy aliases held out. User's 美/top + 工/bottom -> 差 evaluated separately: query unseen,
target seen. Not a held-out-target result. 恙 and 志 moved into test before full training to cover
both axes, alongside 杜/杠/材. Validation remains 羔/杰/林. Four unsupported pilot targets are
excluded and recorded: 善, 休, 体, 沐.

Loss: multi-positive softmax, grouping identical clue lists; 512 fixed sampled distractors plus
training targets. Validation/test targets excluded from loss candidate pool. Full covered corpus
used for evaluation. Adapter is shared 768-to-32 linear projection, cosine normalization,
temperature 0.1, AdamW. Validation MRR selects epoch. No test-based tuning.

Evaluation slices: held-out base proxies, held-out alternate proxies, exact canonical slots,
seen-target alternate proxies, original user example, direction ablation, reversed directions.
Reversed inputs intentionally contradict clues; original-target ranks measure sensitivity,
not relevance accuracy for the altered query. Exact canonical slice checks plumbing and
descriptor ambiguity; it is not proof of fuzzy matching.

Recall@K is single-designated-target Hit@K here. Other candidates may also be valid. Save
per-query ranks/top-10, exact-score tie ranges, confusion matrices, selected checkpoints,
splits, candidate lists, source snapshots/hashes, environment versions, and provenance.

## Tracking And Performance

MLflow epoch metrics record train loss and validation metrics; layout also records validation
loss. Child runs record final test metrics. MLflow spans trace source preparation, fitting,
and evaluation. These are distinct from loss curves, which belong to experiment tracking.

`study_tracking.py` explicitly targets the selected MLflow experiment and removes inherited
OTLP endpoints from this Python process only. No machine-wide settings changed. A preflight
span must round-trip through storage before training starts. Initial runs preserved metric
histories but inherited host OTLP settings caused no-op spans; trace-verified rerun uses the
same training protocol. Inspect `trace_preflight` tag to identify verified suites.

Warm timing: 10 warmups, 100 single-query score-plus-top-10 repetitions on CPU. Includes
normalization inside scorer; excludes model projection (precomputed), request parsing, network,
service queueing, and startup. p99 is exploratory and unstable at 100 repetitions. Not an SLO.

MLflow contains safetensor source identity and local `.pt` learned checkpoints. Only load trusted
local checkpoints; this experiment loads downloaded model weights through safetensors.

## Architecture Decisions

- Typed inputs stay primary. Canvas/OCR adds a different problem, not a requirement.
- Exact corpus scoring first; current corpus is small. ANN can reduce recall and adds index
  tuning. Benchmark before FAISS/Qdrant; custom C++ HNSW not justified yet.
- Query contains multiple directional vectors. One pooled-vector index might discard spatial
  evidence. Establish exact-score reference before any approximate index or reranker.
- ONNX/TensorRT deferred until a useful model exists. Export does not guarantee speedup;
  measure operator/runtime/hardware effects and numerical ranking parity.
- FastAPI is sufficient eventual boundary for typed query validation and top-K metadata.
  gRPC, Docker, persistent vector service, and browser extension remain deployment choices.
- Define end-to-end SLO with hardware, concurrency, corpus, payload, and network assumptions.
  Current local timing cannot support a sub-30ms p99 promise.

## Limits

Five held-out retrieval targets and three validation targets are too few for reliable population
claims. Shared components/families cross splits; held-out character does not mean held-out family.
Pretraining corpus exposure is uncontrolled. Synthetic query labels may be questionable.
Covered-corpus results do not establish coverage of all 9,574 characters. Layout probe success
does not establish perceptual matching. No user study, full contextual encoder, learned visual
encoder, cross-font evaluation, or production service benchmark included.

## Verify

```powershell
.venv-experiment/Scripts/python.exe -m pytest tests/test_embedding_study.py tests/test_embedding_data.py -q
.venv-experiment/Scripts/python.exe -m ruff check experiments/embedding_study.py experiments/summarize_embedding_study.py tests/test_embedding_study.py tests/test_embedding_data.py
.venv-experiment/Scripts/python.exe -m experiments.summarize_embedding_study artifacts/embedding-study/PARENT_RUN_ID
```

## User-Confirmed Challenges

`user_proxy_challenges.json` preserves user inputs verbatim, including `Ⅱ` (U+2161).
Replay without retraining:

```powershell
.venv-experiment/Scripts/python.exe -m experiments.replay_proxy_challenges `
  artifacts/embedding-study/PARENT_RUN_ID `
  --source data/raw/makemeahanzi/bddc96d41bef78427ed0e034e9f7e31d71fd1b92 `
  --model-dir data/models/bert-base-chinese/8f23c25b06e129b6c986331a13d8d025a92cf0ea
```

Unsupported inputs and unindexed targets are recorded separately, not assigned fabricated
ranks. This preserves the gap between conditional ranking quality and end-to-end coverage.
User approved Luna samples 1/5/8 only. Stored as 央 (unchanged), 桌 (日/top + 木/bottom only),
and 坐 (人/top_left + 人/top_right + 土/bottom). Diagonal directions remain explicit;
frozen four-direction baseline reports them unsupported. No unapproved Luna samples included.
