"""运行时配置：全部由环境变量驱动。"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

TIER_READ = "read"
TIER_WRITE = "write"
TIER_NETWORK = "network"

ALL_TIERS = frozenset({TIER_READ, TIER_WRITE, TIER_NETWORK})

# dev 全开；prod 只留本地能力，网络操作在权限层直接拦下
PROFILES: dict[str, frozenset[str]] = {
    "dev": ALL_TIERS,
    "prod": frozenset({TIER_READ, TIER_WRITE}),
}


@dataclass(frozen=True)
class Config:
    root: Path
    tiers: frozenset[str]
    timeout: float
    net_timeout: float
    max_chars: int
    gpg_sign: bool


def _parse_tiers(raw: str) -> frozenset[str]:
    items = {part.strip().lower() for part in raw.split(",") if part.strip()}
    unknown = items - ALL_TIERS
    if unknown:
        raise ValueError(f"SGIT_PERMISSIONS 含未知档位: {', '.join(sorted(unknown))}")
    return frozenset(items)


def load_config(environ: dict[str, str] | None = None) -> Config:
    env = os.environ if environ is None else environ

    root_raw = env.get("SGIT_ROOT")
    root = Path(root_raw).expanduser().resolve() if root_raw else Path.cwd().resolve()

    if raw_perms := env.get("SGIT_PERMISSIONS"):
        tiers = _parse_tiers(raw_perms)
    else:
        profile = env.get("SGIT_PROFILE", "dev").strip().lower()
        tiers = PROFILES.get(profile, PROFILES["dev"])

    return Config(
        root=root,
        tiers=tiers,
        timeout=float(env.get("SGIT_TIMEOUT", "60")),
        net_timeout=float(env.get("SGIT_NET_TIMEOUT", "300")),
        max_chars=int(env.get("SGIT_MAX_CHARS", "40000")),
        gpg_sign=env.get("SGIT_GPG_SIGN", "0") == "1",
    )
