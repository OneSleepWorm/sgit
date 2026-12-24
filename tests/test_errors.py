"""错误归类测试：用构造的 GitResult 覆盖 hint 映射。"""

from __future__ import annotations

import pytest

from sgit.errors import diagnose
from sgit.runner import GitResult


def make_result(exit_code: int = 1, stdout: str = "", stderr: str = "", timed_out: bool = False) -> GitResult:
    return GitResult(
        op="test",
        exit_code=exit_code,
        stdout=stdout,
        stderr=stderr,
        duration_ms=1,
        timed_out=timed_out,
    )


@pytest.mark.parametrize(
    ("stderr", "expected"),
    [
        ("fatal: not a git repository (or any of the parent directories)", "不是 git 仓库"),
        ("fatal: Unable to create '.git/index.lock': File exists.", "index.lock"),
        ("fatal: unable to auto-detect email address", "user.email"),
        ("fatal: Authentication failed for 'https://x/y.git/'", "credential helper"),
        ("fatal: could not read Username for 'https://x': terminal prompts disabled", "credential helper"),
        ("git@x: Permission denied (publickey).", "ssh-agent"),
        ("fatal: unable to access: Could not resolve host: x", "域名解析"),
        ("fatal: couldn't find remote ref feat", "ls_remote"),
        ("error: Your local changes to the following files would be overwritten", "stash_save"),
        ("error: pathspec 'x' did not match any file(s) known to git", "路径不存在"),
    ],
)
def test_hint_mapping(stderr, expected):
    diagnosis = diagnose(make_result(stderr=stderr))
    assert diagnosis.kind == "error"
    assert any(expected in hint for hint in diagnosis.hints), diagnosis.hints


def test_conflict_detected_from_stdout():
    result = make_result(stdout="Auto-merging a.txt\nCONFLICT (content): Merge conflict in a.txt\n")
    assert diagnose(result).kind == "conflict"


def test_nothing_to_commit_is_info():
    diagnosis = diagnose(make_result(stderr="nothing to commit, working tree clean\n"))
    assert diagnosis.kind == "info"


def test_timeout_kind():
    diagnosis = diagnose(make_result(exit_code=-9, timed_out=True))
    assert diagnosis.kind == "timeout"
    assert any("超时" in hint for hint in diagnosis.hints)


def test_unknown_failure_stays_error():
    diagnosis = diagnose(make_result(stderr="fatal: something unexpected"))
    assert diagnosis.kind == "error"
    assert diagnosis.hints == []
