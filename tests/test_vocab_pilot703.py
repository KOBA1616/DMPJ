# -*- coding: utf-8 -*-
"""第703弾: break_replacement_mill（シールドをブレイクする時またはバトルに勝つ時、
かわりに相手の山札の上から２枚を墓地に置く、pure 1件）

対象: T1685 先導のクリス アジャリ型（無色、コスト6、パワー3000、
オラクル・セレス／ヒューマノイド、パワード・ブレイカー）。
「このクリーチャーがシールドをブレイクする時またはバトルに勝つ時、かわりに
相手の山札の上から２枚を墓地に置く。」

形: 新語彙なし（ブレイク置換は第146弾・第701弾の確立形）。
- ブレイク置換: kind: replace＋when {event: break, subject: self}＋instead
  [move {select: {zone: deck, owner: opp, from_top: 2, count: all},
  to: graveyard, reason: put}]。「〜してもよい」が無いため optional は付けない
  （choose_replacement に decline は出ない）。subject: self で「この
  クリーチャーがブレイクする時」を絞る（break レコードの subject はブレイカー）。
- バトル勝利置換: kind: replace＋when {event: battle_win, subject: self}＋
  instead は同じミル2枚。_record_for は battle_win にレコードを返さなかった
  ため replace は諮問されなかった。本弾のエンジン変更で battle_win も
  dict(ev) を返すようにした（battle_start と同一形。第271弾の注記と同様、
  battle_win の replace は converted に無く既存カードへの影響は無い）。
- パワード・ブレイカー（breaks_per_power: 6000）は n = 1 + power//6000。
  パワー3000ならブレイク1枚。裏向きマナが無い時のパワー静的（+3000／枚）は
  partial にある通りそのまま載せる。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

MILL = [
    {"op": "move",
     "select": {"zone": "deck", "owner": "opp", "from_top": 2,
                "count": "all"},
     "to": "graveyard",
     "reason": "put"},
]

POWER_STATIC = {
    "kind": "static",
    "affects": "self",
    "mod": {"power": {"amount": 3000,
                      "count": {"zone": "mana", "owner": "you",
                                "filter": {"face_down": True}}}},
}

REPLACE_BREAK = {
    "kind": "replace",
    "when": {"event": "break", "subject": "self"},
    "instead": copy.deepcopy(MILL),
}

REPLACE_BATTLE_WIN = {
    "kind": "replace",
    "when": {"event": "battle_win", "subject": "self"},
    "instead": copy.deepcopy(MILL),
}

FORM_T1685 = {
    "id": "T1685", "name": "先導のクリス アジャリ型",
    "types": ["creature"], "civs": [],
    "cost": 6, "mana": 1, "power": 3000,
    "races": ["オラクル・セレス", "ヒューマノイド"],
    "keywords": ["powered_breaker"],
    "abilities": [copy.deepcopy(POWER_STATIC),
                  copy.deepcopy(REPLACE_BREAK),
                  copy.deepcopy(REPLACE_BATTLE_WIN)],
    "text": ("パワード・ブレイカー（このクリーチャーは、そのパワー6000ごとに"
             "シールドをさらに１つブレイクする）\n"
             "自分のマナゾーンの裏向きのカード１枚につき、このクリーチャーの"
             "パワーを+3000する。\n"
             "このクリーチャーがシールドをブレイクする時またはバトルに勝つ時、"
             "かわりに相手の山札の上から２枚を墓地に置く。"),
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot703_parse():
    d = find(PROTO, "T1685")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1685
    parsed = parse_card(d, TABLES)
    assert parsed.types == ["creature"] and parsed.civs == []
    assert parsed.power == 3000
    # powered_breaker のキーワード展開で static が先頭に追加されるため4件
    assert len(parsed.abilities) == 4
    kinds = [a["kind"] for a in parsed.abilities]
    assert kinds == ["static", "static", "replace", "replace"]
    assert parsed.abilities[2]["when"]["event"] == "break"
    assert parsed.abilities[3]["when"]["event"] == "battle_win"


def test_pilot703_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_T1685)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot703_invalid_forms():
    bad = copy.deepcopy(FORM_T1685)
    bad["abilities"][1]["when"]["event"] = "frobnicate"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_T1685)
    bad["abilities"][2]["when"]["top"] = "nobody"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _defns(e, zone, player=0):
    return [e.s.cards[c].defn for c in e.zlist(zone, player)]


def _answer(e, d, keys):
    kind = d["kind"]
    if kind == "choose_replacement":
        rep = [i for i, k in enumerate(keys) if k.startswith("replace:")]
        assert rep, f"置換の選択肢がない: {keys}"
        assert "decline" not in keys, "必須の置換に decline が出た"
        e.answer([rep[0]])
    elif kind in ("declare_strigger", "declare_sback"):
        e.answer([])
    elif "pass" in keys:
        e.answer([keys.index("pass")])
    else:
        e.answer(list(range(d["min"])))


def _run_break(rules, max_steps=300, card_id="T1685"):
    """T1685 がターン1にプレイヤーへ攻撃してシールドを1枚ブレイクしようと
    すると、置換でミル2枚になる。相手ターン1の charge 決定時点で返す。
    card_id で実カード（dm23ex3-010）の挙動も同じドライバで回せる。"""
    e = setup(rules,
              {"bz": [card_id], "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    t1685 = next(i for i, c in enumerate(e.s.cards) if c.defn == card_id)
    chosen = {}
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if e.s.turn >= 2:
            return e, t1685, chosen.get("cid")
        if kind == "attack" and d.get("player") == 0 \
                and f"attack:{card_id}:player" in keys:
            e.answer([keys.index(f"attack:{card_id}:player")])
        elif kind == "choose_shields":
            chosen["cid"] = d["options"][0]["cid"]
            e.answer([0])
        else:
            _answer(e, d, keys)
    raise AssertionError("ブレイクの解決に到達しなかった")


def _run_battle(rules, max_steps=500, card_id="T1685"):
    """ターン1は pass、ターン2に相手の T001 がプレイヤーへ攻撃してタップ
    させ、ターン3に T1685 が T001 に攻撃してバトルに勝つ。置換でミル2枚に
    なる。相手ターン2の charge 決定時点で返す。
    card_id で実カード（dm23ex3-010）の挙動も同じドライバで回せる。"""
    e = setup(rules,
              {"bz": [card_id], "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    t1685 = next(i for i, c in enumerate(e.s.cards) if c.defn == card_id)
    t001 = next(i for i, c in enumerate(e.s.cards)
                if c.defn == "T001" and c.controller == 1
                and i in e.bz_tops(1))
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if e.s.turn >= 4:
            return e, t1685, t001
        if kind == "attack" and d.get("player") == 1 \
                and e.s.turn == 2 and "attack:T001:player" in keys:
            e.answer([keys.index("attack:T001:player")])
        elif kind == "attack" and d.get("player") == 0 \
                and e.s.turn == 3 and f"attack:{card_id}:T001" in keys:
            e.answer([keys.index(f"attack:{card_id}:T001")])
        elif kind == "choose_shields":
            e.answer([0])
        else:
            _answer(e, d, keys)
    raise AssertionError("バトルの解決に到達しなかった")


def test_pilot703_break_replaced_by_mill(rules):
    """ブレイク置換: 選ばれたシールドは残り、相手の山札の上から2枚が墓地へ。"""
    e, t1685, chosen_cid = _run_break(rules)
    assert e.s.cards[chosen_cid].zone == "shield", "選ばれたシールドが残っていない"
    assert len(e.zlist("shield", 1)) == 5
    assert _defns(e, "graveyard", 1) == ["T001", "T001"], \
        _defns(e, "graveyard", 1)
    # 山札20枚 − ミル2枚 − ターン開始ドロー1枚
    assert len(e.zlist("deck", 1)) == 17
    assert e.s.cards[t1685].zone == "bz"


def test_pilot703_battle_win_replaced_by_mill(rules):
    """バトル勝利置換: T001 は墓地へ、相手の山札の上から2枚が墓地へ。"""
    e, t1685, t001 = _run_battle(rules)
    assert e.s.cards[t001].zone == "graveyard", "負けた T001 が墓地にない"
    assert e.s.cards[t1685].zone == "bz", "T1685 が場に残っていない"
    assert _defns(e, "graveyard", 1) == ["T001", "T001", "T001"], \
        _defns(e, "graveyard", 1)
    # 山札20枚 − ターン2ドロー1枚 − ミル2枚 − ターン4ドロー1枚
    assert len(e.zlist("deck", 1)) == 16
    # ターン2に T001 がブレイクした自分のシールドは1枚減っている
    assert len(e.zlist("shield", 0)) == 4
