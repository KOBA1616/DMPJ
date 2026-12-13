"""語彙パイロット第618弾: races_all_filter
（自分の、アンノウンとゼニス両方を種族に持つ
クリーチャー1体につき、この呪文を唱えるコストを
最大2少なくする。アンノウン以外のクリーチャーを
すべて破壊する、pure 1件）。

新規語彙なし。部品はすべて確立済み:
- 「両方を種族に持つ」は既存フィルタ races_all
  （defs FILTER_KEYS・selectors.filter_match
  実装済み）。
- 「1体につき最大N少なくする（下限0）」は
  dmc57-013《バイオレンス・ヘヴン》の登録形と
  同型の opt_reduce {amount, per: true, do:
  {select: {zone: bz, owner: you, filter}}}。
  あちらは下限1のため floor: 1 が明記されて
  いるが、本カードは「0以下にはならない」＝
  floor の既定0なので省略する。do.select の
  選択件数×amount が軽減量になる（選ぶ件数は
  0〜候補数が「最大」に対応）。
- 「アンノウン以外のクリーチャーをすべて破壊
  する」は同じく dmc57-013 の destroy 形:
  destroy {select: {count: all, filter:
  {not_race_has: アンノウン, types: [creature]},
  owner: any, zone: bz}}。
- T1540 ゼニス型: dm23ex3-t08 と同形。
踏み台: T1541（アンノウン＋ゼニス）、T1542
（アンノウンのみ）、T001（バニラ2000）、
T1085（強ブロッカー6000）、T008（闇のマナ役）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.base.workspace import load_rules  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1540 = (
    "自分の、アンノウンとゼニス両方を種族に持つ"
    "クリーチャー１体につき、この呪文を唱えるコストを"
    "最大２少なくする。ただし、コストは０以下には"
    "ならない。\n"
    "アンノウン以外のクリーチャーをすべて破壊する。")

FORM_1540 = {
    "id": "T1540", "name": "T1540 ゼニス型",
    "types": ["spell"], "civs": ["darkness"],
    "cost": 11, "mana": 1, "text": TEXT_1540,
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


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def test_pilot618_parse_and_skeleton():
    d = find(PROTO, "T1540")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1540
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _drive_cast(e, reduce, max_steps=600):
    """T1540 を唱える。reduce が真なら「reduce」を
    選び、燃料として T1541 をすべて選ぶ。相手の
    charge 決定まで進める。"""
    cast = False
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if cast and d["kind"] == "charge" and d["player"] == 1:
            return
        if d["kind"] == "main" and d["player"] == 0 \
                and "play:T1540" in keys:
            e.answer([keys.index("play:T1540")])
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


def test_pilot618_reduce_and_destroy(rules):
    """軽減＋全体破壊: アンノウン＋ゼニスが2体
    いれば4軽減され、マナ7で唱えられる。破壊は
    アンノウン以外すべて（自他問わず）。"""
    e = setup(rules,
              {"hand": ["T1540"],
               "bz": ["T1541", "T1541", "T1542", "T001"],
               "mana": ["T008"] + ["T001"] * 6,
               "shield": ["T001"] * 5},
              {"bz": ["T001", "T1085"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _drive_cast(e, reduce=True)
    assert _defns(e, "bz", 0) == ["T1541", "T1541", "T1542"]
    assert _defns(e, "bz", 1) == []
    assert _defns(e, "graveyard", 1) == ["T001", "T1085"]
    assert "T001" in _defns(e, "graveyard", 0)
    assert "T1540" in _defns(e, "graveyard", 0)


def test_pilot618_no_qualifying_no_cast(rules):
    """対照: 軽減対象がいなければコストは11の
    ままで、マナ7では唱える選択肢が出ない。"""
    e = setup(rules,
              {"hand": ["T1540"], "bz": ["T001"],
               "mana": ["T008"] + ["T001"] * 6,
               "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    for _ in range(200):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d["player"] == 0:
            assert "play:T1540" not in keys
            return
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("自分の main 決定に到達しなかった")


def test_pilot618_normal_cast(rules):
    """通常コスト: 軽減を使わなければマナ11で
    唱えられ、破壊だけが解決される。"""
    e = setup(rules,
              {"hand": ["T1540"],
               "mana": ["T008"] + ["T001"] * 10,
               "shield": ["T001"] * 5},
              {"bz": ["T001", "T1542"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _drive_cast(e, reduce=False)
    assert _defns(e, "bz", 1) == ["T1542"]
    assert _defns(e, "graveyard", 1) == ["T001"]
