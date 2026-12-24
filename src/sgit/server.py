"""sgit：面向受限子代理的 Git MCP server。"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Literal

from mcp.server import MCPServer

from . import permissions
from .config import load_config
from .ops import net, read, write

mcp = MCPServer(
    "sgit",
    instructions=(
        "本地 Git 操作工具。所有 git 动作都通过 sgit 一个工具完成，用 op 选择动作。"
        "每个子代理可以用 op=clone 克隆到自己的目录，再用 op=switch 建立自己的分支。"
        "网络操作（fetch/push/pull/ls_remote）可能被运行时权限拦下并返回 [denied]。"
    ),
)


@dataclass
class Params:
    op: str
    repo: str | None = None
    url: str | None = None
    dest: str | None = None
    remote: str = "origin"
    paths: list[str] | None = None
    message: str | None = None
    ref: str | None = None
    branch: str | None = None
    start_point: str | None = None
    mode: str = "mixed"
    staged: bool = False
    stat: bool = False
    limit: int = 20
    max_chars: int | None = None
    force: bool = False
    no_verify: bool = False


_READ_OPS = {
    "status": read.status,
    "diff": read.diff,
    "log": read.log,
    "show": read.show,
    "blame": read.blame,
    "ls_files": read.ls_files,
    "reflog": read.reflog,
    "rev_parse": read.rev_parse,
    "remote_list": read.remote_list,
    "branch_list": read.branch_list,
    "tag_list": read.tag_list,
}

_WRITE_OPS = {
    "init": write.init,
    "clone": write.clone,
    "add": write.add,
    "rm": write.rm,
    "mv": write.mv,
    "commit": write.commit,
    "branch_create": write.branch_create,
    "branch_delete": write.branch_delete,
    "switch": write.switch,
    "restore": write.restore,
    "reset": write.reset,
    "merge": write.merge,
    "merge_abort": write.merge_abort,
    "clean": write.clean,
    "stash_save": write.stash_save,
    "stash_pop": write.stash_pop,
    "stash_list": write.stash_list,
    "stash_drop": write.stash_drop,
    "tag_create": write.tag_create,
    "tag_delete": write.tag_delete,
    "remote_add": write.remote_add,
    "remote_remove": write.remote_remove,
}

_NET_OPS = {
    "fetch": net.fetch,
    "ls_remote": net.ls_remote,
    "push": net.push,
    "pull": net.pull,
}

_HANDLERS = {**_READ_OPS, **_WRITE_OPS, **_NET_OPS}


@mcp.tool()
def sgit(
    op: str,
    repo: str | None = None,
    url: str | None = None,
    dest: str | None = None,
    remote: str = "origin",
    paths: list[str] | None = None,
    message: str | None = None,
    ref: str | None = None,
    branch: str | None = None,
    start_point: str | None = None,
    mode: Literal["soft", "mixed", "hard"] = "mixed",
    staged: bool = False,
    stat: bool = False,
    limit: int = 20,
    max_chars: int | None = None,
    force: bool = False,
    no_verify: bool = False,
) -> str:
    """执行一个 git 操作。

    op 取值：
      只读: status, diff, log, show, blame, ls_files, reflog, rev_parse,
            remote_list, branch_list, tag_list
      本地写: init, clone, add, rm, mv, commit, branch_create, branch_delete,
            switch, restore, reset, merge, merge_abort, clean,
            stash_save, stash_pop, stash_list, stash_drop,
            tag_create, tag_delete, remote_add, remote_remove
      网络: fetch, ls_remote, push, pull

    常用参数组合：
      status                     查看工作区与分支状态
      diff [paths] [staged]      查看差异；staged=true 看暂存区
      log [limit] [ref]          查看提交历史
      add paths=["a.py"]         暂存文件；不传 paths 等价 add -A
      commit message="fix: xxx"  提交（消息走 stdin，无需引号转义）
      branch_create branch="feat"
      switch branch="feat" start_point="main"   新建并切换
      clone url="<repo>" dest="agents/a1/proj"  克隆到自己的目录
      push branch="feat"         推送并建立上游（可能被权限拦下）
      merge ref="main"           合并；冲突时返回冲突文件清单
      reset mode="hard" ref="HEAD"

    repo/dest 相对 SGIT_ROOT（缺省为当前目录），也可传绝对路径。
    返回体首行是 [op] 状态 · exit=N · 耗时，其后是命令输出与 hint。
    """
    params = Params(
        op=op,
        repo=repo,
        url=url,
        dest=dest,
        remote=remote,
        paths=paths,
        message=message,
        ref=ref,
        branch=branch,
        start_point=start_point,
        mode=mode,
        staged=staged,
        stat=stat,
        limit=limit,
        max_chars=max_chars,
        force=force,
        no_verify=no_verify,
    )
    return handle(params)


def handle(params: Params) -> str:
    cfg = load_config()
    if params.max_chars is not None:
        cfg = replace(cfg, max_chars=params.max_chars)

    try:
        permissions.check(params.op, cfg)
    except permissions.OpUnknown:
        return permissions.unknown_message(params.op)
    except PermissionError as exc:
        return permissions.denied_message(params.op, str(exc), cfg)

    handler = _HANDLERS[params.op]
    return handler(params, cfg)
