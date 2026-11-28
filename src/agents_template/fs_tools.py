"""Sandboxed filesystem tools.

All agent file work is rooted at WORKSPACE_DIR (default: ./workspace).
Paths are normalized (agents tend to prefix "workspace/") and anything
that escapes the sandbox is rejected.
"""

import os
import subprocess
import sys
from pathlib import Path, PurePosixPath

from langchain.tools import tool

ROOT = Path(os.getenv("WORKSPACE_DIR", "workspace")).resolve()
ROOT.mkdir(parents=True, exist_ok=True)


def _safe(path: str) -> Path:
    parts = PurePosixPath(path.replace("\\", "/")).parts
    while parts and parts[0] in ("", ".", "workspace"):
        parts = parts[1:]  # strip sandbox-name prefixes agents like to add
    p = (ROOT.joinpath(*parts) if parts else ROOT).resolve()
    if not p.is_relative_to(ROOT):
        raise ValueError(f"path escapes workspace: {path}")
    return p


@tool
def list_files(subdir: str = "") -> list[str]:
    """List files in the workspace, returns relative paths."""
    base = _safe(subdir)
    if not base.exists():
        return []
    return sorted(str(p.relative_to(ROOT)) for p in base.rglob("*") if p.is_file())


@tool
def read_file(path: str, max_chars: int = 8000) -> str:
    """Read a text file. Files longer than max_chars return head+tail."""
    try:
        text = _safe(path).read_text(encoding="utf-8")
    except FileNotFoundError:
        available = ", ".join(list_files.func(""))[:400]
        return f"not found: {path}. Existing files: {available}"
    if len(text) <= max_chars:
        return text
    half = max_chars // 2
    skipped = len(text) - max_chars
    return f"{text[:half]}\n...[{skipped} chars truncated]...\n{text[-half:]}"


@tool
def write_file(path: str, content: str) -> str:
    """Create or overwrite a text file in the workspace."""
    p = _safe(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return f"wrote {p.relative_to(ROOT)} ({len(content)} chars)"


@tool
def delete_file(path: str) -> str:
    """Delete a single file in the workspace. PLAN.md is protected."""
    p = _safe(path)
    if p == ROOT / "PLAN.md":
        return "refused: PLAN.md is pipeline state and cannot be deleted"
    if p.is_dir():
        return f"refused: {p.relative_to(ROOT)} is a directory; delete files individually"
    try:
        p.unlink()
        return f"deleted {p.relative_to(ROOT)}"
    except FileNotFoundError:
        return f"not found: {path}"


@tool
def run_tests(timeout: int = 120) -> str:
    """Run pytest in the workspace, return exit code and output tail."""
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "--tb=short"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        out = (proc.stdout + "\n" + proc.stderr)[-2500:]
        return f"exit={proc.returncode}\n{out}"
    except subprocess.TimeoutExpired:
        return f"exit=timeout after {timeout}s"


# coder cleans up its own scratch files; tester additionally runs tests.
FS_TOOLS = [list_files, read_file, write_file, delete_file]
TEST_TOOLS = FS_TOOLS + [run_tests]
