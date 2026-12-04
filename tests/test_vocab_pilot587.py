"""語彙パイロット第587弾: cost_comparison_with_milled_card
（選んだクリーチャーのコストが、墓地に置いたカードの
コストより小さければ破壊する、pure 1件）。

新語彙なし。部品はすべて確立済み:
- 対象は choose {zone: bz, owner: opp, filter: {types:
  [creature]}, count: 1} as target で束縛する。
- 「自分の山札の上から１枚目を墓地に置く」は move
  {select: {zone: deck, owner: you, from_top: 1},
  to: graveyard, reason: put} as milled（move の as で
  移動したカードを束縛する dmrp02-029 の確立形）。
- 比較は op if の cond {cmp: [{cost_of: target}, '<',
  {cost_of: milled}]}（dm24ex3-030 の cost_of の cmp
  形と同型）。条件成立時のみ destroy {ref: target}。
残っていた dm17-032 は「墓地に置いたカードのコストと
対象のコストの比較を式で表せない」とされたドリフトで、
move の as 束縛＋cost_of の cmp で正確に表せる。
- T1507 鳥速火炎弾型: dm17-032 と同形。
踏み台: T001（コスト2）/ T068（コスト3）/ T142（コスト7）。
山札は filler で一色にし、ミルされるカードのコストを
固定する。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1507 = ("バトルゾーンにある相手のクリーチャーを１体選ぶ。"
             "その後、自分の山札の上から１枚目を墓地に置く。"
             "選んだクリーチャーのコストが、墓地に置いたカードの"
             "コストより小さければ、そのクリーチャーを破壊する。")

FORM_1507 = {
    "id": "T1507", "name": "T1507 鳥速火炎弾型",
    "types": ["spell"], "civs": ["fire"], "cost": 4,
    "mana": 1, "text": TEXT_1507,
    "spell": [
        {"op": "choose",
         "select": {"zone": "bz", "owner": "opp",
                    "filter": {"types": ["creature"]}, "count": 1},
         "as": "target"},
        {"op": "move",
         "select": {"zone": "deck", "owner": "you", "from_top": 1},
         "to": "graveyard", "reason": "put", "as": "milled"},
        {"op": "if",
         "cond": {"cmp": [{"cost_of": "target"}, "<",
                          {"cost_of": "milled"}]},
         "then": [
             {"op": "destroy", "select": {"ref": "target"}}]}],
}


def test_pilot587_parse_and_skeleton():
    d = find(PROTO, "T1507")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1507
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _drive(e, play_key):
    """play_key の呪文を唱え、相手の charge 決定
    （自分のターン終了）まで進める。"""
    played = False
    for _ in range(600):
        d = e.advance()
        assert d is not None
        if d["kind"] == "charge" and d["player"] == 1:
            return
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d["player"] == 0 and not played \
                and play_key in keys:
            e.answer([keys.index(play_key)])
            played = True
        elif d["kind"] == "yes_no" and d["player"] == 0:
            e.answer([keys.index("yes")] if "yes" in keys else [0])
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))


def test_pilot587_destroy_when_target_cost_smaller(rules):
    """ミルした T142（コスト7）より対象 T068（コスト3）が
    小さいので破壊される。ミル自体は常に行われる。"""
    e = setup(rules,
              {"hand": ["T1507"],
               "mana": ["T1507", "T1507", "T1507", "T1507"],
               "shield": ["T001"] * 5},
              {"bz": ["T068"], "shield": ["T001"] * 5},
              filler="T142", deck_size=20)
    _drive(e, "play:T1507")
    assert _defns(e, "bz", 1) == []
    assert _defns(e, "graveyard", 1) == ["T068"]
    # 自分の墓地: ミルした T142＋唱え終わった T1507
    assert _defns(e, "graveyard", 0) == ["T142", "T1507"]


def test_pilot587_no_destroy_when_equal_cost(rules):
    """対照: 対象 T142（コスト7）とミルした T142（コスト7）が
    同じコストなら「より小さい」にならず破壊されない。"""
    e = setup(rules,
              {"hand": ["T1507"],
               "mana": ["T1507", "T1507", "T1507", "T1507"],
               "shield": ["T001"] * 5},
              {"bz": ["T142"], "shield": ["T001"] * 5},
              filler="T142", deck_size=20)
    _drive(e, "play:T1507")
    assert _defns(e, "bz", 1) == ["T142"]
    assert _defns(e, "graveyard", 1) == []
    assert _defns(e, "graveyard", 0) == ["T142", "T1507"]


def test_pilot587_no_destroy_when_milled_smaller(rules):
    """対照: ミルした T001（コスト2）より対象 T068（コスト3）が
    大きければ破壊されない。"""
    e = setup(rules,
              {"hand": ["T1507"],
               "mana": ["T1507", "T1507", "T1507", "T1507"],
               "shield": ["T001"] * 5},
              {"bz": ["T068"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _drive(e, "play:T1507")
    assert _defns(e, "bz", 1) == ["T068"]
    assert _defns(e, "graveyard", 1) == []
    assert _defns(e, "graveyard", 0) == ["T001", "T1507"]
