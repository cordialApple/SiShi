import argparse
import json
import shutil
import subprocess
import time
from pathlib import Path

from playwright.sync_api import Locator, Page, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
VIEWPORT = {"width": 1280, "height": 720}
TYPE_DELAY_MS = 120

OVERLAY_SCRIPT = r"""
(() => {
  const css = `
    #rec-caption {
      position: fixed; left: 50%; bottom: 12px; transform: translate(-50%, 8px);
      max-width: 1180px; width: max-content; padding: 10px 26px; border-radius: 14px;
      background: rgba(29, 26, 22, 0.86); color: #fffdf8; text-align: center;
      font: 600 23px/1.3 "Segoe UI", "Microsoft YaHei", sans-serif;
      box-shadow: 0 6px 24px rgba(0, 0, 0, 0.25);
      opacity: 0; transition: opacity 0.35s, transform 0.35s;
      z-index: 2147483646; pointer-events: none;
    }
    #rec-caption.on { opacity: 1; transform: translate(-50%, 0); }
    #rec-caption small { display: block; font-weight: 400; font-size: 19px; opacity: 0.85; }
    #rec-card {
      position: fixed; inset: 0; display: flex; flex-direction: column;
      align-items: center; justify-content: center; gap: 18px;
      background: #f7f3ea; color: #1d1a16; text-align: center;
      font-family: "Segoe UI", "Microsoft YaHei", sans-serif;
      opacity: 0; transition: opacity 0.5s; z-index: 2147483645; pointer-events: none;
    }
    #rec-card.on { opacity: 1; }
    #rec-card .kicker {
      font-size: 22px; letter-spacing: 0.12em; text-transform: uppercase; color: #5b544a;
    }
    #rec-card .title { font-size: 64px; font-weight: 700; line-height: 1.1; }
    #rec-card .title span { color: #b8322a; font-family: "Microsoft YaHei", sans-serif; }
    #rec-card .sub { font-size: 28px; color: #5b544a; max-width: 1000px; }
    #rec-cursor {
      position: fixed; left: 0; top: 0; width: 22px; height: 22px; margin: -11px 0 0 -11px;
      border-radius: 50%; background: rgba(31, 95, 191, 0.35);
      border: 2px solid rgba(31, 95, 191, 0.9);
      z-index: 2147483647; pointer-events: none; transition: transform 0.12s;
      transform: translate(-100px, -100px);
    }
    #rec-cursor.down { background: rgba(184, 50, 42, 0.45); border-color: #b8322a; }
  `;
  const mount = () => {
    const style = document.createElement("style");
    style.textContent = css;
    const caption = document.createElement("div");
    caption.id = "rec-caption";
    const card = document.createElement("div");
    card.id = "rec-card";
    const cursor = document.createElement("div");
    cursor.id = "rec-cursor";
    document.head.append(style);
    document.body.append(card, caption, cursor);
    let x = -100;
    let y = -100;
    const place = (scale) => {
      cursor.style.transform = `translate(${x}px, ${y}px) scale(${scale})`;
    };
    document.addEventListener("mousemove", (e) => { x = e.clientX; y = e.clientY; place(1); });
    document.addEventListener("mousedown", () => { cursor.classList.add("down"); place(0.8); });
    document.addEventListener("mouseup", () => { cursor.classList.remove("down"); place(1); });
    window.__rec = {
      caption(main, sub) {
        caption.replaceChildren(document.createTextNode(main));
        if (sub) {
          const s = document.createElement("small");
          s.textContent = sub;
          caption.append(s);
        }
        caption.classList.add("on");
      },
      hideCaption() { caption.classList.remove("on"); },
      card(kicker, titleHtml, sub) {
        card.innerHTML = "";
        const parts = [["kicker", kicker], ["title", "", titleHtml], ["sub", sub]];
        for (const [cls, text, html] of parts) {
          const el = document.createElement("div");
          el.className = cls;
          if (html) { el.innerHTML = html; } else { el.textContent = text; }
          card.append(el);
        }
        card.classList.add("on");
        cursor.style.opacity = "0";
      },
      hideCard() {
        card.classList.remove("on");
        cursor.style.opacity = "1";
      },
    };
  };
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", mount);
  } else {
    mount();
  }
})();
"""


class Director:
    def __init__(self, page: Page, frames: Path) -> None:
        self.page = page
        self.frames = frames
        self.start = time.monotonic()
        self.log: list[dict[str, object]] = []
        self.frameCount = 0

    def now(self) -> float:
        return time.monotonic() - self.start

    def hold(self, seconds: float) -> None:
        self.page.wait_for_timeout(seconds * 1000)

    def caption(self, main: str, sub: str = "", seconds: float = 0.0) -> None:
        self.page.evaluate("([m, s]) => window.__rec.caption(m, s)", [main, sub])
        self.log.append({"t": round(self.now(), 1), "kind": "caption", "text": main, "sub": sub})
        self.hold(seconds)

    def hideCaption(self) -> None:
        self.page.evaluate("window.__rec.hideCaption()")
        self.hold(0.4)

    def card(self, kicker: str, titleHtml: str, sub: str, label: str) -> None:
        self.page.evaluate("([k, t, s]) => window.__rec.card(k, t, s)", [kicker, titleHtml, sub])
        self.log.append({"t": round(self.now(), 1), "kind": "card", "text": label, "sub": sub})
        self.hold(0.6)

    def hideCard(self) -> None:
        self.page.evaluate("window.__rec.hideCard()")
        self.hold(0.6)

    def snap(self, name: str) -> None:
        self.frameCount += 1
        path = self.frames / f"{self.frameCount:02d}-{name}.png"
        cursor = "document.getElementById('rec-cursor').style.visibility"
        self.page.evaluate(f"{cursor} = 'hidden'")
        self.page.screenshot(path=str(path))
        self.page.evaluate(f"{cursor} = ''")
        self.log.append({"t": round(self.now(), 1), "kind": "frame", "text": path.name})

    def pointAt(self, target: Locator) -> None:
        target.scroll_into_view_if_needed()
        box = target.bounding_box()
        if box is None:
            raise RuntimeError(f"no box for {target}")
        self.page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2, steps=24)
        self.hold(0.25)

    def click(self, target: Locator) -> None:
        self.pointAt(target)
        self.page.mouse.down()
        self.hold(0.12)
        self.page.mouse.up()
        self.hold(0.35)

    def typeGlyph(self, rowIndex: int, glyph: str) -> None:
        field = self.page.locator(".clue-row").nth(rowIndex).locator(".glyph-input")
        self.click(field)
        field.press_sequentially(glyph, delay=TYPE_DELAY_MS)
        self.hold(0.5)

    def choosePosition(self, rowIndex: int, position: str) -> None:
        row = self.page.locator(".clue-row").nth(rowIndex)
        self.click(row.locator(f'.position-button[data-position="{position}"]'))

    def scrollTo(self, y: float) -> None:
        self.page.evaluate("y => window.scrollTo({top: y, behavior: 'smooth'})", y)
        self.hold(1.0)

    def scrollToSelector(self, selector: str, offset: float = 0) -> None:
        y = self.page.evaluate(
            "s => document.querySelector(s).getBoundingClientRect().top + window.scrollY", selector
        )
        self.scrollTo(y + offset)

    def search(self) -> None:
        self.click(self.page.locator("#searchButton"))
        self.waitForResults()

    def waitForResults(self) -> None:
        self.page.wait_for_function(
            "document.querySelector('#resultsSection').getAttribute('aria-busy') === 'false'"
            " && document.querySelectorAll('.result-card').length > 0"
        )
        self.hold(0.4)

    def topResult(self) -> str:
        return self.page.locator(".result-card").first.locator(".glyph").inner_text()

    def clickExample(self, expected: str) -> None:
        chip = self.page.locator(".chip", has_text=expected).first
        self.click(chip)
        self.waitForResults()


def performDemo(d: Director) -> None:
    page = d.page
    d.card(
        "CSC 4343 Final Project · Brandon Randle",
        'SiShi <span lang="zh-Hans">似识</span>',
        "Find a Han character you can't type by describing what it looks like",
        "CSC 4343 Final Project · Brandon Randle — SiShi 似识",
    )
    d.hold(4.0)
    d.snap("title")
    d.hideCard()

    d.caption(
        "Problem: you can SEE a character but can't TYPE it",
        "pinyin needs the pronunciation, handwriting needs stroke order",
        seconds=6.5,
    )
    d.snap("problem")
    d.hideCaption()

    d.scrollTo(150)
    d.caption("Type look-alike parts + where they sit", seconds=1.5)
    d.typeGlyph(0, "恒")
    d.choosePosition(0, "left")
    d.hold(0.6)
    d.typeGlyph(1, "青")
    d.choosePosition(1, "right")
    d.hold(1.2)
    d.hideCaption()
    d.snap("query-built")
    d.search()
    d.scrollToSelector("#resultsSection", -8)
    d.hold(0.3)
    if d.topResult() != "情":
        raise RuntimeError(f"expected 情 at #1, got {d.topResult()}")
    d.pointAt(page.locator(".result-card .glyph").first)
    d.snap("qing-results")
    d.caption(
        "恒 stands in for 忄 (heart radical) — the CNN matches shapes, not labels",
        "4,000 candidates ranked in milliseconds",
        seconds=6.5,
    )
    d.hideCaption()

    d.scrollToSelector("#examplesBlock", -400)
    d.caption(
        "Top/bottom layouts work too",
        "白 top + 泵 bottom (泵 only shares the 水 at its bottom)",
    )
    d.hold(1.8)
    d.clickExample("泉")
    d.hideCaption()
    d.scrollToSelector("#resultsSection", -8)
    d.pointAt(page.locator(".result-card .glyph").first)
    d.snap("quan-results")
    d.caption("泉 spring ranks #1 — a target the model never trained on", seconds=4.0)
    d.hideCaption()

    d.scrollToSelector("#examplesBlock", -400)
    d.caption("Real components work as well: 雨 top + 辰 bottom")
    d.hold(1.5)
    d.clickExample("震")
    d.hideCaption()
    d.scrollToSelector("#resultsSection", -8)
    d.pointAt(page.locator(".result-card .glyph").first)
    d.snap("zhen-results")
    d.caption("震 quake at #1", seconds=2.5)
    d.hideCaption()

    d.caption("Click a result to copy it — paste the character anywhere")
    d.hold(1.0)
    d.click(page.locator(".result-card .glyph").first)
    d.hold(0.3)
    d.snap("copied-toast")
    d.hold(2.0)
    d.hideCaption()

    d.scrollTo(150)
    d.typeGlyph(0, "土")
    d.choosePosition(0, "left")
    d.typeGlyph(1, "勿")
    d.choosePosition(1, "right")
    d.caption("An honest failure: 土 left + 勿 right should give 场 (field)", seconds=2.5)
    d.hideCaption()
    d.search()
    d.scrollToSelector("#resultsSection", -8)
    if d.topResult() == "场":
        raise RuntimeError("场 unexpectedly ranked #1")
    d.snap("limitation-chang")
    d.pointAt(page.locator(".result-card .glyph").first)
    d.caption(
        "Limitation: labels are structural, not human-judged (场 ranks 58)",
        "the dictionary says 土 + 勿, but the pixels of 场 disagree",
        seconds=7.0,
    )
    d.hideCaption()

    d.card(
        "Under the hood",
        "FastAPI + PyTorch CNN in Docker",
        "github.com/cordialApple/SiShi · two-tower CNN, 75,840 params, 4,000 candidates",
        "FastAPI + PyTorch CNN in Docker · github.com/cordialApple/SiShi",
    )
    d.hold(4.5)
    d.snap("end-card")


def encodeVideo(raw: Path, target: Path, trimStart: float) -> None:
    codec = "-c:v libx264 -preset slow -crf 20 -pix_fmt yuv420p -r 30 -movflags +faststart -an"
    command = ["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{trimStart:.2f}", "-i", str(raw)]
    subprocess.run([*command, *codec.split(), str(target)], check=True)


def parseArgs() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Record the SiShi live demo video.")
    parser.add_argument("--url", default="http://localhost:8001")
    parser.add_argument("--out", type=Path, default=ROOT / "docs" / "demo")
    return parser.parse_args()


def main() -> None:
    args = parseArgs()
    out: Path = args.out
    frames = out / "frames"
    rawDir = out / "_raw_video"
    shutil.rmtree(rawDir, ignore_errors=True)
    frames.mkdir(parents=True, exist_ok=True)
    for old in frames.glob("*.png"):
        old.unlink()

    with sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context(
            viewport=VIEWPORT,
            device_scale_factor=1,
            record_video_dir=str(rawDir),
            record_video_size=VIEWPORT,
        )
        context.grant_permissions(["clipboard-read", "clipboard-write"], origin=args.url)
        context.add_init_script(OVERLAY_SCRIPT)
        recordStart = time.monotonic()
        page = context.new_page()
        page.goto(args.url)
        page.wait_for_selector("#exampleChips .chip")
        page.wait_for_function("window.__rec !== undefined")
        director = Director(page, frames)
        trimStart = director.start - recordStart
        try:
            performDemo(director)
        finally:
            video = page.video
            context.close()
            browser.close()
        raw = Path(video.path()) if video else None

    if raw is None or not raw.exists():
        raise RuntimeError("no video recorded")
    target = out / "sishi_demo.mp4"
    encodeVideo(raw, target, trimStart)
    shutil.rmtree(rawDir, ignore_errors=True)
    print(json.dumps({"video": str(target), "events": director.log}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
