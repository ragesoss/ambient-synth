#!/usr/bin/env python3
"""Build the page into _site/, as GitHub Pages serves it (.github/workflows/pages.yml).

    python3 tools/build.py
    python3 -m http.server -d _site 8000     to try it, at http://localhost:8000

Python 3.10 or later is all it needs. Csound and Python for the browser come from npm's registry, pinned by checksum
(VENDOR), and are kept in .cache/ for the next time.
"""

import base64
import hashlib
import io
import json
import shutil
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE, CACHE = ROOT / "_site", ROOT / ".cache"

# name -> its archive, the archive's checksum, and the files the page uses
VENDOR = {
    "csound-6.18.7": ("https://registry.npmjs.org/@csound/browser/-/browser-6.18.7.tgz",
                      "sha512-pHC83n1fzV9xp7hkFNBTWYsqkBnOS3qNAA9AJNnu3ZCG35a4rMZ5ydOuFi3qqfkLwRTd+frazabxM/lu0+u0qw==",
                      {"dist/csound.js": "csound.js"}),
    "pyodide-314.0.8": ("https://registry.npmjs.org/pyodide/-/pyodide-314.0.8.tgz",
                        "sha512-74Wq1kXOC+CCEzAfxuRAO701nAcCMLjf8NrwvWpu8S41dVMXwXmLQ05dYB+F4e46AdnGo0oq7YHSVUpHsoarLQ==",
                        {n: n for n in ("pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm", "python_stdlib.zip",
                                        "pyodide-lock.json")}),
}
CSOUND, PYODIDE = VENDOR


def archive(name: str) -> bytes:
    url, checksum, _ = VENDOR[name]
    kept = CACHE / f"{name}.tgz"
    data = kept.read_bytes() if kept.is_file() else urllib.request.urlopen(url, timeout=120).read()
    found = "sha512-" + base64.b64encode(hashlib.sha512(data).digest()).decode()
    if found != checksum:
        raise SystemExit(f"{name} is not the archive this was built with: {found}, not {checksum}")
    if not kept.is_file():
        CACHE.mkdir(exist_ok=True)
        kept.write_bytes(data)
    return data


def vendor(name: str) -> None:
    folder = SITE / "vendor" / name
    folder.mkdir(parents=True)
    with tarfile.open(fileobj=io.BytesIO(archive(name))) as tar:
        for path, to in VENDOR[name][2].items():
            (folder / to).write_bytes(tar.extractfile(f"package/{path}").read())


def conductor() -> bytes:
    """What Python in the browser runs, as a zip: the same bytes for the same files."""
    out = io.BytesIO()
    files = [*(ROOT / "ambient").glob("*.py"), ROOT / "ambient" / "balance.json", *(ROOT / "tunes").glob("*.json"),
             ROOT / "recordings" / "recordings.json"]
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for path in sorted(files):
            z.writestr(zipfile.ZipInfo(path.relative_to(ROOT).as_posix()), path.read_bytes(), zipfile.ZIP_DEFLATED)
    return out.getvalue()


def module(**values) -> bytes:
    """A script that exports these."""
    return "".join(f"export const {k} = {json.dumps(v, ensure_ascii=False)};\n" for k, v in values.items()).encode()


def main() -> None:
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(ROOT))
    sys.path.insert(0, str(ROOT / "tools"))
    import notes
    from ambient import compose, perform, samples
    from ambient.app import App, options
    from ambient.engine import orchestra

    shutil.rmtree(SITE, ignore_errors=True)
    SITE.mkdir()
    for name in VENDOR:
        vendor(name)
    for folder in ("recordings", "licences"):
        shutil.copytree(ROOT / folder, SITE / folder, ignore=shutil.ignore_patterns("*.json", "*.md"))
    shutil.copy(ROOT / "LICENSE", SITE / "licences" / "LICENSE.txt")

    web = ROOT / "web"
    app = {p.name: p.read_bytes() for p in web.glob("*.js")}
    # single notes, for other pages (web/notes.js): their orchestra, and their voices with where everything is
    levels = json.loads((ROOT / "tools" / "levels.json").read_text())
    table = {name: {"instrument": v["instrument"], "kind": v["kind"], "level": float(f"{10 ** (levels[name] / 20):.6g}"),
                    "about": v["about"], **{k: v[k] for k in ("recording", "low", "strings", "pick") if k in v}}
             for name, v in notes.voices().items()}
    paths = {"csound": f"../vendor/{CSOUND}/csound.js", "recordings": "../recordings/",
             "parts": {name: samples.parts(name) for name in samples.SAMPLES}}
    # the composer, for other pages (web/compose.js, web/perform.js, web/tunes.js, web/ensemble.js): the presets, the settings, and which
    # version of it answers
    known = {"paths": {"pyodide": f"../vendor/{PYODIDE}/"}, "presets": compose.presets(), "settings": compose.settings(),
             "version": perform.version()}
    # and what makes the samples: everything that they depend on
    sounding = [CSOUND.encode(), notes.orchestra().encode(), json.dumps(table).encode(), *(app[n] for n in ("boot.js", "curves.js", "notes.js", "render.js")),
                *(p.read_bytes() for p in sorted((ROOT / "recordings").glob("*.flac")))]
    app |= {"ambient.zip": conductor(), "synth.orc": orchestra().encode(), "notes.orc": notes.orchestra().encode(),
            "voices.js": module(paths=paths, table=table, renderer=hashlib.sha256(b"".join(sounding)).hexdigest()[:12]), "presets.js": module(**known)}
    # its folder is named by what is in it: a browser never mixes two versions
    digest = hashlib.sha256(b"".join(k.encode() + v for k, v in sorted(app.items()))).hexdigest()[:12]
    folder = f"app-{digest}"
    (SITE / folder).mkdir()
    for name, data in app.items():
        (SITE / folder / name).write_bytes(data)

    # the addresses other pages import, each with the version of what it offers
    (SITE / "notes-1.js").write_text(f'export {{ voices, open, render, noteAt }} from "./{folder}/notes.js";\n')
    (SITE / "compose-1.js").write_text(f'export * from "./{folder}/compose.js";\n')
    (SITE / "perform-1.js").write_text(f'export * from "./{folder}/perform.js";\n')
    (SITE / "tunes-1.js").write_text(f'export * from "./{folder}/tunes.js";\n')
    (SITE / "ensemble-1.js").write_text(f'export * from "./{folder}/ensemble.js";\n')

    baked = {"paths": {"app": folder, "csound": f"vendor/{CSOUND}/csound.js", "pyodide": f"vendor/{PYODIDE}/",
                       "recordings": "recordings/"},
             "options": options(), "status": App().room.status()}
    text = json.dumps(baked, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    page = (web / "index.html").read_text(encoding="utf-8")
    assert page.count("@SCRIPTS@") == 1
    assert page.count("{") == page.count("}"), "the page's styles: a brace is missing, or one too many"
    scripts = f'<script type="application/json" id="baked">{text}</script>\n<script type="module" src="{folder}/page.js"></script>'
    (SITE / "index.html").write_text(page.replace("@SCRIPTS@", scripts), encoding="utf-8")
    for name in ("about.html", "text.css", "icon.svg", "manifest.webmanifest"):
        shutil.copy(web / name, SITE / name)
    size = sum(p.stat().st_size for p in SITE.rglob("*") if p.is_file())
    print(f"_site: {size / 1e6:.1f} MB, {folder}")


if __name__ == "__main__":
    main()
