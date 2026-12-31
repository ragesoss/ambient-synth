"""The web copy and the offline copy describe one release."""

import hashlib
import json
from zipfile import ZipFile

import pytest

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
