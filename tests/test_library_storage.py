"""Saving the library list while it is read, requests from elsewhere, cancelled imports."""
import threading
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from cladia import config, library, reads
from cladia.server import app


@pytest.fixture
def lib(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "APP_DIR", tmp_path / ".cladia")
    library.ensure_folders()
    return tmp_path


def test_list_is_saved_while_it_is_being_read(lib):
    library._save([{"id": str(i), "file": f"{i}.gb", "kind": "sequence", "name": "x" * 50} for i in range(200)], [])
    stop, failed = threading.Event(), []

    def read():
        while not stop.is_set():
            try:
                library.load()
                with open(library._items_file(), encoding="utf-8") as f:  # another program holding it for a moment
                    f.read(10)
                time.sleep(0.002)
            except PermissionError:
                pass  # the outside reader's own problem
            except Exception as e:
                failed.append(e)
    reader = threading.Thread(target=read)
    reader.start()
    try:
        for _ in range(60):
            library._save(library.load())
    finally:
        stop.set()
        reader.join()
    assert not failed and len(library.load()) == 200


def test_loaded_list_is_a_copy_and_follows_the_file(lib):
    library._save([{"id": "a", "file": "a.gb", "kind": "sequence", "name": "a"}], [])
    library.load()[0]["name"] = "changed only here"
    assert library.load()[0]["name"] == "a"
    library._items_file().write_text(library._items_file().read_text().replace('"a.gb"', '"other.gb"'))
    assert library.load()[0]["file"] == "other.gb"
    library._items_file().unlink()
    assert library.load() == []


def test_import_opens_the_list_few_times(lib, monkeypatch):
    paths = []
    for i in range(12):
        path = lib / f"s{i}.fasta"
        path.write_text(f">s{i}\nACGTACGT\n")
        paths.append(str(path))
    saves, real = [], library._save
    monkeypatch.setattr(library, "_save", lambda *a, **k: (saves.append(1), real(*a, **k)))
    ids, errors = library.import_paths(paths)
    assert len(ids) == 12 and not errors
    assert len(saves) == 13  # one per file and one for where they all came from
    assert [Path(e["original"]["path"]).name for e in library.load()] == [Path(p).name for p in paths]


@pytest.mark.parametrize("headers, status", [
    ({}, 200),
    ({"host": "127.0.0.1:5000", "origin": "http://127.0.0.1:5000"}, 200),
    ({"host": "127.0.0.1:5000", "origin": "http://evil.example"}, 403),
    ({"host": "127.0.0.1:5000", "origin": "http://127.0.0.1:9999"}, 403),
    ({"host": "127.0.0.1:5000", "origin": "null"}, 403),
    ({"host": "evil.example:5000"}, 403),
])
def test_only_cladias_own_page_reaches_the_server(lib, headers, status):
    assert TestClient(app).get("/api/library", headers=headers).status_code == status


def test_a_cancelled_reads_import_leaves_nothing(lib):
    source = lib / "S_R1.fastq"
    source.write_text("@r\nACGT\n+\nIIII\n" * 50)
    job = {"id": "j", "log": "", "outputs": [], "cancel": True}
    with pytest.raises(RuntimeError, match="cancelled"):
        reads.import_job(job, lib, "S", [str(source)])
    assert not list(library.library_dir().iterdir()) and source.exists()
