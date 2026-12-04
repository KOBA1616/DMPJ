"""第618弾 races_all_filter の実カードテスト。
dm23ex3-t08《天頂開戦ゼニス》の登録形照合と
実挙動。プロトテスト（tests/test_vocab_pilot618.py）
とは別 invocation で実行すること。踏み台は
プロトテストと同じ（T1541＝アンノウン＋ゼニス、
T1542＝アンノウンのみ、T001＝バニラ2000、
T1085＝強ブロッカー6000、T008＝闇マナ）。
登録形は提出形と一致（source 以外）。
"""
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REAL_Y = ROOT / "data" / "cards" / "real.yaml"

TEXT = (
    "自分の、アンノウンとゼニス両方を種族に持つ"
    "クリーチャー１体につき、この呪文を唱えるコストを"
    "最大２少なくする。ただし、コストは０以下には"
    "ならない。\n"
    "アンノウン以外のクリーチャーをすべて破壊する。")

FORM = {
    "id": "dm23ex3-t08", "name": "天頂開戦ゼニス",
    "types": ["spell"], "civs": ["darkness"],
    "cost": 11, "mana": 1, "text": TEXT,
    "abilities": [
        {"kind": "static", "affects": "self", "zone": "hand",
         "mod": {"opt_reduce": {
             "amount": 2, "per": True,
             "do": {"select": {"zone": "bz", "owner": "you",
                               "filter": {"races_all":
                                          ["アンノウン",
                                           "ゼニス"]}}}}}}],
    "spell": [
        {"op": "destroy",
         "select": {"count": "all",
                    "filter": {"not_race_has": "アンノウン",
                               "types": ["creature"]},
                    "owner": "any", "zone": "bz"}}],
}

SELF = "dm23ex3-t08"


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_dm23ex3_t08_form():
    d = find(CONV, "dm23ex3-t08")
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    assert find(REAL_Y, "dm23ex3-t08") is None


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _drive_cast(e, reduce, max_steps=600):
    cast = False
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if cast and d["kind"] == "charge" and d["player"] == 1:
            return
        if d["kind"] == "main" and d["player"] == 0 \
                and f"play:{SELF}" in keys:
            e.answer([keys.index(f"play:{SELF}")])
            cast = True
        elif d["kind"] == "choose_cards" and "reduce" in keys:
            e.answer([keys.index("reduce" if reduce else "normal")])
        elif d["kind"] == "choose_cards":
            idx = [i for i, o in enumerate(d["options"])
                   if o.get("cid") is not None
                   and e.s.cards[o["cid"]].defn == "T1541"]
            e.answer(idx if idx else list(range(d.get("min", 0))))
        elif d["kind"] == "pay_mana":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("相手の charge 決定に到達しなかった")


def test_dm23ex3_t08_reduce_and_destroy(rules):
    """アンノウン＋ゼニス2体で4軽減されマナ7で
    唱えられ、アンノウン以外すべてが破壊される。"""
    e = setup(rules,
              {"hand": [SELF],
               "bz": ["T1541", "T1541", "T1542", "T001"],
               "mana": ["T008"] + ["T001"] * 6,
               "shield": ["T001"] * 5},
              {"bz": ["T001", "T1085"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _drive_cast(e, reduce=True)
    assert _defns(e, "bz", 0) == ["T1541", "T1541", "T1542"]
    assert _defns(e, "bz", 1) == []
    assert _defns(e, "graveyard", 1) == ["T001", "T1085"]
    assert SELF in _defns(e, "graveyard", 0)


def test_dm23ex3_t08_normal_cast(rules):
    """通常コスト（マナ11）でも唱えられ、アンノウン
    のみが生き残る。"""
    e = setup(rules,
              {"hand": [SELF],
               "mana": ["T008"] + ["T001"] * 10,
               "shield": ["T001"] * 5},
              {"bz": ["T001", "T1542"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _drive_cast(e, reduce=False)
    assert _defns(e, "bz", 1) == ["T1542"]
    assert _defns(e, "graveyard", 1) == ["T001"]
