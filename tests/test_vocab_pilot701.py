# -*- coding: utf-8 -*-
"""第701弾: shield_break_replacement（dm26rp1-057 我竜塔第一層 セイント・キャッスル型）

対象: T1683 我竜塔第一層 セイント・キャッスル型（光、コスト1、G城）。
「相手のクリーチャーがシールドを１つ以上ブレイクする時、かわりにこの
シールドをブレイクさせてもよい。」

形: 新語彙なし。kind: replace＋zone: shield のブレイク置換（第146弾の
確立形。dm23bd7-014「雷光の聖騎士」と同型で、シールドゾーンの発生源は
zone 宣言が実ゾーンと一致するものだけが候補になる）。
when {event: break, player: you, subject: {owner: opp, filter: {types:
[creature]}}}＋optional: true。
instead は自分を墓地へ直接移す: 置換の instead 内の移動は
replaced=True の印が付いて再置換されない（events.py ev_task）ため、
G城の型ルール（表向きでシールドを離れる時、かわりに墓地に置く）は
働かない。最終的な行き先（墓地）を instead に直接書く。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

REPLACE = {
    "kind": "replace",
    "zone": "shield",
    "when": {
        "event": "break",
        "player": "you",
        "subject": {
            "owner": "opp",
            "filter": {"types": ["creature"]},
        },
    },
    "optional": True,
    "instead": [
        {"op": "move", "select": {"ref": "self"}, "to": "graveyard",
         "reason": "put"},
    ],
}

FORM_T1683 = {
    "id": "T1683", "name": "我竜塔第一層 セイント・キャッスル型",
    "types": ["g_castle"], "civs": ["light"],
    "cost": 1, "mana": 1,
    "abilities": [copy.deepcopy(REPLACE)],
    "text": ("（G城は実行したら、表向きでシールド化される。このカードが表向きで"
             "自分のシールドゾーンを離れる時、かわりに墓地に置く）\n"
             "相手のクリーチャーがシールドを１つ以上ブレイクする時、かわりに"
             "このシールドをブレイクさせてもよい。"),
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot701_parse():
    d = find(PROTO, "T1683")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1683
    parsed = parse_card(d, TABLES)
    assert parsed.types == ["g_castle"]
    # G城の型ルール（表向きで離れる時、かわりに墓地）が自動で付く
    leave = [a for a in parsed.abilities if a.get("keyword") == "g_castle"]
    assert len(leave) == 1 and leave[0]["kind"] == "replace"


def test_pilot701_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_T1683)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot701_invalid_forms():
    bad = copy.deepcopy(FORM_T1683)
    bad["abilities"][0]["when"]["event"] = "frobnicate"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_T1683)
    bad["abilities"][0]["continue"] = "yes"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _defns(e, zone, player=0):
    return [e.s.cards[c].defn for c in e.zlist(zone, player)]


def _run(rules, answer_replace, max_steps=300, card_id="T1683"):
    """T1683 をターン1に実行して表向きシールド化し、ターン2に相手の T001
    がプレイヤーへ攻撃してシールドを1枚ブレイクする。choose_shields では
    T001 のシールドを選び、choose_replacement で置換する／しないを選ぶ。
    ブレイク解決直後（自分のターン2の charge 決定時点）で状態を返す。
    card_id で実カード（dm26rp1-057）の挙動も同じドライバで回せる。"""
    e = setup(rules,
              {"hand": [card_id], "mana": ["T004"],
               "shield": ["T001"] * 4},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    castle = next(i for i, c in enumerate(e.s.cards) if c.defn == card_id)
    chosen = {}
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if e.s.turn >= 3:
            return e, castle, chosen.get("cid")
        if kind == "charge":
            e.answer([keys.index("pass")] if "pass" in keys
                     else list(range(d["min"])))
        elif kind == "main" and d.get("player") == 0:
            if f"play:{card_id}" in keys:
                e.answer([keys.index(f"play:{card_id}")])
            else:
                e.answer([keys.index("pass")])
        elif kind == "main":
            e.answer([keys.index("pass")] if "pass" in keys
                     else list(range(d["min"])))
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "attack" and d.get("player") == 1 \
                and "attack:T001:player" in keys:
            e.answer([keys.index("attack:T001:player")])
        elif kind == "attack":
            e.answer([keys.index("pass")] if "pass" in keys
                     else list(range(d["min"])))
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
        elif kind in ("declare_strigger", "declare_sback"):
            e.answer([])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("ブレイクの解決に到達しなかった")


def test_pilot701_replace_breaks_castle(rules):
    """置換する: 選ばれた T001 シールドは残り、城が墓地へ行く。"""
    e, castle, chosen_cid = _run(rules, True)
    assert e.s.cards[castle].zone == "graveyard", \
        "置換で城が墓地に行かなかった"
    assert e.s.cards[chosen_cid].zone == "shield", \
        "置換したはずのシールドがシールドゾーンに残っていない"
    assert len(e.zlist("shield", 0)) == 4
    assert sorted(_defns(e, "shield", 0)) == ["T001"] * 4
    assert "T1683" not in _defns(e, "hand", 0)


def test_pilot701_decline_breaks_chosen(rules):
    """置換しない: 選ばれた T001 シールドが手札へ、城は残る。"""
    e, castle, chosen_cid = _run(rules, False)
    assert e.s.cards[castle].zone == "shield", "城がシールドに残っていない"
    assert e.s.cards[castle].face_up is True
    assert e.s.cards[chosen_cid].zone == "hand", \
        "選ばれたシールドが手札に加わらなかった"
    assert len(e.zlist("shield", 0)) == 4
    assert sorted(_defns(e, "shield", 0)) == ["T001"] * 3 + ["T1683"]
