import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("DMSIM_CHECK", "1")   # タスク・選択肢の形を毎回検査する（全体スイープ時だけ DMSIM_CHECK=0 で外せる。対象テストでは常に有効）
os.environ["DMSIM_SKIP_CONVERTED"] = "1"   # 確認前の変換結果（converted.yaml、約1,600枚）はテストの対象にしない（全カードを回すテストが遅くなる）

from tests._conv_cache import cached_rules  # noqa: E402
from dmsim.engine import scenario  # noqa: E402


@pytest.fixture(autouse=True, scope="module")
def _skip_converted_per_module(request):
    """DMSIM_SKIP_CONVERTED は環境変数（プロセス全体）なので、モジュール先頭で pop するテストが多数あると、
    収集時の最後の import が勝って実行順で結果が変わる（並列実行で unknown card）。
    モジュール単位で、converted.yaml を要求するか（先頭で pop しているか）に合わせて設定し直し、終わったら戻す。
    module スコープなので、モジュール内の module スコープ fixture（load_rules を呼ぶ rules など）より先に効く。"""
    path = str(request.node.fspath)
    try:
        src = Path(path).read_text(encoding="utf-8")
    except OSError:
        src = ""
    wants = 'environ.pop("DMSIM_SKIP_CONVERTED"' in src
    saved = os.environ.get("DMSIM_SKIP_CONVERTED")
    if wants:
        os.environ.pop("DMSIM_SKIP_CONVERTED", None)
    else:
        os.environ["DMSIM_SKIP_CONVERTED"] = "1"
    yield
    if saved is None:
        os.environ.pop("DMSIM_SKIP_CONVERTED", None)
    else:
        os.environ["DMSIM_SKIP_CONVERTED"] = saved


@pytest.fixture(scope="module")
def rules():
    # converted の要否（_skip_converted_per_module でモジュールごとに設定し直す）ごとに
    # 1プロセス1回だけ構築した Rules を使い回す（読み取り専用。_conv_cache.cached_rules）。
    return cached_rules()


def setup(rules, p0: dict, p1: dict | None = None, filler="T001", seed=1, deck_size=20, deck_left=None):
    """指定した配置から始まる局面を作る（dmsim.engine.scenario.build の薄い包み）。"""
    return scenario.build(rules, {"p0": p0, "p1": p1 or {}, "filler": filler, "seed": seed,
                                  "deck_size": deck_size, "deck_left": deck_left})


def find_option(d, key):
    keys = [o["key"] for o in d["options"]]
    assert key in keys, f"{key} not in {keys}"
    return keys.index(key)


def answer(e, kind, key):
    d = e.advance()
    assert d is not None and d["kind"] == kind, (d and d["kind"], kind, d and [o["key"] for o in d["options"]])
    e.answer([find_option(d, key)])
    return d


@pytest.fixture(autouse=True)
def _registry_macro_off(monkeypatch):
    """登録簿の手（search.macro）は既定有効だが、テストは探索そのものの挙動を見るので切っておく。
    手の効き目を見るテスト（test_search_macro.py）は ts.macros や macro.enable で明示的に入れる。"""
    from dmsim.search import macro
    monkeypatch.setenv("DMSIM_REGISTRY_MACRO", "0")
    was = macro._ENABLED
    macro._ENABLED = None
    yield
    macro._ENABLED = was


def pytest_addoption(parser):
    parser.addoption("--rust-seeds", type=int, default=0,
                     help="tests/test_rust_engine.py の seed 付きケースを、各テストの先頭 N 個の seed だけに絞る"
                          "（必須テストの簡易版。0=絞らない。全数は rust_sync が test_rust_*.py で回す）")


def pytest_collection_modifyitems(config, items):
    n = config.getoption("--rust-seeds")
    if not n:
        return
    seen: dict[str, list] = {}
    keep, drop = [], []
    for it in items:
        cs = getattr(it, "callspec", None)
        if Path(str(it.fspath)).name != "test_rust_engine.py" or cs is None or "seed" not in cs.params:
            keep.append(it)
            continue
        seeds = seen.setdefault(it.originalname, [])
        s = cs.params["seed"]
        if s not in seeds:
            seeds.append(s)
        (keep if seeds.index(s) < n else drop).append(it)
    if drop:
        config.hook.pytest_deselected(items=drop)
        items[:] = keep
