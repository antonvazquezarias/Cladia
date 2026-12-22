"""Optional tools' installation choices flow from the engines into Windows setup."""
import json
import threading

import pytest

from cladia import config, tool_install_request
from cladia.tool_registry import build_registry
from scripts.installer_tools import render


@pytest.mark.parametrize('status, expected', [('done', 0), ('failed', 1), ('cancelled', 1)])
def test_setup_waits_for_tool_and_reports_outcome(monkeypatch, status, expected):
    from cladia import installer_downloads, tool_install
    finished = threading.Event()
    finished.set()
    job = {'_finished': finished, 'status': status, 'log': 'Downloaded packages',
           'error': 'Download failed' if status == 'failed' else None}
    calls, messages, updates = [], [], []
    monkeypatch.setattr(tool_install, 'install_engines', lambda selected: calls.append(selected) or job)
    assert installer_downloads.install('getorganelle', ['other_pt'], messages.append,
                                       lambda amount, detail: updates.append((amount, detail))) == expected
    assert updates[0][0] == -1  # Unknown progress requests an activity bar, not a fake percentage.
    assert calls == [[{'id': 'getorganelle', 'choices': ['other_pt']}]]
    assert 'Downloaded packages' in messages
    assert ('Ready to use.' in messages) == (status == 'done')


def test_installer_offers_engine_images_and_ticks_the_default_ones():
    rows = [{"id": "a", "label": "Aaa", "choices": [], "default": True, "estimateBytes": 1_600_000_000},
            {"id": "b", "label": "Bbb", "choices": []}]
    tasks, runs = render(rows)
    assert 'Name: "tool_a"; Description: "Aaa (about 1.6 GB)"; Types: default custom; ' in tasks
    assert 'Name: "tool_b"; Description: "Bbb (size unavailable)"; Types: custom' in tasks
    offered = build_registry(installed={}).installer()
    mfannot = next(row for row in offered if row["id"] == "mfannot")
    assert mfannot["default"] is False and {"clipkit", "getorganelle"} <= {row["id"] for row in offered}


def test_basic_tools_and_images_are_prepared_by_a_job(tmp_path, monkeypatch):
    from cladia import installer_downloads, linux
    monkeypatch.setattr(config, "APP_DIR", tmp_path / ".cladia")
    made, messages = [], []

    def ensure(kind, log, report):
        made.append(kind)
        log("made\n")
        report("unpacking", 0.5)
    monkeypatch.setattr(linux, "ensure", ensure)
    assert installer_downloads.install("tools", [], messages.append) == 0
    assert installer_downloads.install("mfannot", [], messages.append) == 0
    assert made == ["tools", "mfannot"] and messages[-1] == "Ready to use."
    monkeypatch.setattr(linux, "ensure", lambda *a: (_ for _ in ()).throw(RuntimeError("no connection")))
    assert installer_downloads.install("tools", [], messages.append) == 1 and "no connection" in messages


def test_setup_can_read_any_log_through_its_pipe(tmp_path):
    """As the installer runs it: a pipe in Windows' own encoding, which has no "─" (a job's log does)."""
    import os
    import subprocess
    import sys
    script = ("import sys; from cladia import installer_downloads, linux; "
              "linux.ensure = lambda kind, log, report: log('── Łódź → ready ──\\n'); "
              "sys.exit(installer_downloads.main(['tools']))")
    done = subprocess.run([sys.executable, "-c", script], capture_output=True,
                          env={**os.environ, "CLADIA_DATA": str(tmp_path / "data"), "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"})
    out = done.stdout.decode("utf-8")
    assert done.returncode == 0, out + done.stderr.decode("utf-8", "replace")
    assert "── Łódź → ready ──" in out and "Ready to use." in out


def test_tools_left_for_later_wait_until_wsl_starts(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from cladia import linux, tool_install
    monkeypatch.setattr(config, "APP_DIR", tmp_path / ".cladia")
    monkeypatch.setattr(tool_install_request.threading, "Thread", lambda target, daemon: SimpleNamespace(start=target))
    submitted = []
    monkeypatch.setattr(tool_install, "prepare", lambda kinds: submitted.append(kinds) or {"id": "a"})
    monkeypatch.setattr(tool_install, "install_engines", lambda chosen: submitted.append(chosen) or {"id": "b"})
    monkeypatch.setattr(linux, "check_start", lambda: (_ for _ in ()).throw(linux.WslPrerequisiteError("restart")))
    tool_install_request.submit_when_ready()  # nothing noted
    for engine in ("tools", "mfannot", "clipkit"):
        tool_install_request.add(engine)
    tool_install_request.submit_when_ready()
    note = config.APP_DIR / tool_install_request.PENDING
    assert not submitted and note.exists()
    monkeypatch.setattr(linux, "check_start", lambda: None)
    tool_install_request.submit_when_ready()
    assert submitted == [["tools", "mfannot"], [{"id": "clipkit", "choices": []}]] and not note.exists()


def test_installer_tasks_follow_the_optional_engines():
    tasks, runs = render(build_registry(installed={}).installable())
    for tool in ("getorganelle", "clustal_omega", "krait"):
        assert f'Name: "tool_{tool}"' in tasks
    assert 'Name: "tool_getorganelle\\other_pt"' in tasks
    assert "WizardIsComponentSelected('tool_getorganelle\\other_pt')" in runs
    assert "Arguments := Arguments + ' other_pt'" in runs
    assert runs.count("InstallOptionalTool(Arguments, 'GetOrganelle") == 1
    assert "alignment_snps" not in tasks  # built in: nothing to install
    assert 'Types: default custom; Flags: fixed' in tasks
    optional = [line for line in tasks.splitlines() if 'Name: "tool_' in line]
    assert all('Types: custom' in line for line in optional)
    assert 'Clustal Omega (about 34 MB)' in tasks
    assert 'GetOrganelle (about 1.4 GB)' in tasks
    assert 'extra space varies' in tasks
    clustal = next(line for line in optional if 'Name: "tool_clustal_omega"' in line)
    assert 'ExtraDiskSpaceRequired: 34000000' in clustal
    organelle = next(line for line in optional if 'Name: "tool_getorganelle"' in line)
    assert 'ExtraDiskSpaceRequired: 1400000000' in organelle
    database = next(line for line in optional if 'Name: "tool_getorganelle\\other_pt"' in line)
    assert 'ExtraDiskSpaceRequired' not in database
    extra_tasks, extra_runs = render([{"id": "example", "label": "Example", "choices": []}])
    assert 'Name: "tool_example"' in extra_tasks
    assert "Arguments := 'example'" in extra_runs
    assert "InstallOptionalTool(Arguments, 'Example" in extra_runs


def test_installer_can_queue_tool_without_packages(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "APP_DIR", tmp_path / ".cladia")
    tool_install_request.add("example")
    tool_install_request.add("getorganelle", "other_pt")
    tool_install_request.add("getorganelle", "other_pt")
    queued = json.loads((config.APP_DIR / tool_install_request.PENDING).read_text())
    assert queued == {"example": [], "getorganelle": ["other_pt"]}


def test_first_launch_queues_the_chosen_tools(tmp_path, monkeypatch):
    from cladia import tool_install
    monkeypatch.setattr(config, "APP_DIR", tmp_path / ".cladia")
    tool_install_request.add("getorganelle", "other_pt")
    tool_install_request.add("gone_tool")  # (a tool this Cladia no longer has is skipped)
    queued = []
    monkeypatch.setattr(tool_install, "install_engines", lambda choices: queued.append(choices) or {"id": "job"})
    assert tool_install_request.submit_pending() == {"id": "job"}
    assert queued == [[{"id": "getorganelle", "choices": ["other_pt"]}]]
    assert not (config.APP_DIR / tool_install_request.PENDING).exists()
