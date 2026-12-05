"""語彙パイロット第583弾の実カード parse テスト（ラウンド617で登録）。

highest_power_condition 家族:
- dm26rp1-021 武神のF オルメガス: ハイパー面の
  「自分のターンの終わりに、自分のクリーチャーのパワーが
  一番大きければ、カードを２枚引く」。解放は Zラッシュ、
  ハイパー時限定の静的3件と出場時 modify は partial の
  骨格のまま。
実挙動は踏み台の proto（T001 / T068）で固定する。
登録形の text は partial の原文（面1の全文）がそのまま
残った形。
"""
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()
CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

_MAX_YOU = {"max_power": {"zone": "bz", "owner": "you",
                          "filter": {"types": ["creature"]}}}

FORM = {
    "id": "dm26rp1-021", "name": "武神のF オルメガス",
    "types": ["creature"], "civs": ["nature"], "cost": 4,
    "power": 4000, "races": ["ゴッド", "超化獣"], "mana": 1,
    "keywords": ["z_rush"],
    "text": ("マッハファイター（このクリーチャーは、出た"
             "ターンの間、タップまたはアンタップしている"
             "クリーチャーを攻撃できる）\n"
             "このクリーチャーは、このクリーチャーより"
             "パワーが小さいクリーチャーにブロックされない。\n"
             "Zラッシュ（シールドが離れたら、次の自分の"
             "ターンのはじめまで、このクリーチャーの"
             "ハイパーモードを解放する）"),
    "abilities": [
        {"kind": "static", "affects": "self",
         "mod": {"power": 8000}, "if": {"hyper": True}},
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "modify", "select": {"ref": "self"},
              "mod": {"allow": [{"action": "attack_creature",
                                 "other": {"tapped": False}}]},
              "duration": "end_of_turn"}]},
        {"kind": "static", "affects": "self",
         "mod": {"grant": ["triple_breaker"]},
         "if": {"hyper": True}},
        {"kind": "static", "affects": "self",
         "if": {"hyper": True},
         "mod": {"deny": [{"action": "be_blocked",
                           "other": {"power_le":
                                     {"sum": [{"power_of": "self"},
                                              -1]}}}]}},
        {"kind": "trigger",
         "when": {"event": "turn_end", "player": "you"},
         "if": {"all": [
             {"hyper": True},
             {"cmp": [_MAX_YOU, ">",
                      {"max_power": {"zone": "bz", "owner": "opp",
                                     "filter": {"types": ["creature"]}}}]},
             {"cmp": [{"count": {"zone": "bz", "owner": "any",
                                 "filter": {"types": ["creature"],
                                            "power_ge": _MAX_YOU}}},
                      "==", 1]}]},
         "effect": [{"op": "draw", "count": 2}]}],
}


def test_021_registered_form():
    d = find(CONV, "dm26rp1-021")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    parse_card(d, TABLES)


def test_021_not_registered_anywhere_else():
    from tests._conv_cache import all_cards
    for name in ("real.yaml", "real_vocab.yaml", "real_zone.yaml"):
        p = CONV.parent / name
        ids = [c["id"] for c in all_cards(p)]
        assert "dm26rp1-021" not in ids, name


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)
            if e.s.cards[c].controller == p]


def _run(rules, own_bz, foe_bz, attack):
    e = setup(rules,
              {"bz": own_bz, "mana": ["T001"] * 3,
               "shield": ["T001"] * 5},
              {"bz": foe_bz, "shield": ["T001"] * 5},
              filler="T001", deck_size=10)
    attacked = False
    first = True
    for _ in range(600):
        d = e.advance()
        assert d is not None
        if d["kind"] == "charge" and d["player"] == 1 and not first:
            return e, attacked
        first = False
        keys = [o["key"] for o in d["options"]]
        if attack and not attacked and d["kind"] == "attack" \
                and "attack:dm26rp1-021:player" in keys:
            e.answer([keys.index("attack:dm26rp1-021:player")])
            attacked = True
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif d["kind"] == "yes_no" and d["player"] == 0:
            e.answer([keys.index("yes")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("相手の charge に到達しなかった")


def test_021_break_releases_hyper_and_draws():
    """実カード: 相手プレイヤーを攻撃してシールドを
    ブレイクすると Zラッシュでハイパーが解放され、
    自分のターンの終わりに２枚引く。"""
    rules = full_rules()
    e, attacked = _run(rules, ["dm26rp1-021", "T001"], ["T068"],
                       attack=True)
    assert attacked
    assert _defns(e, "hand", 0) == ["T001", "T001"]
    assert len(e.zlist("deck", 0)) == 8


def test_021_no_draw_without_hyper():
    """実カード対照: 攻撃しなければハイパーは解放されず、
    4000 で最大でも引かない。"""
    rules = full_rules()
    e, attacked = _run(rules, ["dm26rp1-021"], ["T001"],
                       attack=False)
    assert not attacked
    assert _defns(e, "hand", 0) == []
    assert len(e.zlist("deck", 0)) == 10
