"""ルールの読み込み（load_rules）を子プロセスで構築し pickle・ディスクの写しで返す仕組み（2026-12-16）の同一性。"""
import pickle

from dmsim.base.parallel import call_isolated
from dmsim.cards import defs


def test_call_isolated_returns_child_result_and_falls_back():
    assert call_isolated(lambda: b"abc" * 1000) == b"abc" * 1000

    def boom():
        raise ValueError("x")
    try:
        call_isolated(boom)
    except ValueError:
        pass
    else:
        raise AssertionError("子の失敗は親で呼び直して例外を出す")


def test_load_rules_same_as_direct_build_and_independent(tmp_path, monkeypatch):
    files = defs.card_yaml_files()[:3]   # 小さな組で確かめる（全件と同じ経路）
    monkeypatch.setattr(defs, "_RULES_CACHE", {})
    a = defs.load_rules(files)
    ref = defs._load_rules_impl(files, False)
    assert pickle.dumps(a, protocol=5) == pickle.dumps(ref, protocol=5)
    b = defs.load_rules(files)             # キャッシュから: 同じ中身で、別の物
    assert pickle.dumps(b, protocol=5) == pickle.dumps(ref, protocol=5)
    k = next(iter(a.cards))
    a.cards.pop(k)
    assert k in b.cards and k in defs.load_rules(files).cards


def test_disk_cache_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setattr(defs, "REPO", tmp_path)
    key = defs._rules_cache_key(defs.card_yaml_files()[:1], False)
    p = defs._disk_cache_path(key)
    assert p is not None and str(p).startswith(str(tmp_path))
    defs._disk_put(p, b"blob", {"duplicate_ability": ["x"]})
    assert defs._disk_get(p) == (b"blob", {"duplicate_ability": ["x"]})
    p.write_bytes(b"broken")
    assert defs._disk_get(p) is None
    monkeypatch.setenv("DMSIM_RULES_DISK_CACHE", "0")
    assert defs._disk_cache_path(key) is None
