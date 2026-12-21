"""The port stays the same between runs: the browser keeps view choices per address."""

import socket

from fastapi.testclient import TestClient

from cladia import __main__ as main
from cladia.server import app


def test_usual_port_or_another_when_taken(monkeypatch):
    with socket.socket() as probe:  # any port that is free now stands for Cladia's
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    monkeypatch.setattr(main, "PORT", port)
    assert main.free_port() == port
    with socket.socket() as other:
        other.bind(("127.0.0.1", port))
        other.listen()
        assert main.free_port() not in (0, port)


def test_page_files_are_checked_for_changes():
    client = TestClient(app, base_url="http://127.0.0.1")
    for path in ("/", "/app.js"):
        assert client.get(path).headers["cache-control"] == "no-cache"


def test_a_failed_start_is_shown_in_the_window(tmp_path, monkeypatch, capsys):
    import socket
    import threading
    from types import SimpleNamespace
    import pytest
    from cladia import __main__ as app
    with socket.socket() as taken:  # the port is in use: the server ends instead of being waited for
        taken.bind(("127.0.0.1", 0))
        taken.listen()
        with pytest.raises(RuntimeError, match="couldn't start"):
            app.start_server(taken.getsockname()[1])
    pages = []
    monkeypatch.setattr(threading.Event, "wait", lambda *a: True)
    try:
        raise ValueError("broken <file>")
    except ValueError:
        app.startup_failed(SimpleNamespace(load_html=pages.append, events=SimpleNamespace(loaded=threading.Event())))
    assert "broken &lt;file&gt;" in pages[0] and "cladia.log" in pages[0]
    assert "ValueError" in capsys.readouterr().err  # (the log has the whole error)
