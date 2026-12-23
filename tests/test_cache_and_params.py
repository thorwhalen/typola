"""What a failed download leaves behind, and estimator settings in API answers.

No network and no dataset: a small archive made here, and the toy typology.
"""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

import pytest

from typola import load
from typola.sources import base
from typola.sources.base import SourceSpec

TABLES = {
    "languages": "ID,Name,Family\na,A,F\nb,B,F\n",
    "parameters": "ID,Name\nP1,Order\n",
    "codes": "ID,Parameter_ID,Name,Number\nP1-1,P1,SV,1\n",
    "values": "ID,Language_ID,Parameter_ID,Value,Code_ID\n1,a,P1,1,P1-1\n",
}


def _archive(top="toy-1.0/"):
    file = io.BytesIO()
    with zipfile.ZipFile(file, "w") as z:
        for name, text in TABLES.items():
            z.writestr(f"{top}cldf/{name}.csv", text)
    return file.getvalue()


@pytest.fixture()
def spec(tmp_path, monkeypatch):
    monkeypatch.setenv("TYPOLA_DATA_DIR", str(tmp_path))
    return SourceSpec(name="toy", url="https://example.org/a.zip", strip_components=1)


def _answer(monkeypatch, answer):
    def get(url):
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(base, "_http_get_bytes", get)


def _files(spec):
    root = spec.cache_root()
    return sorted(str(p.relative_to(root)) for p in root.rglob("*") if p.is_file())


@pytest.mark.parametrize("failure", ["no network", "not an archive", "cut off"])
def test_a_failed_download_can_be_tried_again(spec, monkeypatch, failure):
    if failure == "no network":
        _answer(monkeypatch, OSError(failure))
    else:
        _answer(monkeypatch, b"<html>")
    if failure == "cut off":

        def extract(data, archive_type, dest):
            (dest / "half.csv").write_text("ID")
            raise EOFError(failure)

        monkeypatch.setattr(base, "_extract", extract)
    with pytest.raises((OSError, EOFError, zipfile.BadZipFile)):
        load(spec, verbose=False)
    assert not spec.is_cached()
    with pytest.raises(FileNotFoundError, match="not cached"):
        load(spec, download_if_missing=False)

    data_dir = str(spec.cache_root().parent.parent)
    monkeypatch.undo()
    monkeypatch.setenv("TYPOLA_DATA_DIR", data_dir)
    _answer(monkeypatch, _archive())
    assert len(load(spec, verbose=False).languages) == 2
    assert all(name.startswith("_extracted") for name in _files(spec))


def test_what_is_cached_is_not_downloaded_again(spec, monkeypatch):
    _answer(monkeypatch, _archive())
    load(spec, verbose=False)
    files = _files(spec)
    _answer(monkeypatch, AssertionError("downloaded again"))
    load(spec, verbose=False)
    spec.download(verbose=False)
    assert _files(spec) == files and len(files) == len(TABLES)


def test_a_forced_download_replaces_the_cache_only_when_it_works(spec, monkeypatch):
    _answer(monkeypatch, _archive())
    spec.download(verbose=False)
    files = _files(spec)
    _answer(monkeypatch, OSError("no network"))
    with pytest.raises(OSError, match="no network"):
        spec.download(force=True, verbose=False)
    assert _files(spec) == files
    _answer(monkeypatch, _archive("toy-1.1/new/"))
    spec.download(force=True, verbose=False)
    assert len(_files(spec)) == len(files) and _files(spec) != files


def test_a_forced_download_that_cannot_be_put_in_place_keeps_the_cache(
    spec, monkeypatch
):
    _answer(monkeypatch, _archive())
    spec.download(verbose=False)
    files = _files(spec)
    rename = Path.rename

    def refuse_new(self, target):
        if self.name == "toy-1.1":
            raise PermissionError("a file is open")
        return rename(self, target)

    monkeypatch.setattr(Path, "rename", refuse_new)
    _answer(monkeypatch, _archive("toy-1.1/"))
    with pytest.raises(PermissionError):
        spec.download(force=True, verbose=False)
    assert _files(spec) == files


def test_a_dataset_that_another_process_put_there_meanwhile_is_kept(spec, monkeypatch):
    theirs = spec.cache_root() / "_extracted" / "theirs.csv"

    def slow(url):
        theirs.parent.mkdir(parents=True)
        theirs.write_text("ID")
        return _archive()

    monkeypatch.setattr(base, "_http_get_bytes", slow)
    spec.download(verbose=False)
    assert _files(spec) == [str(theirs.relative_to(spec.cache_root()))]


@pytest.mark.parametrize(
    "given", [{}, {"given": "P2"}, {"given": "P2", "given_value": "P2-1"}]
)
def test_a_query_with_empirical_bayes_is_answered(toy_typology, monkeypatch, given):
    testclient = pytest.importorskip("fastapi.testclient")
    from webapp.api import main

    monkeypatch.setattr(main, "get_typology", lambda name: toy_typology)
    estimator = {"name": "empirical_bayes", "params": {"strength": 2.0}}
    query = {"typology": "toy", "target": "P1", "estimator": estimator, **given}
    answer = testclient.TestClient(main.app).post("/api/query", json=query)
    assert answer.status_code == 200, answer.text
    assert answer.json()["estimator_params"] == {
        "global_counts": [3.0, 1.0],
        "strength": 2.0,
    }
