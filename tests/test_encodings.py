"""Accents and other alphabets in names, folders and files."""
import ast
from pathlib import Path

from cladia import align_io

ROOT = Path(__file__).resolve().parent.parent


def test_files_are_never_read_or_written_in_windows_own_encoding():
    """Without encoding=, Python uses the PC's code page: "ñ" breaks a tool's script, "Ł" the job."""
    bare = []
    for path in (ROOT / "cladia").rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not isinstance(node, ast.Call) or any(k.arg == "encoding" for k in node.keywords):
                continue
            method = isinstance(node.func, ast.Attribute)
            name = node.func.attr if method else getattr(node.func, "id", "")
            texts = [a.value for a in node.args if isinstance(a, ast.Constant) and isinstance(a.value, str)]
            if name in ("read_text", "write_text") and method or name == "open" and not method and not any("b" in t for t in texts):
                bare.append(f"{path.relative_to(ROOT)}:{node.lineno}")
    assert not bare, f"No encoding given: {bare}"


def test_tree_names_lose_their_accents_not_their_letters(tmp_path):
    path = tmp_path / "a.fasta"
    path.write_text(">Únic_ñ\nACGT\n>Unic_n\nACGT\n>海藻\nACGT\n", encoding="utf-8")
    records, renamed = align_io.tree_rows({"path": str(path)})
    assert [r.id for r in records] == ["Unic_n", "Unic_n_", "_"] and renamed["Únic_ñ"] == "Unic_n"
