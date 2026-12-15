import argparse
import hashlib
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXTENSION_DIR = ROOT / "extension"
EXTENSION_ONLY = {"manifest.json", "background.js", "panel.html"}
OG_IMAGE = ROOT / "docs" / "demo" / "sishi_og.png"
SERVICE_WORKER = ROOT / "site" / "sw.js"
SW_REGISTRATION = (
    '<script>if ("serviceWorker" in navigator) '
    'navigator.serviceWorker.register("sw.js");</script>\n'
)


def hashTree(root: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        digest.update(path.relative_to(root).as_posix().encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()[:12]


def buildSite(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for path in EXTENSION_DIR.iterdir():
        if path.name in EXTENSION_ONLY:
            continue
        target = out / path.name
        if path.is_dir():
            shutil.copytree(path, target, dirs_exist_ok=True)
        else:
            shutil.copy(path, target)
    page = (EXTENSION_DIR / "panel.html").read_text(encoding="utf-8")
    page = page.replace("</body>", SW_REGISTRATION + "</body>")
    (out / "index.html").write_text(page, encoding="utf-8")
    if OG_IMAGE.exists():
        shutil.copy(OG_IMAGE, out / "og.png")
    worker = SERVICE_WORKER.read_text(encoding="utf-8")
    worker = worker.replace("__VERSION__", hashTree(EXTENSION_DIR))
    (out / "sw.js").write_text(worker, encoding="utf-8")
    (out / ".nojekyll").touch()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=ROOT / "build" / "site")
    buildSite(parser.parse_args().out)


if __name__ == "__main__":
    main()
