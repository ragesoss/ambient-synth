#!/usr/bin/env python3
"""Build the page into _site/, as GitHub Pages serves it (.github/workflows/pages.yml).

    python3 tools/build.py
    python3 tools/build.py --release COMMIT     also make the offline ZIP and version.json
    python3 tools/build.py --preview COMMIT URL     mark a test build at this address
    python3 -m http.server -d _site 8000     to try it, at http://localhost:8000

Python 3.10 or later is all it needs. Csound and Python for the browser come from npm's registry, pinned by checksum
(VENDOR), and are kept in .cache/ for the next time.
"""

import argparse
import base64
import hashlib
import html
import io
import json
import re
import shutil
import sys
import tarfile
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE, CACHE = ROOT / "_site", ROOT / ".cache"
PUBLIC = "https://modecollapse.ragesoss.com/"  # where it is published: a preview has to have whole addresses
NOINDEX = '<meta name="robots" content="noindex">'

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
PLAYER_API = 1  # Increase only for incompatible changes to window.modeCollapse.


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


def slug(name: str) -> str:
    """As the page has it (web/link.js)."""
    return re.sub(r"[^a-z0-9]+", "-", name.lower())


def card(title: str, about: str, view: str, seen: str, address: str, base: str = PUBLIC) -> str:
    """What the preview of a link shows: a title, a few words and a picture."""
    tags = {"og:site_name": "Mode Collapse", "og:type": "website", "og:title": title, "og:description": about, "og:url": base + address,
            "og:image": f"{base}share/{slug(view)}.jpg", "og:image:width": "1200", "og:image:height": "630", "og:image:alt": seen}
    lines = [] if base == PUBLIC else [NOINDEX]
    lines.extend(f'<meta property="{k}" content="{html.escape(v)}">' for k, v in tags.items())
    return "\n".join([*lines, '<meta name="twitter:card" content="summary_large_image">'])


def shared(presets: list[dict], base: str = PUBLIC) -> int:
    """A page for each preset and each picture, and for each of the two alone: what is shared of it is its preview, as those who make one do not run the page
    or see what is after a #. Whoever opens it is led to the page, with whatever else the link says."""
    views = json.loads((ROOT / "web" / "share" / "views.json").read_text(encoding="utf-8"))
    (SITE / "share" / "small").mkdir(parents=True)
    for view in views:
        for size in (".", "small"):  # (the small ones are for the gallery)
            shutil.copy(ROOT / "web" / "share" / size / f"{slug(view)}.jpg", SITE / "share" / size)
    taken = {p.name for p in SITE.iterdir()}
    names = [slug(p["id"]) for p in presets] + [slug(v) for view, its in views.items() for v in (view, *its.get("was", ()))]
    assert len(set(names)) == len(names) and not taken & set(names), "two pages with one address"
    made = 0
    for preset in (None, *presets):
        for view, its in views.items():
            art = view != "Wheel"
            if not preset and not art:
                continue  # the page itself
            path = "".join(f"{slug(name)}/" for name in (preset and preset["id"], art and view) if name)
            title = " · ".join(name for name in (preset and preset["id"], art and view) if name)
            play = f"{preset['about'][0].upper()}{preset['about'][1:]}." if preset else "Music that plays itself."
            credit = f"{preset['credit']['text']}. " if preset and preset["credit"] else ""
            about = (f"{its.get('drawn', 'The notes draw')} {view}, {its['by']}. " if art else "") + credit + play  # whose they are first: the end is often cut off
            up, asks = "../" * path.count("/"), json.dumps(view if art else None)
            to = f"{up}{'?study=' + urllib.parse.quote_plus(view) if art else ''}{'#' + slug(preset['id']) if preset else ''}"
            folder = SITE / path
            folder.mkdir(parents=True, exist_ok=True)
            (folder / "index.html").write_text(f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)} · Mode Collapse</title>
<meta name="description" content="{html.escape(about)}">
{card(title, about, view, its["seen"], path, base)}
<style>html {{ background: #0b0d12; color: #e8eaf0; font: 16px system-ui, sans-serif; }} a {{ color: inherit; }}</style>
<script>
const q = new URLSearchParams(location.search), view = {asks};
if (view) q.set("study", view);
location.replace("{up}" + (`${{q}}` && `?${{q}}`) + (location.hash || "{'#' + slug(preset['id']) if preset else ''}"));
</script>
</head>
<body><noscript><p>{html.escape(about)}</p></noscript><p><a href="{to}">Open Mode Collapse</a></p></body>
</html>
""", encoding="utf-8")
            made += 1
            for old in its.get("was", ()):  # a link to a picture that has given way to this one
                (folder.parent / slug(old)).mkdir()
                shutil.copy(folder / "index.html", folder.parent / slug(old))
    return made


def release(site: Path, commit: str) -> None:
    """Package the fresh build, with index.html at the root. Neither output belongs in the ZIP."""
    if not re.fullmatch("[0-9a-f]{40}", commit):
        raise ValueError("Expected the full Git commit ID")
    archive = site / f"mode-collapse-{commit}.zip"
    manifest = site / "version.json"
    files = sorted(p for p in site.rglob("*") if p.is_file())
    with zipfile.ZipFile(archive, "x") as z:
        for path in files:
            entry = zipfile.ZipInfo(path.relative_to(site).as_posix())
            entry.external_attr = 0o100644 << 16
            z.writestr(entry, path.read_bytes(), zipfile.ZIP_DEFLATED)
    info = {"commit": commit, "api": PLAYER_API, "archive": {
        "url": "/" + archive.name, "size": archive.stat().st_size,
        "sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
    }}
    manifest.write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")
    print(manifest.read_text(encoding="utf-8"))


def preview_site(site: Path, commit: str) -> None:
    """A stable entry page can stay cached. Each visit asks for the current player."""
    label = f"Preview {commit[:7]}"
    index = site / "index.html"
    player = index.read_text(encoding="utf-8").replace("<title>Mode Collapse</title>", f"<title>Mode Collapse · {label}</title>")
    player = player.replace("<span>Mode Collapse</span>", f"<span>{label}</span>")
    player = player.replace('href="about.html"', f'href="about.html?rev={commit}"')
    (site / "player.html").write_text(player, encoding="utf-8")
    index.write_text("""<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="robots" content="noindex">
<title>Mode Collapse Preview</title>
<style>html { background:#0b0d12 }</style>
<script>
const to = new URL("player.html", location.href);
to.search = location.search;
to.hash = location.hash;
to.searchParams.set("_preview", Date.now());
location.replace(to);
</script>
</html>
""", encoding="utf-8")
    about = site / "about.html"
    page = about.read_text(encoding="utf-8").replace("</h1>", f"</h1>\n<p><strong>{label}</strong></p>", 1)
    about.write_text(page.replace("<head>", f"<head>\n{NOINDEX}"), encoding="utf-8")
    manifest = site / "manifest.webmanifest"
    info = json.loads(manifest.read_text())
    info.update(name="Mode Collapse Preview", short_name="MC Preview")
    manifest.write_text(json.dumps(info, indent=2) + "\n")
    (site / "preview.json").write_text(json.dumps({"commit": commit}) + "\n")


def main(commit: str | None = None, preview: tuple[str, str] | None = None) -> None:
    base = PUBLIC
    if preview:
        if commit or not re.fullmatch("[0-9a-f]{40}", preview[0]):
            raise ValueError("Expected a full Git commit ID for a preview only")
        base = preview[1].rstrip("/") + "/"
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(ROOT))
    sys.path.insert(0, str(ROOT / "tools"))
    import notes, sleeves
    from ambient.state import merge, whole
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
    shutil.copytree(ROOT / "web" / "autumn-leaves", SITE / "autumn-leaves")  # one picture's photographs (web/art.js)

    web = ROOT / "web"
    app = {p.name: p.read_bytes() for p in web.glob("*.js")}
    if preview:
        app["preview.js"] = (web / "preview" / "report.js").read_bytes()
        app["monitor.js"] = (web / "preview" / "monitor.js").read_bytes()
    # The scroll's swatches and the two painters must use the same palette definitions.
    with zipfile.ZipFile(ROOT / "licences" / "stray-signals-source.zip") as source:
        for name in ("redsky/palettes.js", "upstream/palettes/colors.js"):
            app[name] = source.read(name)
    # Keep the shelf independent of both the score data and the opt-in worker.
    kit = "unravel-0.20.0"
    shutil.copytree(web / kit, SITE / kit)
    editions, prints = {}, {}
    (SITE / "covers").mkdir()
    for tune, score, file in sleeves.catalogue(ROOT):
        editions[tune["name"]] = score
        notes_in_tune = tune["pickup"] + tune["melody"]
        cover = web / "covers" / file
        if cover.is_file():
            shutil.copy(cover, SITE / "covers" / file)
            prints[tune["name"]] = {"image": f"covers/{file}", "count": len(notes_in_tune),
                                     "label": "#" + sleeves.palette(notes_in_tune)[2]}
        else:
            prints[tune["name"]] = sleeves.sleeve(notes_in_tune)
    app["prints.js"] = module(prints=prints)
    app["editions.js"] = module(editions=editions)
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
        path = SITE / folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    # the addresses other pages import, each with the version of what it offers
    (SITE / "notes-1.js").write_text(f'export {{ voices, open, render, noteAt }} from "./{folder}/notes.js";\n')
    (SITE / "compose-1.js").write_text(f'export * from "./{folder}/compose.js";\n')
    (SITE / "perform-1.js").write_text(f'export * from "./{folder}/perform.js";\n')
    (SITE / "tunes-1.js").write_text(f'export * from "./{folder}/tunes.js";\n')
    (SITE / "ensemble-1.js").write_text(f'export * from "./{folder}/ensemble.js";\n')

    baked = {"playerApi": PLAYER_API, "paths": {"app": folder, "csound": f"vendor/{CSOUND}/csound.js", "pyodide": f"vendor/{PYODIDE}/",
                       "recordings": "recordings/"},
             "options": options(), "status": App().room.status()}
    first = merge(whole("Mode Collapse"), {"melody": {"line": True}, "evolve": {"rate": .45, "melody": .35}})
    baked["first"] = App(json.dumps({"state": first, "tuning": None})).room.status()
    baked["views"] = json.loads((web / "share" / "views.json").read_text())
    if preview:
        baked["preview"] = preview[0][:7]
    text = json.dumps(baked, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    page = (web / "index.html").read_text(encoding="utf-8")
    for name in ("listening.html", "listening.css", "wheel.html", "wheel.css"):
        assert page.count(f"@{name}@") == 1
        page = page.replace(f"@{name}@", (web / name).read_text())
    assert page.count("@SCRIPTS@") == 1 and page.count("@CARD@") == 1
    assert page.count("{") == page.count("}"), "the page's styles: a brace is missing, or one too many"
    scripts = f'<script type="application/json" id="baked">{text}</script>\n<script type="module" src="{folder}/page.js"></script>'
    wheel = baked["views"]["Wheel"]
    about = re.search(r'<meta name="description" content="([^"]*)">', page)[1]
    (SITE / "index.html").write_text(page.replace("@SCRIPTS@", scripts).replace("@CARD@", card("Mode Collapse", about, "Wheel", wheel["seen"], "", base)), encoding="utf-8")
    about_page = (web / "about.html").read_text(encoding="utf-8")
    (SITE / "about.html").write_text(about_page.replace("@app@", folder), encoding="utf-8")
    for name in ("text.css", "icon.svg", "manifest.webmanifest"):
        shutil.copy(web / name, SITE / name)
    if preview:
        preview_site(SITE, preview[0])
    pages = shared(baked["options"]["presets"], base)
    size = sum(p.stat().st_size for p in SITE.rglob("*") if p.is_file())
    print(f"_site: {size / 1e6:.1f} MB, {pages} pages to share, {folder}")
    if commit:
        release(SITE, commit)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--release", metavar="COMMIT", help="full Git commit ID for the offline release")
    mode.add_argument("--preview", nargs=2, metavar=("COMMIT", "URL"), help="full Git commit ID and base URL for testing")
    args = parser.parse_args()
    main(args.release, args.preview)
