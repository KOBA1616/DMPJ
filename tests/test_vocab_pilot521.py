"""語彙パイロット第521弾: win_condition（勝利条件の変更、pure 2件）。

対象家族 win_condition は2枚とも「勝敗そのもの」に触れる能力で、
不足していたのは次の2点:

- スペルビア型: 「自分はゲームに勝てず、相手はゲームに負けない」。
  第188弾の常在型 no_lose は「持ち主が負けない」形しか無く、相手を
  守る形が無かった。本弾で static no_lose の辞書に {player: opp} を
  追加する（defs 検証＋Engine._lose_immune の走査を両プレイヤーの場に
  拡張。エンジン変更はこの2点のみ）。「自分は勝てず」は2人戦では
  「相手は負けない」と同値（第188弾の _lose_immune の一元化どおり）。
- ジョニー型: 「攻撃の後、相手のシールドもクリーチャーもなければ
  ゲームに勝つ」は attack_end 誘発＋if＋op win の既存語彙で組める。
  あわせて「ジョーカーズ5枚以上でブロックされない」は static の
  if＋deny be_blocked、マスター・W・ブレイカーの破壊部分は
  break 誘発＋entered_this_turn の exists 条件＋op destroy で表す。

proto:
- T1396（スペルビア型）
- T1397（ジョニー型）
"""
import copy
import json
from pathlib import Path

import pytest

from dmsim.cards.defs import DefError, load_tables, parse_card
from dmsim.base.workspace import load_rules  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()

JOKERS5 = {"cmp": [{"sum": [
    {"count": {"zone": "bz", "owner": "you", "filter": {"race_has": "ジョーカーズ"}}},
    {"count": {"zone": "mana", "owner": "you", "filter": {"race_has": "ジョーカーズ"}}}]},
    ">=", 5]}

FORM_1396 = {
    "id": "T1396", "name": "スペルビア型",
    "types": ["creature"], "civs": ["darkness"], "cost": 6,
    "power": 15000, "races": ["デーモン・コマンド・ドラゴン"],
    "mana": 1,
    "keywords": ["triple_breaker"],
    "abilities": [
        {"kind": "static", "no_lose": {"player": "opp"}},
    ],
    "text": ("T・ブレイカー（このクリーチャーはシールドを３枚ブレイクする）\n"
             "自分はゲームに勝てず、相手はゲームに負けない。"),
}

FORM_1397 = {
    "id": "T1397", "name": "ジョニー型",
    "types": ["creature"], "civs": ["zero"], "cost": 7,
    "power": 10000, "races": ["ジョーカーズ"],
    "mana": 1,
    "keywords": ["speed_attacker", "double_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "break", "subject": "self"},
         "if": {"exists": {"ref": "self", "filter": {"entered_this_turn": True}}},
         "effect": [
             {"op": "destroy",
              "select": {"zone": "bz", "owner": "opp",
                         "filter": {"types": ["creature"]}, "count": 1}}]},
        {"kind": "static", "affects": "self",
         "if": JOKERS5,
         "mod": {"deny": ["be_blocked"]}},
        {"kind": "trigger",
         "when": {"event": "attack_end", "subject": "self"},
         "if": {"all": [
             JOKERS5,
             {"cmp": [{"count": {"zone": "shield", "owner": "opp"}}, "==", 0]},
             {"cmp": [{"count": {"zone": "bz", "owner": "opp",
                                  "filter": {"types": ["creature"]}}}, "==", 0]},
         ]},
         "effect": [{"op": "win"}]},
    ],
    "text": ("スピードアタッカー\n"
             "マスター・W・ブレイカー（このクリーチャーはシールドを２つブレイクする。"
             "このクリーチャーが出たターン、各ブレイクの前に、相手のクリーチャーを１体破壊する）\n"
             "バトルゾーンまたはマナゾーンに自分のジョーカーズが５枚以上あれば、"
             "このクリーチャーはブロックされず、攻撃の後、相手のシールドもクリーチャーもなければ、"
             "自分はゲームに勝つ。"),
}


def test_parse_and_skeleton_1396():
    d = find(PROTO, "T1396")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1396


def test_parse_and_skeleton_1397():
    d = find(PROTO, "T1397")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1397


def test_pilot521_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (ROOT / "data/schema/card.schema.json")
        .read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    for form in (FORM_1396, FORM_1397):
        errs = list(v.iter_errors(copy.deepcopy(form)))
        assert not errs, [str(e)[:200] for e in errs]


def test_pilot521_invalid_forms():
    bad = copy.deepcopy(FORM_1396)
    bad["abilities"][0]["no_lose"] = {"player": "you"}   # player は opp だけ
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_1396)
    bad["abilities"][0] = {"kind": "trigger",
                           "when": {"event": "move", "to": "bz", "subject": "self"},
                           "no_lose": {"player": "opp"}, "effect": []}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_1396)
    bad["abilities"][0]["no_lose"] = {"player": "opp", "deck_out_only": "yes"}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_1396)
    bad["abilities"][0]["no_lose"] = {"player": "opp", "unknown": 1}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def _duel(rules, p0, p1, deck_exact=(False, False), deck_size=20):
    return scenario.build(rules, {
        "p0": p0, "p1": p1, "filler": "T001", "seed": 1,
        "deck_size": deck_size, "deck_exact": list(deck_exact)})


def _drive(e, plan=None, limit=800, stop=None):
    """plan: {play: defn, play_player: int, attacks: {player: key},
    block: key, pick: defn（choose_cards で選ぶ対象の defn）}"""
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
        if kind == "main" and plan.get("play") \
                and pl == plan.get("play_player", 0) \
                and f"play:{plan['play']}" in keys:
            e.answer([keys.index(f"play:{plan['play']}")])
        elif kind == "attack" and plan.get("attacks", {}).get(pl) in keys:
            e.answer([keys.index(plan["attacks"][pl])])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "block":
            if plan.get("block") in keys:
                e.answer([keys.index(plan["block"])])
            elif "no_block" in keys:
                e.answer([keys.index("no_block")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif kind == "choose_breaker":
            e.answer([max(range(len(keys)),
                          key=lambda i: int(keys[i].split(":")[1]))])
        elif kind == "choose_cards":
            hit = next((i for i, o in enumerate(d["options"])
                        if plan.get("pick")
                        and e.s.cards[o["cid"]].defn == plan["pick"]), None)
            e.answer([hit] if hit is not None
                     else list(range(d.get("min", 0))))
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


def _zone_has(e, zone, p, defn):
    return any(e.s.cards[c].defn == defn
               and (zone != "bz" or e.s.cards[c].controller == p)
               for c in e.zlist(zone, p))


def test_spellbia_saves_opponent_from_deck_out(rules):
    """T1396: 相手の山札切れ敗北を防ぐ（相手は負けない）。"""
    e = _duel(rules, {"bz": ["T1396"]},
              {"bz": ["T001"], "deck": []}, deck_exact=(False, True))
    _drive(e, limit=200, stop=lambda e: e.s.turn >= 5)
    assert e.s.result is None
    assert e.zlist("deck", 1) == []


def test_deck_out_without_spellbia(rules):
    """対照: T1396 が無ければ相手は山札切れで負ける。"""
    e = _duel(rules, {"bz": ["T001"]},
              {"bz": ["T001"], "deck": []}, deck_exact=(False, True))
    _drive(e, limit=200)
    assert e.s.result is not None
    assert e.s.result["winner"] == 0
    assert e.s.result["reason"] == "deck_out"


def test_spellbia_does_not_save_self(rules):
    """T1396: 持ち主自身の敗北は防がない（非対称）。"""
    e = _duel(rules, {"bz": ["T1396"], "deck": []},
              {"bz": ["T001"]}, deck_exact=(True, False))
    _drive(e, limit=200)
    assert e.s.result is not None
    assert e.s.result["winner"] == 1
    assert e.s.result["reason"] == "deck_out"


def test_spellbia_blocks_state_win(rules):
    """T1396: 常在勝利（T457）も相手が負けない間は働かない。"""
    e = _duel(rules, {"bz": ["T457", "T001", "T001", "T1396"]},
              {"bz": ["T001"]})
    _drive(e, limit=60, stop=lambda e: e.s.turn >= 3)
    assert e.s.result is None


def test_state_win_without_spellbia(rules):
    """対照: T1396 が無ければ常在勝利が働く。"""
    e = _duel(rules, {"bz": ["T457", "T001", "T001"]},
              {"bz": ["T001"]})
    _drive(e, limit=60)
    assert e.s.result is not None
    assert e.s.result["winner"] == 0


def test_johnny_attack_end_win(rules):
    """T1397: 攻撃の後、相手のシールドもクリーチャーもなければ勝つ。
    相手ブロッカー（T004）を先に攻撃させてタップさせ、返しに
    ジョニーが倒して attack_end の条件を満たす。"""
    e = setup(rules,
              {"bz": ["T1397"], "mana": ["T1395"] * 4},
              {"bz": ["T004"], "shield": []})
    _drive(e, {"attacks": {1: "attack:T004:player",
                           0: "attack:T1397:T004"}}, limit=400)
    assert e.s.result is not None
    assert e.s.result["winner"] == 0
    assert e.s.result["reason"] == "effect"


def test_johnny_no_win_with_fewer_jokers(rules):
    """対照: 勝利テストと同じ流れでも、ジョーカーズが4枚しか
    なければ attack_end の条件を満たさず勝たない。"""
    e = setup(rules,
              {"bz": ["T1397"], "mana": ["T1395"] * 3},
              {"bz": ["T004"], "shield": []})
    _drive(e, {"attacks": {1: "attack:T004:player",
                           0: "attack:T1397:T004"}},
           limit=600, stop=lambda e: e.s.turn >= 5)
    assert _zone_has(e, "graveyard", 1, "T004")   # バトル自体は起きている
    assert e.s.result is None


def test_johnny_master_w_breaker_destroys_before_break(rules):
    """T1397: 出たターンの各ブレイクの前に相手クリーチャーを破壊する。"""
    e = setup(rules,
              {"hand": ["T1397"],
               "mana": ["T423"] + ["T001"] * 6},   # 無色コストは無色マナが1枚要る
              {"bz": ["T004"], "shield": ["T001", "T001"]})
    _drive(e, {"play": "T1397", "attacks": {0: "attack:T1397:player"},
               "pick": "T004"},
           limit=400,
           stop=lambda e: len(e.zlist("shield", 1)) == 0)
    assert _zone_has(e, "graveyard", 1, "T004")
    assert len(e.zlist("shield", 1)) == 0
    assert e.s.result is None   # ジョーカーズは1枚だけなので勝利条件は不成立


def test_johnny_no_master_w_after_entry_turn(rules):
    """対照: 出たターンでなければブレイク前の破壊は起きない。"""
    e = setup(rules,
              {"bz": ["T1397"]},
              {"bz": ["T004"], "shield": ["T001", "T001"]})
    _drive(e, {"attacks": {0: "attack:T1397:player"}},
           limit=400,
           stop=lambda e: len(e.zlist("shield", 1)) == 0)
    assert len(e.zlist("shield", 1)) == 0
    assert _zone_has(e, "bz", 1, "T004")
    assert e.s.result is None
