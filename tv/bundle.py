"""Build the self-contained TV app in .cache/ with the site's pinned dependencies."""

import gzip
import hashlib
import json
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from tools import build


def main():
    # Make a separate site so no local preview files or settings can get in
    # and an update never replaces the tree the screen is running from.
    build.CACHE.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=build.CACHE) as tmp:
        root = Path(tmp)
        build.SITE = root / "_site"
        build.main()
        (root / "tv").mkdir()
        for name in ("README.md", "server.py", "screen.js", "remote.html", "remote.js"):
            shutil.copyfile(HERE / name, root / "tv" / name)
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        local = subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT)
        version = commit[:12] + ("-local" if local else "")
        info = {"contract": "collapse/1", "version": version, "commit": commit}
        (root / "tv/version.json").write_text(json.dumps(info) + "\n", encoding="utf-8")
        print(f"TV version {version}")
        files = sorted(p for p in root.rglob("*") if p.is_file())
        archive = root / "tv.tar.gz"
        with archive.open("wb") as out, gzip.GzipFile(filename="", fileobj=out, mode="wb", mtime=0) as z:
            with tarfile.open(fileobj=z, mode="w") as tar:
                for path in files:
                    entry = tarfile.TarInfo(path.relative_to(root).as_posix())
                    entry.size = path.stat().st_size
                    with path.open("rb") as src:
                        tar.addfile(entry, src)
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        where = build.CACHE / f"mode-collapse-tv-{digest[:12]}.tar.gz"
        archive.replace(where)
        print(f"{digest}  {where.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
