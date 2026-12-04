"""語彙パイロット第519弾: ninja_k
（ニンジャ・K、pure 2件のうち1件）。

ニンジャ・K N は「相手のクリーチャーが攻撃
またはブロックした時、その攻撃中に自分が
『ニンジャ』能力を使っていなければ、自分の
コストN以上の、メカまたはシノビのクリーチャー
を1体、手札に戻してもよい。そうしたら、この
呪文をコストを支払わずに唱える」という呪文の
宣言型能力。新規語彙は足さず、既存部品の
組み合わせで表す:

- declare + group: ninja（第262弾。ニンジャ・
  チェンジと同グループで「その攻撃中に1回」を
  共有する）
- 戻す部分は op: may の中の move（bz→hand、
  reason: return、filter は cost_ge: N +
  any_of [race_has: メカ, race_has: シノビ]、
  as: bounced）
- 「そうしたら」は op: if {exists: {ref:
  bounced}} → play_free {ref: self}
  （dm10-020 の確立形）

proto:
- T1392（裏切の決闘型: 闇呪文。本体は相手
  クリーチャー破壊＋任意ミル3）
- T1393（忍法ドロー型: 水呪文。本体はドロー。
  グループ共有の検証用）

dm25ex4-003（照宝闘の術）は跳次元召喚
（超次元ゾーンからの召喚）の確立形が無い
ため差し戻し（ラウンド553）。
"""
import copy
import json
from pathlib import Path

import pytest

from dmsim.cards.defs import DefError, load_tables, parse_card
from dmsim.base.workspace import load_rules  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()

NINJA_K_TEXT = (
    "ニンジャ・K３（相手のクリーチャーが攻撃またはブロックした時、その攻撃中に自分が「ニンジャ」能力を使っていなければ、"
    "自分のコスト３以上の、メカまたはシノビのクリーチャーを１体、手札に戻してもよい。そうしたら、この呪文をコストを支払わずに唱える）")


def _ninja_k_effect():
    return [
        {"op": "may", "body": [
            {"op": "move",
             "select": {"zone": "bz", "owner": "you",
                        "filter": {"types": ["creature"], "cost_ge": 3,
                                   "any_of": [{"race_has": "メカ"},
                                              {"race_has": "シノビ"}]},
                        "count": 1},
             "to": "hand", "reason": "return", "as": "bounced"}]},
        {"op": "if", "cond": {"exists": {"ref": "bounced"}},
         "then": [{"op": "play_free", "select": {"ref": "self"}}]},
    ]


def _declares():
    return [
        {"kind": "declare", "zone": "hand", "group": "ninja",
         "when": {"event": "attack", "subject": {"owner": "opp"}},
         "effect": _ninja_k_effect()},
        {"kind": "declare", "zone": "hand", "group": "ninja",
         "when": {"event": "block", "subject": {"owner": "opp"}},
         "effect": _ninja_k_effect()},
    ]


FORM_1392 = {
    "id": "T1392", "name": "裏切の決闘型",
    "types": ["spell"], "civs": ["darkness"], "cost": 6, "mana": 1,
    "abilities": _declares(),
    "spell": [
        {"op": "destroy",
         "select": {"zone": "bz", "owner": "opp",
                    "filter": {"types": ["creature"]}, "count": 1}},
        {"op": "may", "body": [{"op": "mill", "owner": "you", "count": 3}]},
    ],
    "text": (NINJA_K_TEXT +
             "\n相手のクリーチャーを１体選び、破壊する。"
             "\n自分の山札の上から３枚を墓地に置いてもよい。"),
}

FORM_1393 = {
    "id": "T1393", "name": "忍法ドロー型",
    "types": ["spell"], "civs": ["water"], "cost": 4, "mana": 1,
    "abilities": _declares(),
    "spell": [{"op": "draw", "count": 1}],
    "text": NINJA_K_TEXT + "\nカードを１枚引く。",
}


def test_parse_and_skeleton_1392():
    d = find(PROTO, "T1392")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1392


def test_parse_and_skeleton_1393():
    d = find(PROTO, "T1393")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1393


def test_pilot519_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (ROOT / "data/schema/card.schema.json")
        .read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    for form in (FORM_1392, FORM_1393):
        errs = list(v.iter_errors(copy.deepcopy(form)))
        assert not errs, [str(e)[:200] for e in errs]


def test_pilot519_invalid_forms():
    bad = copy.deepcopy(FORM_1392)
    bad["abilities"][0]["kind"] = "trigger"   # group は declare 専用
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_1392)
    bad["abilities"][0]["group"] = 3          # group は非空文字列
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_1392)
    bad["abilities"][0]["effect"][0]["body"][0]["reason"] = "mill"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _drive(e, plan, limit=600):
    """plan: {attacker: player, attack_with: defn,
    block_with: defn|None, declare: [defn,...]（宣言する札。複数は全部選ぶ）,
    choose_seq: [defn,...]（choose_cards で優先する札の列）,
    may: [bool,...]（yes_no の回答列。尽きたら False）}
    stop(e) が真になったら止める。"""
    choose_seq = list(plan.get("choose_seq", []))
    mays = list(plan.get("may", []))
    for _ in range(limit):
        if plan.get("stop") and plan["stop"](e):
            return
        d = e.advance()
        assert d is not None, "game ended"
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if kind in ("declare_attack", "declare_block"):
            want = [i for i, k in enumerate(keys)
                    if any(k.startswith(f"declare:{x}")
                           for x in plan.get("declare", []))]
            e.answer(want)
        elif kind == "attack":
            atk = next((i for i, k in enumerate(keys)
                        if k.startswith(f"attack:{plan['attack_with']}")
                        and e.s.active == plan["attacker"]), None)
            if atk is not None:
                e.answer([atk])
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif kind == "block":
            bw = plan.get("block_with")
            hit = next((i for i, k in enumerate(keys)
                        if bw and k.startswith(f"bz:{bw}")), None)
            if hit is not None:
                e.answer([hit])
            elif "no_block" in keys:
                e.answer([keys.index("no_block")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif kind == "choose_cards":
            hit = None
            if choose_seq:
                want_defn = choose_seq[0]
                hit = next((i for i, o in enumerate(d["options"])
                            if e.s.cards[o["cid"]].defn == want_defn), None)
                if hit is not None:
                    choose_seq.pop(0)
            e.answer([hit] if hit is not None
                     else list(range(d.get("min", 0))))
        elif kind == "yes_no":
            ans = mays.pop(0) if mays else False
            e.answer([keys.index("yes" if ans else "no")])
        elif kind == "order_pending":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("drive limit exceeded")


def _zone_has(e, zone, p, defn):
    return any(e.s.cards[c].defn == defn for c in e.zlist(zone, p))


def _count_in_zone(e, zone, p, defn):
    return sum(1 for c in e.zlist(zone, p) if e.s.cards[c].defn == defn)


def test_defender_ninja_k_on_attack():
    """相手の攻撃時に宣言し、シノビを手札に
    戻して無料で唱え、攻撃クリーチャーを破壊する。"""
    e = setup(load_rules(),
              {"bz": ["T707"], "hand": ["T1392"]},
              {"bz": ["T001"]})
    _drive(e, {"attacker": 1, "attack_with": "T001",
               "declare": ["T1392"], "choose_seq": ["T707", "T001"],
               "may": [True, False],
               "stop": lambda e: _zone_has(e, "graveyard", 0, "T1392")})
    assert _zone_has(e, "graveyard", 1, "T001")       # 攻撃側は破壊された
    assert _zone_has(e, "hand", 0, "T707")            # 戻したシノビは手札へ
    assert _zone_has(e, "graveyard", 0, "T1392")      # 唱えた呪文は墓地へ
    assert not _zone_has(e, "bz", 0, "T707")


def test_ninja_k_group_once_per_attack():
    """手札にニンジャ・K が2枚あっても、同じ
    攻撃で使えるのは1枚まで（group: ninja の共有）。"""
    e = setup(load_rules(),
              {"bz": ["T707", "T707"], "hand": ["T1392", "T1393"]},
              {"bz": ["T001"]})
    _drive(e, {"attacker": 1, "attack_with": "T001",
               "declare": ["T1392", "T1393"],
               "choose_seq": ["T707", "T001"],
               "may": [True, False],
               "stop": lambda e: _zone_has(e, "graveyard", 1, "T001")
               and any(_zone_has(e, "graveyard", 0, x)
                       for x in ("T1392", "T1393"))})
    cast = [x for x in ("T1392", "T1393")
            if _zone_has(e, "graveyard", 0, x)]
    held = [x for x in ("T1392", "T1393")
            if _zone_has(e, "hand", 0, x)]
    assert len(cast) == 1 and len(held) == 1          # 唱えたのは1枚だけ
    assert _count_in_zone(e, "hand", 0, "T707") == 1  # 戻したのも1体だけ
    assert _count_in_zone(e, "bz", 0, "T707") == 1


def test_attacker_ninja_k_on_block():
    """相手がブロックした時に宣言し、ブロッカーを破壊する。"""
    e = setup(load_rules(),
              {"bz": ["T001", "T707"], "hand": ["T1392"]},
              {"bz": ["T004"]})
    _drive(e, {"attacker": 0, "attack_with": "T001",
               "block_with": "T004",
               "declare": ["T1392"], "choose_seq": ["T707", "T004"],
               "may": [True, False],
               "stop": lambda e: _zone_has(e, "graveyard", 0, "T1392")})
    assert _zone_has(e, "graveyard", 1, "T004")       # ブロッカーは破壊された
    assert _zone_has(e, "hand", 0, "T707")
    assert _zone_has(e, "graveyard", 0, "T1392")


def test_ninja_k_no_eligible_creature_no_cast():
    """戻せるクリーチャーがいなければ、宣言しても
    唱えられない（exists のガード）。"""
    e = setup(load_rules(),
              {"bz": ["T001"], "hand": ["T1392"]},
              {"bz": ["T004"]})
    _drive(e, {"attacker": 1, "attack_with": "T004",
               "declare": ["T1392"], "may": [True],
               "stop": lambda e: e.s.turn >= 3})
    assert _zone_has(e, "hand", 0, "T1392")           # 呪文は手札に残る
    assert not _zone_has(e, "graveyard", 0, "T1392")
