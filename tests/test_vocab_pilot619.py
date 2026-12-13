"""語彙パイロット第619弾: same_race_filter
（自分のクリーチャーが出た時、そのクリーチャーと
同じ種族を1つでも持つクリーチャーを1体、自分の
墓地から手札に戻してもよい、pure 1件）。

新規語彙なし。部品はすべて確立済み:
- 「同じ種族を1つでも持つ」はフィルタ races の
  積集合 semantics（selectors.filter_match:
  set(f["races"]) & set(ch["races"])）そのもの。
  races は FILTER_EXPR_KEYS にあるため値に式が
  書け、出たクリーチャーの種族集合は
  {races_of: event.subject} で取る（第607弾は
  subject フィルタで {races_of: self} を使用。
  effect 側の select フィルタで event.subject の
  式を使う形は第606弾の cost_of と同系）。
- 誘発は第三者観測形の move 誘発 {event: move,
  to: bz, subject: {owner: you, filter:
  {types: [creature]}}}（自身の登場でも誘発する
  ため other は付けない）。
- 効果は may [move {select: {zone: graveyard,
  owner: you, count: 1, filter: {types:
  [creature], races: {races_of: event.subject}}},
  to: hand, reason: return}]。
- T1543 ヒドラ型: dmex17-cho03 と同形。
踏み台: T1544（ダークロードのバニラ）、T001
（バニラ2000、種族テスト）、T008（闇のマナ役）。
may の確認は yes_no 決定で来る。候補が1枚
だけの時は選択決定が出ず自動で決まる。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.base.workspace import load_rules  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1543 = (
    "W・ブレイカー\n"
    "自分のクリーチャーが出た時、そのクリーチャーと同じ"
    "種族を１つでも持つクリーチャーを１体、自分の墓地から"
    "手札に戻してもよい。")

FORM_1543 = {
    "id": "T1543", "name": "T1543 ヒドラ型",
    "types": ["creature"], "civs": ["darkness"],
    "cost": 6, "power": 6000, "races": ["ダークロード"],
    "mana": 1, "keywords": ["double_breaker"],
    "text": TEXT_1543,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz",
                  "subject": {"owner": "you",
                              "filter": {"types": ["creature"]}}},
         "effect": [
             {"op": "may",
              "body": [
                  {"op": "move",
                   "select": {"zone": "graveyard", "owner": "you",
                              "count": 1,
                              "filter": {
                                  "types": ["creature"],
                                  "races": {"races_of":
                                            "event.subject"}}},
                   "to": "hand", "reason": "return"}]}]}],
}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def test_pilot619_parse_and_skeleton():
    d = find(PROTO, "T1543")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1543
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _drive_enter(e, play_key, may_answer, pick=None, max_steps=400):
    """play_key のクリーチャーを手札から出し、誘発の
    may に may_answer（"yes"/"no"）で答える。候補が
    複数ある時は pick の defn を選ぶ。相手の charge
    決定まで進める。"""
    played = False
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if played and d["kind"] == "charge" and d["player"] == 1:
            return
        if d["kind"] == "main" and d["player"] == 0 \
                and not played and play_key in keys:
            e.answer([keys.index(play_key)])
            played = True
        elif d["kind"] == "yes_no":
            e.answer([keys.index(may_answer)])
        elif d["kind"] == "pay_mana":
            e.answer([0])
        elif d["kind"] == "choose_cards" and pick is not None:
            idx = [i for i, o in enumerate(d["options"])
                   if o.get("cid") is not None
                   and e.s.cards[o["cid"]].defn == pick]
            assert idx, f"{pick} が候補に無い"
            e.answer(idx[:1])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("相手の charge 決定に到達しなかった")


def test_pilot619_return_shared_race(rules):
    """種族共有の回収: ダークロードが出ると、墓地の
    ダークロード2体が候補になり（種族テストの
    T001 は候補にならない）、選んだ1体が手札に戻る。"""
    e = setup(rules,
              {"bz": ["T1543"], "hand": ["T1544"],
               "mana": ["T008", "T001", "T001"],
               "graveyard": ["T1544", "T1543", "T001"],
               "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _drive_enter(e, "play:T1544", "yes", pick="T1543")
    assert "T1543" in _defns(e, "hand", 0)
    assert _defns(e, "graveyard", 0) == ["T001", "T1544"]


def test_pilot619_decline(rules):
    """対照: may を断れば何も戻らない。"""
    e = setup(rules,
              {"bz": ["T1543"], "hand": ["T1544"],
               "mana": ["T008", "T001", "T001"],
               "graveyard": ["T1544", "T001"],
               "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _drive_enter(e, "play:T1544", "no")
    assert _defns(e, "graveyard", 0) == ["T001", "T1544"]
    assert "T1544" not in _defns(e, "hand", 0)


def test_pilot619_no_shared_race(rules):
    """候補なし: 種族を共有するクリーチャーが墓地に
    いなければ何も戻らない。"""
    e = setup(rules,
              {"bz": ["T1543"], "hand": ["T1544"],
               "mana": ["T008", "T001", "T001"],
               "graveyard": ["T001"],
               "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _drive_enter(e, "play:T1544", "yes")
    assert _defns(e, "graveyard", 0) == ["T001"]


def test_pilot619_self_entry_triggers(rules):
    """自身の登場でも誘発する: ヒドラ自身を出すと、
    墓地のダークロードが手札に戻る（候補1枚のため
    選択決定は出ず自動で決まる）。"""
    e = setup(rules,
              {"hand": ["T1543"],
               "mana": ["T008"] + ["T001"] * 5,
               "graveyard": ["T1544"],
               "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _drive_enter(e, "play:T1543", "yes")
    assert "T1544" in _defns(e, "hand", 0)
    assert _defns(e, "graveyard", 0) == []
    assert _defns(e, "bz", 0) == ["T1543"]
