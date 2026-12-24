"""网络 op 测试：以本地 bare 仓库充当远端，覆盖 clone/fetch/push/pull。"""

from __future__ import annotations

import pytest

from tests.conftest import git, make_bare


@pytest.fixture
def seeded_remote(sandbox, repo) -> str:
    """把已有一笔提交的仓库推成裸仓库，作为远端。"""
    bare = make_bare(sandbox.parent / "remote.git")
    git(repo, "remote", "add", "origin", str(bare))
    git(repo, "push", "-u", "origin", "main")
    return str(bare)


def test_clone_into_agent_dir(sandbox, call, seeded_remote):
    out = call("clone", url=seeded_remote, dest="agents/a1/proj")
    assert "[clone] ok" in out
    target = sandbox / "agents/a1/proj"
    assert (target / ".git").exists()
    assert "hello" in (target / "a.txt").read_text(encoding="utf-8")

    status = call("status", repo="agents/a1/proj")
    assert "分支: main" in status


def test_clone_default_dest_from_url(sandbox, call, seeded_remote):
    call("clone", url=seeded_remote)
    assert (sandbox / "remote/.git").exists()


def test_push_branch_creates_upstream(sandbox, call, seeded_remote):
    call("clone", url=seeded_remote, dest="agents/a1/proj")
    call("switch", repo="agents/a1/proj", branch="feat", start_point="main")
    (sandbox / "agents/a1/proj/b.txt").write_text("b\n", encoding="utf-8")
    call("add", repo="agents/a1/proj")
    call("commit", repo="agents/a1/proj", message="feat: b")
    out = call("push", repo="agents/a1/proj", branch="feat")
    assert "[push] ok" in out

    # 远端确实多了一个分支
    remote_branches = git(sandbox / "agents/a1/proj", "ls-remote", "--heads", seeded_remote).stdout
    assert "refs/heads/feat" in remote_branches


def test_ls_remote_and_fetch(sandbox, call, seeded_remote):
    call("clone", url=seeded_remote, dest="agents/a1/proj")
    branches = call("ls_remote", repo="agents/a1/proj")
    assert "refs/heads/main" in branches
    assert "[fetch] ok" in call("fetch", repo="agents/a1/proj")


def test_pull_conflict_returns_file_list(sandbox, call, seeded_remote):
    call("clone", url=seeded_remote, dest="agents/a1/proj")
    call("clone", url=seeded_remote, dest="agents/a2/proj")

    # a1 先改并推送
    (sandbox / "agents/a1/proj/a.txt").write_text("a1\n", encoding="utf-8")
    call("add", repo="agents/a1/proj")
    call("commit", repo="agents/a1/proj", message="a1 change")
    call("push", repo="agents/a1/proj", branch="main")

    # a2 改同一行后拉取 → 冲突
    (sandbox / "agents/a2/proj/a.txt").write_text("a2\n", encoding="utf-8")
    call("add", repo="agents/a2/proj")
    call("commit", repo="agents/a2/proj", message="a2 change")
    out = call("pull", repo="agents/a2/proj", branch="main")
    assert "conflict" in out or "冲突文件: 1" in out
    assert "a.txt" in out


def test_network_denied_in_prod(sandbox, call, seeded_remote, monkeypatch):
    call("clone", url=seeded_remote, dest="agents/a1/proj")
    monkeypatch.setenv("SGIT_PROFILE", "prod")
    assert call("push", repo="agents/a1/proj", branch="main").startswith("[denied]")
    assert call("fetch", repo="agents/a1/proj").startswith("[denied]")
