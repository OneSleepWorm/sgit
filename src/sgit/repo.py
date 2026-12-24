"""仓库与路径解析。"""

from __future__ import annotations

from pathlib import Path

from .config import Config
from .runner import run_git


def resolve_path(cfg: Config, raw: str | None) -> Path:
    """repo/dest 参数解析：相对 SGIT_ROOT 或绝对路径。"""
    if not raw:
        return cfg.root
    path = Path(raw).expanduser()
    if not path.is_absolute():
        path = cfg.root / path
    return path.resolve()


def is_repo(cfg: Config, path: Path) -> bool:
    if not path.exists() or not path.is_dir():
        return False
    result = run_git(cfg, "rev_parse", ["rev-parse", "--git-dir"], repo=path, read_only=True)
    return result.exit_code == 0


def toplevel(cfg: Config, path: Path) -> Path | None:
    result = run_git(cfg, "rev_parse", ["rev-parse", "--show-toplevel"], repo=path, read_only=True)
    if result.exit_code != 0:
        return None
    return Path(result.stdout.strip()).resolve()
