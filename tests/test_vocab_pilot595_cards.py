"""語彙パイロット第595弾の実カード parse テスト（ラウンド629で登録）。

attack_end_trigger 家族:
- dmrp21-002 神ナル機カイ「亜堕無」: 水のコスト４
  スター進化クリーチャー。CIP の数字の条項は partial
  構築済みで、攻撃の終わりの自己退場（may で手札に
  戻す）＋タマシードへの重ね置き（choose で下敷きを
  束縛し move stack_evo、動かす側は ref: bounced）を
  追加して登録した。
実挙動は踏み台の proto（T721 / T001）で固定する。
"""
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()
CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

_CIP = {"kind": "trigger",
        "when": {"event": "move", "to": "bz",
                 "reason": "summon", "subject": "self"},
        "effect": [
            {"op": "choose_number", "as": "n"},
            {"op": "modify",
             "select": {"zone": "hand", "owner": "opp",
                        "filter": {"types": ["spell"],
                                   "cost_le": {"declared": "n"},
                                   "cost_ge": {"declared": "n"}},
                        "count": "all"},
             "mod": {"deny": ["cast"]},
             "duration": "until_next_own_turn_start"},
            {"op": "modify",
             "select": {"zone": "bz", "owner": "opp",
                        "filter": {"types": ["creature"],
                                   "cost_le": {"declared": "n"},
                                   "cost_ge": {"declared": "n"}},
                        "count": "all"},
             "mod": {"deny": ["attack_player", "attack_creature",
                              "block"]},
             "duration": "until_next_own_turn_start"}]}

_ATTACK_END = {"kind": "trigger",
               "when": {"event": "attack_end", "subject": "self"},
               "effect": [
                   {"op": "may", "body": [
                       {"op": "move",
                        "select": {"ref": "self"},
                        "to": "hand", "reason": "return",
                        "as": "bounced"},
                       {"op": "if",
                        "cond": {"exists": {"ref": "bounced"}},
                        "then": [
                            {"op": "may", "body": [
                                {"op": "choose",
                                 "select": {"zone": "bz",
                                            "owner": "you",
                                            "filter": {
                                                "types": ["tamaseed"],
                                                "tapped": False},
                                            "count": 1},
                                 "as": "base"},
                                {"op": "move",
                                 "select": {"ref": "bounced"},
                                 "to": "bz", "reason": "put",
                                 "stack_evo": True,
                                 "evo_source": {"ref": "base"}}]}]}]}]}

FORM = {
    "id": "dmrp21-002", "name": "神ナル機カイ「亜堕無」",
    "types": ["creature", "evolution"], "civs": ["water"],
    "cost": 4, "power": 5000,
    "races": ["アダムユニット", "デモニオ", "鬼レクスターズ"],
    "mana": 1, "star": True,
    "evolve_from": {"any_of": [{"race_has": "レクスターズ"},
                               {"civs": ["water"]}]},
    "keywords": ["blocker"],
    "text": ("スター進化：レクスターズまたは水のクリーチャー"
             "１体の上に置く。\nブロッカー\n"
             "このクリーチャーが召喚によって出た時、数字を１つ言う。"
             "次の自分のターンのはじめまで、相手はその数字と同じ"
             "コストを持つ呪文を唱えられず、同じコストを持つ相手の"
             "クリーチャーは攻撃もブロックもできない。\n"
             "このクリーチャーの攻撃の終わりに、このクリーチャーを"
             "手札に戻してもよい。そうしたら、このクリーチャーを"
             "自分のアンタップしているタマシード１枚の上に"
             "置いてもよい。"),
    "abilities": [_CIP, _ATTACK_END],
}


def test_002_registered_form():
    d = find(CONV, "dmrp21-002")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    parse_card(d, TABLES)


def test_002_not_registered_anywhere_else():
    from tests._conv_cache import all_cards
    for name in ("real.yaml", "real_vocab.yaml", "real_zone.yaml"):
        p = CONV.parent / name
        ids = [c["id"] for c in all_cards(p)]
        assert "dmrp21-002" not in ids, name


def _cid(e, defn, p=0):
    for c in e.zlist("bz", p) + e.zlist("hand", p):
        if e.s.cards[c].defn == defn \
                and e.s.cards[c].controller == p:
            return c
    return None


def _run(bounce, place, with_seed=True):
    rules = full_rules()
    bz = ["dmrp21-002"] + (["T721"] if with_seed else [])
    e = setup(rules,
              {"bz": bz, "shield": ["T001"] * 5,
               "mana": ["T001"] * 3},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    attacked = False
    yes_no_count = 0
    for _ in range(800):
        d = e.advance()
        assert d is not None
        if d["kind"] == "charge" and d["player"] == 1:
            return e, yes_no_count
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "attack" and d["player"] == 0 \
                and not attacked \
                and "attack:dmrp21-002:player" in keys:
            e.answer([keys.index("attack:dmrp21-002:player")])
            attacked = True
        elif d["kind"] == "yes_no" and d["player"] == 0:
            yes_no_count += 1
            want = bounce if yes_no_count == 1 else place
            e.answer([keys.index("yes" if want else "no")])
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("相手の charge に到達しなかった")


def test_002_bounce_and_stack_on_tamaseed():
    """実カード: 攻撃の終わりに戻してタマシード（T721）
    の上に置くと、下敷きにして場に戻る。"""
    e, yn = _run(bounce=True, place=True)
    assert yn == 2
    top = _cid(e, "dmrp21-002")
    seed = _cid(e, "T721")
    assert e.s.cards[top].zone == "bz"
    assert e.s.cards[top].under == [seed]
    assert e.s.cards[seed].top_of == top


def test_002_decline_bounce_stays():
    """実カード・対照: 戻すことを断れば場に残る。"""
    e, yn = _run(bounce=False, place=True)
    assert yn == 1
    top = _cid(e, "dmrp21-002")
    assert e.s.cards[top].zone == "bz"
    assert e.s.cards[top].under == []


def test_002_bounce_only_goes_to_hand():
    """実カード・対照: 戻すが重ね置きを断れば手札に
    残る。"""
    e, yn = _run(bounce=True, place=False)
    assert yn == 2
    top = _cid(e, "dmrp21-002")
    assert e.s.cards[top].zone == "hand"
