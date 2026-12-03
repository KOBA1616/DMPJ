"""第514弾 hand_shield_recycle: 手札とシールドの入れ替え。

T1385 = サイキック・ユー型（呪文）。形は2段とも
トリック・クラッカー（dm10-020）の確立形:
may [move {zone: hand, count: 1} to shield
reason: charge, as: added] の後、if {exists:
{ref: added}} で「そうした場合」の後段
（move {zone: shield, count: 1} to hand
reason: return）を続ける。reason: return の
移動はブレイク処理を通らないので「その
シールドの S・トリガー能力は使えない」は
形そのもので満たされる。後段（相手側）は
choose {zone: hand, owner: opp, look: true}
で相手の手札を見て1枚選び、同じ may＋exists
の型で持ち主のシールドゾーンへ加え、相手の
シールドを1枚（選ぶのは使用者）手札に加える。

Vチャロン（dm26sd1-f004）は差し戻し:
「選んだプレイヤーは自身の手札／シールドを
すべて好きな順序で山札の下に置く」は、
並び順の決定者が選ばれたプレイヤー自身で
なければならないが、move の order: choose は
効果の使用者（env["you"]）にしか諮問できない
（ops.py の op_move）。choose_player＋{var:}
参照と draw の {var:} 枚数そろえ自体は
第192弾／サイクロン・パニックで確立済みだが、
順序の帰属が原文とずれるため本弾では扱わない。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import proto_card  # noqa: E402
from tests.test_vocab_pilot513 import _settle_to_main  # noqa: E402

TABLES = load_tables()
R_CARD = proto_card("T1385")

SPELL = [
    {"op": "may", "body": [
        {"op": "move", "select": {"zone": "hand", "owner": "you", "count": 1},
         "to": "shield", "reason": "charge", "as": "added"}]},
    {"op": "if", "cond": {"exists": {"ref": "added"}},
     "then": [{"op": "move",
               "select": {"zone": "shield", "owner": "you", "count": 1},
               "to": "hand", "reason": "return"}]},
    {"op": "choose",
     "select": {"zone": "hand", "owner": "opp", "count": 1, "look": True},
     "as": "picked"},
    {"op": "may", "body": [
        {"op": "move", "select": {"ref": "picked", "count": 1},
         "to": "shield", "reason": "charge", "as": "added2"}]},
    {"op": "if", "cond": {"exists": {"ref": "added2"}},
     "then": [{"op": "move",
               "select": {"zone": "shield", "owner": "opp", "count": 1},
               "to": "hand", "reason": "return"}]},
]


def _raw(**kw):
    d = {"id": "TX", "name": "試験", "types": ["spell"], "civs": ["water"],
         "cost": 5, "mana": 1, "keywords": ["s_trigger"],
         "spell": copy.deepcopy(SPELL), "text": "x"}
    d.update(kw)
    return d


def test_parse():
    d = parse_card(_raw(), TABLES)
    assert d.spell == SPELL
    assert R_CARD["spell"] == SPELL


def test_bad_forms():
    bad = _raw()
    bad["spell"][1]["cond"] = {"exists": {"ref2": "added"}}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad2 = _raw()
    bad2["spell"][0]["body"][0]["to"] = "nowhere"
    with pytest.raises(DefError):
        parse_card(bad2, TABLES)
    bad3 = _raw()
    bad3["spell"][2]["select"]["bogus"] = 1
    with pytest.raises(DefError):
        parse_card(bad3, TABLES)


def _resolve(e, d, plan, limit=60):
    """呪文の解決を plan で駆動する。

    plan のキー: may1/may2 は yes/no の希望、add は自手札から
    シールド化する札、take は自シールドから手札に加える札、
    pick は相手の手札から選ぶ札、otake は相手のシールドから
    手札に加える札。選択の割り当ては選択肢のカードのゾーンと
    持ち主で決める（候補が1枚だけの選択は自動で進み、決定が
    出ないこともある）。
    """
    steps = []
    for _ in range(limit):
        if d is None:
            break
        kind = d["kind"]
        if kind in ("main", "attack", "charge", "result"):
            break
        if kind == "yes_no":
            which = "may1" if "may1" not in steps else "may2"
            steps.append(which)
            keys = [o["key"] for o in d["options"]]
            want = "yes" if plan.get(which, True) else "no"
            e.answer([keys.index(want)])
        elif kind == "pay_mana":
            e.answer([0])
        else:
            opts = d["options"]
            c0 = e.s.cards[opts[0]["cid"]]
            if c0.zone == "hand" and c0.owner == 0:
                slot = "add"
            elif c0.zone == "hand":
                slot = "pick"
            elif c0.zone == "shield" and c0.owner == 0:
                slot = "take"
            else:
                slot = "otake"
            steps.append(slot)
            want = plan[slot]
            hit = [i for i, o in enumerate(opts)
                   if e.cdef(o["cid"]).id == want]
            assert hit, (slot, want, [(o["cid"], e.cdef(o["cid"]).id)
                                      for o in opts])
            e.answer(hit[:max(d.get("min", 1), 1)])
        d = e.advance()
    return steps


def _cast(spec, plan):
    from dmsim.cards.defs import load_rules
    e = scenario.build(load_rules(), spec)
    d = _settle_to_main(e)
    keys = [o["key"] for o in d["options"]]
    key = next(k for k in keys if k.startswith("play:T1385"))
    e.answer([keys.index(key)])
    steps = _resolve(e, e.advance(), plan)
    return e, steps


def _ids(e, zone, player):
    return [e.cdef(c).id for c in e.s.zones[zone][player]]


def test_recycle_both_sides():
    spec = {"p0": {"hand": ["T1385", "T079"], "mana": ["T079"] * 5,
                   "shield": ["T001"], "bz": ["T079"]},
            "p1": {"hand": ["T005"], "shield": ["T025"], "bz": ["T001"]},
            "seed": 21}
    e, steps = _cast(spec, {"add": "T079", "take": "T001",
                            "pick": "T005", "otake": "T025"})
    assert _ids(e, "hand", 0) == ["T001"]         # 自シールドが手札へ
    assert _ids(e, "shield", 0) == ["T079"]       # 自手札が新シールドへ
    assert _ids(e, "hand", 1) == ["T025"]         # 相手シールドが相手の手札へ
    assert _ids(e, "shield", 1) == ["T005"]       # 相手の手札が新シールドへ
    assert _ids(e, "graveyard", 0) == ["T1385"]   # 呪文は墓地へ


def test_decline_both_mays():
    spec = {"p0": {"hand": ["T1385", "T079"], "mana": ["T079"] * 5,
                   "shield": ["T001"], "bz": ["T079"]},
            "p1": {"hand": ["T005"], "shield": ["T025"], "bz": ["T001"]},
            "seed": 22}
    e, steps = _cast(spec, {"may1": False, "may2": False,
                            "pick": "T005"})
    assert _ids(e, "hand", 0) == ["T079"]         # 変化なし
    assert sorted(_ids(e, "shield", 0)) == ["T001"]
    assert _ids(e, "hand", 1) == ["T005"]
    assert _ids(e, "shield", 1) == ["T025"]
    assert "take" not in steps and "otake" not in steps


def test_added_shield_itself_can_be_taken_back():
    # 加えたばかりのシールドも「自分のシールド」として選べる
    spec = {"p0": {"hand": ["T1385", "T079"], "mana": ["T079"] * 5,
                   "shield": ["T001"], "bz": ["T079"]},
            "p1": {"hand": ["T005"], "shield": ["T025"], "bz": ["T001"]},
            "seed": 23}
    e, steps = _cast(spec, {"add": "T079", "take": "T079",
                            "pick": "T005", "otake": "T025"})
    assert _ids(e, "hand", 0) == ["T079"]         # 加えた札がそのまま手札へ
    assert _ids(e, "shield", 0) == ["T001"]
