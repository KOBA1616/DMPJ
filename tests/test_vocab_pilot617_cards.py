"""第617弾 or_filter の実カードテスト。
dmr08-sec02《誇り高き破壊者 ムスタング》の登録形
照合と実挙動。プロトテスト
（tests/test_vocab_pilot617.py）とは別 invocation
で実行すること。踏み台はプロトテストと同じ
（T001＝バニラ2000、T1446＝バニラ2000、T1085＝
強ブロッカー6000、T1539＝強バニラ7000、T686＝
手札破壊呪文、T008＝闇マナ）。登録形は提出形と
一致（source 以外）。
"""
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REAL_Y = ROOT / "data" / "cards" / "real.yaml"

TEXT = (
    "W・ブレイカー（このクリーチャーはシールドを２枚"
    "ブレイクする）自分の他のクリーチャーがどこからでも"
    "自分の墓地に置かれた時、相手の「ブロッカー」を持つ"
    "クリーチャーまたは相手のパワー5000以下の"
    "クリーチャーを１体、破壊する。")

FORM = {
    "id": "dmr08-sec02", "name": "誇り高き破壊者 ムスタング",
    "types": ["creature"], "civs": ["fire"],
    "cost": 6, "power": 6000, "races": ["アウトレイジ"],
    "mana": 1, "keywords": ["double_breaker"],
    "text": TEXT,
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

SELF = "dmr08-sec02"


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_dmr08_sec02_form():
    d = find(CONV, "dmr08-sec02")
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    assert find(REAL_Y, "dmr08-sec02") is None


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _pick(e, d, defn):
    idx = [i for i, o in enumerate(d["options"])
           if o.get("cid") is not None
           and e.s.cards[o["cid"]].defn == defn]
    assert idx, f"{defn} が選択肢に無い"
    e.answer(idx[:1])


def _drive(e, script, max_steps=600):
    charges_p0 = 0
    used = [False] * len(script)
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "charge" and d["player"] == 0:
            charges_p0 += 1
            if charges_p0 >= 2:
                return
        done = False
        for i, item in enumerate(script):
            if used[i]:
                continue
            if item[0] in ("choose", "block") \
                    and d["kind"] in ("choose_cards", "block"):
                if (item[0] == "choose") != (d["kind"] == "choose_cards"):
                    continue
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


def test_dmr08_sec02_blocker_branch_by_battle(rules):
    """自分のクリーチャーがブロックされて破壊されると
    誘発し、パワー6000のブロッカーを破壊する。"""
    e = setup(rules,
              {"bz": [SELF, "T001"], "shield": ["T001"] * 5},
              {"bz": ["T1085"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _drive(e, [("attack", 0, "attack:T001:player"),
               ("block", "T1085"),
               ("choose", "T1085")])
    assert _defns(e, "graveyard", 0) == ["T001"]
    assert _defns(e, "graveyard", 1) == ["T1085"]


def test_dmr08_sec02_power_branch_and_exclusion(rules):
    """パワー7000の非ブロッカーは対象にならず、
    パワー2000の非ブロッカーだけが破壊される。"""
    e = setup(rules,
              {"bz": [SELF, "T1446"], "shield": ["T001"] * 5},
              {"bz": ["T1539", "T001"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _drive(e, [("attack", 1, "attack:T1539:player"),
               ("attack", 0, "attack:T1446:T1539"),
               ("choose", "T001")])
    assert _defns(e, "graveyard", 0) == ["T1446"]
    assert _defns(e, "graveyard", 1) == ["T001"]
    assert _defns(e, "bz", 1) == ["T1539"]


def test_dmr08_sec02_self_does_not_trigger(rules):
    """ムスタング自身が墓地に置かれても誘発しない。"""
    e = setup(rules,
              {"bz": [SELF], "shield": ["T001"] * 5},
              {"bz": ["T1539", "T1085"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _drive(e, [("attack", 1, "attack:T1539:player"),
               ("attack", 0, f"attack:{SELF}:T1539")])
    assert _defns(e, "graveyard", 0) == [SELF]
    assert _defns(e, "bz", 1) == ["T1085", "T1539"]
