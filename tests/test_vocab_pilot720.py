# -*- coding: utf-8 -*-
"""第720弾: choose_number（ディール型ツインパクト）

対象: T1702 ディール型 / ラッキーナンバー型（水、クリーチャー面
コスト6・パワー6000・マジック・コマンド・W・ブレイカー、呪文面
コスト3）。実カードは dm23ex2-cho009 機術士ディール /
「本日のラッキーナンバー！」（alias: dm22bd2-011、dmrp05-003）。

形: 新語彙なし（既存語彙の組み合わせ）。rejects の choose_number は
語彙追加前の stale な申告で、op: choose_number {as} は実装済み
（ops.py、既定範囲 0〜10。参照は filter の cost_le/cost_ge
{declared: n}。シャッフ dm26rp2-tr008・ハヨダイス・フレア
dmrp12-027 が確立形）。
- クリーチャー面: CIP で choose_number → move {select: {zone: bz,
  owner: opp, filter: {types: [creature], cost_le/cost_ge:
  {declared: n}}, count: all}, to: hand, reason: return}。
- 呪文面: choose_number → modify を2本（手札の同コスト
  クリーチャーに deny: [summon]、手札の同コスト呪文に
  deny: [cast]、どちらも duration: until_next_own_turn_start。
  シャッフの cast 版と同形）。

T1702 の実挙動: (1) クリーチャー面を召喚し数字3を選ぶと、相手の
コスト3クリーチャー T004 が手札に戻り、コスト2の T001 は場に
残る。(2) 呪文面を唱え数字2を選ぶと、相手のメイン決定でコスト2
クリーチャー T001 の play が出ず、コスト3の T004 は出る。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

_FACE1_ABILITY = {
    "kind": "trigger",
    "when": {"event": "move", "to": "bz", "subject": "self"},
    "effect": [
        {"op": "choose_number", "as": "n"},
        {"op": "move",
         "select": {"zone": "bz", "owner": "opp",
                    "filter": {"types": ["creature"],
                               "cost_le": {"declared": "n"},
                               "cost_ge": {"declared": "n"}},
                    "count": "all"},
         "to": "hand", "reason": "return"},
    ],
}

_FACE2_SPELL = [
    {"op": "choose_number", "as": "n"},
    {"op": "modify",
     "select": {"zone": "hand", "owner": "opp",
                "filter": {"types": ["creature"],
                           "cost_le": {"declared": "n"},
                           "cost_ge": {"declared": "n"}},
                "count": "all"},
     "mod": {"deny": ["summon"]},
     "duration": "until_next_own_turn_start"},
    {"op": "modify",
     "select": {"zone": "hand", "owner": "opp",
                "filter": {"types": ["spell"],
                           "cost_le": {"declared": "n"},
                           "cost_ge": {"declared": "n"}},
                "count": "all"},
     "mod": {"deny": ["cast"]},
     "duration": "until_next_own_turn_start"},
]

FORM_T1702 = {
    "id": "T1702",
    "faces": [
        {"name": "ディール型", "types": ["creature"], "civs": ["water"],
         "cost": 6, "power": 6000, "races": ["マジック・コマンド"],
         "keywords": ["double_breaker"], "abilities": [_FACE1_ABILITY]},
        {"name": "ラッキーナンバー型", "types": ["spell"],
         "civs": ["water"], "cost": 3, "spell": _FACE2_SPELL},
    ],
    "mana": 1,
    "text": ("ディール型: W・ブレイカー このクリーチャーが出た時、数字を１つ選ぶ。"
             "その数字と同じコストの相手のクリーチャーをすべて、持ち主の手札に戻す。 ／ "
             "ラッキーナンバー型: 数字を１つ選ぶ。次の自分のターンのはじめまで、相手は"
             "その数字と同じコストのクリーチャーを召喚できず、同じコストの呪文を"
             "唱えられない。"),
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot720_parse():
    d = find(PROTO, "T1702")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1702
    parsed = parse_card(d, TABLES)
    assert len(parsed.faces) == 2
    assert parsed.faces[0].name == "ディール型"
    # double_breaker キーワードが static（breaks: 2）に展開される分を含む
    assert len(parsed.faces[0].abilities) == 2
    assert parsed.faces[1].name == "ラッキーナンバー型"
    assert len(parsed.faces[1].spell) == 3


def test_pilot720_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    import json
    import pathlib
    schema = json.loads(
        (pathlib.Path(__file__).resolve().parent.parent
         / "data/schema/card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_T1702)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot720_invalid_forms():
    bad = copy.deepcopy(FORM_T1702)
    del bad["faces"][0]["abilities"][0]["effect"][0]["as"]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_T1702)
    bad["faces"][1]["spell"][1]["duration"] = "forever"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_T1702)
    bad["faces"][0]["abilities"][0]["effect"][1]["reason"] = "vanish"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _defns(e, zone, player):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, player))


def _answer_common(e, d, num=None):
    """共通の決定応答。choose_one（数字選択）では num を選ぶ。
    処理したら True、未処理なら False。"""
    kind = d["kind"]
    keys = [o["key"] for o in d["options"]]
    if kind == "charge":
        e.answer([keys.index("pass")])
    elif kind == "pay_mana":
        e.answer([0])
    elif kind == "choose_one" and num is not None:
        e.answer([keys.index(f"num:{num}")])
    elif kind in ("declare_strigger", "declare_sback"):
        e.answer([])
    elif "pass" in keys:
        e.answer([keys.index("pass")])
    else:
        e.answer(list(range(d["min"])))
        return False
    return True


def test_pilot720_creature_face_bounces_declared_cost(rules):
    """クリーチャー面を召喚し数字3を選ぶと、相手のコスト3
    クリーチャーが手札に戻り、コスト2は場に残る。"""
    e = setup(rules,
              {"hand": ["T1702"], "mana": ["T003"] * 6},
              {"bz": ["T004", "T001"]},
              filler="T001", deck_size=20)
    for _ in range(400):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "attack" and d.get("player") == 0:
            break
        if kind == "main" and d.get("player") == 0:
            if "play:T1702:0" in keys:
                e.answer([keys.index("play:T1702:0")])
            else:
                e.answer([keys.index("pass")])
        else:
            _answer_common(e, d, num=3)
    else:
        raise AssertionError("自分の攻撃決定に到達しなかった")
    # bz は両プレイヤー共有のリスト（自分の T1702 と相手の T001 が残る）
    assert _defns(e, "bz", 1) == ["T001", "T1702"]
    assert "T004" in _defns(e, "hand", 1)


def test_pilot720_spell_face_denies_summon_of_declared_cost(rules):
    """呪文面を唱え数字2を選ぶと、相手のメイン決定でコスト2
    クリーチャーの play が出ず、コスト3は出る。"""
    e = setup(rules,
              {"hand": ["T1702"], "mana": ["T003"] * 3},
              {"hand": ["T001", "T004"],
               "mana": ["T001", "T003", "T004", "T005", "T012"]},
              filler="T003", deck_size=20)
    opp_main = None
    for _ in range(600):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "main" and d.get("player") == 1:
            opp_main = d
            break
        if kind == "main" and d.get("player") == 0:
            if "play:T1702:1" in keys:
                e.answer([keys.index("play:T1702:1")])
            else:
                e.answer([keys.index("pass")])
        else:
            _answer_common(e, d, num=2)
    else:
        raise AssertionError("相手のメイン決定に到達しなかった")
    keys = [o["key"] for o in opp_main["options"]]
    assert "play:T001" not in keys, keys
    assert "play:T004" in keys, keys
