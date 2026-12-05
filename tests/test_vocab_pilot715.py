# -*- coding: utf-8 -*-
"""第715弾: per_player_shield_comparison（dm24ex3-001 逆転の使徒エストール型）

対象: T1697 逆転の使徒エストール型（光、コスト10、パワー5500、
イニシエート、S・トリガー）。
「このクリーチャーが出た時、自分よりシールドの数が多い相手プレイヤー
１人につき、自分の山札の上から１枚目をシールド化する。
自分のシールドがブレイクされる時、かわりに自分のクリーチャーを１体
タップしてもよい。」

形: 新語彙なし。CIP は op: if＋cmp のシールド枚数比較（2人対戦では
相手は1人だけなので「１人につき」は0回か1回。条件が真なら1枚だけ
シールド化する）。ブレイク置換は kind: replace＋when {event: break,
player: you}＋optional: true（第701弾の確立形。subject フィルタ無し
なので自分のシールドのブレイク全般に諮問される）。instead は tap
op（select で選ぶ。候補が複数なら choose_cards で諮問される）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_T1697 = {
    "id": "T1697", "name": "逆転の使徒エストール型",
    "types": ["creature"], "civs": ["light"],
    "cost": 10, "power": 5500, "races": ["イニシエート"], "mana": 1,
    "text": ("S・トリガー\n"
             "このクリーチャーが出た時、自分よりシールドの数が多い相手"
             "プレイヤー１人につき、自分の山札の上から１枚目をシールド"
             "化する。\n"
             "自分のシールドがブレイクされる時、かわりに自分のクリー"
             "チャーを１体タップしてもよい。"),
    "keywords": ["s_trigger"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "if",
              "cond": {"cmp": [{"count": {"zone": "shield",
                                          "owner": "opp"}},
                               ">",
                               {"count": {"zone": "shield",
                                          "owner": "you"}}]},
              "then": [{"op": "move",
                        "select": {"zone": "deck", "owner": "you",
                                   "from_top": 1},
                        "to": "shield", "reason": "charge"}]},
         ]},
        {"kind": "replace",
         "when": {"event": "break", "player": "you"},
         "optional": True,
         "instead": [{"op": "tap",
                      "select": {"zone": "bz", "owner": "you",
                                 "filter": {"types": ["creature"]},
                                 "count": 1}}]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot715_parse():
    d = find(PROTO, "T1697")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1697
    parsed = parse_card(d, TABLES)
    assert parsed.types == ["creature"]
    assert parsed.keywords == ["s_trigger"]
    # s_trigger のキーワード展開で static が先頭に1件追加される
    # （第690弾と同一。declare 添字は展開後の番号）。
    assert len(parsed.abilities) == 3
    assert parsed.abilities[0]["kind"] == "static"
    assert parsed.abilities[0]["mod"] == {"allow": ["s_trigger"]}
    assert parsed.abilities[1]["kind"] == "trigger"
    assert parsed.abilities[2]["kind"] == "replace"


def test_pilot715_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_T1697)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot715_invalid_forms():
    bad = copy.deepcopy(FORM_T1697)
    bad["abilities"][0]["effect"][0]["cond"]["cmp"][1] = ">>"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_T1697)
    bad["abilities"][1]["when"]["event"] = "frobnicate"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _defns(e, zone, player=0):
    return [e.s.cards[c].defn for c in e.zlist(zone, player)]


def _run_cip(rules, own_shields, opp_shields, card_id="T1697",
             max_steps=300):
    """T1697 を手札から召喚する。相手ターン開始（e.s.turn >= 2）で返す。
    先手のターン1にはドローが無いため、自分の山札はシールド化分だけ減る。
    """
    e = setup(rules,
              {"hand": [card_id], "mana": ["T004"] * 10,
               "shield": ["T004"] * own_shields},
              {"shield": ["T004"] * opp_shields},
              filler="T001", deck_size=20)
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        if e.s.turn >= 2:
            return e
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge":
            e.answer([keys.index("pass")])
        elif kind == "main" and d.get("player") == 0:
            if f"play:{card_id}" in keys:
                e.answer([keys.index(f"play:{card_id}")])
            else:
                e.answer([keys.index("pass")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind in ("declare_strigger", "declare_sback"):
            e.answer([])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("相手ターン開始に到達しなかった")


def test_pilot715_cip_shieldizes_when_opponent_has_more(rules):
    """相手のシールド5枚＞自分のシールド4枚なら、山札の上から1枚を
    シールド化する。"""
    e = _run_cip(rules, 4, 5)
    assert len(e.zlist("shield", 0)) == 5, len(e.zlist("shield", 0))
    assert len(e.zlist("deck", 0)) == 19, len(e.zlist("deck", 0))
    # シールド化されるのは山札の上（フィラー T001）なので、元の T004×4
    # に T001 が1枚加わる。
    assert sorted(_defns(e, "shield", 0)) == ["T001"] + ["T004"] * 4, \
        _defns(e, "shield", 0)


def test_pilot715_cip_no_shieldize_when_equal(rules):
    """シールドが同数（5枚＝5枚）ならシールド化しない。"""
    e = _run_cip(rules, 5, 5)
    assert len(e.zlist("shield", 0)) == 5, len(e.zlist("shield", 0))
    assert len(e.zlist("deck", 0)) == 20, len(e.zlist("deck", 0))


def _run_break(rules, answer_replace, card_id="T1697", max_steps=400):
    """T1697 と T004 を自分の場に置き、ターン2に相手の T001×2 のうち
    1体目がプレイヤーへ攻撃してシールドを1枚ブレイクする。choose_shields
    では T001 のシールドを選び、choose_replacement で置換する／しないを
    選ぶ。置換する場合はタップ対象に T004 を選ぶ。攻撃決定は攻撃する
    たびに再提示されるため、2体目の攻撃決定（まだターン2）で止めて状態
    を返す。こうするとターン3開始のアンタップで T004 のタップが消える
    前に照合できる。"""
    e = setup(rules,
              {"bz": [card_id, "T004"], "shield": ["T001"] * 5},
              {"bz": ["T001", "T001"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    chosen = {}
    tapped = {}
    attacked = {"done": False}
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "attack" and d.get("player") == 1 \
                and attacked["done"]:
            return e, chosen.get("cid"), tapped.get("cid")
        if kind == "charge":
            e.answer([keys.index("pass")] if "pass" in keys
                     else list(range(d["min"])))
        elif kind == "main":
            e.answer([keys.index("pass")] if "pass" in keys
                     else list(range(d["min"])))
        elif kind == "attack" and d.get("player") == 1 \
                and "attack:T001:player" in keys:
            attacked["done"] = True
            e.answer([keys.index("attack:T001:player")])
        elif kind == "attack":
            e.answer([keys.index("pass")] if "pass" in keys
                     else list(range(d["min"])))
        elif kind == "block":
            # T004 はブロッカーだが、ブレイクの観測のためブロックしない。
            e.answer([keys.index("no_block")])
        elif kind == "choose_shields":
            hit = [i for i, o in enumerate(d["options"])
                   if o.get("cid") is not None
                   and e.s.cards[o["cid"]].defn == "T001"]
            assert hit, "T001 のシールドが選択肢にない"
            chosen["cid"] = d["options"][hit[0]]["cid"]
            e.answer((hit + [i for i in range(len(keys))
                             if i not in hit])[:d["min"]])
        elif kind == "choose_replacement":
            rep = [i for i, k in enumerate(keys) if k.startswith("replace:")]
            assert rep, f"置換の選択肢がない: {keys}"
            if answer_replace:
                e.answer([rep[0]])
            else:
                assert "decline" in keys
                e.answer([keys.index("decline")])
        elif kind == "choose_cards":
            hit = [i for i, o in enumerate(d["options"])
                   if o.get("cid") is not None
                   and e.s.cards[o["cid"]].defn == "T004"]
            assert hit, f"T004 がタップ対象の選択肢にない: {keys}"
            tapped["cid"] = d["options"][hit[0]]["cid"]
            e.answer((hit + [i for i in range(len(keys))
                             if i not in hit])[:d["min"]])
        elif kind in ("declare_strigger", "declare_sback"):
            e.answer([])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("ブレイクの解決に到達しなかった")


def test_pilot715_replace_taps_instead_of_break(rules):
    """置換する: 選ばれた T001 シールドは残り、T004 がタップされる。"""
    e, chosen_cid, tapped_cid = _run_break(rules, True)
    assert e.s.cards[chosen_cid].zone == "shield", \
        "置換したはずのシールドがシールドゾーンに残っていない"
    assert len(e.zlist("shield", 0)) == 5
    assert e.s.cards[tapped_cid].defn == "T004"
    assert e.s.cards[tapped_cid].tapped is True, "T004 がタップされていない"
    assert e.s.cards[tapped_cid].zone == "bz"


def test_pilot715_decline_breaks_chosen(rules):
    """置換しない: 選ばれた T001 シールドが手札へ、T004 は起きたまま。"""
    e, chosen_cid, tapped_cid = _run_break(rules, False)
    assert e.s.cards[chosen_cid].zone == "hand", \
        "選ばれたシールドが手札に加わらなかった"
    assert len(e.zlist("shield", 0)) == 4
    assert tapped_cid is None
    # bz は共有ゾーンのため自分のクリーチャーだけを e.bz_tops(0) で取る
    # （第744弾と同一。e.zlist("bz", 0) は相手の攻撃者も含む）。
    assert all(e.s.cards[c].tapped is False
               for c in e.bz_tops(0)), "自分のクリーチャーがタップされた"
