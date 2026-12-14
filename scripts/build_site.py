import argparse
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXTENSION_DIR = ROOT / "extension"
EXTENSION_ONLY = {"manifest.json", "background.js", "panel.html"}
OG_IMAGE = ROOT / "docs" / "demo" / "sishi_og.png"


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
    shutil.copy(EXTENSION_DIR / "panel.html", out / "index.html")
    if OG_IMAGE.exists():
        shutil.copy(OG_IMAGE, out / "og.png")
    (out / ".nojekyll").touch()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=ROOT / "build" / "site")
    buildSite(parser.parse_args().out)


if __name__ == "__main__":
    main()
