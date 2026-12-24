"""本地写操作（含 clone）。"""

from __future__ import annotations

from pathlib import Path

from ..config import Config
from ..errors import diagnose
from ..format import parse_conflicts, render
from ..repo import resolve_path
from ..runner import run_git


def _finish(cfg: Config, op: str, args: list[str], *, repo: Path | None, stdin_text: str | None = None) -> str:
    result = run_git(cfg, op, args, repo=repo, stdin_text=stdin_text)
    return render(result, diagnose(result))


def _finish_maybe_conflict(cfg: Config, op: str, args: list[str], *, repo: Path, stdin_text: str | None = None) -> str:
    """merge / pull 失败时，把冲突文件清单作为正文返回，而不是只丢 stderr。"""
    result = run_git(cfg, op, args, repo=repo, stdin_text=stdin_text)
    diagnosis = diagnose(result)
    if result.exit_code == 0 or diagnosis.kind != "conflict":
        return render(result, diagnosis)

    status = run_git(cfg, "status", ["status", "--porcelain=v2"], repo=repo, read_only=True)
    conflicts = parse_conflicts(status.stdout)
    body = "冲突文件: " + str(len(conflicts))
    body += "".join(f"\n  {path}" for path in conflicts)
    body += "\n解决后: add + commit；放弃: op=merge_abort"
    return render(result, diagnosis, body)


def init(p, cfg: Config) -> str:
    path = resolve_path(cfg, p.repo)
    path.mkdir(parents=True, exist_ok=True)  # git -C 要求目录已存在
    args = ["init"]
    if p.branch:
        args += ["-b", p.branch]
    return _finish(cfg, "init", args, repo=path)


def clone(p, cfg: Config) -> str:
    if not p.url:
        return "[error] op=clone 需要 url"
    args = ["clone", p.url]
    if p.dest:
        args.append(str(resolve_path(cfg, p.dest)))
    return _finish(cfg, "clone", args, repo=cfg.root)


def add(p, cfg: Config) -> str:
    if p.paths:
        args = ["add", "--", *p.paths]
    else:
        args = ["add", "-A"]
    return _finish(cfg, "add", args, repo=resolve_path(cfg, p.repo))


def rm(p, cfg: Config) -> str:
    if not p.paths:
        return "[error] op=rm 需要 paths"
    return _finish(cfg, "rm", ["rm", "-r", "--", *p.paths], repo=resolve_path(cfg, p.repo))


def mv(p, cfg: Config) -> str:
    if not p.paths or len(p.paths) != 2:
        return "[error] op=mv 需要 paths=[源路径, 目标路径]"
    return _finish(cfg, "mv", ["mv", p.paths[0], p.paths[1]], repo=resolve_path(cfg, p.repo))


def commit(p, cfg: Config) -> str:
    if not p.message:
        return "[error] op=commit 需要 message"
    args = ["commit", "-F", "-"]
    if p.no_verify:
        args.append("--no-verify")
    if p.paths:
        args += ["--", *p.paths]
    return _finish(cfg, "commit", args, repo=resolve_path(cfg, p.repo), stdin_text=p.message)


def branch_create(p, cfg: Config) -> str:
    if not p.branch:
        return "[error] op=branch_create 需要 branch"
    args = ["branch"]
    if p.force:
        args.append("-f")
    args.append(p.branch)
    if p.start_point:
        args.append(p.start_point)
    return _finish(cfg, "branch_create", args, repo=resolve_path(cfg, p.repo))


def branch_delete(p, cfg: Config) -> str:
    if not p.branch:
        return "[error] op=branch_delete 需要 branch"
    return _finish(cfg, "branch_delete", ["branch", "-D" if p.force else "-d", p.branch], repo=resolve_path(cfg, p.repo))


def switch(p, cfg: Config) -> str:
    if not p.branch:
        return "[error] op=switch 需要 branch"
    args = ["switch"]
    if p.start_point:
        args += ["-C" if p.force else "-c", p.branch, p.start_point]
    else:
        args.append(p.branch)
    return _finish(cfg, "switch", args, repo=resolve_path(cfg, p.repo))


def restore(p, cfg: Config) -> str:
    if not p.paths:
        return "[error] op=restore 需要 paths"
    args = ["restore"]
    if p.staged:
        args.append("--staged")
    args += ["--", *p.paths]
    return _finish(cfg, "restore", args, repo=resolve_path(cfg, p.repo))


def reset(p, cfg: Config) -> str:
    args = ["reset", f"--{p.mode or 'mixed'}", p.ref or "HEAD"]
    return _finish(cfg, "reset", args, repo=resolve_path(cfg, p.repo))


def merge(p, cfg: Config) -> str:
    if not p.ref:
        return "[error] op=merge 需要 ref"
    args = ["merge"]
    if p.message:
        args += ["-m", p.message]
    else:
        args.append("--no-edit")
    args.append(p.ref)
    return _finish_maybe_conflict(cfg, "merge", args, repo=resolve_path(cfg, p.repo))


def merge_abort(p, cfg: Config) -> str:
    return _finish(cfg, "merge_abort", ["merge", "--abort"], repo=resolve_path(cfg, p.repo))


def clean(p, cfg: Config) -> str:
    args = ["clean", "-fd"]
    if p.force:
        args.append("-x")
    return _finish(cfg, "clean", args, repo=resolve_path(cfg, p.repo))


def stash_save(p, cfg: Config) -> str:
    args = ["stash", "push"]
    if p.message:
        args += ["-m", p.message]
    if p.paths:
        args += ["--", *p.paths]
    return _finish(cfg, "stash_save", args, repo=resolve_path(cfg, p.repo))


def stash_pop(p, cfg: Config) -> str:
    return _finish(cfg, "stash_pop", ["stash", "pop"], repo=resolve_path(cfg, p.repo))


def stash_list(p, cfg: Config) -> str:
    return _finish(cfg, "stash_list", ["stash", "list"], repo=resolve_path(cfg, p.repo))


def stash_drop(p, cfg: Config) -> str:
    args = ["stash", "drop"]
    if p.ref:
        args.append(p.ref)
    return _finish(cfg, "stash_drop", args, repo=resolve_path(cfg, p.repo))


def tag_create(p, cfg: Config) -> str:
    if not p.branch:
        return "[error] op=tag_create 需要 branch（tag 名）"
    args = ["tag"]
    if p.force:
        args.append("-f")
    if p.message:
        args += ["-a", "-F", "-"]
    args.append(p.branch)
    if p.ref:
        args.append(p.ref)
    return _finish(cfg, "tag_create", args, repo=resolve_path(cfg, p.repo), stdin_text=p.message if p.message else None)


def tag_delete(p, cfg: Config) -> str:
    if not p.branch:
        return "[error] op=tag_delete 需要 branch（tag 名）"
    # 无本地写限制，直接允许强删
    return _finish(cfg, "tag_delete", ["tag", "-d", p.branch], repo=resolve_path(cfg, p.repo))


def remote_add(p, cfg: Config) -> str:
    if not p.url:
        return "[error] op=remote_add 需要 url"
    return _finish(cfg, "remote_add", ["remote", "add", p.remote, p.url], repo=resolve_path(cfg, p.repo))


def remote_remove(p, cfg: Config) -> str:
    return _finish(cfg, "remote_remove", ["remote", "remove", p.remote], repo=resolve_path(cfg, p.repo))
