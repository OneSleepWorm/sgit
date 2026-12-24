"""op → 权限档位映射与裁决。"""

from __future__ import annotations

from .config import TIER_NETWORK, TIER_READ, TIER_WRITE, Config

# 每个 op 固定属于一个档位：read(本地只读) / write(本地写 + clone) / network(其余网络操作)
OP_TIERS: dict[str, str] = {
    # 本地只读
    "status": TIER_READ,
    "diff": TIER_READ,
    "log": TIER_READ,
    "show": TIER_READ,
    "blame": TIER_READ,
    "ls_files": TIER_READ,
    "reflog": TIER_READ,
    "rev_parse": TIER_READ,
    "remote_list": TIER_READ,
    "branch_list": TIER_READ,
    "tag_list": TIER_READ,
    # 本地写 + clone
    "init": TIER_WRITE,
    "clone": TIER_WRITE,
    "add": TIER_WRITE,
    "rm": TIER_WRITE,
    "mv": TIER_WRITE,
    "commit": TIER_WRITE,
    "branch_create": TIER_WRITE,
    "branch_delete": TIER_WRITE,
    "switch": TIER_WRITE,
    "restore": TIER_WRITE,
    "reset": TIER_WRITE,
    "merge": TIER_WRITE,
    "merge_abort": TIER_WRITE,
    "clean": TIER_WRITE,
    "stash_save": TIER_WRITE,
    "stash_pop": TIER_WRITE,
    "stash_list": TIER_WRITE,
    "stash_drop": TIER_WRITE,
    "tag_create": TIER_WRITE,
    "tag_delete": TIER_WRITE,
    "remote_add": TIER_WRITE,
    "remote_remove": TIER_WRITE,
    # 网络（clone 之外）
    "fetch": TIER_NETWORK,
    "ls_remote": TIER_NETWORK,
    "push": TIER_NETWORK,
    "pull": TIER_NETWORK,
}

NET_OPS = frozenset(op for op, tier in OP_TIERS.items() if tier == TIER_NETWORK)


class OpUnknown(Exception):
    """op 不在白名单内。"""


def check(op: str, cfg: Config) -> str:
    """返回该 op 的档位；无权限时抛 PermissionError。"""
    tier = OP_TIERS.get(op)
    if tier is None:
        raise OpUnknown(op)
    if tier not in cfg.tiers:
        raise PermissionError(tier)
    return tier


def denied_message(op: str, tier: str, cfg: Config) -> str:
    return (
        f"[denied] op={op} 需要 {tier} 权限（当前可用档位: {','.join(sorted(cfg.tiers))}）。\n"
        f"如需放开，设置 SGIT_PROFILE=dev 或 SGIT_PERMISSIONS=read,write,network。"
    )


def unknown_message(op: str) -> str:
    ops = ", ".join(OP_TIERS)
    return f"[error] unknown op: {op!r}\n可用 op: {ops}"
