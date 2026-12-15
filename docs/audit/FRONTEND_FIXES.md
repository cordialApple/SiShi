# Frontend audit fixes: before and after

Date: 2026-12-14. Site: <https://cordialapple.github.io/SiShi/>.
Written in Simplified Technical English (ASD-STE100 style).
Findings are in [FRONTEND_AUDIT.md](FRONTEND_AUDIT.md).

## 1. Summary

- We fixed all 9 audit findings.
- The live site now has all the changes.
- The search results did not change. The extension check compared 306 queries, and the top-10 order was the same for all of them.
- Text contrast still passes WCAG 2.2 AA on all measured text.

## 2. Material differences

| # | Finding | Before | After | How we checked |
|---|---|---|---|---|
| 1 | Mobile search gives no feedback | The results appear below the screen. The screen does not move. | The page scrolls to the results heading and moves focus to it. | The heading is at 0 px from the top after a search, on desktop and on mobile. |
| 2 | Concept needs Chinese text | Only Chinese text explains the tool. | A diagram without words shows 恒 (left) + 青 (right) → 情. | Screenshot. Screen readers get one Chinese sentence. |
| 3 | No link preview | Shared links show the title only. | Links show a description and a 1200 × 630 image. | The live HTML has the `og:` tags. `og.png` loads (HTTP 200). |
| 4 | Empty clue box looks full | The box shows a grey 木. | The empty box has a dashed border and no text. | Screenshot. |
| 5 | Raw scores on every card | Each card shows a number, for example 0.927. | Each card shows the bar only. The number shows on hover. | Screenshot. |
| 6 | Examples use too much space on mobile | 6 rows in one column, about 440 px high. | 3 rows in two columns, about 210 px high. | Screenshot at 375 px width. |
| 7 | Footer shows model details | 卷积神经网络字形检索 · 种子 19 · 4,000 个候选字 | 收录 4,000 个字. The model name shows on hover. | Screenshot. |
| 8 | Remove button too small | 41 × 41 px on mobile. | 44 × 44 px minimum. | Script measurement. |
| 9 | Large download on each visit | Each visit downloads about 3.1 MB compressed. | After the first visit, the model files come from the browser cache: 0 bytes. The site also works offline. | Seven model files had a transfer size of 0. A search with the network off returned 村. |

## 3. Screenshots

### 3.1 Desktop, after a search

| Before | After |
|---|---|
| ![before](img/frontend/before-desktop.png) | ![after](img/frontend/after-desktop.png) |

Differences: the diagram under the title, no score numbers, and the shorter footer.

### 3.2 Mobile, empty form

| Before | After |
|---|---|
| ![before](img/frontend/before-mobile-empty.png) | ![after](img/frontend/after-mobile-empty.png) |

Differences: the diagram, empty dashed clue boxes, and the examples in two columns.

### 3.3 Mobile, after a search

| Before | After |
|---|---|
| ![before](img/frontend/before-mobile-results.png) | ![after](img/frontend/after-mobile-results.png) |

These are full-page images. In the live site, the "after" page scrolls to 结果 when the search is done.

## 4. Changed files

| File | Change |
|---|---|
| `app/static/index.html` | Added the meta and Open Graph tags and the diagram. The results heading can now get focus. The clue placeholder is empty. |
| `app/static/app.js` | Added the scroll to results. Added the icons to the diagram. Removed the score numbers. Made the footer text shorter. |
| `app/static/styles.css` | Added styles for the diagram and for the dashed empty box. Set a 44 px minimum on the remove button. Added two-column examples on mobile. |
| `site/sw.js` | New service worker. Model files come from the cache first. Pages and scripts come from the network first. |
| `scripts/build_site.py` | Adds the service worker (versioned with a hash of the build), its registration, and `og.png` to the site build. |
| `docs/demo/sishi_og.png` | New link preview image. |

The service worker is only in the website. It is not in the Chrome extension or the Docker app.

## 5. Limits

- We did not test the link preview in a real chat app or social network.
- We measured contrast with a script. We checked the gradient on the top card by eye.
- The full-page mobile screenshots show hover borders on some cards. This is an effect of the screenshot tool, not of the page.
