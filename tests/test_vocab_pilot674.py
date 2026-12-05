# -*- coding: utf-8 -*-
"""第674弾: cast_cost_restriction — 「相手は、自分の手札の枚数より小さいコストの
呪文を唱えられない」（海龍神クリスド）。

形: 新語彙なし。確立形の static affects＋deny [cast]（第182弾 dm25bd2-006
と同型）。「より小さい」は cost_le = 手札枚数-1（{sum: [{count: {zone: hand,
owner: opp}}, -1]}）。affects フィルタの式値は _subject_match が照合時に
eval_expr で畳み込む（発生源の env で owner: opp＝相手の手札を数える）。
「5枚まで引く」は repeat 5 + may draw（dm21-040 の先例）。
ジャストダイバーは partial の形そのまま（出た時、自分に deny [be_chosen,
be_attacked] を until_next_own_turn_start で付与）。

テスト上の注意:
- T1608 の召喚には水マナ10枚（T003×10。支払いが1通りなので pay_mana 決定は出ない）。
- 唱え制限の境界は permits の直接照合（第182弾の test_t419_hand_size_cap と同型）。
  行動レベルの照合は相手のメイン決定まで駆動する（_drive）。相手ターン開始の
  ドローで手札が1枚増えるため、境界の枚数はそれを見込むこと（許可側は初期手札1枚）。
- 攻撃決定には pass 選択肢があるため、T1608 が bz にいても pass で流せる。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_T1608 = {
    "id": "T1608", "name": "海龍神クリスド型",
    "types": ["creature"], "civs": ["water"],
    "cost": 10, "power": 15000, "mana": 1,
    "races": ["ファイブ・オリジン・ドラゴン"],
    "keywords": ["triple_breaker"],
    "text": ("ジャストダイバー（このクリーチャーが出た時、次の自分のターンのはじめまで、"
             "このクリーチャーは相手に選ばれず、攻撃されない）\n"
             "T・ブレイカー\n"
             "自分のドラゴンが出た時、カードを５枚まで引く。\n"
             "相手は、自分の手札の枚数より小さいコストの呪文を唱えられない。"),
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [{"op": "modify", "select": {"ref": "self"},
                     "mod": {"deny": ["be_chosen", "be_attacked"]},
                     "duration": "until_next_own_turn_start"}]},
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz",
                  "subject": {"owner": "you", "filter": {"race_has": "ドラゴン"}}},
         "effect": [{"op": "repeat", "times": 5,
                     "body": [{"op": "may", "body": [{"op": "draw", "count": 1}]}]}]},
        {"kind": "static",
         "affects": {"zone": "hand", "owner": "opp",
                     "filter": {"types": ["spell"],
                                "cost_le": {"sum": [{"count": {"zone": "hand", "owner": "opp"}}, -1]}}},
         "mod": {"deny": ["cast"]}},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _answer_default(e, d, may_yes=True):
    keys = [o["key"] for o in d["options"]]
    if d["kind"] == "pay_mana":
        e.answer(list(range(d["min"])))
    elif d["kind"] in ("yes_no", "may"):
        # may は kind "yes_no" で来る（op_may は ask kind "yes_no"）。may_yes=False の時は
        # yes/no の2択をすべて no で答える（この窓では may 以外の yes_no は出ない）。
        if not may_yes and keys == ["yes", "no"]:
            e.answer([keys.index("no")])
        else:
            e.answer([keys.index("yes") if "yes" in keys else 0])
    elif "pass" in keys:
        e.answer([keys.index("pass")])
    else:
        e.answer(list(range(d["min"])))


def drive(e, stop_at_play=None, max_steps=400, may_yes=True):
    """判断を既定の答えで処理し続ける。stop_at_play がメインの選択肢に出たらそれを出して止める。"""
    for _ in range(max_steps):
        d = e.advance()
        if d is None:
            return "done"
        keys = [o["key"] for o in d["options"]]
        if stop_at_play and d["kind"] == "main" and stop_at_play in keys:
            e.answer([keys.index(stop_at_play)])
            return "played"
        _answer_default(e, d, may_yes)
    raise AssertionError("drive did not settle")


def drive_until(e, pred, max_steps=100, may_yes=True):
    """pred(d) が真になる決定まで既定回答で進める。その決定を返して止まる（答えない）。
    CIP 解決直後の照合はここで止めること（次の main まで進むと相手ターン開始の
    ドロー等で手札が変わる）。"""
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None, "game ended unexpectedly"
        if pred(d):
            return d
        _answer_default(e, d, may_yes)
    raise AssertionError("condition never met")


def _find(e, defn, zone="bz", p=0):
    return [c for c in e.zlist(zone, p) if e.s.cards[c].defn == defn]


def _cid(e, player, defn, zone="hand"):
    return next(c for c in e.zlist(zone, player)
                if e.s.cards[c].defn == defn and e.s.cards[c].controller == player)


def _drive_to(e, want, max_steps=600):
    """want(d, keys) が真になるまで既定回答で進める。決定を返して止まる。"""
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None, "game ended unexpectedly"
        keys = [o["key"] for o in d["options"]]
        if want(d, keys):
            return d, keys
        _answer_default(e, d)
    raise AssertionError("condition never met")


def test_pilot674_parse():
    assert parse_card(FORM_T1608, TABLES) is not None


def test_pilot674_form_matches_json_schema():
    import json
    from pathlib import Path

    import jsonschema
    schema = json.loads((Path("data") / "schema" / "card.schema.json").read_text())
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(FORM_T1608))
    assert errs == [], [e.message for e in errs]


def test_pilot674_invalid():
    # 未知の許可アクションは DefError。
    bad = copy.deepcopy(FORM_T1608)
    bad["abilities"][2]["mod"]["deny"] = ["cast", "unknown_action_xyz"]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def test_pilot674_dragon_draw_up_to_five(rules):
    """自分のドラゴンが出た時、カードを5枚まで引く（全部引く場合）。"""
    e = setup(rules, {"hand": ["T1608"], "mana": ["T003"] * 10}, {})
    assert drive(e, "play:T1608") == "played"
    # CIP 解決直後（相手の charge 決定）で止める。次の main まで進むと
    # 相手ターン開始のドローで手札が変わるため。
    drive_until(e, lambda d: d["player"] == 1)
    assert len(e.zlist("hand", 0)) == 5
    self = _find(e, "T1608")[0]
    assert e.permits(self, "be_chosen") is False   # ジャストダイバーも付いている
    assert e.permits(self, "be_attacked") is False


def test_pilot674_dragon_draw_may_decline(rules):
    """may を辞退すれば引かない（「まで」の任意性）。"""
    e = setup(rules, {"hand": ["T1608"], "mana": ["T003"] * 10}, {})
    assert drive(e, "play:T1608", may_yes=False) == "played"
    drive_until(e, lambda d: d["player"] == 1, may_yes=False)
    assert len(e.zlist("hand", 0)) == 0


def test_pilot674_cast_restriction_permits(rules):
    """唱え制限の境界: コスト < 手札枚数なら唱えられない、コスト >= 手札枚数なら唱えられる。"""
    e = setup(rules, {"bz": ["T1608"]}, {"hand": ["T003", "T001", "T001"]})
    assert not e.permits(_cid(e, 1, "T003"), "cast")    # コスト2 < 手札3
    assert e.permits(_cid(e, 1, "T001", "hand"), "summon")  # クリーチャーは制限外
    e = setup(rules, {"bz": ["T1608"]}, {"hand": ["T003", "T001"]})
    assert e.permits(_cid(e, 1, "T003"), "cast")         # コスト2 == 手札2（境界・可）
    e = setup(rules, {"bz": ["T1608"]}, {"hand": ["T003"]})
    assert e.permits(_cid(e, 1, "T003"), "cast")         # コスト2 > 手札1


def test_pilot674_cast_restriction_in_main(rules):
    """相手の手札5枚ではコスト2の呪文は唱えられない（play 選択肢に出ない）。
    pass だけの main は提示自体が省略されるため、相手の charge 決定時点で
    _play_options で照合する。"""
    e = setup(rules, {"bz": ["T1608"]},
              {"hand": ["T003", "T001", "T001", "T001", "T001"], "mana": ["T003"] * 2})
    drive_until(e, lambda d: d["player"] == 1)
    assert "play:T003" not in [o["key"] for o in e._play_options(1)]


def test_pilot674_cast_allowed_in_main(rules):
    """手札1枚ならコスト2は唱えられる（境界・可）。唱えると墓地へ行く。"""
    e = setup(rules, {"bz": ["T1608"]},
              {"hand": ["T003"], "mana": ["T003"] * 2})
    drive_until(e, lambda d: d["player"] == 1)
    assert "play:T003" in [o["key"] for o in e._play_options(1)]
    _, keys = _drive_to(e, lambda d, k: d["kind"] == "main" and d["player"] == 1)
    assert "play:T003" in keys
    t003 = _cid(e, 1, "T003")
    e.answer([keys.index("play:T003")])
    _drive_to(e, lambda d, k: e.s.cards[t003].zone == "graveyard")
    assert e.s.cards[t003].zone == "graveyard"
    assert len(e.zlist("hand", 1)) == 3   # ドロー1（ターン開始）＋唱えた呪文の2ドロー
