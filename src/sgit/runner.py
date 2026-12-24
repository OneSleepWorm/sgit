"""git 子进程执行层：环境加固、超时、stdin、截断。"""

from __future__ import annotations

import os
import re
import signal
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

from .config import Config

# 每次调用都注入的 git 全局参数：关颜色、关 pager、路径不转义
_GLOBAL_FLAGS = [
    "-c",
    "color.ui=false",
    "-c",
    "core.quotepath=false",
    "-c",
    "core.pager=cat",
    "-c",
    "advice.detachedHead=false",
]

_STDERR_CAP = 8000

_CREDENTIALS_RE = re.compile(r"(?P<scheme>[a-zA-Z][a-zA-Z0-9+.-]*://)[^/@\s]+@")


@dataclass
class GitResult:
    op: str
    exit_code: int
    stdout: str
    stderr: str
    duration_ms: int
    timed_out: bool = False
    truncated: bool = False


def redact(text: str) -> str:
    """把 URL 里的 user:token@ 换成 ***@，避免凭据回显。"""
    return _CREDENTIALS_RE.sub(r"\g<scheme>***@", text)


def truncate(text: str, max_chars: int) -> tuple[str, bool]:
    if len(text) <= max_chars:
        return text, False
    total_lines = text.count("\n") + 1
    kept = text[:max_chars]
    note = (
        f"\n... [已截断] 共 {len(text)} 字符 / {total_lines} 行，"
        f"仅显示前 {max_chars} 字符。可用 paths、limit 或 stat 缩小范围。"
    )
    return kept + note, True


def _build_env(read_only: bool) -> dict[str, str]:
    env = dict(os.environ)
    env.update(
        {
            "GIT_TERMINAL_PROMPT": "0",  # 绝不停下来等输入
            "GIT_EDITOR": "true",
            "EDITOR": "true",
            "VISUAL": "true",
            "GIT_PAGER": "cat",
            "PAGER": "cat",
            "LC_ALL": "C.UTF-8",
        }
    )
    if read_only:
        env["GIT_OPTIONAL_LOCKS"] = "0"
    return env


def run_git(
    cfg: Config,
    op: str,
    args: list[str],
    *,
    repo: Path | None = None,
    stdin_text: str | None = None,
    timeout: float | None = None,
    read_only: bool = False,
) -> GitResult:
    flags = list(_GLOBAL_FLAGS)
    if not cfg.gpg_sign:
        # 签名会在无交互环境下等 passphrase，直接关掉
        flags += ["-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false"]

    cmd = ["git"]
    if repo is not None:
        cmd += ["-C", str(repo)]
    cmd += flags + args

    limit = timeout if timeout is not None else (cfg.net_timeout if op in {"fetch", "push", "pull", "clone"} else cfg.timeout)

    started = time.monotonic()
    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE if stdin_text is not None else subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=_build_env(read_only),
        start_new_session=True,  # 独立进程组，超时时能整组杀掉
    )

    timed_out = False
    try:
        out, err = proc.communicate(input=stdin_text, timeout=limit)
    except subprocess.TimeoutExpired:
        timed_out = True
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            proc.kill()
        out, err = proc.communicate()

    duration_ms = int((time.monotonic() - started) * 1000)

    out = out or ""
    err = err or ""
    out, truncated = truncate(out, cfg.max_chars)
    if len(err) > _STDERR_CAP:
        err = err[:_STDERR_CAP] + "\n... [stderr 已截断]"

    return GitResult(
        op=op,
        exit_code=proc.returncode if proc.returncode is not None else -1,
        stdout=redact(out),
        stderr=redact(err),
        duration_ms=duration_ms,
        timed_out=timed_out,
        truncated=truncated,
    )
