"""错误归类与 hint：把 git 的 stderr 翻译成可行动的提示。"""

from __future__ import annotations

from dataclasses import dataclass, field

from .runner import GitResult

# (stderr 关键字, 提示)
_PATTERNS: list[tuple[str, str]] = [
    (
        "nothing to commit",
        "没有可提交的改动；先用 status 确认工作区状态。",
    ),
    (
        "no changes added to commit",
        "改动未加入暂存区；先调用 op=add。",
    ),
    (
        "not a git repository",
        "目标目录不是 git 仓库；可用 op=init 初始化。",
    ),
    (
        "index.lock",
        "index.lock 被占用：另一个 git 进程正在操作该仓库，等待后重试。",
    ),
    (
        "Please tell me who you are",
        "缺少提交身份；设置 user.name / user.email（git config --global）。",
    ),
    (
        "unable to auto-detect email address",
        "缺少提交身份；设置 user.email。",
    ),
    (
        "Authentication failed",
        "认证失败；检查 credential helper 或 SSH key。",
    ),
    (
        "could not read Username",
        "仓库需要凭据但无法交互输入；改用 credential helper 或 SSH 地址。",
    ),
    (
        "Permission denied (publickey)",
        "SSH 公钥认证失败；确认 ssh-agent 中已加载对应私钥。",
    ),
    (
        "Could not resolve host",
        "域名解析失败；检查网络或远端地址拼写。",
    ),
    (
        "Connection timed out",
        "连接超时；检查网络连通性，或调大 SGIT_NET_TIMEOUT。",
    ),
    (
        "couldn't find remote ref",
        "远端不存在该引用；可先用 op=ls_remote 查看可用分支。",
    ),
    (
        "CONFLICT",
        "存在合并冲突；用 status 查看冲突文件，解决后 add+commit，或用 op=merge_abort 放弃。",
    ),
    (
        "Automatic merge failed",
        "合并冲突未解决；同上。",
    ),
    (
        "Your local changes to the following files would be overwritten",
        "本地改动会被覆盖；先 commit 或 stash_save 再切换/合并。",
    ),
    (
        "would be overwritten by checkout",
        "本地改动会被覆盖；先 commit 或 stash_save。",
    ),
    (
        "did not match any file(s) known to git",
        "路径不存在或未被跟踪；检查 paths 拼写，新增文件需先创建并 add。",
    ),
    (
        "Your branch is behind",
        "本地分支落后于远端；可先 op=pull。",
    ),
]

@dataclass
class Diagnosis:
    kind: str  # ok | info | conflict | error | timeout
    hints: list[str] = field(default_factory=list)


def diagnose(result: GitResult) -> Diagnosis:
    if result.timed_out:
        return Diagnosis(
            kind="timeout",
            hints=[
                f"命令超时（{result.duration_ms}ms）已被终止；可能是钩子、网络或 index.lock 阻塞。",
                "可调大 SGIT_TIMEOUT / SGIT_NET_TIMEOUT 后重试。",
            ],
        )

    # git 有的提示走 stderr，有的走 stdout（如 merge 冲突），合并检索
    text = result.stderr + "\n" + result.stdout
    hints: list[str] = []
    seen: set[str] = set()
    for keyword, hint in _PATTERNS:
        if keyword in text and hint not in seen:
            hints.append(hint)
            seen.add(hint)

    if result.exit_code == 0:
        return Diagnosis(kind="ok", hints=[])

    is_conflict = "CONFLICT" in text or "Automatic merge failed" in text
    if is_conflict:
        return Diagnosis(kind="conflict", hints=hints or ["存在未解决的合并冲突。"])
    if hints:
        # 全是可以预期的“非错误”情况，降级为 info
        benign = any(
            key in text
            for key in ("nothing to commit", "no changes added to commit", "Your branch is behind")
        )
        return Diagnosis(kind="info" if benign else "error", hints=hints)
    return Diagnosis(kind="error", hints=[])
