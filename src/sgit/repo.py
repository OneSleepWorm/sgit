"""仓库与路径解析。"""

from __future__ import annotations

from pathlib import Path

from .config import Config


def resolve_path(cfg: Config, raw: str | None) -> Path:
    """repo/dest 参数解析：相对 SGIT_ROOT 或绝对路径。"""
    if not raw:
        return cfg.root
    path = Path(raw).expanduser()
    if not path.is_absolute():
        path = cfg.root / path
    return path.resolve()
