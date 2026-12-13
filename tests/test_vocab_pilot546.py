"""語彙パイロット第546弾: conditional_require_attack 家族の精査。

rejects の pure 2件（dmr01-025 催眠鎌カマン・カマーン／dmr05-042
偽りの名オラオラ・レオーネ）は同じ gap ラベルだが機構が違う:
- dmr01-025: 誘発で選んだ相手クリーチャーに「次の相手のターン中、
  可能であれば攻撃する」を付与する。mod.require [attack] は既存語彙で、
  modify で付ける先例もある（dm10-094 魂縛）。duration は
  until_next_opp_turn_end（第276弾の確立した意味論: 生成ターンより
  後の相手ターンの終了時に切れる）。新規語彙・エンジン変更なし。
- dmr05-042: 見送り。「そのターンまだ一度も攻撃していなければ」の
  対象ごとの攻撃履歴条件を表すフィルタ／条件が無い（FILTER_KEYS に
  攻撃履歴系が無い）。常在型 require の近似は原文と一致しない。

proto:
- T1444（カマン・カマーン型。観測型 trigger＋choose＋modify require）
- T1445（闇ハンター判別役）/ T1446（光ハンター判別役）
"""
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.base.workspace import load_rules  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402

TABLES = load_tables()

FORM = {
    "id": "T1444", "name": "T1444 カマン型",
    "types": ["creature"], "civs": ["darkness"], "cost": 4,
    "power": 3000, "races": ["ダークロード", "ハンター"], "mana": 1,
    "keywords": ["hunting"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz",
                  "subject": {"owner": "you",
                              "filter": {"types": ["creature"],
                                         "civs": ["darkness"],
                                         "races": ["ハンター"]}}},
         "effect": [
             {"op": "choose",
              "select": {"zone": "bz", "owner": "opp",
                         "filter": {"types": ["creature"]},
                         "count": 1, "up_to": True},
              "as": "t"},
             {"op": "modify",
              "select": {"ref": "t", "count": "all"},
              "mod": {"require": ["attack"]},
              "duration": "until_next_opp_turn_end"}]}],
    "text": "このクリーチャーまたは自分の他の闇のハンターをバトルゾーンに出した時、バトルゾーンにある相手のクリーチャーを１体選んでもよい。次の相手のターン中、そのクリーチャーは可能であれば攻撃する。ハンティング",
}


def test_parse_and_skeleton():
    d = find(PROTO, "T1444")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    for cid in ("T1444", "T1445", "T1446"):
        parse_card(find(PROTO, cid), TABLES)


def _drive(rules, plays, choose_target=True):
    """p0 が plays（手札の ID 列）を順に召喚するシナリオを回す。
    choose 決定が出たら choose_target の真偽で対象を選ぶ／選ばない。
    戻り値: (engine, 相手クリーチャーの cid, choose が出た回数,
    require が付いた瞬間があったか, 相手が攻撃したか)
    攻撃の強制は、攻撃対象がプレイヤーのみの場合は選択肢が1つで
    attack 決定自体が省略され自動実行されるため、対象のタップと
    p0 のシールド減少で判定する。"""
    e = scenario.build(rules, {
        "p0": {"hand": list(plays),
               "mana": ["T1445", "T001", "T001", "T001", "T001", "T001"],
               "shield": ["T001"], "deck": ["T001"] * 12},
        "p1": {"bz": ["T001"], "shield": ["T001"] * 3,
               "deck": ["T001"] * 12},
        "seed": 71})
    opp_cid = next(c for c in e.zlist("bz", 1))
    shields0 = len(e.zlist("shield", 0))
    chooses = 0
    req_seen = False
    played = set()
    for _ in range(900):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if kind == "choose_cards":
            chooses += 1
            if choose_target:
                hit = next((i for i, o in enumerate(d["options"])
                            if o.get("cid") == opp_cid), None)
                e.answer([hit] if hit is not None else [])
            else:
                e.answer([])
        elif kind == "main" and e.s.active == 0:
            nxt = next((p for p in plays if p not in played
                        and f"play:{p}" in keys), None)
            if nxt is not None:
                e.answer([keys.index(f"play:{nxt}")])
                played.add(nxt)
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "attack" and e.s.active == 1:
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer([0])
        elif kind == "declare_strigger":
            e.answer([])
        elif kind == "block":
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if "attack" in e.chars_ro(opp_cid)["require"]:
            req_seen = True
        if len(played) == len(plays) and chooses >= 1 \
                and e.s.turn >= 4:
            break
    opp_attacked = e.s.cards[opp_cid].tapped \
        or len(e.zlist("shield", 0)) < shields0
    return e, opp_cid, chooses, req_seen, opp_attacked


def test_pilot546_self_entry_grants_require():
    """自身が出た時に誘発し、選んだ相手クリーチャーは次の相手の
    ターン中 require: attack を得る（chars に載る）。"""
    rules = load_rules()
    e, opp_cid, chooses, req_seen, _ = _drive(rules, ["T1444"])
    assert chooses >= 1
    assert req_seen


def test_pilot546_choose_none_grants_nothing():
    """対照: 選ばなければ（0枚選択）require は付かない。"""
    rules = load_rules()
    e, opp_cid, chooses, req_seen, _ = _drive(rules, ["T1444"],
                                              choose_target=False)
    assert chooses >= 1
    assert not req_seen
    assert "attack" not in e.chars_ro(opp_cid)["require"]


def test_pilot546_forced_attack_on_opponent_turn():
    """次の相手のターン、対象クリーチャーは攻撃を強制される
    （実際に攻撃してタップし、p0 のシールドをブレイクする）。"""
    rules = load_rules()
    e, opp_cid, chooses, req_seen, opp_attacked = _drive(rules, ["T1444"])
    assert chooses >= 1 and req_seen
    assert opp_attacked


def test_pilot546_other_dark_hunter_triggers():
    """自分の他の闇のハンター（T1445）が出た時も誘発する。"""
    rules = load_rules()
    e, opp_cid, chooses, _, _ = _drive(rules, ["T1444", "T1445"])
    assert chooses >= 2


def test_pilot546_light_hunter_does_not_trigger():
    """対照: 光のハンター（T1446）では誘発しない（choose は自身の
    出た時の1回だけ）。"""
    rules = load_rules()
    e, opp_cid, chooses, _, _ = _drive(rules, ["T1444", "T1446"])
    assert chooses == 1
