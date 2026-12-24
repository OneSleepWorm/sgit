"""输出整形：porcelain v2 解析 + 统一返回格式。"""

from __future__ import annotations

from dataclasses import dataclass, field

from .errors import Diagnosis
from .runner import GitResult

UNMERGED_CODES = {"DD", "AU", "UD", "UA", "DU", "AA", "UU"}


@dataclass
class StatusInfo:
    branch: str = ""
    oid: str | None = None
    upstream: str | None = None
    ahead: int = 0
    behind: int = 0
    staged: list[str] = field(default_factory=list)
    unstaged: list[str] = field(default_factory=list)
    untracked: list[str] = field(default_factory=list)
    conflicts: list[str] = field(default_factory=list)


def _clean_path(raw: str) -> str:
    """porcelain 里路径可能是 "quoted" 形式，去掉外层引号即可。"""
    if len(raw) >= 2 and raw.startswith('"') and raw.endswith('"'):
        return raw[1:-1]
    return raw


def parse_status(text: str) -> StatusInfo:
    info = StatusInfo()
    for line in text.splitlines():
        if not line:
            continue
        if line.startswith("# "):
            key, _, value = line[2:].partition(" ")
            if key == "branch.oid":
                info.oid = None if value == "(initial)" else value
            elif key == "branch.head":
                info.branch = "(detached)" if value == "(detached)" else value
            elif key == "branch.upstream":
                info.upstream = value
            elif key == "branch.ab":
                parts = value.split()
                for part in parts:
                    if part.startswith("+"):
                        info.ahead = int(part[1:])
                    elif part.startswith("-"):
                        info.behind = int(part[1:])
            continue

        kind = line[0]
        if kind == "?":
            info.untracked.append(_clean_path(line[2:]))
        elif kind == "!":
            continue
        elif kind == "1":
            parts = line.split(" ", 8)
            xy, path = parts[1], _clean_path(parts[8])
            _classify(info, xy, path)
        elif kind == "2":
            parts = line.split(" ", 9)
            xy, path = parts[1], _clean_path(parts[9].split("\t")[0])
            _classify(info, xy, path)
        elif kind == "u":
            parts = line.split(" ", 10)
            info.conflicts.append(_clean_path(parts[10]))
    return info


def _classify(info: StatusInfo, xy: str, path: str) -> None:
    if xy in UNMERGED_CODES:
        info.conflicts.append(path)
        return
    if xy[0] != ".":
        info.staged.append(f"{xy[0]} {path}")
    if xy[1] != ".":
        info.unstaged.append(f"{xy[1]} {path}")


def parse_conflicts(text: str) -> list[str]:
    return parse_status(text).conflicts


def render_status(info: StatusInfo) -> str:
    if info.branch == "(detached)":
        head = f"分支: (detached) {info.oid[:7] if info.oid else ''}".rstrip()
    else:
        head = f"分支: {info.branch or '(unknown)'}"
        if info.upstream:
            head += f"  上游: {info.upstream}  ahead {info.ahead} / behind {info.behind}"
        elif info.oid:
            head += "  (无上游)"

    sections = [head]
    for title, items in (
        ("暂存", info.staged),
        ("未暂存", info.unstaged),
        ("未跟踪", info.untracked),
        ("冲突", info.conflicts),
    ):
        if items:
            sections.append(f"{title}: {len(items)} 个")
            sections.extend(f"  {item}" for item in items)

    if len(sections) == 1:
        if info.oid is None:
            sections.append("空仓库：尚无任何提交")
        else:
            sections.append("工作区干净")
    return "\n".join(sections)


def render(result: GitResult, diagnosis: Diagnosis, body: str | None = None) -> str:
    """统一返回体：首行状态摘要，其后是正文与 hint。"""
    status = "ok" if result.exit_code == 0 else diagnosis.kind
    header = f"[{result.op}] {status} · exit={result.exit_code} · {result.duration_ms}ms"

    content = (body if body is not None else result.stdout).rstrip()
    chunks = [header]
    if content:
        chunks.append(content)
    elif result.stderr.strip():
        chunks.append(result.stderr.strip())

    if diagnosis.hints:
        chunks.append("hint:")
        chunks.extend(f"  - {hint}" for hint in diagnosis.hints)

    return "\n".join(chunks)
