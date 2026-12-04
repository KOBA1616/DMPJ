"""語彙パイロット第572弾: turn_history_entry
（自分のターン中に自分のドリームメイトかビークル・ビーを
バトルゾーンに出していなければ、そのターンの終わりに破壊する、
pure 1件）。

新規語彙は足さない:
- 「そのターン中に出していなければ」は履歴式 entered の
  filter 数え（第515弾で filter 追加済み、第552弾で確立）。
  種族ごとに entered {owner: you, filter: {race_has: ...}} == 0
  を all で結ぶ。
- 「そのターンの終わりに」は when {event: turn_end,
  player: you}（第555弾の確立形）。
- 破壊は op destroy {select: {ref: self, count: 1}}。
残っていた dmc55-061 は entered の filter が入る前に
「ターンの履歴を判定する語彙が無い」とされたドリフトだった。
- T1490 バッタン型: dmc55-061 と同形（ビークル・ビー）。
- T1491 ドリームメイト役: 数えの対象（ドリームメイト側）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1490 = ("自分のターン中に自分のドリームメイトかビークル・ビーを"
             "バトルゾーンに出していなければ、そのターンの終わりに、"
             "このクリーチャーを破壊する。\n"
             "W・ブレイカー(このクリーチャーはシールドを２枚ブレイクする)")

FORM_1490 = {
    "id": "T1490", "name": "T1490 バッタン型",
    "types": ["creature"], "civs": ["nature"], "cost": 4,
    "power": 7000, "races": ["ビークル・ビー"], "mana": 1,
    "keywords": ["double_breaker"], "text": TEXT_1490,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "turn_end", "player": "you"},
         "if": {"all": [
             {"cmp": [{"entered": {"owner": "you",
                                    "filter": {"race_has": "ドリームメイト"}}},
                      "==", 0]},
             {"cmp": [{"entered": {"owner": "you",
                                    "filter": {"race_has": "ビークル・ビー"}}},
                      "==", 0]}]},
         "effect": [
             {"op": "destroy",
              "select": {"ref": "self", "count": 1}}]}],
}

FORM_1491 = {
    "id": "T1491", "name": "T1491 ドリームメイト役",
    "types": ["creature"], "civs": ["nature"], "cost": 2,
    "power": 2000, "races": ["ドリームメイト"], "mana": 1,
    "text": "",
}


def test_pilot572_parse_and_skeleton():
    d = find(PROTO, "T1490")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1490
    parse_card(d, TABLES)
    d = find(PROTO, "T1491")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1491
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)
            if e.s.cards[c].controller == p]


def _run_until_opp_charge(e, plays=()):
    """相手の charge 決定（＝自分のターンが終わった直後）まで進める。
    plays にある defn は main で順に出す。leg の先頭に残っている
    相手 charge は前 leg の終端なので消費してから進める。"""
    played = []
    first = True
    for _ in range(600):
        d = e.advance()
        if d is None:
            break
        if d["kind"] == "charge" and d["player"] == 1 and not first:
            return played
        first = False
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main":
            hit = next((p for p in plays
                        if p not in played
                        and f"play:{p}" in keys), None)
            if hit is not None:
                e.answer([keys.index(f"play:{hit}")])
                played.append(hit)
                continue
        if d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif d["kind"] == "yes_no":
            e.answer([keys.index("no")] if "no" in keys else [0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("相手の charge に到達しなかった")


def test_pilot572_destroyed_when_nothing_entered(rules):
    """場に出たまま何も出さないターン: 終わりに自身が破壊される。"""
    e = setup(rules,
              {"bz": ["T1490"], "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5})
    _run_until_opp_charge(e)
    assert "T1490" in _defns(e, "graveyard", 0)
    assert "T1490" not in _defns(e, "bz", 0)


def test_pilot572_self_entry_saves_then_destroyed_next_turn(rules):
    """出したターン（自身がビークル・ビー）は残り、
    次のターンに何も出さなければ破壊される。"""
    e = setup(rules,
              {"hand": ["T1490"], "mana": ["T001"] * 4,
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5})
    played = _run_until_opp_charge(e, plays=("T1490",))
    assert played == ["T1490"]
    assert "T1490" in _defns(e, "bz", 0)
    _run_until_opp_charge(e)
    assert "T1490" in _defns(e, "graveyard", 0)
    assert "T1490" not in _defns(e, "bz", 0)


def test_pilot572_dreammate_entry_saves(rules):
    """ドリームメイトを出したターンは残る（ビークル・ビーでない
    T1491 の出場だけが数えに効くターンで確認）。"""
    e = setup(rules,
              {"hand": ["T1490", "T1491", "T1491"],
               "mana": ["T001"] * 8, "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5})
    played = _run_until_opp_charge(e, plays=("T1490", "T1491"))
    assert played == ["T1490", "T1491"]
    assert "T1490" in _defns(e, "bz", 0)
    # 次のターン: T1491（ドリームメイト）だけを出す → 残る
    played = _run_until_opp_charge(e, plays=("T1491",))
    assert played == ["T1491"]
    assert "T1490" in _defns(e, "bz", 0)
    # その次のターン: 何も出さない → 破壊される
    _run_until_opp_charge(e)
    assert "T1490" in _defns(e, "graveyard", 0)
