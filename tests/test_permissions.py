"""权限档位裁决测试。"""

from __future__ import annotations

import pytest

from tests.conftest import make_bare


def test_prod_denies_network_op(sandbox, call, monkeypatch):
    monkeypatch.setenv("SGIT_PROFILE", "prod")
    out = call("push", branch="feat")
    assert out.startswith("[denied]")
    assert "network" in out


def test_denied_op_does_not_spawn_subprocess(sandbox, call, monkeypatch):
    monkeypatch.setenv("SGIT_PROFILE", "prod")

    import sgit.ops.net as net_ops

    def _boom(*args, **kwargs):
        raise AssertionError("被拦下的 op 不应启动子进程")

    monkeypatch.setattr(net_ops, "run_git", _boom)
    assert call("fetch").startswith("[denied]")
    assert call("pull").startswith("[denied]")


def test_prod_still_allows_local_and_clone(sandbox, call, monkeypatch):
    monkeypatch.setenv("SGIT_PROFILE", "prod")
    bare = make_bare(sandbox.parent / "remote.git")
    out = call("clone", url=str(bare), dest="agents/a1/proj")
    assert "[clone] ok" in out
    assert (sandbox / "agents/a1/proj/.git").exists()


def test_explicit_permissions_override_profile(repo, call, monkeypatch):
    monkeypatch.setenv("SGIT_PERMISSIONS", "read")
    assert call("add").startswith("[denied]")
    assert call("status").startswith("[status] ok")


def test_unknown_op_lists_available(sandbox, call):
    out = call("nope")
    assert "[error] unknown op" in out
    assert "status" in out and "push" in out


def test_unknown_tier_rejected(monkeypatch):
    from sgit.config import load_config

    monkeypatch.setenv("SGIT_PERMISSIONS", "read,net")
    with pytest.raises(ValueError):
        load_config()
