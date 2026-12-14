<!-- Research report by a Claude Fable 5.2 agent, 2026-12-13. Sources fetched live; [V]/[P]/[S]/[U] tags mark verification level. -->

# SiShi data sources: findings

Provenance labels: **[官]** official, **[语料]** human corpus, **[众]** crowd-curated, **[个人]** individual compilation, **[爬]** scraped. "Verified" means I fetched the file or page this session. All listed data is human-produced unless noted.

## 1. 通用规范汉字表 (2013)

| Source | Provenance | License | Verdict |
|---|---|---|---|
| Unihan `kTGH` (unicode.org/Public/UCD/latest/ucd/Unihan.zip) | [官] Unicode, from the State Council table | Unicode License V3: "use, copy, modify, merge, publish, distribute", notice required | **OK, best** |
| gov.cn 国发〔2013〕23号, attachment `tygfhzb.pdf` (gov.cn/zwgk/2013-08/19/content_2469793.htm) | [官] | No copyright statement on the page; administrative documents are generally outside copyright under 著作权法 Art. 5 (my reading, not legal advice) | OK as a citation; the PDF is not machine-readable |
| jaywcjlove/table-of-general-standard-chinese-characters | [个人] | MIT (LICENSE read); its pinyin comes from zh Wiktionary, so those files are really CC BY-SA | List OK; skip the pinyin files |

- **Unihan check:** I parsed Unihan and `kTGH` gives exactly 8,105 characters, split 3,500 / 3,000 / 1,605 by level.
- **Font risk:** 196 of those are outside the BMP and 77 are in Extension A.
- **现代汉语常用字表 (1988):** 3,500 characters (2,500 + 1,000), superseded by level 1 of the 2013 table, so not needed. This is from memory, not fetched.

## 2. Frequency

| List | Size | License | Verdict |
|---|---|---|---|
| **SUBTLEX-CH** (Cai & Brysbaert 2010; ugent.be/pp/experimentele-psychologie/en/research/documents/subtlexch) [语料] | Subtitles, 46.8M characters / 33.5M words; character, word and POS files | No formal license; the paper says "freely available for research purposes" and asks for citation | Grey but widely redistributed; ship derived ranks plus citation |
| wordfreq (rspeer) [语料 mix] | Wikipedia, subtitles, news, books, web, Twitter, jieba list | Data CC BY-SA 4.0; must credit SUBTLEX; the author admits the jieba list's provenance is unknown | OK, **share-alike** |
| Jun Da (lingua.mtsu.edu/chinese-computing) [语料] | About 193M characters (inferred from the list) | "for research and teaching/learning purposes only… commercial use… prior written permission" | No redistribution grant; avoid shipping |
| Leiden Weibo (lwc.daanvanesch.nl/openaccess.php) [语料] | 5.1M posts, about 100M words, 2012 | CC BY-NC-SA 3.0 (verified on site) | **NC + SA**; avoid |
| BCC (BLCU) [语料] | 15bn characters (secondhand figure) | No license found; the known zip URL now returns an HTML page | Avoid |
| CCL (PKU), 国家语委语料库 | — | No downloadable licensed list found | Not usable |

- **Best for ranking:** SUBTLEX-CH. Subtitle frequency tracks everyday familiarity, and it has both character and word lists.
- **Clean-license fallback:** compute your own counts from a zh Wikipedia dump (CC BY-SA, encyclopedic register).

## 3. Chinese definitions (释义)

| Source | Coverage | License | Verdict |
|---|---|---|---|
| **zh Wiktionary** [众] (kaikki.org/zhwiktionary, raw JSONL 220 MB gzipped, extracted from the 2026-12-01 dump) | 312,687 漢語 senses | "CC-BY-SA and GFDL" | **OK, share-alike plus attribution** |
| 萌典 / MOE dictionaries [官, Taiwan] (g0v/moedict-data; 重編國語辭典修訂本, 簡編本, 國語小字典, 成語典) | Large, high quality, traditional | CC BY-ND 3.0 TW; commercial use allowed, "不得修改該著作"; MOE says the limit applies to the text itself, not format conversion | Verbatim traditional is OK; **simplified conversion is arguably a derivative, so risky** |
| pwxcoo/chinese-xinhua [爬] | 16,142 characters, 264,434 words, 31,648 idioms | MIT on the repo, but the README says the data was scraped from websites and "如果有侵权行为将及时删除" | **Avoid**: the MIT label cannot license 新华字典-type text |

Two things about zh Wiktionary matter for you:
- **Simplified entries are soft redirects.** For example, 赢 contains only `{{zh-see|贏}}`. You must follow the redirect and convert the definition text with OpenCC.
- **Quality is uneven.** 明白 has good senses, examples and synonyms; I did not measure how many level-1 characters have real definitions.

Safest viable option for simplified Chinese: zh Wiktionary. No openly licensed 新华 or 现汉 text exists.

## 4. Character → words

- **HSK 3.0 / 《国际中文教育中文水平等级标准》(2021)** [官]: ivankra/hsk30 has 11,092 words and 3,000 characters with levels. It is derived from the MOE PDF via elkmovie/hsk30 (OCR). The compilation is MIT, but the README notes the government source carries a PRC copyright notice. A word list is factual, so risk is low. It also has an English CEDICT column, which you should drop.
- **SUBTLEX-CH-WF**: use for ranking, with the same grey-license caveat as above.
- **jieba `dict.txt`**: MIT, with frequencies, provenance unknown. Use as backfill only.
- **THUOCL**: document-frequency lists drawn from web tags and IME lexicons; I did not read its license section.
- **现代汉语常用词表 (2008, 56,008 words)**: a Commercial Press book; the copies online are unlicensed. Avoid.

## 5. Decomposition

I computed coverage against `kTGH` for the two main IDS sources:

| Source | Coverage of 8,105 | Multiple decompositions | License | Verdict |
|---|---|---|---|---|
| **BabelStone IDS.TXT** (babelstone.co.uk/CJK/IDS.TXT; 97,680 entries, Unicode 16, dated 2025-06-27) [个人, expert] | 8,105 / 8,105 | 1,058 characters, tagged by region, e.g. `^⿰冫欠$(GHJKPV)` vs `(T)`; pick the G-tagged one | Header: "anyone is free to make use of the IDS data… for personal or commercial purposes without asking permission or providing attribution"; also waives format claims | **OK, best** |
| cjkvi-ids `ids.txt` (CHISE-derived) | 8,105 / 8,105 | 612 characters, tagged `[G]` / `[TJK]` | README: CHISE terms / "GPLv2" | **Copyleft**; use as cross-check only |
| CHISE IDS (git.chise.org) | — | — | No license on its page; GPLv2 per cjkvi | As above |
| chilingg/hanzi-jiegou [个人] | 6,763 GB2312 characters, 808 base components | Nested JSON, keeps semantic components (意符) | MIT (read) | OK; good second opinion |
| kfcd/chaizi [个人] | 17,803 characters | Flat, up to 6 splits, typing-oriented | CC BY 3.0 | OK, but no tree |
| cjk-decomp (Gavin Grover) | About 75k | — | Six licenses to choose from, including MIT | Unmaintained; its README points to cjkvi |
| Unihan | — | No IDS | Unicode License V3 | Use for radical, stroke count and variants (`kRSUnicode`, `kTotalStrokes`, `kSpoofingVariant`) |

- **Top-level structure (BabelStone, first IDS):** ⿰ 5,386 and ⿱ 1,802, so 7,188 characters (88.7%) are two-part at the top. Another 883 use other operators and 34 are atomic.
- **Unencoded components:** 170 characters have a placeholder such as `{108}` in at least one IDS and need special handling.
- **Provenance caveat:** BabelStone says it is partly based on Kawabata's IDS data, which is CHISE/GPL-lineage. West's position is that IDS sequences are uncopyrightable facts.
- **Current data:** makemeahanzi's `dictionary.txt` is LGPLv3+ (COPYING read), so you already carry a copyleft notice obligation.
- **Official 部件 standards:** I found no open machine-readable copy of 《现代常用字部件及部件名称规范》(GF 0014-2009) or the GB13000.1 部件规范 (GF 3001-1997). IDS trees are structural and will differ from the official 部件 splits; treat them as approximate.

## 6. Near-synonyms (for later)

- **同义词词林扩展版 (HIT):** the official download link on ltp-cloud.com is dead and I found no license text. Copies online are unlicensed, and it derives from a copyrighted 1983 book. Do not redistribute.
- **OpenHowNet:** code is MIT (read). No data license is stated on any page I could reach, and HowNet itself is proprietary (Dong). Avoid shipping the data.
- **Chinese Open Wordnet** (bond-lab/cow, v1.1, 2026-10): simplified, 46,189 synsets, 6,534 Chinese definitions. The page says "feel free to use the wordnet in any way you please"; I did not read the license file itself. Version 1.1 was cleaned with LLM-assisted review, which matters for your provenance labelling.
- **Chinese WordNet (NTU / Academia Sinica):** site returned 404; traditional; license unverified.
- **zh Wiktionary 近義詞 sections:** CC BY-SA, and they come free with the definitions pick.

## Recommended stack

| Need | Pick |
|---|---|
| Character set and levels | Unihan `kTGH` |
| Decomposition tree | BabelStone IDS (G-tagged), cross-checked offline against hanzi-jiegou and cjkvi |
| Ranking | SUBTLEX-CH character and word ranks, derived and cited; fallback is self-computed zh Wikipedia counts |
| Definitions | zh Wiktionary via kaikki, with redirect following and OpenCC |
| Character → words | HSK 3.0 list plus SUBTLEX words, with Wiktionary headwords as backfill |
| Synonyms | Wiktionary 近義詞, then Chinese Open Wordnet |

## Risks

1. **CC BY-SA on Wiktionary:** the derived data files must stay BY-SA with attribution. Keep them in a separate folder with their own license notice, apart from the code license.
2. **SUBTLEX-CH has no explicit redistribution license.** Its only stated terms are research use and citation.
3. **Wiktionary gaps:** thin character definitions and the simplified-to-traditional redirect step may leave level-2 and level-3 characters without a definition.
4. **Not aligned with the official 部件 standards:** say so in the product, or hand-curate the level-1 characters.
5. **196 non-BMP characters** need a font that covers them.
6. **MOE BY-ND text converted to simplified** and **any 新华-derived repo** are the two tempting shortcuts; both are legally unsafe.
