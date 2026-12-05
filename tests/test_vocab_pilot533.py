"""語彙パイロット第533弾: lose_protection（敗北の防止と置換、pure 2件）。

対象家族 lose_protection は2枚とも「敗北そのもの」に触れる能力で、
不足していたのは次の2点:

- ジャッジCREWニー型: 「すべてのプレイヤーは、クリーチャーで攻撃する
  以外の方法でゲームに勝たず、負けない」。第188弾の常在型 no_lose は
  全面防止か deck_out_only（山札切れだけ）しか無く、「攻撃による敗北
  だけは防がない」形が無かった。本弾で no_lose の辞書に
  {non_attack_only: bool} を追加する（defs 検証＋Engine._lose_immune の
  両経路＋op no_lose の同名引数）。両プレイヤーを守るのは static 2つ
  （自陣用と {player: opp}）で表す。「勝たない」は2人戦では「相手が
  負けない」と同値（第188弾・第521弾の一元化どおり）。
- フルメタル・レモン型: 「相手のクリーチャーの攻撃によって相手が
  ゲームに勝つ時、かわりに自分の山札の上から10枚を墓地に置いても
  よい」は kind: replace（when: {event: lose, reason: direct_attack}、
  第188弾の敗北置換）＋move（山札上10枚→墓地）の既存語彙で組める。
  マナゾーンに置く時タップして置くは面項目 tap_entry（既存）。

proto:
- T1419（ジャッジCREWニー型）
- T1420（フルメタル・レモン型）
"""
import copy
import json
from pathlib import Path

import pytest

from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()

FORM_1419 = {
    "id": "T1419", "name": "ジャッジCREWニー型",
    "types": ["creature"], "civs": [], "cost": 3,
    "power": 3000, "races": ["ジョーカーズ"],
    "mana": 1,
    "abilities": [
        {"kind": "static", "no_lose": {"non_attack_only": True}},
        {"kind": "static", "no_lose": {"non_attack_only": True, "player": "opp"}},
    ],
    "text": "すべてのプレイヤーは、クリーチャーで攻撃する以外の方法でゲームに勝たず、負けない。",
}

FORM_1420 = {
    "id": "T1420", "name": "フルメタル・レモン型",
    "types": ["creature"], "civs": ["light", "water", "nature"], "cost": 3,
    "power": 1000, "races": ["グレートメカオー", "ワイルド・ベジーズ"],
    "mana": 1,
    "tap_entry": True,
    "abilities": [
        {"kind": "replace", "optional": True,
         "when": {"event": "lose", "reason": "direct_attack"},
         "instead": [
             {"op": "move",
              "select": {"zone": "deck", "owner": "you", "from_top": 10},
              "to": "graveyard", "reason": "put"}]},
    ],
    "text": ("マナゾーンに置く時、このカードはタップして置く。\n"
             "相手のクリーチャーの攻撃によって、相手がゲームに勝つ時、かわりに自分の山札の上から"
             "10枚を墓地に置いてもよい。そうした場合、相手はゲームに勝たない。"),
}


def test_parse_and_skeleton_1419():
    d = find(PROTO, "T1419")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1419


def test_parse_and_skeleton_1420():
    d = find(PROTO, "T1420")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1420


def test_pilot533_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (ROOT / "data/schema/card.schema.json")
        .read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    for form in (FORM_1419, FORM_1420):
        errs = list(v.iter_errors(copy.deepcopy(form)))
        assert not errs, [str(e)[:200] for e in errs]


def test_pilot533_invalid_forms():
    bad = copy.deepcopy(FORM_1419)
    bad["abilities"][0]["no_lose"] = {"non_attack_only": "yes"}   # bool だけ
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_1419)
    bad["abilities"][0]["no_lose"] = {"non_attack_only": True, "unknown": 1}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_1419)
    bad["abilities"][0] = {"kind": "trigger",
                           "when": {"event": "move", "to": "bz", "subject": "self"},
                           "no_lose": {"non_attack_only": True}, "effect": []}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)   # no_lose は static だけ


# ---------- 実挙動 ----------

def _duel(rules, p0, p1, deck_exact=(False, False), deck_size=20):
    return scenario.build(rules, {
        "p0": p0, "p1": p1, "filler": "T001", "seed": 1,
        "deck_size": deck_size, "deck_exact": list(deck_exact)})


def _drive(e, plan=None, limit=800, stop=None, seen=None):
    """plan: {attacks: {player: key}, lose_replace: "accept"|"decline"}"""
    plan = plan or {}
    for _ in range(limit):
        if e.s.result is not None:
            return
        if stop is not None and stop(e):
            return
        d = e.advance()
        if d is None:
            return
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        pl = d.get("player")
        if seen is not None:
            seen.append(kind)
        if kind == "attack" and plan.get("attacks", {}).get(pl) in keys:
            e.answer([keys.index(plan["attacks"][pl])])
        elif kind == "lose_replace":
            if plan.get("lose_replace") == "accept":
                hit = next(i for i, k in enumerate(keys)
                           if k.startswith("lose_replace:"))
                e.answer([hit])
            elif "decline" in keys:
                e.answer([keys.index("decline")])
            else:
                e.answer([0])
        elif kind == "block":
            if "no_block" in keys:
                e.answer([keys.index("no_block")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif kind in ("declare_strigger", "declare_sback"):
            e.answer([])
        elif kind == "yes_no":
            e.answer([keys.index("no")] if "no" in keys else [0])
        elif kind == "choose_replacement":
            e.answer([keys.index("decline")] if "decline" in keys else [0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("drive limit exceeded")


def test_crew_saves_opponent_from_deck_out(rules):
    """T1419: 相手の山札切れ敗北を防ぐ（すべてのプレイヤーは負けない）。"""
    e = _duel(rules, {"bz": ["T1419"]},
              {"bz": ["T001"], "deck": []}, deck_exact=(False, True))
    _drive(e, limit=200, stop=lambda e: e.s.turn >= 5)
    assert e.s.result is None
    assert e.zlist("deck", 1) == []


def test_crew_saves_self_from_deck_out(rules):
    """T1419: 持ち主自身の山札切れ敗北も防ぐ。"""
    e = _duel(rules, {"bz": ["T1419"], "deck": []},
              {"bz": ["T001"]}, deck_exact=(True, False))
    _drive(e, limit=200, stop=lambda e: e.s.turn >= 5)
    assert e.s.result is None
    assert e.zlist("deck", 0) == []


def test_deck_out_without_crew(rules):
    """対照: T1419 が無ければ山札切れで負ける。"""
    e = _duel(rules, {"bz": ["T001"]},
              {"bz": ["T001"], "deck": []}, deck_exact=(False, True))
    _drive(e, limit=200)
    assert e.s.result is not None
    assert e.s.result["winner"] == 0
    assert e.s.result["reason"] == "deck_out"


def test_crew_blocks_state_win(rules):
    """T1419: 常在勝利（T457）も、相手が負けない間は働かない。"""
    e = _duel(rules, {"bz": ["T457", "T001", "T001", "T1419"]},
              {"bz": ["T001"]})
    _drive(e, limit=60, stop=lambda e: e.s.turn >= 3)
    assert e.s.result is None


def test_crew_does_not_save_from_direct_attack(rules):
    """T1419: クリーチャーの攻撃による敗北は防がない（non_attack_only）。"""
    e = setup(rules,
              {"bz": ["T1419"]},
              {"bz": [], "shield": []})
    _drive(e, {"attacks": {0: "attack:T1419:player"}}, limit=200)
    assert e.s.result is not None
    assert e.s.result["winner"] == 0
    assert e.s.result["reason"] == "direct_attack"


def test_lemon_replaces_direct_attack_loss(rules):
    """T1420: ダイレクトアタックの敗北を、山札10枚の墓地置きで置換する。"""
    e = setup(rules,
              {"bz": ["T1420"], "shield": []},
              {"bz": ["T004"]})
    seen = []
    before = {}

    def stop(e):
        if "lose_replace" in seen and "deck_before" in before:
            return len(e.zlist("graveyard", 0)) >= before["gy_before"] + 10
        return False

    for _ in range(400):
        if e.s.result is not None or stop(e):
            break
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        pl = d.get("player")
        seen.append(kind)
        if kind == "lose_replace":
            before["deck_before"] = len(e.zlist("deck", 0))
            before["gy_before"] = len(e.zlist("graveyard", 0))
            hit = next(i for i, k in enumerate(keys)
                       if k.startswith("lose_replace:"))
            e.answer([hit])
        elif kind == "attack" and pl == 1 and "attack:T004:player" in keys:
            e.answer([keys.index("attack:T004:player")])
        elif kind == "block":
            e.answer([keys.index("no_block")] if "no_block" in keys
                     else list(range(d.get("min", 0))))
        elif kind in ("declare_strigger", "declare_sback"):
            e.answer([])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert "lose_replace" in seen
    assert e.s.result is None   # 置換したので敗北は無かったことになる
    assert len(e.zlist("graveyard", 0)) == before["gy_before"] + 10
    # 山札は10枚減り、その後の自分のターンのドローでさらに減りうる
    assert len(e.zlist("deck", 0)) <= before["deck_before"] - 10


def test_lemon_decline_loses(rules):
    """T1420: 置換しなければ敗北が確定する。"""
    e = setup(rules,
              {"bz": ["T1420"], "shield": []},
              {"bz": ["T004"]})
    _drive(e, {"attacks": {1: "attack:T004:player"},
               "lose_replace": "decline"}, limit=400)
    assert e.s.result is not None
    assert e.s.result["winner"] == 1
    assert e.s.result["reason"] == "direct_attack"


def test_lemon_no_replace_on_deck_out(rules):
    """T1420: 山札切れの敗北は reason が合わず置換できない。"""
    e = _duel(rules, {"bz": ["T1420"], "deck": []},
              {"bz": ["T001"]}, deck_exact=(True, False))
    seen = []
    _drive(e, limit=200, seen=seen)
    assert e.s.result is not None
    assert e.s.result["winner"] == 1
    assert e.s.result["reason"] == "deck_out"
    assert "lose_replace" not in seen
