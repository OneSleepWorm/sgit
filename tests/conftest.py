"""测试夹具：临时根目录 + 真实 git 仓库。"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

IDENTITY = {
    "GIT_AUTHOR_NAME": "sgit-test",
    "GIT_AUTHOR_EMAIL": "sgit@test.local",
    "GIT_COMMITTER_NAME": "sgit-test",
    "GIT_COMMITTER_EMAIL": "sgit@test.local",
}


@pytest.fixture(autouse=True)
def _identity(monkeypatch):
    for key, value in IDENTITY.items():
        monkeypatch.setenv(key, value)


@pytest.fixture
def sandbox(tmp_path, monkeypatch) -> Path:
    root = tmp_path / "root"
    root.mkdir()
    monkeypatch.setenv("SGIT_ROOT", str(root))
    monkeypatch.setenv("SGIT_PROFILE", "dev")
    monkeypatch.delenv("SGIT_PERMISSIONS", raising=False)
    return root


@pytest.fixture
def call():
    from sgit.server import Params, handle

    def _call(op: str, **kwargs) -> str:
        return handle(Params(op=op, **kwargs))

    return _call


@pytest.fixture
def repo(sandbox, call) -> Path:
    call("init", branch="main")
    (sandbox / "a.txt").write_text("hello\n", encoding="utf-8")
    call("add")
    call("commit", message="init")
    return sandbox


def git(cwd: Path, *args: str) -> subprocess.CompletedProcess:
    """直接调 git 做断言，不经过 sgit。"""
    return subprocess.run(
        ["git", *args],
        check=False,
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


def make_bare(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    git(path, "init", "--bare", "-b", "main")
    return path
