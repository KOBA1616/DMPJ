"""両面フィールドの裏返し（op flip / cond flipped）。欲望の邪道 ニガ=アブシューム／支配の邪道 獄鬼夜城（dm25ex2-045）で確かめる。"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from conftest import answer, setup  # noqa: E402

FIELD = "dm25ex2-045"


def _field(e):
    return next(c for c in e.s.zones["bz"][0] if e.s.cards[c].defn == FIELD)


def test_flipped_flag_resets_when_card_leaves(rules):
    e = setup(rules, {"bz": [FIELD], "shield": ["T001"] * 3})
    f = _field(e)
    e.s.mut_card(f).flipped = True
    e._raw_move(f, "graveyard")
    assert e.s.cards[f].flipped is False


def test_back_side_discounts_only_the_next_summon(rules):
    """裏側: そのターンの印が立つと手札のクリーチャーのコストが2少なくなり（0以下にならない）、1体召喚したら効かなくなる。"""
    e = setup(rules, {"bz": [FIELD], "hand": ["dm25rp4-066", "T001"], "mana": ["T001"] * 3, "shield": ["T001"] * 3})
    f = _field(e)
    h = e.zlist("hand", 0)[0]
    base = e.chars(h)["pay_cost"]
    e.s.mut_card(f).flipped = True
    assert e.chars(h)["pay_cost"] == base                       # 印が無い間は軽減なし
    e.s.turn_counters["gokuki_discount"] = 1
    assert base == 2 and e.chars(h)["pay_cost"] == 1             # コスト2→1（0以下にならない）
    e.s.turn_counters["gokuki_used"] = 1
    assert e.chars(h)["pay_cost"] == base                       # 1体召喚した後は効かない
    e.s.mut_card(f).flipped = False
    e.s.turn_counters.pop("gokuki_used")
    assert e.chars(h)["pay_cost"] == base                       # 表側では効かない
