"""語彙パイロット第617弾: or_filter
（自分の他のクリーチャーがどこからでも自分の墓地に
置かれた時、相手の「ブロッカー」を持つクリーチャー
または相手のパワー5000以下のクリーチャーを1体、
破壊する、pure 1件）。

新規語彙なし。フィルタの OR は既存の any_of
（defs FILTER_KEYS にあり、selectors.filter_match が
実装済み）で足りる:
- 誘発は第三者観測形の move 誘発（確立形）:
  when {event: move, to: graveyard, subject:
  {owner: you, other: true, filter:
  {types: [creature]}}}。from を書かないのが
  「どこからでも」に対応する。other: true で
  このクリーチャー自身の移動は数えない。
- 効果は destroy {select: {zone: bz, owner: opp,
  count: 1, filter: {any_of: [{keyword: blocker},
  {power_le: 5000}]}}}。keyword フィルタと
  power_le（式フィルタ）はどちらも既存。
- T1538 ムスタング型: dmr08-sec02 と同形。
踏み台: T001（バニラ2000）、T1446（バニラ2000）、
T1085（強ブロッカー6000）、T1539（強バニラ7000、
本弾の踏み台）、T686（相手に1枚捨てさせる呪文）、
T008（闇のマナ役）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.base.workspace import load_rules  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1538 = (
    "W・ブレイカー（このクリーチャーはシールドを２枚"
    "ブレイクする）自分の他のクリーチャーがどこからでも"
    "自分の墓地に置かれた時、相手の「ブロッカー」を持つ"
    "クリーチャーまたは相手のパワー5000以下の"
    "クリーチャーを１体、破壊する。")

FORM_1538 = {
    "id": "T1538", "name": "T1538 ムスタング型",
    "types": ["creature"], "civs": ["fire"],
    "cost": 6, "power": 6000, "races": ["アウトレイジ"],
    "mana": 1, "keywords": ["double_breaker"],
    "text": TEXT_1538,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "graveyard",
                  "subject": {"owner": "you", "other": True,
                              "filter": {"types": ["creature"]}}},
         "effect": [
             {"op": "destroy",
              "select": {"zone": "bz", "owner": "opp", "count": 1,
                         "filter": {"any_of": [{"keyword": "blocker"},
                                                {"power_le": 5000}]}}}]}],
}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def test_pilot617_parse_and_skeleton():
    d = find(PROTO, "T1538")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1538
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _pick(e, d, defn):
    idx = [i for i, o in enumerate(d["options"])
           if o.get("cid") is not None
           and e.s.cards[o["cid"]].defn == defn]
    assert idx, f"{defn} が選択肢に無い"
    e.answer(idx[:1])


def _drive(e, script, stop_charges_p0=2, max_steps=600):
    """script は (kind, player, key) の列。該当する決定で
    その key を答える。choose_cards は script の
    ("choose", defn) 項目で答える。自分の charge が
    stop_charges_p0 回目に来たら止める。"""
    charges_p0 = 0
    used = [False] * len(script)
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "charge" and d["player"] == 0:
            charges_p0 += 1
            if charges_p0 >= stop_charges_p0:
                return
        done = False
        for i, item in enumerate(script):
            if used[i]:
                continue
            if item[0] == "choose" and d["kind"] == "choose_cards":
                _pick(e, d, item[1])
                used[i] = True
                done = True
                break
            if item[0] == "block" and d["kind"] == "block":
                _pick(e, d, item[1])
                used[i] = True
                done = True
                break
            if len(item) == 3 and d["kind"] == item[0] \
                    and d["player"] == item[1] and item[2] in keys:
                e.answer([keys.index(item[2])])
                used[i] = True
                done = True
                break
        if done:
            continue
        if "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("自分の charge 決定に到達しなかった")


def test_pilot617_blocker_branch_by_battle(rules):
    """キーワード分岐: 自分のクリーチャーがブロック
    されて破壊されると誘発し、パワー6000でも
    ブロッカーであれば破壊できる。"""
    e = setup(rules,
              {"bz": ["T1538", "T001"], "shield": ["T001"] * 5},
              {"bz": ["T1085"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _drive(e, [("attack", 0, "attack:T001:player"),
               ("block", "T1085"),
               ("choose", "T1085")])
    assert _defns(e, "graveyard", 0) == ["T001"]
    assert _defns(e, "graveyard", 1) == ["T1085"]
    assert _defns(e, "bz", 1) == []


def test_pilot617_power_branch_and_exclusion(rules):
    """パワー分岐と除外: パワー7000の非ブロッカーは
    対象にならず、パワー2000の非ブロッカーだけが
    選べて破壊される。"""
    e = setup(rules,
              {"bz": ["T1538", "T1446"], "shield": ["T001"] * 5},
              {"bz": ["T1539", "T001"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _drive(e, [("attack", 1, "attack:T1539:player"),
               ("attack", 0, "attack:T1446:T1539"),
               ("choose", "T001")])
    assert _defns(e, "graveyard", 0) == ["T1446"]
    assert _defns(e, "graveyard", 1) == ["T001"]
    assert _defns(e, "bz", 1) == ["T1539"]


def test_pilot617_no_candidate(rules):
    """候補なし: 相手のクリーチャーがパワー7000の
    非ブロッカーだけなら、誘発しても何も破壊されない。"""
    e = setup(rules,
              {"bz": ["T1538", "T1446"], "shield": ["T001"] * 5},
              {"bz": ["T1539"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _drive(e, [("attack", 1, "attack:T1539:player"),
               ("attack", 0, "attack:T1446:T1539")])
    assert _defns(e, "graveyard", 0) == ["T1446"]
    assert _defns(e, "bz", 1) == ["T1539"]
    assert _defns(e, "graveyard", 1) == []


def test_pilot617_self_does_not_trigger(rules):
    """自己除外: ムスタング自身が墓地に置かれても
    誘発しない（相手のブロッカーは残る）。"""
    e = setup(rules,
              {"bz": ["T1538"], "shield": ["T001"] * 5},
              {"bz": ["T1539", "T1085"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _drive(e, [("attack", 1, "attack:T1539:player"),
               ("attack", 0, "attack:T1538:T1539")])
    assert _defns(e, "graveyard", 0) == ["T1538"]
    assert _defns(e, "bz", 1) == ["T1085", "T1539"]


def test_pilot617_from_hand_discard_triggers(rules):
    """どこからでも: 手札から捨てられた場合も誘発する。"""
    e = setup(rules,
              {"hand": ["T001"], "bz": ["T1538"],
               "shield": ["T001"] * 5},
              {"hand": ["T686"], "mana": ["T008", "T001"],
               "bz": ["T1085"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _drive(e, [("main", 1, "play:T686"),
               ("choose", "T001"),
               ("choose", "T1085")])
    assert _defns(e, "graveyard", 0) == ["T001"]
    # 相手の墓地には唱えた T686 自身も入る
    assert "T1085" in _defns(e, "graveyard", 1)
    assert _defns(e, "bz", 1) == []
