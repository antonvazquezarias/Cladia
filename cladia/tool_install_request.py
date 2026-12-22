"""What the Windows installer couldn't prepare (WSL needed a restart, or a download
failed), noted for when Cladia opens."""
import json
import threading

from . import config

PENDING = "pending-tool-install.json"


def add(engine, choice=None):
    path = config.APP_DIR / PENDING
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        selected = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        selected = {}
    selected.setdefault(engine, [])
    if choice is not None and choice not in selected[engine]:
        selected[engine].append(choice)
    path.write_text(json.dumps(selected, indent=2), encoding="utf-8")


def submit_when_ready():
    """At startup, behind the window: the noted tools' jobs once WSL can start. Until then the
    note stays, without a word: the installer said what to do, and running a tool says it again."""
    if not (config.APP_DIR / PENDING).exists():
        return

    def check():
        from . import linux
        try:
            linux.check_start()
            submit_pending()
        except Exception as exc:
            print(f"The tools noted by the installer wait: {exc}")
    threading.Thread(target=check, daemon=True).start()


def submit_pending():
    """The installer's choices as jobs, Cladia's Linux first (tools this Cladia no longer has
    are skipped); the last one."""
    path = config.APP_DIR / PENDING
    if not path.exists():
        return None
    from .tool_install import install_engines, is_prepared, prepare
    from .tool_registry import build_registry
    selected = json.loads(path.read_text(encoding="utf-8"))
    known = build_registry().engines
    chosen = [{"id": engine, "choices": choices} for engine, choices in selected.items()
              if known.get(engine, {}).get("optional")]
    kinds = [engine for engine in selected if is_prepared(engine)]
    job = prepare(kinds) if kinds else None
    job = install_engines(chosen) if chosen else job
    path.unlink()
    return job

