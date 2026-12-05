# -*- coding: utf-8 -*-
"""第697弾: tap_each_civilization（dm27-018 晶鎧亜スペクトライト型）

対象: T1669 晶鎧亜スペクトライト型（光/水/闇/火/自然、コスト7、パワー11000、
スピリット・クォーツ/ロスト・クルセイダー、W・ブレイカー）。
第1文「マナゾーンに置く時、このカードはタップして置く」は多色カードの
マナ配置 405.1（_raw_move が civs>1 をタップして置く）で既に再現されるため
能力は不要。第2文が新規の形:
  when {event: attack, subject: self}
  + may {body: [tap {zone: mana, owner: you, filter: {civs: [X], tapped: false}, count: 1} ×5文明,
                tap {zone: bz, owner: opp, filter: {types: [creature]}, count: all},
                move {zone: shield, owner: opp, count: 1, to: graveyard, reason: put}]}
「そうした場合」は may の body の継続で表す。tap の select は候補0なら
決定を出さず不発する（文明が無い時はその文明分だけ空振りする）。
シールド→墓地は move reason: put の確立形。
新語彙なし。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

CIVS = ["light", "water", "darkness", "fire", "nature"]


def _tap_mana(civ):
    return {"op": "tap",
            "select": {"zone": "mana", "owner": "you",
                       "filter": {"civs": [civ], "tapped": False},
                       "count": 1}}


ATTACK_TRIGGER = {
    "kind": "trigger",
    "when": {"event": "attack", "subject": "self"},
    "effect": [
        {"op": "may",
         "body": [_tap_mana(c) for c in CIVS] + [
             {"op": "tap",
              "select": {"zone": "bz", "owner": "opp",
                         "filter": {"types": ["creature"]},
                         "count": "all"}},
             {"op": "move",
              "select": {"zone": "shield", "owner": "opp", "count": 1},
              "to": "graveyard", "reason": "put"},
         ]},
    ],
}

FORM_T1669 = {
    "id": "T1669", "name": "晶鎧亜スペクトライト型",
    "types": ["creature"],
    "civs": ["light", "water", "darkness", "fire", "nature"],
    "cost": 7, "power": 11000, "mana": 1,
    "races": ["スピリット・クォーツ", "ロスト・クルセイダー"],
    "keywords": ["double_breaker"],
    "abilities": [copy.deepcopy(ATTACK_TRIGGER)],
    "text": ("マナゾーンに置く時、このカードはタップして置く。\n"
             "このクリーチャーが攻撃する時、自分のマナゾーンにある光、水、"
             "闇、火、自然のカードをそれぞれ１枚ずつタップしてもよい。"
             "そうした場合、バトルゾーンにある相手のクリーチャーをすべて"
             "タップし、相手のシールドを１枚選んで墓地に置く。"
             "(まず何を攻撃するか選んでから、タップするクリーチャーを選ぶ)\n"
             "W・ブレイカー"),
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _defns(e, zone, player=0):
    return [e.s.cards[c].defn for c in e.zlist(zone, player)]


def _bz_defns(e, player):
    """bz は共有ゾーンのため e.zlist("bz", p) は両プレイヤー分を返す。
    相手のクリーチャーは e.bz_tops(p) で取る（第694弾までの教訓）。"""
    return [e.s.cards[c].defn for c in e.bz_tops(player)]


def _bz_tapped(e, player):
    return {e.s.cards[c].defn: e.s.cards[c].tapped
            for c in e.bz_tops(player)}


def _tapped_mana_by_civ(e, player=0):
    out = {}
    for c in e.zlist("mana", player):
        if e.s.cards[c].tapped:
            civ = e.rules.cards[e.s.cards[c].defn].civs[0]
            out[civ] = out.get(civ, 0) + 1
    return out


def _generic(d, keys, e):
    if d["kind"] == "pay_mana":
        e.answer(list(range(d["min"])))
    elif d["kind"] == "block" and "no_block" in keys:
        e.answer([keys.index("no_block")])
    elif d["kind"] == "choose_breaker":
        e.answer([max(range(len(keys)),
                  key=lambda i: int(keys[i].split(":")[1]))])
    elif d["kind"] == "choose_shields":
        e.answer(list(range(d["min"])))
    elif "pass" in keys:
        e.answer([keys.index("pass")])
    else:
        e.answer(list(range(d["min"])))


def _run(rules, may_answer, max_steps=200):
    """T1669 をターン1に召喚し、ターン2にプレイヤーへ攻撃する。

    may_answer: may の yes_no への答え（"yes" / "no"）。
    戻り値: (engine, 効果直後の状態)。効果直後の状態はブレイクの
    choose_shields が提示された時点（＝シールド移動済み・ブレイク未解決）
    で採取する。相手ターン開始のアンタップより前に止めるための留保。
    """
    e = setup(rules,
              {"hand": ["T1669"],
               "mana": ["T1670", "T1671", "T1672", "T1673", "T1674",
                        "T1670", "T1671"],
               "shield": ["T001"] * 5},
              {"bz": ["T1675", "T1676"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    attacked = False
    effect = None
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if effect is not None and kind == "charge" and d.get("player") == 1:
            return e, effect
        if kind == "choose_shields" and attacked and effect is None:
            effect = {
                "tapped_mana": _tapped_mana_by_civ(e, 0),
                "opp_tapped": _bz_tapped(e, 1),
                "shields": len(e.zlist("shield", 1)),
                "graveyard": len(e.zlist("graveyard", 1)),
            }
            e.answer(list(range(d["min"])))
            continue
        if kind == "charge" and "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "main" and d.get("player") == 0:
            hand = _defns(e, "hand", 0)
            if "T1669" in hand:
                e.answer([keys.index("play:T1669")])
            else:
                e.answer([keys.index("pass")])
        elif kind == "attack" and d.get("player") == 0 \
                and "attack:T1669:player" in keys:
            e.answer([keys.index("attack:T1669:player")])
            attacked = True
        elif kind == "yes_no":
            e.answer([keys.index(may_answer)])
        elif kind == "choose_cards":
            e.answer([0])
        elif kind == "attack" and "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            _generic(d, keys, e)
    raise AssertionError("攻撃の解決に到達しなかった")


def test_pilot697_parse():
    d = find(PROTO, "T1669")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1669
    parse_card(d, TABLES)


def test_pilot697_form_matches_json_schema():
    import json
    import pathlib
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (pathlib.Path(__file__).resolve().parent.parent
         / "data/schema/card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_T1669)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot697_invalid_forms():
    bad = copy.deepcopy(FORM_T1669)
    bad["abilities"][0]["effect"][0]["body"][0]["select"]["filter"]["civs"] = "light"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad2 = copy.deepcopy(FORM_T1669)
    bad2["abilities"][0]["effect"][0]["body"][6]["reason"] = "bogus"
    with pytest.raises(DefError):
        parse_card(bad2, TABLES)


def test_pilot697_attack_taps_mana_and_shield(rules):
    """may=yes: 各文明のマナ1枚ずつがタップされ、相手クリーチャー全てが
    タップされ、相手シールド1枚が墓地へ。ブレイク2枚と合わせて盾は2枚残る。"""
    e, effect = _run(rules, "yes")
    for civ in CIVS:
        assert effect["tapped_mana"].get(civ, 0) == 1, \
            f"{civ} のタップ済みマナが1枚でない: {effect['tapped_mana']}"
    assert all(effect["opp_tapped"].values())
    assert effect["shields"] == 4  # 5枚→シールド移動で1枚墓地へ
    assert effect["graveyard"] >= 1
    assert "T1669" in _bz_defns(e, 0)
    assert len(e.zlist("shield", 1)) == 2  # ブレイク2枚でさらに減る


def test_pilot697_may_no_does_nothing(rules):
    """may=no: マナも相手クリーチャーもタップされず、シールドも動かない。
    ブレイク2枚だけが盾を減らす（5→3）。"""
    e, effect = _run(rules, "no")
    assert effect["tapped_mana"] == {}
    assert not any(effect["opp_tapped"].values())
    assert effect["shields"] == 5  # シールド移動なし
    assert effect["graveyard"] == 0
    assert len(e.zlist("shield", 1)) == 3  # ブレイク2枚だけが盾を減らす


def test_pilot697_charged_multicolor_is_tapped(rules):
    """多色カードをマナにチャージするとタップして置かれる（405.1）。
    第1文はエンジンの既定動作で再現される。"""
    e = setup(rules,
              {"hand": ["T1669"], "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    for _ in range(30):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge" and "charge:T1669" in keys:
            e.answer([keys.index("charge:T1669")])
            # 決定への回答は次の advance() で消費されるため、1回進めてから照合する。
            e.advance()
            break
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            _generic(d, keys, e)
    mana = e.zlist("mana", 0)
    assert len(mana) == 1
    assert e.s.cards[mana[0]].defn == "T1669"
    assert e.s.cards[mana[0]].tapped is True
