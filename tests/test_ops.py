"""本地 op 行为测试：完整工作流与边界情况。"""

from __future__ import annotations

from tests.conftest import git


def test_status_clean(repo, call):
    out = call("status")
    assert "[status] ok" in out
    assert "工作区干净" in out


def test_add_diff_commit_log(repo, call):
    (repo / "a.txt").write_text("hello\nworld\n", encoding="utf-8")
    assert "未暂存" in call("status")
    assert "+world" in call("diff")
    call("add")
    assert "+world" in call("diff", staged=True)
    out = call("commit", message="feat: 加一行\n\n正文不应影响解析")
    assert "[commit] ok" in out
    assert "feat: 加一行" in call("log")
    assert "feat: 加一行" in git(repo, "log", "-1", "--pretty=%s").stdout


def test_default_add_stages_everything(repo, call):
    (repo / "b.txt").write_text("b\n", encoding="utf-8")
    (repo / "c.txt").write_text("c\n", encoding="utf-8")
    call("add")
    out = call("status")
    assert "暂存: 2 个" in out


def test_branch_create_and_switch(repo, call):
    assert "[branch_create] ok" in call("branch_create", branch="feat")
    assert "feat" in call("branch_list")
    out = call("switch", branch="dev", start_point="feat")
    assert "[switch] ok" in out
    assert "分支: dev" in call("status")


def test_conflict_merge_and_abort(repo, call):
    call("branch_create", branch="feat")
    call("switch", branch="feat")
    (repo / "a.txt").write_text("feat\n", encoding="utf-8")
    call("add")
    call("commit", message="feat change")

    call("switch", branch="main")
    (repo / "a.txt").write_text("main\n", encoding="utf-8")
    call("add")
    call("commit", message="main change")

    out = call("merge", ref="feat")
    assert "conflict" in out
    assert "冲突文件: 1" in out
    assert "a.txt" in out

    assert "[merge_abort] ok" in call("merge_abort")
    assert "冲突" not in call("status")


def test_stash_cycle(repo, call):
    (repo / "a.txt").write_text("dirty\n", encoding="utf-8")
    assert "[stash_save] ok" in call("stash_save", message="wip")
    assert "工作区干净" in call("status")
    assert "wip" in call("stash_list")
    assert "[stash_pop] ok" in call("stash_pop")
    assert "未暂存" in call("status")


def test_reset_hard_and_clean(repo, call):
    (repo / "a.txt").write_text("dirty\n", encoding="utf-8")
    assert "[reset] ok" in call("reset", mode="hard", ref="HEAD")
    assert (repo / "a.txt").read_text(encoding="utf-8") == "hello\n"

    (repo / "junk.txt").write_text("junk\n", encoding="utf-8")
    assert "[clean] ok" in call("clean")
    assert not (repo / "junk.txt").exists()


def test_unicode_and_space_path(repo, call):
    name = "中文 文件.txt"
    (repo / name).write_text("内容\n", encoding="utf-8")
    call("add", paths=[name])
    assert name in call("status")
    call("commit", message=f"add {name}")
    assert name in call("ls_files")


def test_empty_repo_log_hint(sandbox, call):
    call("init")
    out = call("log")
    assert "空仓库" in out
    assert "[log] info" in out


def test_empty_repo_show_and_rev_parse_hint(sandbox, call):
    call("init")
    show_out = call("show")
    assert "空仓库" in show_out
    assert "[show] info" in show_out

    rev_out = call("rev_parse", ref="HEAD")
    assert "空仓库" in rev_out
    assert "[rev_parse] info" in rev_out


def test_detached_head_status(repo, call):
    git(repo, "checkout", "--detach", "-q")
    assert "分支: (detached)" in call("status")


def test_rev_parse_and_show(repo, call):
    sha = call("rev_parse", ref="HEAD").strip().splitlines()[-1]
    assert len(sha) == 40
    assert "init" in call("show", ref="HEAD")


def test_missing_required_param(repo, call):
    assert "需要 paths" in call("blame")
    assert "需要 message" in call("commit")
    assert "需要 ref" in call("rev_parse")


def test_rm_and_mv(repo, call):
    (repo / "old.txt").write_text("x\n", encoding="utf-8")
    call("add")
    call("commit", message="add old")
    assert "[mv] ok" in call("mv", paths=["old.txt", "new.txt"])
    assert (repo / "new.txt").exists()
    call("commit", message="rename")
    assert "[rm] ok" in call("rm", paths=["new.txt"])
    assert not (repo / "new.txt").exists()


def test_clean_ignored_when_force(repo, call):
    (repo / ".gitignore").write_text("build/\n", encoding="utf-8")
    call("add")
    call("commit", message="ignore")
    (repo / "build").mkdir()
    (repo / "build/out.bin").write_text("x", encoding="utf-8")
    call("clean")
    assert (repo / "build/out.bin").exists()
    call("clean", force=True)
    assert not (repo / "build/out.bin").exists()


def test_blame(repo, call):
    out = call("blame", paths=["a.txt"])
    assert "[blame] ok" in out
    assert "sgit-test" in out


def test_reflog(repo, call):
    out = call("reflog", limit=5)
    assert "[reflog] ok" in out
    assert "commit" in out


def test_tag_lifecycle(repo, call):
    assert "[tag_create] ok" in call("tag_create", branch="v1", message="release 1")
    assert "[tag_create] ok" in call("tag_create", branch="v2")
    listed = call("tag_list")
    assert "v1" in listed and "v2" in listed
    assert "[tag_delete] ok" in call("tag_delete", branch="v1")
    assert "v1" not in call("tag_list")


def test_branch_delete(repo, call):
    call("branch_create", branch="tmp")
    assert "[branch_delete] ok" in call("branch_delete", branch="tmp")
    assert "tmp" not in call("branch_list")


def test_stash_drop(repo, call):
    (repo / "a.txt").write_text("wip\n", encoding="utf-8")
    call("stash_save")
    assert "stash@{0}" in call("stash_list")
    assert "[stash_drop] ok" in call("stash_drop")
    assert "stash@{0}" not in call("stash_list")


def test_remote_config_ops(repo, call):
    assert "[remote_add] ok" in call("remote_add", url="https://example.com/x.git")
    assert "origin" in call("remote_list")
    assert "[remote_remove] ok" in call("remote_remove")
    assert "origin" not in call("remote_list")


def test_diff_and_log_with_paths(repo, call):
    (repo / "a.txt").write_text("changed\n", encoding="utf-8")
    (repo / "b.txt").write_text("b\n", encoding="utf-8")
    out = call("diff", paths=["a.txt"])
    assert "changed" in out and "b.txt" not in out
    call("add")
    call("commit", message="touch a and b")
    assert "a.txt" in call("log", paths=["a.txt"], stat=True)


def test_partial_commit_with_paths(repo, call):
    (repo / "a.txt").write_text("part\n", encoding="utf-8")
    (repo / "other.txt").write_text("other\n", encoding="utf-8")
    call("add")
    out = call("commit", message="only a", paths=["a.txt"])
    assert "[commit] ok" in out
    assert "other.txt" in call("status")  # 未被提交的文件仍在暂存区
    assert "only a" in git(repo, "log", "-1", "--pretty=%s").stdout


def test_show_stat(repo, call):
    out = call("show", ref="HEAD", stat=True)
    assert "a.txt" in out


def test_reset_soft_keeps_changes(repo, call):
    (repo / "a.txt").write_text("second\n", encoding="utf-8")
    call("add")
    call("commit", message="second")
    assert "[reset] ok" in call("reset", mode="soft", ref="HEAD~1")
    assert "暂存: 1 个" in call("status")


def test_restore_worktree_and_staged(repo, call):
    (repo / "a.txt").write_text("dirty\n", encoding="utf-8")
    assert "[restore] ok" in call("restore", paths=["a.txt"])
    assert (repo / "a.txt").read_text(encoding="utf-8") == "hello\n"

    (repo / "a.txt").write_text("staged\n", encoding="utf-8")
    call("add")
    assert "暂存: 1 个" in call("status").splitlines()
    assert "[restore] ok" in call("restore", paths=["a.txt"], staged=True)
    lines = call("status").splitlines()
    assert "暂存: 1 个" not in lines
    assert "未暂存: 1 个" in lines
    assert (repo / "a.txt").read_text(encoding="utf-8") == "staged\n"

