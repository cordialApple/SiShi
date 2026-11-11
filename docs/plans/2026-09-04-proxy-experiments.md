# Proxy learning implementation plan

**Goal:** Run six small learned retrieval experiments from prior chat.

**Architecture:** Render typed proxies and candidate glyphs. Small shared CNN plus direction-conditioned query head; mean-pool variable pair lists. Contrastive ranking with matched random/hard-negative budgets. Candidate-ID and direction-blind controls.

**Stack:** PyTorch CPU, Pillow, NumPy, Matplotlib. Experiment code outside production package.

1. Write explicit pilot query hypotheses in `experiments/proxy_queries.json`. Use 24 targets, 96 candidates, three fonts. No human-gold claim. Include non-canonical proxies and repeated-direction support.
2. Add failing tests in `tests/test_proxy_experiment.py` for query splits, held-out edges, unseen targets, ranking ties, order invariance, direction sensitivity, and training behavior.
3. Implement rendering, split manifest, two-tower model, training and metrics in `experiments/proxy_lab.py`. No FFT or engineered shape features. Freeze protocol before seeing results.
4. Run three seeds with equal epochs/negative counts: visual/random, visual/hard, direction-blind/random, target-ID/random. Save checkpoints, epoch traces, query ranks, top-five outputs, configuration and font hashes.
5. Compare single/multiple/misleading pairs, reversed directions, unseen edges, unseen targets, unseen font, proxy-image shuffle. Report paired target-cluster bootstrap intervals and seed spread; no tuning on tests.
6. Render figures and inspect rankings. Save `experiments/FINDINGS.md`, short notebook, reproduction commands. Run simplifier once, then Ruff, mypy, pytest with coverage and experiment smoke verification.

Prior task: `before we start, confirm you are in the Sishi folder and we…` (01a06938-9fe6-76e2-993c-b1d829af3732), including final correction to start with learned retrieval. Reference style: [First_data_challenge](https://github.com/AI-Journal-Club/First_data_challenge): short notebook, small helpers, figures, measured observations and untried next steps.

Existing FFT/noise files predate this work. Preserve existing uncommitted files; experiment does not import them.
