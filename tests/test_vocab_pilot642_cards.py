"""第642弾 attacker_cost_reference_put の実カードテスト。
dm24ex3-rp1dm1《蒼き王道 ドギラゴン超》の登録形照合と実挙動。
プロトテスト（tests/test_vocab_pilot642.py）とは別 invocation
で実行すること。登録形は提出形と一致（source.aliases 3件は
dm24ex3-rp1dmsec1／dm24rp1-dm1／dm24rp1-secdm1）。
実挙動は T1567 型と同形で、実カードで次を確認する。
- ハイパー解放後、多色クリーチャーの攻撃時にコストの小さい
  クリーチャーをマナから出せる
- ハイパーでなければ出せない／単色の攻撃では発火しない
- マナに小さいクリーチャーがいない時は出ない
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = __import__("pathlib").Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REAL_Y = ROOT / "data" / "cards" / "real.yaml"

TABLES = load_tables()

CARD = "dm24ex3-rp1dm1"

TEXT_DM1 = ("W・ブレイカー\nこのクリーチャーが出た時、相手の"
            "クリーチャーを１体選び、持ち主のマナゾーンに置く。\n"
            "ハイパー化：自分の他のクリーチャーを１体タップする。"
            "（自分のメインステップ中に、ハイパーモードを解放できる。"
            "ハイパーモードは次の自分のターンのはじめまで続く）")

FORM_DM1 = {
    "id": CARD, "name": "蒼き王道 ドギラゴン超",
    "types": ["creature"], "civs": ["fire", "nature"],
    "cost": 6, "power": 6000,
    "races": ["メガ・コマンド・ドラゴン", "超化獣"],
    "mana": 1, "keywords": ["double_breaker"], "hyper": True,
    "text": TEXT_DM1,
    "abilities": [
        {"kind": "static", "affects": "self",
         "mod": {"power": 7000}, "if": {"hyper": True}},
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [{"op": "move",
                     "select": {"zone": "bz", "owner": "opp", "count": 1,
                                "filter": {"types": ["creature"]}},
                     "to": "mana", "reason": "put"}]},
        {"kind": "static", "affects": "self",
         "mod": {"grant": ["triple_breaker"]}, "if": {"hyper": True}},
        {"kind": "static",
         "affects": {"zone": "bz", "owner": "you", "count": "all",
                     "filter": {"types": ["creature"]}},
         "mod": {"grant": ["speed_attacker"]}, "if": {"hyper": True}},
        {"kind": "trigger", "if": {"hyper": True},
         "when": {"event": "attack",
                  "subject": {"owner": "you",
                              "filter": {"multicolor": True,
                                         "types": ["creature"]}}},
         "effect": [{"op": "may",
                     "body": [{"op": "move",
                               "select": {"zone": "mana", "owner": "you",
                                          "filter": {"types": ["creature"],
                                                     "cost_le": {"sum": [
                                                         {"cost_of": {"ref": "event.subject"}},
                                                         -1]}},
                                          "count": 1},
                               "to": "bz", "reason": "put"}]}]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot642_cards_parse(rules):
    d = find(CONV, CARD)
    assert {k: v for k, v in d.items() if k != "source"} == FORM_DM1
    assert d["source"]["aliases"] == ["dm24ex3-rp1dmsec1", "dm24rp1-dm1",
                                      "dm24rp1-secdm1"]
    parse_card(d, TABLES)
    assert find(REAL_Y, CARD) is None


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _in_zone(e, zone, player, defn):
    return any(e.s.cards[c].defn == defn
               for c in e.zlist(zone, player))


def _drive(e, attack_plan=(), stop=None, release_hyper=False,
           limit=600):
    state = {"attacked": 0, "released": False, "may_asked": 0}
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if release_hyper and not state["released"] \
                and kind == "main" and d.get("player") == 0 \
                and e.s.turn == 1 and f"hyper:{CARD}" in keys:
            state["released"] = True
            e.answer([keys.index(f"hyper:{CARD}")])
        elif kind == "attack" and state["attacked"] < len(attack_plan):
            p, atk, tgt = attack_plan[state["attacked"]]
            if d.get("player") == p:
                want = f"attack:{atk}:{tgt}"
                if want in keys:
                    e.answer([keys.index(want)])
                    state["attacked"] += 1
                elif "pass" in keys:
                    e.answer([keys.index("pass")])
                else:
                    e.answer(list(range(d.get("min", 0))))
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif kind == "yes_no":
            state["may_asked"] += 1
            e.answer([keys.index("yes")])
        elif kind == "choose_cards":
            idx = next((i for i, k in enumerate(keys)
                        if "T002" in k), 0)
            e.answer([idx])
        elif kind == "choose_shields":
            e.answer([0])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind in ("charge", "main"):
            e.answer([keys.index("pass")] if "pass" in keys else [0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop and stop(e):
            break
    return state


def _setup(e_rules, own_bz, own_mana, opp_bz=("T001",)):
    e = setup(e_rules,
              {"bz": own_bz, "mana": own_mana,
               "shield": ["T001"] * 5},
              {"bz": list(opp_bz), "shield": ["T001"] * 5},
              filler="T001")
    for defn in own_bz:
        e.s.cards[_bz_cid(e, 0, defn)].entered_turn = -1
    return e


def test_pilot642_cards_hyper_multicolor_attack_puts(rules):
    """実カード: ハイパー解放後、多色の攻撃時にマナから出せる。"""
    e = _setup(rules, [CARD, "T133", "T002"], ["T004", "T143"])
    st = _drive(e, attack_plan=((0, "T133", "player"),),
                stop=lambda e: _in_zone(e, "bz", 0, "T004"),
                release_hyper=True)
    assert st["released"]
    assert st["attacked"] == 1
    assert st["may_asked"] == 1
    assert _in_zone(e, "bz", 0, "T004")
    assert _in_zone(e, "mana", 0, "T143")
    assert e.chars_ro(_bz_cid(e, 0, CARD))["power"] == 13000


def test_pilot642_cards_no_hyper_no_put(rules):
    """実カード: ハイパーでなければ出せない。"""
    e = _setup(rules, [CARD, "T133", "T002"], ["T004"])
    st = _drive(e, attack_plan=((0, "T133", "player"),),
                stop=lambda e: len(e.zlist("shield", 1)) == 4,
                release_hyper=False)
    assert not st["released"]
    assert st["attacked"] == 1
    assert st["may_asked"] == 0
    assert _in_zone(e, "mana", 0, "T004")
    assert e.chars_ro(_bz_cid(e, 0, CARD))["power"] == 6000


def test_pilot642_cards_non_multicolor_no_put(rules):
    """実カード: 単色の攻撃では発火しない。"""
    e = _setup(rules, [CARD, "T142", "T002"], ["T004"])
    st = _drive(e, attack_plan=((0, "T142", "player"),),
                stop=lambda e: len(e.zlist("shield", 1)) == 4,
                release_hyper=True)
    assert st["released"]
    assert st["attacked"] == 1
    assert st["may_asked"] == 0
    assert _in_zone(e, "mana", 0, "T004")


def test_pilot642_cards_no_smaller_no_put(rules):
    """実カード: マナに小さいクリーチャーがいない時は出ない。"""
    e = _setup(rules, [CARD, "T133", "T002"], ["T143"])
    st = _drive(e, attack_plan=((0, "T133", "player"),),
                stop=lambda e: len(e.zlist("shield", 1)) == 4,
                release_hyper=True)
    assert st["released"]
    assert st["attacked"] == 1
    assert st["may_asked"] == 1
    assert _in_zone(e, "mana", 0, "T143")
    assert not _in_zone(e, "bz", 0, "T143")
