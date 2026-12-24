"""执行层单元测试：截断、脱敏、超时。"""

from __future__ import annotations

from dataclasses import replace

from sgit.config import load_config
from sgit.runner import redact, run_git, truncate


def test_truncate_marks_and_keeps_head():
    text = "x" * 100
    kept, truncated = truncate(text, 10)
    assert truncated is True
    assert kept.startswith("x" * 10)
    assert "已截断" in kept


def test_truncate_noop_when_small():
    kept, truncated = truncate("abc", 10)
    assert (kept, truncated) == ("abc", False)


def test_redact_strips_credentials():
    text = "clone https://user:token@github.com/a/b.git failed"
    assert "token" not in redact(text)
    assert "https://***@github.com/a/b.git" in redact(text)


def test_timeout_kills_process(repo):
    cfg = load_config()
    result = run_git(cfg, "status", ["status"], repo=repo, timeout=0.001)
    assert result.timed_out is True


def test_max_chars_applies(repo):
    cfg = replace(load_config(), max_chars=5)
    result = run_git(cfg, "log", ["log", "-n1", "--stat"], repo=repo, read_only=True)
    assert result.truncated is True
