"""本地只读操作。"""

from __future__ import annotations

from ..config import Config
from ..errors import Diagnosis, diagnose
from ..format import parse_status, render, render_status
from ..repo import resolve_path
from ..runner import run_git

EMPTY_REPO_HINT = "空仓库：尚无任何提交；先 add + commit。"


def _is_unborn(cfg: Config, repo) -> bool:
    """当前仓库是否还没有任何提交（HEAD 未指向任何提交）。"""
    probe = run_git(cfg, "rev_parse", ["rev-parse", "--verify", "HEAD"], repo=repo, read_only=True)
    return probe.exit_code != 0


def _finish(cfg: Config, op: str, args: list[str], *, repo, body=None) -> str:
    result = run_git(cfg, op, args, repo=repo, read_only=True)
    if body is None and result.exit_code != 0 and _is_unborn(cfg, repo):
        return render(result, Diagnosis(kind="info"), EMPTY_REPO_HINT)
    return render(result, diagnose(result), body)


def status(p, cfg: Config) -> str:
    path = resolve_path(cfg, p.repo)
    result = run_git(cfg, "status", ["status", "--porcelain=v2", "--branch"], repo=path, read_only=True)
    if result.exit_code != 0:
        return render(result, diagnose(result))
    return render(result, diagnose(result), render_status(parse_status(result.stdout)))


def diff(p, cfg: Config) -> str:
    args = ["diff"]
    if p.staged:
        args.append("--cached")
    if p.stat:
        args.append("--stat")
    if p.ref:
        args.append(p.ref)
    if p.paths:
        args += ["--", *p.paths]
    return _finish(cfg, "diff", args, repo=resolve_path(cfg, p.repo))


def log(p, cfg: Config) -> str:
    args = ["log", f"-n{p.limit}", "--date=short", "--pretty=format:%h %ad %an%d %s"]
    if p.stat:
        args.append("--stat")
    if p.ref:
        args.append(p.ref)
    if p.paths:
        args += ["--", *p.paths]
    return _finish(cfg, "log", args, repo=resolve_path(cfg, p.repo))


def show(p, cfg: Config) -> str:
    args = ["show"]
    if p.stat:
        args.append("--stat")
    args.append(p.ref or "HEAD")
    return _finish(cfg, "show", args, repo=resolve_path(cfg, p.repo))


def blame(p, cfg: Config) -> str:
    if not p.paths:
        return "[error] op=blame 需要 paths（单个文件路径）"
    args = ["blame"]
    if p.ref:
        args.append(p.ref)
    args += ["--", p.paths[0]]
    return _finish(cfg, "blame", args, repo=resolve_path(cfg, p.repo))


def ls_files(p, cfg: Config) -> str:
    args = ["ls-files"]
    if p.paths:
        args += ["--", *p.paths]
    return _finish(cfg, "ls_files", args, repo=resolve_path(cfg, p.repo))


def reflog(p, cfg: Config) -> str:
    return _finish(cfg, "reflog", ["reflog", f"-n{p.limit}"], repo=resolve_path(cfg, p.repo))


def rev_parse(p, cfg: Config) -> str:
    if not p.ref:
        return "[error] op=rev_parse 需要 ref（如 HEAD、main、v1.0）"
    return _finish(cfg, "rev_parse", ["rev-parse", "--verify", p.ref], repo=resolve_path(cfg, p.repo))


def remote_list(p, cfg: Config) -> str:
    return _finish(cfg, "remote_list", ["remote", "-v"], repo=resolve_path(cfg, p.repo))


def branch_list(p, cfg: Config) -> str:
    return _finish(cfg, "branch_list", ["branch", "-vv"], repo=resolve_path(cfg, p.repo))


def tag_list(p, cfg: Config) -> str:
    return _finish(cfg, "tag_list", ["tag", "-n"], repo=resolve_path(cfg, p.repo))
