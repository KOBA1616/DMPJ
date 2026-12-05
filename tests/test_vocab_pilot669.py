# -*- coding: utf-8 -*-
"""第669弾: unblockable_while_condition — 相手の文明のクリーチャーの有無で
変わる4つの条項。

形: CIP は trigger（出た時）＋ if {exists: 相手の自然クリーチャー} で mana_put。
「ブロックされない」は static if {exists: 相手の水クリーチャー} ＋ mod
{deny: [be_blocked]}（dm23rp1-036 の先例。unblockable_vs_creatures は
攻撃先がクリーチャーの時だけブロック候補を消すため、プレイヤー攻撃には
効かない）。「スレイヤーを与える」は static if {exists: 相手の闇クリーチャー}
＋ mod {grant: [slayer]}。ターン終わりのアンタップは trigger {turn_end,
player: you} ＋ if {exists: 相手の光クリーチャー} で untap self。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_T1599 = {
    "id": "T1599", "name": "ガルベリアス・ドラゴン型",
    "types": ["creature"], "civs": ["fire"],
    "cost": 6, "power": 7000, "races": ["アーマード・ドラゴン"], "mana": 1,
    "keywords": ["speed_attacker", "double_breaker"],
    "text": ("スピードアタッカー\nW・ブレイカー\n"
             "このクリーチャーが出た時、相手の自然のクリーチャーがあれば、自分の山札の上から１枚目をマナゾーンに置く。\n"
             "相手の水のクリーチャーがあれば、このクリーチャーはブロックされない。\n"
             "相手の闇のクリーチャーがあれば、このクリーチャーに「スレイヤー」を与える。\n"
             "相手の光のクリーチャーがあれば、自分のターンの終わりに、このクリーチャーをアンタップする。"),
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "if": {"exists": {"zone": "bz", "owner": "opp",
                           "filter": {"civs": ["nature"],
                                      "types": ["creature"]}}},
         "effect": [{"op": "mana_put",
                     "select": {"zone": "deck", "owner": "you",
                                "from_top": 1, "count": 1}}]},
        {"kind": "static", "affects": "self",
         "if": {"exists": {"zone": "bz", "owner": "opp",
                           "filter": {"civs": ["water"],
                                      "types": ["creature"]}}},
         "mod": {"deny": ["be_blocked"]}},
        {"kind": "static", "affects": "self",
         "if": {"exists": {"zone": "bz", "owner": "opp",
                           "filter": {"civs": ["darkness"],
                                      "types": ["creature"]}}},
         "mod": {"grant": ["slayer"]}},
        {"kind": "trigger",
         "when": {"event": "turn_end", "player": "you"},
         "if": {"exists": {"zone": "bz", "owner": "opp",
                           "filter": {"civs": ["light"],
                                      "types": ["creature"]}}},
         "effect": [{"op": "untap", "select": {"ref": "self"}}]},
    ],
    "source": {"official": "pilot669", "review": "synthetic"},
}

GUARDIAN = "T1599"
# 踏み台: 自然 dm01-108（CIP の条件）／水ブロッカー dm01-004 シーマイン
# （ブロックされないことの対照）／光 dm01-075（ターン終わりアンタップの条件）。
# スレイヤー用: 闇 dm01-s05（パワー9000・タップ）／対照は火 dm03-015（同9000）。
NATURE = "dm01-108"
BLOCKER = "dm01-004"
LIGHT = "dm01-075"
DARK_BIG = "dm01-s05"
FIRE_BIG = "dm03-015"
FIRE_MANA = ["dm01-097", "dm01-098", "dm11-050", "dm16-050", "dm18-124",
             "dm18-125"]


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _run(rules, mode):
    """mode == "summon": T1599 を6マナで召喚。CIP で山札の上をマナへ
    （マナ7枚＝支払い6枚＋CIP1枚、山札20枚＝21枚−CIP1枚。相手の charge 決定
    の時点ではターン開始ドローはまだ起きていない）。プレイヤー攻撃で
    ブロック決定は出ず、シールドが2枚割れ、ターンの終わりにアンタップされる。
    mode == "slayer": T1599 がパワー9000の闇クリーチャーに攻撃して負けるが、
    スレイヤーで相手も破壊される（両方墓地）。
    mode == "slayer_control": 同じく火クリーチャーに負けると、スレイヤーが無い
    ので相手はバトルゾーンに残る。
    照合点は相手ターン2開始の charge 決定。
    """
    if mode == "summon":
        p0 = {"hand": [GUARDIAN], "mana": FIRE_MANA,
              "bz": [], "deck": ["T001"], "shield": ["T001"] * 5}
        p1 = {"bz": [NATURE, BLOCKER, LIGHT], "mana": ["T001"] * 5,
              "shield": ["T001"] * 5}
    else:
        target = DARK_BIG if mode == "slayer" else FIRE_BIG
        p0 = {"hand": [], "mana": ["T001"] * 5,
              "bz": [GUARDIAN], "deck": ["T001"], "shield": ["T001"] * 5}
        p1 = {"bz": [target], "mana": ["T001"] * 5, "shield": ["T001"] * 5}
    e = setup(rules, p0, p1, filler="T001", deck_size=20)
    if mode != "summon":
        target = DARK_BIG if mode == "slayer" else FIRE_BIG
        e.s.cards[_bz_cid(e, 1, target)].tapped = True
    st = {"summoned": False, "attacked": False, "saw_block": False,
          "checked": False}
    for _ in range(500):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge" and d.get("player") == 1:
            if mode == "summon":
                assert st["summoned"], "T1599 を召喚していない"
                assert st["attacked"], "プレイヤー攻撃をしていない"
                assert not st["saw_block"], "ブロック決定が出た"
                # 支払いで6枚がタップされ、CIP で山札の上が1枚マナへ（アンタップ）。
                mana = e.zlist("mana", 0)
                assert len(mana) == 7, _defns(e, "mana", 0)
                assert sum(1 for c in mana if e.s.cards[c].tapped) == 6, \
                    [e.s.cards[c].defn for c in mana if e.s.cards[c].tapped]
                assert len(_defns(e, "deck", 0)) == 20, len(_defns(e, "deck", 0))
                assert len(_defns(e, "shield", 1)) == 3, \
                    _defns(e, "shield", 1)
                assert not e.s.cards[_bz_cid(e, 0, GUARDIAN)].tapped, \
                    "ターンの終わりにアンタップされていない"
            elif mode == "slayer":
                assert st["attacked"], "攻撃していない"
                assert GUARDIAN in _defns(e, "graveyard", 0), \
                    _defns(e, "graveyard", 0)
                assert DARK_BIG in _defns(e, "graveyard", 1), \
                    _defns(e, "graveyard", 1)
            else:
                assert st["attacked"], "攻撃していない"
                assert GUARDIAN in _defns(e, "graveyard", 0), \
                    _defns(e, "graveyard", 0)
                assert FIRE_BIG in _defns(e, "bz", 1), _defns(e, "bz", 1)
            st["checked"] = True
            return st
        if kind == "charge":
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "main":
            if mode == "summon" and not st["summoned"] \
                    and f"play:{GUARDIAN}" in keys:
                e.answer([keys.index(f"play:{GUARDIAN}")])
                st["summoned"] = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "attack" and d["player"] == 0:
            if mode == "summon" and not st["attacked"]:
                assert f"attack:{GUARDIAN}:player" in keys, keys
                e.answer([keys.index(f"attack:{GUARDIAN}:player")])
                st["attacked"] = True
            elif mode != "summon" and not st["attacked"]:
                target = DARK_BIG if mode == "slayer" else FIRE_BIG
                assert f"attack:{GUARDIAN}:{target}" in keys, keys
                e.answer([keys.index(f"attack:{GUARDIAN}:{target}")])
                st["attacked"] = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "attack":
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "block":
            st["saw_block"] = True
            if "no_block" in keys:
                e.answer([keys.index("no_block")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "choose_shields":
            e.answer(list(range(d["min"])))
        elif kind == "choose_breaker":
            e.answer([keys.index("breaks:99")] if "breaks:99" in keys else [0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
        if st["checked"]:
            return st
    raise AssertionError("照合に到達しなかった")


def test_pilot669_parse():
    assert parse_card(FORM_T1599, TABLES) is not None


def test_pilot669_form_matches_json_schema():
    import json

    import jsonschema
    from pathlib import Path
    schema = json.loads((Path("data") / "schema" / "card.schema.json").read_text())
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(FORM_T1599))
    assert errs == [], [e.message for e in errs]


def test_pilot669_invalid():
    bad = dict(FORM_T1599)
    bad["abilities"] = [
        {"kind": "static", "affects": "self",
         "mod": {"deny": ["nonsense_action"]}},
    ]
    with pytest.raises(Exception):
        parse_card(bad, TABLES)


def test_pilot669_summon_cip_unblockable_untap(rules):
    """召喚で CIP のマナ置き、プレイヤー攻撃でブロックされず、ターンの終わりにアンタップ。"""
    st = _run(rules, "summon")
    assert st["summoned"] and st["attacked"] and not st["saw_block"] \
        and st["checked"]


def test_pilot669_slayer_destroys_battle_winner(rules):
    """闇クリーチャーがいればスレイヤーが付き、負けたバトルの相手も破壊される。"""
    st = _run(rules, "slayer")
    assert st["attacked"] and st["checked"]


def test_pilot669_no_darkness_no_slayer(rules):
    """闇クリーチャーがいなければスレイヤーは付かず、負けた相手は残る。"""
    st = _run(rules, "slayer_control")
    assert st["attacked"] and st["checked"]
