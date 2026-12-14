# Prior art: cross-lingual Han character incidence as cultural evidence (zh vs ja)

Date: 2026-12-13. Method: web search (en/zh/ja) plus page fetches. Evidence rank: peer-reviewed > preprint/thesis > blog > own reasoning.

Tags: **[verified: URL]** = page fetched, claim seen there. **[partly: URL]** = seen only in search snippet/abstract, or page supports only part of claim. **[unverified]** = own reasoning or not found.

Limit: CNKI, CiNii full text and paywalled journals not searchable directly. "Not found" below means not found in about 30 queries, not proven absent.

## 1. Has the exact thing been done?

No direct hit. No study found that (a) takes shared Han characters or radicals, (b) compares incidence in Chinese vs Japanese running text, and (c) tests the differences against measured cultural or value dimensions. [unverified: absence across en/zh/ja searches]

Closest lines, nearest first:

**A. Single-country corpus cultural psychology (word level, diachronic)**
- Zeng & Greenfield 2015, *Int. J. Psychology*: 16 value words in Google Ngram Chinese, 1970-2008; individualist words rise, collectivist mostly fall, tied to urbanisation, wealth, education. [partly: https://coevolution.fas.harvard.edu/publications/cultural-evolution-over-last-40-years-china-using-google]
- Hamamura & Xu 2015, *JCCP*: pronouns in Ngram Chinese 1950-2008. Own caveat: trend non-linear and resembles trend of words unrelated to individualism. [partly: https://espace.curtin.edu.au/handle/20.500.11937/4539?show=full]
- Hamamura et al. 2021, *American Psychologist*, "Individualism with Chinese characteristics?": HistWords embeddings on Ngram Chinese; no evidence of rising positive disposition to individualism. Bao 2022 commentary disputes interpretation (valence not controlled). [partly: https://zhicongchen.github.io/publication/2021-09-01-amp] [partly: https://psychbruce.github.io/paper/Bao_2022_AmPsy_Commentary.pdf]
- Japan: Ogihara 2017 review (newspaper headline words 1875-2015, names, household data). [partly: https://pmc.ncbi.nlm.nih.gov/articles/PMC5440576]
- Ogihara et al. 2015, *Frontiers in Psychology*: baby names pair common kanji with uncommon readings; read as rising individualism. Nearest case of *character choice* used as a cultural indicator, Japan only. [partly: https://www.frontiersin.org/articles/10.3389/fpsyg.2015.01490]

All are one-society, over-time, word-level. None cross zh/ja and none use the character as unit.

**B. Sino-Japanese contrastive lexicon (cross-lingual, no culture claim)**
- Matsushita et al. 2020, *日本語教育* 177: top 20,000 Japanese words; 50% kango, 70% of kango are zh-ja homographs, about 82% of homographs same meaning, about 18% near-synonym or different. Purpose is pedagogy. [verified: https://www.jstage.jst.go.jp/article/nihongokyoiku/177/0/177_62/_article/-char/ja/]
- Matsushita 2009: frequency correlation of homographs across the two languages reported as about .334. Weak correlation is itself the raw phenomenon this idea would explain. [partly: http://www17408ui.sakura.ne.jp/tatsum/publication/Matsushita2009_Jouyoukanjigo.pdf] (fetch failed; snippet only)
- ANLP 2022: embedding similarity plus parallel co-occurrence to detect homographs with divergent meaning. [partly: https://www.anlp.jp/proceedings/annual_meeting/2022/pdf_dir/A8-1.pdf]
- Psycholinguistics: 1,029 zh-ja two-character homographs with SUBTLEX-CH and NINJAL frequencies. [partly: https://pmc.ncbi.nlm.nih.gov/articles/PMC13601190]

**C. Character inventory and coverage comparisons (cross-lingual, descriptive)**
- 书同文 CJK comparison: shared portions of JP/KR common-character lists carry about 90% frequency weight, but weighted on *mainland Chinese* newspaper text only. Company web page, internally inconsistent figures. [verified: https://hanzi.unihan.com.cn/CJKCompare/FuGai]
- BNU thesis on 通用规范汉字表 vs 常用漢字表: glyph-form comparison, not usage. [partly: https://etdlib.bnu.edu.cn/docinfo.action?id1=3a536e63a49ec05fdf7d5316d7086f30&id2=Zuudqb2fNyg%3D]
- Song et al. 2024 (arXiv 2411.04822, IJCNLP-AACL Findings): Classical Chinese vs Hanja vs Kanbun resources; abstract makes no values claim. Snippet suggests a character-coverage table at 99% threshold. [verified for abstract, partly for coverage table: https://arxiv.org/abs/2411.04822]
- NLP use of shared characters for MT and alignment. [partly: https://aclanthology.org/W18-3015.pdf]

**D. Radicals/components as cultural evidence (single language, mostly inventory counts)**
- 女 radical: "The female radical" study claims 90% of co-occurring words negative or stereotyped; Lan Li chapter uses dictionaries plus a 287M-character corpus, finds over 70% of 女 characters in classic dictionaries obsolete. [partly: https://benjamins.com/catalog/aralss.10.04chi] [partly: https://www.degruyterbrill.com/document/doi/10.1075/scld.13.06li/html]
- 示 radical: descriptive paper on worship-related characters in 说文解字. [partly: https://journal.binus.ac.id/index.php/Lingua/article/download/382/362/754]
- No corpus-based zh-vs-ja radical incidence comparison found. Available radical counts use different bases (Jōyō 2,136 vs Kangxi about 49,000) and count types, not tokens. [partly: https://en.wikipedia.org/wiki/List_of_kanji_radicals_by_frequency]

**E. Character-of-the-year** (今年の漢字 vs 汉语盘点): press comparisons exist; no academic comparative study found. [partly: https://www.thepaper.cn/newsDetail_forward_32239223]

**F. Korea/hanja**: only inventory overlap in blogs and forums. Modern Korean text is almost all hangul, so token-level hanja incidence is not measurable in contemporary corpora. [unverified: own reasoning]

## 2. Documented pitfalls

1. **Corpus composition, not culture.** Pechenick, Danforth & Dodds 2015, *PLoS ONE*: Google Books is a library (one copy per book), a single prolific author can shift counts, and scientific text share grows; authors say this undermines most socio-cultural claims. [partly: https://pmc.ncbi.nlm.nih.gov/articles/4596490/]
2. **Fragility to analyst choices.** Younes & Reips 2019, *PLoS ONE*: results flip with standardisation, word selection, synonyms; OCR, metadata, censorship, meaning change. Recommend multiple corpora, synonyms, inflections, z-scoring. [verified: https://pmc.ncbi.nlm.nih.gov/articles/PMC6430395/]
3. **Word frequency as cultural indicator is contested** even inside the field (Hamamura & Xu's own null-like control; Bao 2022). [partly: links in 1A]
4. **Kana confound.** Kanji are about 42% of characters in Asahi newspaper text; native vocabulary and grammar go in kana. [partly: https://www2.ninjal.ac.jp/past-projects/jalic/group5/96.3.9p43.pdf] A concept written in kana (こころ, かみ, もの) is invisible to a kanji count, so "lower incidence in Japanese" can be script choice only.
5. **Orthographic variation** in Japanese is large and construction-specific (BCCWJ studies: Joyce & Roberts 2012; KAKEN 25370532). [partly: https://www.jbe-platform.com/content/journals/10.1075/wll.15.2.07joy] [partly: https://kaken.nii.ac.jp/grant/KAKENHI-PROJECT-25370532]
6. **Reform asymmetry.** Jōyō list (2,136) restricts and substitutes characters; PRC simplification merges characters (e.g. 后/後, 发/發/髮). One-to-one mapping needs a curated table. [partly: BNU thesis above] [unverified for specific merge examples]
7. **Kanji frequency lists disagree with each other.** Kandrac 2022, *ejcjs*: six databases compared; single-source lists least consistent; Wikipedia-based list had almost a quarter of kanji deviating by more than 300 ranks; low-frequency kanji least stable. [verified: https://www.japanesestudies.org.uk/ejcjs/vol22/iss2/kandrac.html]
8. **Semantic drift / false friends.** About 18% of high-frequency homographs differ in meaning (Matsushita et al. 2020, above). Character-level counts inherit this and add polysemy: 示 in 票, 女 in 好/如.
9. **Unit problem.** Character is a morpheme in Chinese but one of several readings/morphemes in Japanese (on/kun). Function characters (的, 了, 之, 你) dominate Chinese counts and have no kanji counterpart. [partly: 书同文 page notes 之/于/你 as high-frequency HSK-only]
10. **Two-society inference.** N = 2 cultures gives no degrees of freedom for "maps to belief systems"; any difference can be storied post hoc. [unverified: own reasoning, standard cross-cultural methods concern]
11. **No Japanese Google Ngram.** Published language lists show Chinese (simplified) and seven European/Hebrew corpora; Japanese absent. So the Ngram designs above cannot be mirrored. [partly: https://books.google.com/ngrams/info]

## 3. Corpora and frequency lists

| Resource | Content | Licence / access | Tag |
|---|---|---|---|
| BCCWJ frequency lists (NINJAL) | Short/long unit word lists; NDC genre-specific kanji frequency list (10 genres) | "free for use for research or educational purposes"; no named licence. Full corpus under paid contract | [verified: https://clrd.ninjal.ac.jp/bccwj/en/freq-list.html] |
| scriptin/kanji-frequency | Kanji counts from Aozora, ja Wikipedia, Wikinews | CC-BY-4.0. Collection dates unclear | [verified: https://github.com/scriptin/kanji-frequency] |
| 文化庁 漢字出現頻度表 | Kanji ranks across books, newspapers, web | Government document; licence not checked | [partly: https://www.bunka.go.jp/seisaku/bunkashingikai/sokai/sokai_7/45/pdf/besshi_1.pdf] |
| SUBTLEX-CH (Cai & Brysbaert 2010) | 46.8M characters, 33.5M words of subtitles; character and word frequency plus contextual diversity | "freely available for research purposes"; no named licence | [verified: https://pmc.ncbi.nlm.nih.gov/articles/PMC2880003/] |
| Google Books Ngram (Chinese simplified) | Book n-grams; no Japanese | CC BY 3.0 | [partly: https://registry.opendata.aws/google-ngrams/] |
| Leipzig Corpora Collection | Japanese and Chinese sentence corpora | Own terms of usage; CC BY not confirmed | [partly: https://wortschatz.uni-leipzig.de/en/download] |
| zh / ja Wikipedia dumps | Same genre, same era, alignable by topic | CC BY-SA (Wikimedia standard) | [unverified here] |
| Jun Da lists, wordfreq, BCC/CCL | Chinese character/word frequency | Not checked | [unverified] |

Best comparability: zh and ja Wikipedia (interlanguage-linked articles) plus one register check (subtitles: SUBTLEX-CH vs a Japanese subtitle list). Japanese subtitle list licence not checked. [unverified]

## 4. Verdict

**Partially done; the exact combination appears novel but the strong causal claim is not defensible.**

- Done: word-frequency-as-values within China and within Japan; zh-ja homograph databases with frequency; inventory coverage; single-language radical-as-culture essays.
- Not found: token-level incidence of shared characters or semantic radicals compared across zh and ja with matched corpora, and no test against external cultural measures.
- Risk: with two societies and the kana confound, "differences map to belief systems" is unfalsifiable as stated. Reviewers will cite Pechenick 2015 and Younes & Reips 2019.

**Narrowest real contribution:**

1. Descriptive resource first: an open, mapped (simplified/traditional/shinjitai) shared-character and semantic-radical incidence table for zh vs ja on topic-aligned Wikipedia, replicated on a second register, with stability checks across lists (per Kandrac 2022).
2. Kana-corrected: count Japanese at lemma level (UniDic/BCCWJ short units) so kana-written tokens of a kanji lemma are credited to the character.
3. Pre-registered, narrow semantic fields with a dictionary fixed in advance: e.g. 示/礻, 神, 仏/佛, 祭, 孝, 忠, 礼, 和. Report log-odds with random-field baselines, not hand-picked words.
4. Claim only "lexical salience differs in field X after controlling script, genre, topic"; treat culture link as hypothesis. Adding Taiwan and Hong Kong corpora (same script family, different institutions) gives more than two points and separates script reform from society.

That package would be new as a dataset and method paper (digital humanities / corpus linguistics venue). The anthropological inference alone would not survive review.
