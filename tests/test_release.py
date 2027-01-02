"""The web copy and the offline copy describe one release."""

import hashlib
import json
import sys
from zipfile import ZipFile

import pytest

from tools import build
from tools.build import PLAYER_API, release


def test_versioned_site(tmp_path):
    commit = "1abc" * 10
    files = {"index.html": b"player", "app-test/worker.js": b"worker", "keys/index.html": b"link",
             "licences/source.zip": b"credits"}
    for name, data in files.items():
        path = tmp_path / name
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(data)
    release(tmp_path, commit)
    manifest = json.loads((tmp_path / "version.json").read_text())
    assert manifest["api"] == PLAYER_API == 1
    assert manifest["commit"] == commit
    archive = manifest["archive"]
    assert archive["url"] == f"/mode-collapse-{commit}.zip"
    path = tmp_path / archive["url"][1:]
    data = path.read_bytes()
    assert archive["size"] == len(data)
    assert archive["sha256"] == hashlib.sha256(data).hexdigest()
    with ZipFile(path) as z:
        assert sorted(z.namelist()) == sorted(files)
        for name, content in files.items():
            assert z.read(name) == content


def test_release_requires_full_commit(tmp_path):
    with pytest.raises(ValueError):
        release(tmp_path, "latest")
    assert not list(tmp_path.iterdir())


def test_preview_identifies_itself_and_keeps_links_in_the_test_site(tmp_path, monkeypatch):
    commit = "ab123456" * 5
    base = "https://example.org/preview/"
    monkeypatch.setattr(sys, "path", sys.path.copy())
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    monkeypatch.setattr(build, "SITE", tmp_path / "site")
    monkeypatch.setattr(build, "vendor", lambda name: None)  # no downloads
    build.main(preview=(commit, base))
    site = build.SITE
    assert json.loads((site / "preview.json").read_text()) == {"commit": commit}
    assert not (site / "version.json").exists() and not list(site.glob("*.zip"))
    entry = (site / "index.html").read_text()
    assert "player.html" in entry and commit not in entry
    player = (site / "player.html").read_text()
    assert len(list(site.glob("app-*/monitor.js"))) == 1
    assert f"<span>Preview {commit[:7]}</span>" in player
    assert player.count(f'href="about.html?rev={commit}"') == 2
    assert f"Preview {commit[:7]}" in (site / "about.html").read_text()
    assert json.loads((site / "manifest.webmanifest").read_text())["short_name"] == "MC Preview"
    link = (site / "mode-collapse" / "harmonium" / "index.html").read_text()
    assert base + "mode-collapse/harmonium/" in link and base + "share/harmonium.jpg" in link
    assert build.NOINDEX in player and build.NOINDEX in link
    build.main()
    assert not list(site.glob("app-*/monitor.js"))
    assert not list(site.glob("app-*/preview.js"))
    assert {p.name for p in (site / "covers").iterdir()} == {p.name for p in (build.ROOT / "web/covers").glob("*.webp")}
    assert not any(p.suffix == ".onnx" or p.name.startswith("ort-wasm") for p in site.rglob("*"))
    # The complete optional add-on, including the model and notices, works offline.
    kit = site / "unravel-0.20.0"
    manifest = kit / "SHA256SUMS"
    assert hashlib.sha256(manifest.read_bytes()).hexdigest() == "d6deb50be0a3ec41c659b449f752ef5914b5c3b63f2c7efaf2224666b548580e"
    for line in manifest.read_text().splitlines():
        digest, name = line.split("  ")
        assert hashlib.sha256((kit / name).read_bytes()).hexdigest() == digest, name


def test_preview_cannot_be_a_release_or_use_an_invalid_id(tmp_path, monkeypatch):
    monkeypatch.setattr(build, "SITE", tmp_path / "site")
    with pytest.raises(ValueError):
        build.main("a" * 40, ("b" * 40, "https://example.org/"))
    with pytest.raises(ValueError):
        build.main(preview=("latest", "https://example.org/"))
    assert not build.SITE.exists()
