"""第732弾パイロット: accel（ギガザンダ。ブロックされなかった時の山札ミル）。

実カード dm16-029 ギガザンダ（闇コスト2）の形:
「アクセル。このクリーチャーが相手プレイヤーを攻撃してブロックされなかった時、
相手の山札を見る。その中から1枚選び、持ち主の墓地に置いてもよい。その後、
相手は山札をシャッフルする。」

新語彙なし: 「攻撃してブロックされなかった時」は既存のイベント
attack_unblocked（第229弾、when の target: player で相手プレイヤーへの攻撃に
限る）。山札を見て選ぶ部分は choose {zone: deck, owner: opp, look: true,
count: all, as: pile} ＋ may の move {ref: pile, count: 1} ＋ shuffle {player: opp}
の確立イディオム（dm23-005 と同族）。相方ラベル unblocked_trigger も既存だった。

T1715 ギガザンダ型で検証する:
(1) ギアをクロスして相手プレイヤーを攻撃しブロックされない → 山札から
    選んだ1枚が相手の墓地に置かれる。
(2) クロスせずに攻撃 → アクセルの門が閉じていて誘発しない（対照）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_DM16_029 = {
    "id": "dm16-029",
    "name": "ギガザンダ",
    "types": ["creature"],
    "civs": ["darkness"],
    "cost": 2,
    "power": 1000,
    "races": ["キマイラ"],
    "mana": 1,
    "abilities": [
        {"kind": "trigger", "accel": True,
         "when": {"event": "attack_unblocked", "subject": "self", "target": "player"},
         "effect": [
             {"op": "choose",
              "select": {"zone": "deck", "owner": "opp", "look": True, "count": "all"},
              "as": "pile"},
             {"op": "may", "body": [
                 {"op": "move", "select": {"ref": "pile", "count": 1},
                  "to": "graveyard", "reason": "put"},
             ]},
             {"op": "shuffle", "player": "opp"},
         ]},
    ],
    "text": "アクセル（このクリーチャーにクロスギアがクロスされている時、このクリーチャーは次の能力を得る）。このクリーチャーが相手プレイヤーを攻撃してブロックされなかった時、相手の山札を見る。その中から１枚選び、持ち主の墓地に置いてもよい。その後、相手は山札をシャッフルする。",
    "source": {"official": "dm16-029", "review": "pending"},
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot732_parse():
    parse_card(copy.deepcopy(FORM_DM16_029), TABLES)
    parse_card(find(PROTO, "T1715"), TABLES)


def test_pilot732_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_DM16_029)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot732_invalid_forms():
    bad = copy.deepcopy(FORM_DM16_029)
    bad["abilities"][0]["when"]["event"] = "attack_sometimes"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_DM16_029)
    bad["abilities"][0]["effect"][2]["player"] = "someone"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _keys(d):
    return [o["key"] for o in d["options"]]


def _bz(e, p, defn):
    return next(c for c in e.bz_tops(p) if e.s.cards[c].defn == defn)


def _cross(e, gear_defn, host_defn, player=0):
    e.s.cards[_bz(e, player, gear_defn)].crossed = e.s.ref(_bz(e, player, host_defn))


def _attack_and_resolve(e, mill_defn=None):
    """T1715 で相手プレイヤーを攻撃し、誘発の決定に答え切る。"""
    for _ in range(120):
        d = e.advance()
        if d is None:
            return
        keys = _keys(d)
        kind = d["kind"]
        if kind in ("charge", "main"):
            e.answer([keys.index("pass")])
        elif kind == "attack":
            if "attack:T1715:player" in keys:
                e.answer([keys.index("attack:T1715:player")])
            else:
                e.answer([keys.index("pass")])
        elif kind == "yes_no":
            e.answer([keys.index("yes")])
        elif kind == "choose_cards":
            if mill_defn is not None:
                idx = [i for i, o in enumerate(d["options"])
                       if o.get("defn") == mill_defn]
                if idx and d["min"] <= 1:
                    e.answer(idx[:1])
                    continue
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if e.s.active == 1:
            return


def test_pilot732_crossed_unblocked_mills(rules):
    e = setup(rules, {"bz": ["T1715", "T343"]},
              {"deck": ["T004"], "shield": ["T001"]})
    _cross(e, "T343", "T1715")
    e.s.cards[_bz(e, 0, "T1715")].entered_turn = -1
    deck_before = len(e.zlist("deck", 1))
    _attack_and_resolve(e, mill_defn="T004")
    gy = [e.s.cards[c].defn for c in e.zlist("graveyard", 1)]
    assert gy == ["T004"]
    assert len(e.zlist("deck", 1)) == deck_before - 2  # ミル1枚＋相手ターン開始のドロー1枚


def test_pilot732_uncrossed_no_trigger(rules):
    e = setup(rules, {"bz": ["T1715"]},
              {"deck": ["T004"], "shield": ["T001"]})
    e.s.cards[_bz(e, 0, "T1715")].entered_turn = -1
    deck_before = len(e.zlist("deck", 1))
    _attack_and_resolve(e, mill_defn="T004")
    assert [e.s.cards[c].defn for c in e.zlist("graveyard", 1)] == []
    assert len(e.zlist("deck", 1)) == deck_before - 1  # 相手ターン開始のドローのみ
