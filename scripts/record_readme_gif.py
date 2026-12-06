import argparse
import subprocess
import tempfile
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
VIEWPORT = {"width": 1200, "height": 860}
TYPE_DELAY_MS = 180


def scrollTo(page: Page, selector: str) -> None:
    page.evaluate(
        "(selector) => document.querySelector(selector)"
        ".scrollIntoView({behavior: 'smooth', block: 'start'})",
        selector,
    )
    page.wait_for_timeout(1200)


def expectTop(page: Page, char: str) -> None:
    page.wait_for_function(
        "(char) => document.querySelector('.result-card.top-result .glyph')?.textContent === char",
        arg=char,
        timeout=10000,
    )


def searchExample(page: Page, label: str, char: str) -> None:
    scrollTo(page, ".site-header")
    page.locator(".chip", has_text=label).click()
    expectTop(page, char)
    page.wait_for_timeout(900)
    scrollTo(page, "#resultsSection")
    page.wait_for_timeout(2600)


def performDemo(page: Page, url: str) -> None:
    page.goto(url)
    page.locator(".chip").first.wait_for()
    page.wait_for_timeout(1500)
    inputs = page.locator(".glyph-input")
    inputs.nth(0).click()
    page.keyboard.type("木", delay=TYPE_DELAY_MS)
    page.wait_for_timeout(500)
    inputs.nth(1).click()
    page.keyboard.type("寸", delay=TYPE_DELAY_MS)
    page.wait_for_timeout(700)
    page.locator("#searchButton").click()
    expectTop(page, "村")
    page.wait_for_timeout(900)
    scrollTo(page, "#resultsSection")
    page.wait_for_timeout(2600)
    searchExample(page, "情 feeling", "情")
    searchExample(page, "震 quake", "震")


def encodeGif(video: Path, gif: Path, width: int, fps: int) -> None:
    filters = (
        f"fps={fps},scale={width}:-1:flags=lanczos,split[a][b];"
        "[a]palettegen=max_colors=96[p];[b][p]paletteuse=dither=bayer:bayer_scale=4"
    )
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(video), "-vf", filters, str(gif)],
        check=True,
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:8001")
    parser.add_argument("--out", type=Path, default=ROOT / "docs" / "demo" / "sishi_demo.gif")
    parser.add_argument("--width", type=int, default=720)
    parser.add_argument("--fps", type=int, default=8)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as workdir, sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        context = browser.new_context(
            viewport=VIEWPORT, record_video_dir=workdir, record_video_size=VIEWPORT
        )
        page = context.new_page()
        performDemo(page, args.url)
        context.close()
        browser.close()
        video = Path(page.video.path())
        encodeGif(video, args.out, args.width, args.fps)
    print(f"{args.out} {args.out.stat().st_size / 1e6:.2f} MB")


if __name__ == "__main__":
    main()
