"""語彙パイロット第596弾: trigger_when_entered_without_tapping_mana
（相手のターン中、相手のクリーチャーがマナゾーンのカードを
タップせずに出た時、そのクリーチャーを破壊する、pure 1件）。

新規語彙なし。部品はすべて確立済み:
- 「マナゾーンのカードをタップせずに出た」は when の
  unpaid: true（第345弾で新設、第353弾で相手ターン中＋
  subject filter の形が確立。dm26ex2-022 の登録形は
  「コストを支払わずに出た時」を同じ unpaid で判定）。
  unpaid はコストを支払わずに出た場合と、効果で出された
  （reason が summon でない）場合の両方に立つ（第257弾）。
- 「相手のターン中」は誘発の if {is_turn: opp}。
- 対象は移動したクリーチャー自身なので destroy
  {select: {ref: event.subject}}（dm26ex2-022 と同形）。
- ツインパクト呪文面「パワーの合計が9000以下になるよう
  ２体まで選び、破壊する」は destroy の select に
  count: 2 + up_to: true + total_power_le: 9000
  （dm25ex3-042 の total_cost_le 版と同型。合計制限つき
  選択は1枚ずつ反復諮問される）。
残っていた dm23bd6-005 は partial に能力が未構築で、
クリーチャー面の誘発だけが gap として残ったドリフト。
呪文面は既存の select 形で表せる。
- T1516 アカシック・A型: dm23bd6-005 と同形。
踏み台: dm22rp1-002 ラクリマ・クロウラー（ターン終わりに
無償で出る実カード。第353弾の検証系譜）/ T241（コスト5
呪文。ラクリマの出場条件）/ T1202（パワー5000役）/
T242（パワー3000役）/ T001・T009（マナ・山札役）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.base.workspace import load_rules  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402

TABLES = load_tables()


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def setup(rules, p0, p1):
    """実カード（dm22rp1-002）を使うため conftest の setup
    （DMSIM_SKIP_CONVERTED を立てる）ではなく scenario.build
    を直接包む（第353弾以降の作法）。"""
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})

TEXT_1516 = ("T1516 アカシック・A型: 相手のターン中、相手の"
             "クリーチャーがマナゾーンのカードをタップせずに"
             "出た時、そのクリーチャーを破壊する。 ／ "
             "「アサルト！やっちまいな！」型: S・トリガー / "
             "各相手のクリーチャーを、相手１人につきパワーの"
             "合計が9000以下になるよう、それぞれ２体まで選び、"
             "破壊する。")

_TRIG = {"kind": "trigger",
         "when": {"event": "move", "to": "bz",
                  "subject": {"owner": "opp",
                              "filter": {"types": ["creature"]}},
                  "unpaid": True},
         "if": {"is_turn": "opp"},
         "effect": [{"op": "destroy",
                     "select": {"ref": "event.subject"}}]}

_SPELL = [{"op": "destroy",
           "select": {"zone": "bz", "owner": "opp",
                      "filter": {"types": ["creature"]},
                      "count": 2, "up_to": True,
                      "total_power_le": 9000}}]

FORM_1516 = {
    "id": "T1516",
    "name": "T1516 アカシック・A型 /「アサルト！やっちまいな！」型",
    "faces": [
        {"name": "T1516 アカシック・A型",
         "types": ["creature"], "civs": ["fire"], "cost": 4,
         "power": 3000,
         "races": ["アーマード・ワイバーン", "ヒューマノイド"],
         "abilities": [_TRIG]},
        {"name": "「アサルト！やっちまいな！」型",
         "types": ["spell"], "civs": ["fire"], "cost": 7,
         "keywords": ["s_trigger"], "spell": _SPELL},
    ],
    "mana": 1,
    "text": TEXT_1516,
}


def test_pilot596_parse_and_skeleton():
    d = find(PROTO, "T1516")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1516
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _drive_lacrima(e):
    """p1 が T241 を唱え、ターン終わりにラクリマ・
    クロウラー（dm22rp1-002）が無償で出るまで進め、
    p0 の2回目の charge で止める（第353弾の駆動）。"""
    p0_charges = 0
    for _ in range(900):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "charge" and d["player"] == 0:
            p0_charges += 1
            if p0_charges >= 2:
                return
        if d["kind"] == "main" and d["player"] == 1 \
                and "play:T241" in keys:
            e.answer([keys.index("play:T241")])
        elif d["kind"] == "yes_no":
            e.answer([keys.index("yes")])
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("p0 の2回目の charge に到達しなかった")


def test_pilot596_unpaid_entry_destroyed(rules):
    """相手のターン終わりに無償で出たラクリマ・クロウラーは
    T1516 の誘発で破壊され、相手の墓地に置かれる。"""
    e = setup(rules,
              {"bz": ["T1516"], "mana": ["T001"],
               "shield": ["T001"] * 5},
              {"hand": ["dm22rp1-002", "T241"],
               "mana": ["T009"] * 5, "shield": ["T001"] * 5})
    _drive_lacrima(e)
    assert "dm22rp1-002" in _defns(e, "graveyard", 1)
    assert "dm22rp1-002" not in _defns(e, "bz", 1)
    assert "T1516" in _defns(e, "bz", 0)


def test_pilot596_paid_entry_not_destroyed(rules):
    """対照: 相手がコストを支払って召喚したクリーチャーは
    破壊されない。"""
    e = setup(rules,
              {"bz": ["T1516"], "mana": ["T001"],
               "shield": ["T001"] * 5},
              {"hand": ["T001"], "mana": ["T001"] * 3,
               "shield": ["T001"] * 5})
    p0_charges = 0
    played = False
    for _ in range(900):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "charge" and d["player"] == 0:
            p0_charges += 1
            if p0_charges >= 2:
                break
        if d["kind"] == "main" and d["player"] == 1 \
                and not played and "play:T001" in keys:
            e.answer([keys.index("play:T001")])
            played = True
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    else:
        raise AssertionError("p0 の2回目の charge に到達しなかった")
    assert played
    assert "T001" in [e.s.cards[c].defn for c in e.bz_tops(1)]


def test_pilot596_spell_face_total_power(rules):
    """呪文面: パワー5000を先に選ぶと残り予算は4000に
    なり、もう1体の5000は選べず3000だけが選べる。
    選んだ2体が破壊され、残りの5000は場に残る。"""
    e = setup(rules,
              {"hand": ["T1516"],
               "mana": ["T1516"] + ["T001"] * 6,
               "shield": ["T001"] * 5},
              {"bz": ["T1202", "T1202", "T242"],
               "shield": ["T001"] * 5})
    played = False
    picks = []
    for _ in range(900):
        d = e.advance()
        assert d is not None
        if d["kind"] == "charge" and d["player"] == 1 and played:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d["player"] == 0 \
                and not played and "play:T1516:1" in keys:
            e.answer([keys.index("play:T1516:1")])
            played = True
        elif d["kind"] == "choose_cards" and d["player"] == 0:
            by_defn = {}
            for i, o in enumerate(d["options"]):
                if o.get("cid") is not None:
                    by_defn.setdefault(
                        e.s.cards[o["cid"]].defn, []).append(i)
            if not picks:
                assert "T1202" in by_defn, keys
                e.answer(by_defn["T1202"][:1])
                picks.append("T1202")
            else:
                # 残り予算4000: パワー5000は候補に出ない
                assert "T1202" not in by_defn, keys
                assert "T242" in by_defn, keys
                e.answer(by_defn["T242"][:1])
                picks.append("T242")
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    else:
        raise AssertionError("相手の charge に到達しなかった")
    assert picks == ["T1202", "T242"]
    assert _defns(e, "graveyard", 1) == ["T1202", "T242"]
    assert [e.s.cards[c].defn for c in e.bz_tops(1)] == ["T1202"]
