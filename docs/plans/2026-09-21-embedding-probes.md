# Embedding Probes Implementation Plan

**Goal:** Test recoverable layout information, extraction by learned probes, and raw similarity usefulness with MLflow tracking.

**Architecture:** Offline experiment, typed character/direction inputs. Frozen Chinese BERT input-token embeddings versus random-ID controls. Layout probes and component-aware directional retrieval are separate tasks; layout accuracy does not prove proxy resemblance.

**Tech Stack:** PyTorch CPU, safetensors, pinned Hugging Face model, Make Me a Hanzi, MLflow SQLite.

## Protocol

1. Test layout mapping, target-disjoint splitting, rank metrics, direction-sensitive scoring, and unknown-token exclusion before implementation.
2. Pin model revision and source hashes. Use input-token embeddings only, not contextual BERT inference; conclusions limited accordingly.
3. Layout: left-right, top-bottom, other known outer layouts. Exclude unknown/atomic roots. Fixed stratified character split; linear and small MLP probes, train-label shuffled control, random-vector control, raw cosine kNN. Validation selects epoch; test only after selection. Log macro-F1 and balanced accuracy alongside majority baseline.
4. Retrieval: reuse authored proxy hypotheses, including 美/top + 工/bottom -> 差. Train on designated train targets only; validation/test targets excluded from loss denominator. Candidate component descriptors obtained from supplied IDS and stroke-median positions. Frozen embeddings versus learned shared projection; raw cosine and random-ID controls. Evaluate full covered corpus, not only pilot targets. Evaluate canonical, alternate-proxy, direction-reversed, and direction-ablated variants separately. Synthetic labels are hypotheses, not gold relevance.
5. Three fixed seeds. Persist exact records, candidate IDs, coverage exclusions, checkpoint selection, parameters, per-query ranks, dependency versions and hashes. MLflow logs loss/metrics each epoch, traces data/training/evaluation phases, and archives artifacts.
6. Report evidence for each question without treating negative probe results as proof information is absent. Benchmark warm local scoring separately from network/service latency.

## Fit Of Proposed Architecture

- Retain typed pairs; no handwriting/OCR/canvas requirement.
- Exact scoring first for roughly 10k static candidates; establish measured need before ANN.
- Canonical component descriptors are an explicit structural baseline, not unrestricted visual region matching.
- ONNX export, vector service, API, Docker, extension deferred until a useful representation exists.
- Sub-30ms p99 is an aspirational SLO requiring hardware, load, network, and request definitions; not promised.

## Verification

Run new targeted tests, lint, smoke run, complete seeded suite, inspect MLflow metric histories/artifacts/traces, then summarize measured limitations. No existing experiment outputs overwritten.
