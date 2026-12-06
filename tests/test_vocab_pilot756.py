"""第756弾: names_of（参照カード群の名前の集合）＋ deny enter_bz。

- T1741 AQC型: 出た時、相手の進化ではないクリーチャーを表向きに
  相手のシールド1つの上に置く（stack_on）。相手は、自身のシールドに
  ある表向きのクリーチャーと同じ名前のクリーチャーを出せない
  （静的 deny を出場元ゾーンごとに列挙し、名前の集合は filter の
  name: {names_of: セレクタ} で引く。第756弾で新設の式）。
- 実挙動: CIP で相手の T001 を表向きにシールドへ重ねた後、相手は
  同名の T001 を召喚できないが、別名の T004 は召喚できる。
- 対照: 重ねる対象が居なければ（CIP が空振り）T001 を召喚できる。
"""
import os

import pytest

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import full_rules  # noqa: E402

TABLES = load_tables()

SHIELD_NAMES = {"zone": "shield", "owner": "opp",
                "filter": {"types": ["creature"], "face_up": True}}


def _deny_static(zone):
    return {"kind": "static",
            "affects": {"zone": zone, "owner": "opp",
                        "filter": {"types": ["creature"],
                                   "name": {"names_of": SHIELD_NAMES}}},
            "mod": {"deny": ["enter_bz"]}}


FORM_DMRP07_002 = {
    "id": "dmrp07-002",
    "name": "Ａ.Ｑ.Ｃ",
    "types": ["creature"],
    "civs": ["light"],
    "cost": 7,
    "power": 8500,
    "races": ["メタリカ", "スペシャルズ"],
    "mana": 1,
    "keywords": ["blocker", "double_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "move",
              "select": {"zone": "bz", "owner": "opp",
                         "filter": {"types": ["creature"],
                                    "evolution": False},
                         "count": 1},
              "to": "shield", "reason": "put", "face_up": True,
              "stack_on": {"zone": "shield", "owner": "opp",
                           "count": 1}}]},
        _deny_static("hand"),
        _deny_static("deck"),
        _deny_static("graveyard"),
        _deny_static("mana"),
        _deny_static("shield"),
    ],
    "source": {"official": "dmrp07-002", "review": "pending"},
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot756_parse(rules):
    parse_card(FORM_DMRP07_002, TABLES)
    # キーワード2件が静的化して 1 trigger + 5 deny static + 2 = 8
    assert len(rules.cards["T1741"].abilities) == 8


def test_pilot756_invalid_forms(rules):
    bad = {"id": "TX756A", "name": "x", "types": ["creature"],
           "civs": ["water"], "cost": 1, "power": 1000,
           "abilities": [
               {"kind": "static",
                "affects": {"zone": "hand", "owner": "opp",
                            "filter": {"types": ["creature"],
                                       "name": {"names_of":
                                                {"zone": "shield",
                                                 "bogus_key": 1}}}},
                "mod": {"deny": ["enter_bz"]}}]}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _setup(rules, opp_bz):
    return scenario.build(rules, {
        "p0": {"deck": ["T002"] * 20, "hand": ["T1741"],
               "mana": ["T004"] * 7, "shield": ["T001"]},
        "p1": {"deck": ["T002"] * 20, "hand": ["T001", "T004"],
               "mana": ["T004", "T001", "T001", "T001"],
               "bz": opp_bz, "shield": ["T002", "T002"]},
        "seed": 5})


def _opp_main_keys(e):
    """相手（p1）の最初の main の選択肢キーを返す。"""
    s = e.s
    for _ in range(300):
        d = e.advance()
        if d is None:
            break
        keys = [o.get("key") for o in d["options"]]
        if d["kind"] == "main" and d["player"] == 1:
            return keys
        if d["kind"] == "main" and d["player"] == 0:
            if "play:T1741" in keys:
                e.answer([keys.index("play:T1741")])
                continue
        if d["kind"] == "pay_mana":
            e.answer([0])
        elif d["kind"] == "yes_no":
            e.answer([keys.index("yes") if "yes" in keys else 0])
        elif d["kind"] == "choose_cards":
            idxs = []
            for j, o in enumerate(d["options"]):
                if ("cid" in o and s.cards[o["cid"]].defn == "T001"
                        and s.cards[o["cid"]].owner == 1
                        and len(idxs) < d["max"]):
                    idxs.append(j)
            if len(idxs) < d["min"]:
                idxs = list(range(d["min"]))
            e.answer(idxs)
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("相手の main に到達しなかった")


def test_pilot756_same_name_blocked(rules):
    e = _setup(rules, ["T001"])
    keys = _opp_main_keys(e)
    s = e.s
    # CIP で T001 が表向きに相手のシールドの上に重なっている
    tops = [s.cards[c] for c in s.zones["shield"][1]
            if s.cards[c].owner == 1 and s.cards[c].top_of < 0]
    assert any(c.defn == "T001" and c.face_up for c in tops)
    assert "play:T001" not in keys        # 同名は出せない
    assert "play:T004" in keys            # 別名は出せる


def test_pilot756_control_no_face_up(rules):
    e = _setup(rules, [])
    keys = _opp_main_keys(e)
    assert "play:T001" in keys            # 表向きが無ければ出せる
