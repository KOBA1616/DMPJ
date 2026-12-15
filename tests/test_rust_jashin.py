"""測定対象3デッキ（ジャシン帝 user1 / user2、サガ saga_user_v1）で、Rust が Python と1手ずつ一致するか（実デッキでの一致基準）。
3デッキとも全札が Rust で動く（動かなくなったら失敗）。"""
import pytest

from dmsim.base.workspace import load_rules
from dmsim.cards.decks import load_deck
from dmsim.engine import rustcore
from dmsim.engine.api import Session, lockstep

pytestmark = pytest.mark.skipif(not rustcore.available(), reason="dmcore 未ビルド")

DECKS = ["jashin_abyss_user1", "jashin_abyss_user2", "saga_user_v1"]   # 測定対象3デッキ（configs/target_decks.yaml）


@pytest.fixture(scope="module")
def env():
    import os
    old = os.environ.pop("DMSIM_SKIP_CONVERTED", None)
    try:
        r = load_rules()
    finally:
        if old is not None:
            os.environ["DMSIM_SKIP_CONVERTED"] = old
    return r, rustcore.rules_bundle(r)


@pytest.mark.parametrize("seed", range(1, 41))
@pytest.mark.parametrize("name", DECKS)
def test_jashin_deck_matches(env, name, seed):
    r, b = env
    deck = load_deck(f"data/decks/{name}.yaml")
    bad = sorted({i for i in deck if not rustcore._is_plain(r.cards[i])})
    if bad:
        pytest.fail(f"{name} の全札が Rust で動く前提: {[r.cards[i].name for i in bad]}")
    spec = {"kind": "new_game", "decks": [deck, deck], "seed": seed, "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True, res
