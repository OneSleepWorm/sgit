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
