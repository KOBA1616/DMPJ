"""第748弾パイロット: opponent_choice_branch（相手が自分のクリーチャーかマナのカードかを選ぶ）。

実カード dm23rp1-044 破壊兵タクヤ:
「相手がこのターンで2枚目以降のカードをマナゾーンに置いた時、相手は
自身のクリーチャー1体または自身のマナゾーンにあるカードを1枚選び、
墓地に置く」

形: 新語彙なし。
- 誘発条件は確立形: when {event: move, to: mana, subject: {owner: opp},
  ord: {kind: mana_put, ge: 2}}（第397弾・dmrp06-027 の自分のマナ置きを
  相手側にしたもの。ord は置いた本人の通算で数える）。
- 効果側の選択は、バトルゾーン側はクリーチャーのみ・マナ側は全カード
  という、ゾーンで条件の違う単一選択で、そのままの selector では
  表せない。may の player: opp で「クリーチャーを選ぶ（本文）／
  マナのカードを選ぶ（else）」の二択に分け、各側の選択は chooser: opp
  の move とする。到達可能な結果の集合（相手のクリーチャー1体か
  マナのカード1枚が墓地に行く）は原文と一致する。効果は必須なので
  may の二分岐のどちらでも必ず1枚が墓地に行く形にしてある。

T1732 破壊兵タクヤ型で検証する。ord はターン内の通算なので、
チャージだけでは1ターンに2枚目へ届かない。相手のターンに
「チャージ（1枚目）＋ T002 の CIP のマナ置き（2枚目）」で発火させる
（第397弾系 test_vocab_hist_counters の T238 と同じ立て方）:
(1) チャージせず T002 を1体出すだけ（1枚目）では誘発しない（対照）。
(2) 2枚目で誘発し、クリーチャーを選べばそれが墓地へ。
(3) 2枚目で誘発し、マナのカードを選べばそれが墓地へ。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402

TABLES = load_tables()

_ABILITY = {
    "kind": "trigger",
    "when": {"event": "move", "to": "mana",
             "subject": {"owner": "opp"},
             "ord": {"kind": "mana_put", "ge": 2}},
    "effect": [
        {"op": "may", "player": "opp", "label": "自身のクリーチャーを選ぶ",
         "body": [
             {"op": "move",
              "select": {"zone": "bz", "owner": "opp", "chooser": "opp",
                         "filter": {"types": ["creature"]}, "count": 1},
              "to": "graveyard", "reason": "put"}],
         "else": [
             {"op": "move",
              "select": {"zone": "mana", "owner": "opp", "chooser": "opp",
                         "count": 1},
              "to": "graveyard", "reason": "put"}]},
    ],
}

FORM_DM23RP1_044 = {
    "id": "dm23rp1-044",
    "name": "破壊兵タクヤ",
    "types": ["creature"],
    "civs": ["fire"],
    "cost": 3,
    "power": 3000,
    "races": ["ヒューマノイド"],
    "mana": 1,
    "text": "相手がこのターンで２枚目以降のカードをマナゾーンに置いた時、相手は自身のクリーチャー１体または自身のマナゾーンにあるカードを１枚選び、墓地に置く。",
    "abilities": [_ABILITY],
    "source": {"official": "dm23rp1-044", "review": "pending"},
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot748_parse():
    parse_card(copy.deepcopy(FORM_DM23RP1_044), TABLES)
    parse_card(find(PROTO, "T1732"), TABLES)


def test_pilot748_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_DM23RP1_044)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot748_invalid_forms():
    bad = copy.deepcopy(FORM_DM23RP1_044)
    bad["abilities"][0]["effect"][0]["body"][0]["select"]["zone"] = "moon"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_DM23RP1_044)
    bad["abilities"][0]["when"]["ord"]["kind"] = "moon_put"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _drive(e, charge_first, summons, may_answer=None, pick_defn=None):
    """相手（p1）のターンに、チャージ（任意）＋ T002 の召喚をさせて流す。

    T002 の CIP が山札の上1枚をマナゾーンに置く。チャージを先にすれば
    それが1枚目、CIP が2枚目になって誘発する。誘発が解決したら
    （may に答えたら）相手のターンが終わるまで進めて止める。
    """
    s = e.s
    charged = False
    summoned = 0
    may_done = False
    for _ in range(600):
        d = e.advance()
        if d is None or s.result is not None:
            return
        kind = d["kind"]
        opts = d["options"]
        keys = [o["key"] for o in opts]
        if kind == "charge" and d["player"] == 1 and charge_first \
                and not charged:
            hit = [i for i, k in enumerate(keys) if k == "charge:T001"] \
                or [i for i, k in enumerate(keys) if k.startswith("charge:")]
            if hit:
                charged = True
                e.answer([hit[0]])
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif kind == "main" and d["player"] == 1 and summoned < summons \
                and "play:T002" in keys:
            summoned += 1
            e.answer([keys.index("play:T002")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "yes_no" and may_answer is not None and not may_done:
            may_done = True
            e.answer([keys.index(may_answer)])
        elif kind == "choose_cards" and pick_defn:
            idxs = []
            for i, o in enumerate(opts):
                if "cid" in o and e.s.cards[o["cid"]].defn == pick_defn \
                        and len(idxs) < d["max"]:
                    idxs.append(i)
            if len(idxs) < d["min"]:
                idxs = list(range(d["min"]))
            e.answer(idxs)
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if may_done and s.active == 0:
            return
        if may_answer is None and summoned >= summons and s.turn >= 5:
            return


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.s.zones[zone][p]]


def _bz(e, p):
    return [e.s.cards[c].defn for c in e.s.zones["bz"][0]
            if e.s.cards[c].owner == p]


def _setup(rules):
    return scenario.build(rules, {
        "p0": {"bz": ["T1732"], "deck": ["T001"] * 20,
               "shield": ["T001"] * 3},
        "p1": {"hand": ["T002", "T001"], "bz": ["T004"],
               "mana": ["T001"] * 4,
               "deck": ["T001"] * 20, "shield": ["T001"] * 3},
        "seed": 5})


def test_pilot748_first_mana_put_no_trigger(rules):
    e = _setup(rules)
    _drive(e, charge_first=False, summons=1)
    assert len(_defns(e, "mana", 1)) == 5          # CIP で1枚置けている
    assert _defns(e, "graveyard", 1) == []         # 1枚目では誘発しない
    assert _bz(e, 1) == ["T004", "T002"]


def test_pilot748_second_put_choose_creature(rules):
    e = _setup(rules)
    _drive(e, charge_first=True, summons=1, may_answer="yes", pick_defn="T004")
    assert _bz(e, 1) == ["T002"]                   # 選んだクリーチャーが墓地へ
    assert _defns(e, "graveyard", 1) == ["T004"]
    assert len(_defns(e, "mana", 1)) == 6          # マナはそのまま


def test_pilot748_second_put_choose_mana_card(rules):
    e = _setup(rules)
    _drive(e, charge_first=True, summons=1, may_answer="no", pick_defn="T001")
    assert _bz(e, 1) == ["T004", "T002"]            # クリーチャーは残る
    assert _defns(e, "graveyard", 1) == ["T001"]   # 選んだマナのカードが墓地へ
    assert len(_defns(e, "mana", 1)) == 5
