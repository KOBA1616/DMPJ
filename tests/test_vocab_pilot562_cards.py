"""語彙パイロット第562弾の実カード parse テスト（ラウンド596で登録）。

last_shield_trigger 家族:
- dmx26-v01 聖霊龍王 バラディオス: 「このクリーチャーがバトルゾーンに
  出た時、または自分のシールドの最後の１枚がブレイクされた時、
  バトルゾーンにある相手のクリーチャーをすべてタップする。次の相手の
  ターンのはじめに、そのクリーチャーはアンタップされない」
  （break 誘発＋残りシールド0の照合、tap all＋no_untap_next）。
実挙動は proto の踏み台役（T1477 進化元・T001）で固定する。
"""
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402

TABLES = load_tables()
CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

_TAP_ALL = {"op": "tap",
            "select": {"zone": "bz", "owner": "opp",
                       "filter": {"types": ["creature"]},
                       "count": "all"},
            "no_untap_next": True}

FORM_V01 = {
    "id": "dmx26-v01", "name": "聖霊龍王 バラディオス",
    "types": ["creature", "evolution"], "civs": ["light"], "cost": 8,
    "power": 12000, "races": ["エンジェル・コマンド・ドラゴン"],
    "mana": 1, "keywords": ["blocker", "triple_breaker"],
    "evolve_from": {"civs": ["light"], "race_has": "コマンド"},
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [dict(_TAP_ALL)]},
        {"kind": "trigger",
         "when": {"event": "break", "player": "you"},
         "if": {"cmp": [{"count": {"zone": "shield", "owner": "you"}},
                        "==", 0]},
         "effect": [dict(_TAP_ALL)]}],
    "text": ("進化：自分の光のコマンド１体の上に置く。 "
             "ブロッカーT・ブレイカーこのクリーチャーがバトルゾーンに"
             "出た時、または自分のシールドの最後の１枚がブレイクされた時、"
             "バトルゾーンにある相手のクリーチャーをすべてタップする。"
             "次の相手のターンのはじめに、そのクリーチャーは"
             "アンタップされない。"),
}


def test_v01_parse_and_skeleton():
    d = find(CONV, "dmx26-v01")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_V01
    parse_card(d, TABLES)


def test_v01_last_shield_break_taps_all():
    """実カード: 最後の１枚がブレイクされると相手全員がタップする。"""
    rules = full_rules()
    e = scenario.build(rules, {
        "p0": {"bz": ["dmx26-v01"], "shield": ["T001"]},
        "p1": {"bz": ["T001", "T001"], "shield": ["T001"] * 5},
        "seed": 596})
    foes = list(e.bz_tops(1))
    assert len(foes) == 2
    attacked = False
    done = False
    for _ in range(400):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if attacked and len(e.zlist("shield", 0)) == 0 \
                and d["kind"] == "charge":
            done = True
            break
        if d["kind"] == "attack" and d["player"] == 1 \
                and not attacked \
                and any(k.startswith("attack:T001:player")
                        for k in keys):
            e.answer([next(i for i, k in enumerate(keys)
                           if k.startswith("attack:T001:player"))])
            attacked = True
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif d["kind"] == "choose_shields":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert done
    assert [e.s.cards[c].tapped for c in foes] == [True, True]


def test_v01_cip_taps_all():
    """実カード: 進化で出した時も相手全員がタップする。"""
    rules = full_rules()
    e = scenario.build(rules, {
        "p0": {"bz": ["T1477"], "hand": ["dmx26-v01"],
               "mana": ["dmx26-v01"] * 8, "shield": ["T001"] * 5},
        "p1": {"bz": ["T001", "T001"], "shield": ["T001"] * 5},
        "seed": 596})
    foes = list(e.bz_tops(1))
    played = False
    saw_p1_turn = False
    for _ in range(300):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if played and d["player"] == 1:
            saw_p1_turn = True
            break
        if not played and d["kind"] == "main" \
                and "play:dmx26-v01" in keys:
            e.answer([keys.index("play:dmx26-v01")])
            played = True
        elif d["kind"] in ("choose_evo_source", "pay_mana",
                           "choose_cards"):
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert played and saw_p1_turn
    # 次の相手のターンのはじめを過ぎてもタップしたまま（フリーズ）
    assert [e.s.cards[c].tapped for c in foes] == [True, True]
