# -*- coding: utf-8 -*-
"""第679弾: draw_mirror — 相手のドローに追随して同じ枚数引く。

形: 新語彙なし。確立形の組み合わせのみ。
- 誘発は when {event: draw, player: opp}（登録済みカードの確立形。turn_draw
  を player で分ける第219弾の形とは別物で、こちらは draw イベントそのものに
  player: opp を付ける）。
- ドローイベントは1枚ごとのレコード（ops.py の draw は1枚ずつ ev_task を
  defer する）のため、相手が2枚引けば誘発は2回起きる。効果は may [draw 1]
  で、may を受けるたびに1枚引くことで合計が「相手と同じ枚数」になる。
  ターン開始ドローも draw イベントのため追随の対象になる（原文に除外なし）。

テスト上の注意:
- 先手のターン1にはドローが無い（500.6）。相手のターン2開始ドローで
  初めて誘発する。
- 2回分のテストはターン2とターン4の開始ドローで見る。自分のターン3開始
  ドローも手札・山札に混ざるため期待値はそれを見込むこと（第660弾の留保）。
  具体的には: ターン2の鏡で自分の手札1、ターン3の自ドローで手札2、
  ターン4の鏡で手札3。相手の手札はターン2・ターン4のドローで2枚。
- 辞退テストは yes_no に [1]（no）を答える（第219弾の形）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_T1619 = {
    "id": "T1619", "name": "コマンダー・テクノバスター型",
    "types": ["creature"], "civs": ["water"],
    "cost": 7, "power": 6000, "mana": 1,
    "races": ["キカイヒーロー"],
    "text": ("相手がカードを引く時、それと同じ枚数のカードを引いてもよい。\n"
             "W・ブレイカー"),
    "keywords": ["double_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "draw", "player": "opp"},
         "effect": [{"op": "may",
                     "body": [{"op": "draw", "count": 1}]}]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _drive(e, stop, choose=None, play=None, attack_with=None, attack_key=None,
           attacker=0, yes_no=0, limit=800):
    """汎用ドライバ（第263弾の形）。yes_no は答える選択肢番号（0=はい/1=いいえ）。"""
    for _ in range(limit):
        d = e.advance()
        assert d is not None, "game ended"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "choose_cards" and choose is not None:
            ans = choose(e, d)
            if ans is not None:
                e.answer(ans)
                if stop(e):
                    return
                continue
        if kind == "main" and play is not None:
            ans = play(e, d)
            if ans is not None:
                e.answer(ans)
                if stop(e):
                    return
                continue
        if kind == "attack" and attack_with is not None and e.s.active == attacker:
            prefix = attack_key or f"attack:{attack_with}:"
            hit = next((i for i, k in enumerate(keys) if k.startswith(prefix)), None)
            if hit is not None:
                e.answer([hit])
                if stop(e):
                    return
                continue
        if kind == "block":
            if "no_block" in keys:
                e.answer([keys.index("no_block")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif kind == "pay_mana":
            e.answer(list(range(d["min"])))
        elif kind == "yes_no":
            e.answer([yes_no])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop(e):
            return
    raise AssertionError("limit reached")


def test_pilot679_parse():
    t = parse_card(FORM_T1619, TABLES)
    # double_breaker は static {breaks: 2} に展開され先頭に追加される（第690弾）。
    assert [a["kind"] for a in t.abilities] == ["static", "trigger"]
    assert t.abilities[0]["mod"] == {"breaks": 2}
    assert t.abilities[1]["when"] == {"event": "draw", "player": "opp"}


def test_pilot679_form_matches_json_schema():
    import json
    from pathlib import Path

    import jsonschema
    schema = json.loads((Path("data") / "schema" / "card.schema.json").read_text())
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(FORM_T1619))
    assert errs == [], [e.message for e in errs]


def test_pilot679_invalid():
    # draw の count は式でなければならない。
    bad = copy.deepcopy(FORM_T1619)
    bad["abilities"][0]["effect"][0]["body"][0]["count"] = "one"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def test_pilot679_mirror_turn_draw(rules):
    """相手のターン開始ドロー1枚に追随して、自分も1枚引く。"""
    e = setup(rules, {"bz": ["T1619"]}, {})
    deck0_before = len(e.zlist("deck", 0))
    deck1_before = len(e.zlist("deck", 1))
    _drive(e, lambda e: len(e.zlist("hand", 0)) == 1)
    assert len(e.zlist("hand", 0)) == 1
    assert len(e.zlist("hand", 1)) == 1  # 相手のターン2開始ドロー1枚
    assert len(e.zlist("deck", 0)) == deck0_before - 1
    assert len(e.zlist("deck", 1)) == deck1_before - 1


def test_pilot679_mirror_two_turn_draws(rules):
    """相手が2回ドローすれば自分も2回引く（合計が同じ枚数になる）。"""
    e = setup(rules, {"bz": ["T1619"]}, {})
    deck0_before = len(e.zlist("deck", 0))
    deck1_before = len(e.zlist("deck", 1))
    _drive(e, lambda e: len(e.zlist("hand", 0)) == 3
           and len(e.zlist("hand", 1)) == 2)
    # 自分の手札3枚は鏡2枚＋自分のターン3開始ドロー1枚。
    assert len(e.zlist("hand", 0)) == 3
    assert len(e.zlist("hand", 1)) == 2
    assert len(e.zlist("deck", 0)) == deck0_before - 3
    assert len(e.zlist("deck", 1)) == deck1_before - 2


def test_pilot679_mirror_decline(rules):
    """may を断れば引かない。"""
    e = setup(rules, {"bz": ["T1619"]}, {})
    deck0_before = len(e.zlist("deck", 0))
    deck1_before = len(e.zlist("deck", 1))
    _drive(e, lambda e: e.s.turn == 2 and len(e.zlist("hand", 1)) == 1
           and len(e.zlist("hand", 0)) == 0, yes_no=1)
    assert len(e.zlist("hand", 0)) == 0
    assert len(e.zlist("hand", 1)) == 1
    assert len(e.zlist("deck", 0)) == deck0_before
    assert len(e.zlist("deck", 1)) == deck1_before - 1
