# Frontend audit: live demo

Date: 2026-12-14. Target: <https://cordialapple.github.io/SiShi/>, desktop 1280×900 and mobile 375×812 (Playwright Chromium).

Criteria are published consensus standards, not taste:
- WCAG 2.2 AA;
- Nielsen's 10 usability heuristics (H1–H10);
- Open Graph protocol;
- platform touch-target guidance (Apple HIG 44 pt).

Measured by script:
- contrast of every visible text node;
- size of every interactive element;
- keyboard tab order and focus rings;
- form labels and image alt text;
- horizontal overflow at 375 px;
- transfer size.

## What already passes

| Check | Result |
|---|---|
| Text contrast (WCAG 1.4.3) | every measured node ≥ 4.5:1. The top card's gradient was checked by eye only. |
| Focus visible (2.4.7) | 3 px ring on every control |
| Focus order (2.4.3) | clue input → positions → remove → add → search → examples |
| Labels (1.3.1, 4.1.2) | inputs labelled 线索 N; position toggles use `aria-pressed`; remove buttons named |
| Status messages (4.1.3) | result count is `aria-live`; toast is `role=status` |
| Reflow (1.4.10) | no horizontal scroll at 375 px |
| Motion | `prefers-reduced-motion` honoured |
| Target size (2.5.8 AA, 24 px) | smallest is 41 px (remove ×, mobile) |
| Language (3.1.1) | `lang="zh-Hans"`; the Latin brand is marked `lang="en"` |

## Findings, most severe first

| # | Severity | Finding | Standard | Fix |
|---|---|---|---|---|
| 1 | High | On mobile, tapping 查找 changes nothing on screen: results render about 1,300 px below the fold, and neither scroll nor focus moves. | H1 visibility of system status | After a search, scroll the results heading into view and focus it. |
| 2 | High | The idea is only explained in Chinese prose. A visitor who can't read it, or skims, never sees *what the tool does*. | H6 recognition over recall, H10 help | Add a wordless diagram above the form: 恒 [left icon] + 青 [right icon] → 情, reusing the position icons. |
| 3 | High | A shared link previews as a bare title: no `meta description`, no Open Graph or Twitter image, no `theme-color`. | Open Graph protocol | Add `og:title`, `og:description` and `og:image` (the README screenshot), plus `theme-color`. |
| 4 | Medium | The empty clue boxes show a grey 木 placeholder that looks like an entered value. The mobile screenshot shows two "木" clues before any input. | H5 error prevention | Use a dashed, empty-looking box with a faint "?" or "字", and no real glyph. |
| 5 | Medium | Every card shows a raw cosine score to three decimals (0.927). It means nothing to users, and the bar already conveys rank. | H8 minimalist design | Keep the bar and drop the number, or move it to a tooltip. |
| 6 | Medium | Example chips stack in one half-width column on mobile, taking about 450 px of scroll. | H8 | Use a two-column grid under 720 px. |
| 7 | Low | The footer shows model internals (种子 19 · 4,000 个候选字). | H2 match the real world | Say "比对了 N 个常用字" or move the details to an about link. |
| 8 | Low | The remove × button is 41 px on mobile: passes AA, under the 44 pt guidance. | WCAG 2.5.5 AAA, Apple HIG | Raise the minimum size to 44 px. |
| 9 | Low | First load is about 3.1 MB compressed (features.f32 alone is 2.4 MB). It is fine on broadband; slow on 3G. | performance budget | Cache with a service worker; float16 was ruled out because it changed orderings. |

## For a reader who doesn't read Chinese

The visual design already carries a lot without language:
- one red primary action;
- a consistent card grid;
- the #1 result is visually dominant;
- the position icons show *where* a part sits.

Fixes 2, 3 and 4 close the remaining gap: the diagram shows the idea, the link preview shows the product before anyone clicks, and the clue boxes stop pretending to be filled. The product stays monolingual. Fix 2 explains with pictures, not English.
