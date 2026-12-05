# -*- coding: utf-8 -*-
"""第677弾: chain — 連鎖（出た時、山札の上1枚を見て、自分よりコストが小さい
クリーチャーなら出してもよい）＋2体目条項（自分のターン中、そのターンに出した
2体目のクリーチャーが出た時、1枚引いてもよい）。

形: 新語彙なし。連鎖はキーワード rensa の展開（keywords.yaml、バンドB U2）が
提供するため、提出形・proto 形には連鎖の誘発を書かない。書くとキーワード展開と
重複して CIP で2回連鎖が走る（submit 時の live split が keywords: [rensa] を
付与するため、提出形に連鎖誘発を書いた場合は登録形が重複する。実際に起きた）。
2体目の条項は when ord {kind: enter, eq: 2}（そのターンの出場通し番号。
第632弾の cast ord と同機構）＋if {is_turn: you}＋may draw。ord 形なので
1体目の出場で誘発した分が後から2体目と数えられる二重発火は起きない。
なお reveal_until limit: 1＋cost_le {cost_of: event.subject}-1＋if exists →
may [move → bz reason: put] 形も単体では動作確認済みだが、キーワードと重複する
ため登録形には使わない（第632弾の運命の境界線と同型の代替形）。

テスト上の注意:
- 山札の上は既定で filler T001（コスト2のクリーチャー）。T1614（コスト4）
  には該当し、T1617（コスト2）には該当しない（等しいは「より小さい」でない）。
- 山札の上を呪文にする対照は第147弾の手口（setup 後に zones["deck"][0] の
  先頭へ差し替え）で作る。
- 先手のターン1にはドローが無い。2体目のドロー判定は手札枚数で取る。
- 連鎖の may はキーワード展開のもの（may → play_free）。該当なしの場合も
  may 決定は出るが、yes と答えても何も起きない。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

CHAIN_ABILITIES = [
    {"kind": "trigger",
     "when": {"event": "move", "to": "bz",
              "subject": {"owner": "you", "filter": {"types": ["creature"]}},
              "ord": {"kind": "enter", "eq": 2}},
     "if": {"is_turn": "you"},
     "effect": [{"op": "may", "body": [{"op": "draw", "count": 1}]}]},
]

FORM_T1614 = {
    "id": "T1614", "name": "アクア・ジェスタールーペ型",
    "types": ["creature"], "civs": ["water"],
    "cost": 4, "power": 2000, "mana": 1,
    "races": ["リキッド・ピープル"],
    "text": ("連鎖（このクリーチャーをバトルゾーンに出した時、自分の山札の上から１枚目を見る。"
             "そのカードが、このクリーチャーよりコストが小さいクリーチャーであれば、"
             "バトルゾーンに出してもよい）自分のターン中、このクリーチャーまたは自分の他の"
             "クリーチャーをバトルゾーンに出した時、それがそのターンに出した２体目の"
             "クリーチャーであれば、カードを１枚引いてもよい。"),
    "keywords": ["rensa"],
    "abilities": CHAIN_ABILITIES,
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _in_zone(e, zone, p, defn):
    return any(e.s.cards[c].defn == defn for c in e.zlist(zone, p))


def _hand_size(e, p=0):
    return len(e.zlist("hand", p))


def _drive(e, stop, plays=(), limit=800):
    """plays の順に main で出す。may は yes、他は既定回答。"""
    played = {"n": 0}
    for _ in range(limit):
        d = e.advance()
        assert d is not None, "game ended"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "main":
            nxt = next((k for k in plays if k in keys), None)
            if nxt is not None and played["n"] < len(plays):
                played["n"] += 1
                e.answer([keys.index(nxt)])
                if stop(e):
                    return
                continue
            if "pass" in keys:
                e.answer([keys.index("pass")])
                if stop(e):
                    return
                continue
        if kind == "pay_mana":
            e.answer(list(range(d["min"])))
        elif kind == "yes_no":
            e.answer([0])
        elif kind == "block":
            if "no_block" in keys:
                e.answer([keys.index("no_block")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop(e):
            return
    raise AssertionError("limit reached")


def _deck_top_to(e, defn, p=0):
    """山札の上を指定 defn のカードに差し替える（第147弾の手口）。"""
    z = e.s.zones["deck"][p]
    cid = next(c for c in z if e.s.cards[c].defn == defn)
    z.remove(cid)
    e.s.zones["deck"][p] = [cid] + z


def test_pilot677_parse():
    assert parse_card(FORM_T1614, TABLES) is not None
    t = parse_card(FORM_T1614, TABLES)
    # rensa は先頭に連鎖の誘発を展開する。提出形の能力は2体目条項だけ。
    assert [a["kind"] for a in t.abilities] == ["trigger", "trigger"]
    assert t.abilities[0].get("keyword") == "rensa"
    assert t.abilities[1]["when"]["ord"] == {"kind": "enter", "eq": 2}
    assert t.abilities[1]["if"] == {"is_turn": "you"}


def test_pilot677_form_matches_json_schema():
    import json
    from pathlib import Path

    import jsonschema
    schema = json.loads((Path("data") / "schema" / "card.schema.json").read_text())
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(FORM_T1614))
    assert errs == [], [e.message for e in errs]


def test_pilot677_invalid():
    # ord の kind は ORD_KINDS の値のみ。
    bad = copy.deepcopy(FORM_T1614)
    bad["abilities"][0]["when"]["ord"]["kind"] = "bogus"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def test_pilot677_chain_puts_top_creature(rules):
    """連鎖: 山札の上 T001（コスト2 < 4）が出る。山札は1枚減る。"""
    e = setup(rules, {"hand": ["T1614"], "mana": ["T1615"] * 4}, {})
    top = e.s.cards[e.zlist("deck", 0)[0]].defn
    assert top == "T001"
    deck_before = len(e.zlist("deck", 0))
    _drive(e, lambda e: _in_zone(e, "bz", 0, "T001"), plays=("play:T1614",))
    assert _in_zone(e, "bz", 0, "T001")
    assert len(e.zlist("deck", 0)) == deck_before - 1


def test_pilot677_chain_no_hit_spell_on_top(rules):
    """連鎖: 山札の上が呪文なら何も出ない。山札は減らない。"""
    e = setup(rules, {"hand": ["T1614"], "mana": ["T1615"] * 4,
                      "deck": ["T1616"]}, {})
    _deck_top_to(e, "T1616")
    deck_before = len(e.zlist("deck", 0))
    _drive(e, lambda e: e.s.turn == 2, plays=("play:T1614",))
    assert not _in_zone(e, "bz", 0, "T1616")
    assert len(e.zlist("deck", 0)) == deck_before
    assert _in_zone(e, "bz", 0, "T1614")


def test_pilot677_chain_no_hit_equal_cost(rules):
    """連鎖: コストが等しい（2 == 2）と「より小さい」でないため出ない。"""
    e = setup(rules, {"hand": ["T1617"], "mana": ["T1615"] * 2}, {})
    deck_before = len(e.zlist("deck", 0))
    _drive(e, lambda e: e.s.turn == 2, plays=("play:T1617",))
    assert not _in_zone(e, "bz", 0, "T001")
    assert len(e.zlist("deck", 0)) == deck_before


def test_pilot677_second_entry_draws(rules):
    """2体目の出場で1枚引く（T1617 が1体目、T1615 が2体目）。"""
    e = setup(rules, {"hand": ["T1617", "T1615"], "mana": ["T1615"] * 4}, {})
    assert _hand_size(e) == 2
    _drive(e, lambda e: e.s.turn == 2,
           plays=("play:T1617", "play:T1615"))
    assert _in_zone(e, "bz", 0, "T1617")
    assert _in_zone(e, "bz", 0, "T1615")
    assert _hand_size(e) == 1  # 2枚出して1枚引いた


def test_pilot677_first_entry_no_draw(rules):
    """1体目だけでは引かない。"""
    e = setup(rules, {"hand": ["T1617"], "mana": ["T1615"] * 2}, {})
    _drive(e, lambda e: e.s.turn == 2, plays=("play:T1617",))
    assert _hand_size(e) == 0
