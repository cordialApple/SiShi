<!-- Research report by a Claude Fable 5.2 agent, 2026-12-13. Sources fetched live; [V]/[P]/[S]/[U] tags mark verification level. -->

# SiShi novelty research — findings

Verification labels: **[V]** = primary source read this session; **[S]** = abstract/snippet only; **[U]** = not verified, from general knowledge or secondary press.

## (a) Prior-art methods

| Method | User must know/produce | Tolerates wrong-but-similar parts? | Documented limits |
|---|---|---|---|
| 部首检字 (radical + stroke index) | Correct indexing radical, exact residual stroke count | No | 2 novices found 0 characters; root radical picked right only 62.1% of time (Svoboda & West 2002, tech report, n=17 non-readers) [V] |
| 四角号码, Cangjie, Wubi, Zhengma | Exact rule-based code/decomposition | No | [U] — no primary source read |
| SKIP (kanji) | Overall split pattern + two stroke counts | No | Learners make stroke-count errors (per Yencken & Baldwin) [V] |
| Kansuke (kanji) | Counts of horizontal/vertical/other strokes, or components | Partly (coarser code) | Novices had "fewer failures" than conventional methods; no time data seen [S] |
| Multi-radical (WWWJDIC, Jisho, RADKFILE) | Exact components from a fixed list | No; Boolean AND, no position | RADKFILE parts differ from classical 214 radicals [S] |
| IDS search (IDSgrep, CNS11643, MOE 異體字字典) | Exact components, typed; optional position operators, wildcards | No. CNS "fuzzy" = subset of components in order, not visual similarity | IDSgrep: heads must match literally; no user study [V/S] |
| Sogou U-mode 拆分输入 | Pinyin of exact components (u'yu'tian → 畬), or stroke codes | No; no position | Third-party press only [U] |
| zi.tools, 汉典 部件查字, CHISE IDS find | Presumably exact components | Unknown | Could not reach docs [U] |
| Handwriting input (HCCR) | Strokes of whole character | Tolerates sloppy ink, not a forgotten form | WWWJDIC mode needs guessed stroke order (per Skala; Yencken & Baldwin) [V] |
| FOKS similar-kanji search | A known, typeable, visually similar **whole** kanji in a word | **Yes** | Hand-built metrics; whole-character only; no user evaluation [V] |

## (b) Closest academic work

- **Yencken & Baldwin, ECAI 2008**, "Orthographic similarity search for dictionary lookup of Japanese words" — https://eltimster.github.io/www/pubs/ecai2008.pdf [V]. **Closest precedent.** User types a known look-alike kanji (補左 → 補佐); system ranks by similarity × frequency. Compares three metrics, including L1 over rendered 80×80 glyphs. Best (stroke edit distance): MAP 0.564, p@1 0.293 on flashcard confusers. Authors say there was no query data to evaluate real search. Companion: COLING 2008, https://aclanthology.org/C08-1131 [S].
- **Skala, IJALP 23(2) 2015**, IDSgrep — https://arxiv.org/abs/1404.5585 [S]. Structural query with position; exact match only.
- **Tanaka-Ishii & Godon, ACM TOCHI 16(2) 2009**, Kansuke — doi 10.1145/1534903.1534908 [S].
- **Glyph embeddings (representation, not lookup):** Glyce, NeurIPS 2019, https://arxiv.org/abs/1901.10125 [S]; ChineseBERT, ACL 2021, https://arxiv.org/abs/2106.16038 [S]; visual character compositionality, https://arxiv.org/abs/1704.04859 [S, authors not confirmed].
- **Glyph similarity for spelling correction:** FASPell, W-NUT 2019, https://aclanthology.org/D19-5522/ (IDS-based visual features) [S]; DISC, https://arxiv.org/abs/2412.12863 (four-corner-code similarity) [S].
- **Radical-level recognition:** RAN, https://arxiv.org/abs/1711.01889; DenseRAN, https://arxiv.org/abs/1808.04134; STAR, https://arxiv.org/abs/2210.08490 [S]. Input is an image of the target itself.
- **Composed image retrieval:** survey https://arxiv.org/abs/2502.18495 [S]. Query = reference image + modification text. SiShi is structurally analogous (reference glyphs + position); no CJK-character instance found.
- **Non-peer-reviewed:** IDS embedding for glyph retrieval, https://luxxxlucy.github.io/projects/2023_embedding/embedding.html (blog, content unread).

**Result:** I found no paper doing learned retrieval from proxy whole-character clues standing in for components, with positions. Not finding it is not proof of absence; the Chinese-language literature (CNKI) was not searched.

## (c) Novelty assessment — defensible claims

**Not novel:**
1. "Type a character you know as a visual stand-in for one you don't" — Yencken & Baldwin 2008.
2. CNN embeddings of rendered glyphs capturing visual similarity — Glyce, ChineseBERT and others.
3. Component + position lookup — IDS tools; component lookup via typed characters — Sogou U-mode.
4. Two-tower cosine retrieval — standard.

**Plausibly novel (as a combination):**
1. The proxy stands for a **component**, not the whole target (恒→忄, 码→马). FOKS only substitutes whole look-alikes.
2. 1–3 proxies **composed with positions** into one query; similarity **learned**, not hand-built.
3. Tolerance of approximate parts: every component tool verified here requires exact components.

Safe wording: "to our knowledge, first learned retrieval of Han characters from positioned, approximate whole-character proxies for components; extends similarity-based lookup (Yencken & Baldwin 2008) from whole-character substitution to compositional component clues."

**Versus handwriting recognition — more than input mode, but the claim needs care:**
- HCCR is classification of a rendition of the **target itself**. ICDAR 2013 best: 94.77% offline, 97.39% online (Yin et al.) [S]; human 96.13% is secondary-sourced.
- SiShi is retrieval from evidence about **other** characters. No ink of the target is needed.
- Character amnesia is defined as knowing which character but failing to retrieve its orthography, "only producing a few strokes or none" (Xu et al. 2026 preprint, https://arxiv.org/abs/2602.00464) [V]. Handwriting input demands exactly the failed ability.
- Counter-evidence: partial-handwriting auto-completion exists (patent US8542927) [S]. A user who can draw one component may get candidates. Untested head-to-head.

**Product-level problem:** in amnesia the writer still has pronunciation and meaning (same source). Pinyin IME solves that case in seconds. SiShi's real niche is narrower:
- Pronunciation unknown or uncertain, and glyph not in front of the user (else OCR/copy wins).
- 形近字 exploration and decomposition teaching.
- Long homophone candidate lists.

Claiming "solves 提笔忘字" without beating pinyin is not defensible.

## (d) Evaluation protocol

Prior studies are thin; measures used so far:
- Failure rate vs conventional lookup (Kansuke) [S].
- Video + interview of search strategies; errors from pattern/stroke/radical misjudgement (Ito & Suzuki 2000, https://www.jstage.jst.go.jp/article/jlem/7/1/7_KJ00008196688/_article/-char/en) [S].
- Radical identification accuracy (Svoboda & West) [V].
- MAP / p@k on human confuser sets (Yencken & Baldwin) [V].

Proposed:
1. **Conditions (within-subject):** SiShi, pinyin IME, handwriting IME, 部首检字, exact component search (CNS11643 IDS or U-mode).
2. **Scenarios:**
   - A: dictation amnesia — handwriting-to-dictation prompt, items from the 30-item amnesia test (Langsford et al. 2024, doi 10.1007/s11145-023-10506-3) [S]. Pinyin allowed; honest baseline.
   - B: same, pronunciation withheld (meaning/context cue only).
   - C: glyph shown briefly then masked (shape memory, no reading).
3. **Measures:** success within 30/60 s, time-to-target, attempts, rank of target (hit@1/5/10, MRR), abandonment.
4. **Offline:** collect human-chosen proxies per target; report hit@k on those, not synthetic clues. Baselines: IDS exact match, stroke edit distance, pixel L1.
5. **Report amnesia-state items separately**, using the self-report plus checked-penscript method [V].

## (e) Gaps and unknowns

- **What amnesiacs retain** (components? layout?) — not verified. Huang, Lin et al., QJEP 74(9) 2021 (doi 10.1177/17470218211004385) reportedly analyses partial orthographic access; paywalled, unread. Xu, Zhang & Cai 2025 (doi 10.1037/xlm0001497) on radical priming in amnesia — unread. This decides whether component clues match what users remember.
- **Prevalence:** ~5.6% of dictation trials in college students (Huang, Zhou et al., Language Sciences 85, 2021), 98.8% self-reported ever (newspaper survey) — both secondhand via the 2026 preprint. Almog (China Quarterly 2019) questions the evidence; conclusions unread.
- **No head-to-head lookup time/success study** across pinyin, radical, handwriting, component methods was found. "Better than a dictionary" has no established benchmark; SiShi would have to set it.
- zi.tools, 汉典, CHISE, Jisho behaviours and Sogou U-mode official docs unverified. One of them may already offer similar-component matching.
- Kansuke timing data, Yencken's 2010 thesis log analysis, and FASPell's exact similarity formula not read.
- Commercial IME handwriting behaviour on partial characters is undocumented in sources found.
