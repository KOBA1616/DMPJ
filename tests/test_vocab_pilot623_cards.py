"""第623弾 same_race_match の実カードテスト。
dm26ex4-056《凶星王ダーク・ヒドラ / 魂と記憶の盾》（ツインパクト）
の登録形照合と実挙動。プロトテスト
（tests/test_vocab_pilot623.py）とは別 invocation
で実行すること。登録形は提出形と一致（source 以外。
text は submit の正規化後の形）。
"""
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REAL_Y = ROOT / "data" / "cards" / "real.yaml"

TABLES = load_tables()

TEXT_056 = ("凶星王ダーク・ヒドラ: W・ブレイカー "
            "自分のクリーチャーが出た時、そのクリーチャーと同じ種族を"
            "持つクリーチャーを１体、自分の墓地から手札に戻してもよい。"
            " ／ 魂と記憶の盾: 進化ではないクリーチャーを１体選び、"
            "シールド化する。")

FORM_056 = {
    "id": "dm26ex4-056",
    "name": "凶星王ダーク・ヒドラ / 魂と記憶の盾",
    "faces": [
        {"name": "凶星王ダーク・ヒドラ",
         "types": ["creature"], "civs": ["darkness"],
         "cost": 6, "power": 6000, "races": ["ダークロード"],
         "keywords": ["double_breaker"],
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
                        "to": "hand", "reason": "return"}]}]}]},
        {"name": "魂と記憶の盾",
         "types": ["spell"], "civs": ["light", "water"], "cost": 3,
         "spell": [
             {"op": "move",
              "select": {"zone": "bz", "owner": "any",
                         "filter": {"types": ["creature"],
                                    "evolution": False},
                         "count": 1},
              "to": "shield", "reason": "charge"}]},
    ],
    "mana": 1,
    "text": TEXT_056,
}

HYDRA = "dm26ex4-056"


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot623_cards_parse(rules):
    d = find(CONV, HYDRA)
    assert {k: v for k, v in d.items() if k != "source"} == FORM_056
    parse_card(d, TABLES)
    assert find(REAL_Y, HYDRA) is None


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


def _drive(e, play_kind, play_key, picks, max_steps=500):
    """play_key で行動し、choose_cards は picks の defn 順に選ぶ。
    相手の charge 決定まで進める。"""
    played = False
    picks = list(picks)
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if played and d["kind"] == "charge" and d["player"] == 1:
            return
        if d["kind"] == play_kind and d["player"] == 0 \
                and not played and play_key in keys:
            e.answer([keys.index(play_key)])
            played = True
        elif d["kind"] == "pay_mana":
            e.answer(list(range(d.get("min", 1))))
        elif d["kind"] == "choose_cards" and picks:
            pick = picks.pop(0)
            idx = [i for i, o in enumerate(d["options"])
                   if o.get("cid") is not None
                   and e.s.cards[o["cid"]].defn == pick]
            assert idx, f"{pick} が候補に無い"
            e.answer(idx[:1])
        elif d["kind"] == "yes_no":
            e.answer([keys.index("yes")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("相手の charge 決定に到達しなかった")


def test_pilot623_cards_return_shared_race(rules):
    """実カードのクリーチャー面: ダークロードが出ると、
    墓地のダークロードが手札に戻る。"""
    e = setup(rules,
              {"bz": [HYDRA], "hand": ["T1544"],
               "mana": ["T008", "T001", "T001"],
               "graveyard": ["T1544", HYDRA, "T001"],
               "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _drive_enter(e, "play:T1544", "yes", pick=HYDRA)
    assert HYDRA in _defns(e, "hand", 0)
    assert _defns(e, "graveyard", 0) == ["T001", "T1544"]


def test_pilot623_cards_spell_face_shieldize(rules):
    """実カードの呪文面「魂と記憶の盾」: 進化ではない
    クリーチャー T001 を選ぶと、持ち主のシールドに
    なる（シールド6枚）。進化の T017 は残る。"""
    e = setup(rules,
              {"hand": [HYDRA], "mana": ["T030"] * 3,
               "shield": ["T001"] * 5},
              {"bz": ["T001", "T017"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _drive(e, "main", f"play:{HYDRA}:1", ["T001"])
    assert "T001" in _defns(e, "shield", 1)
    assert len(_defns(e, "shield", 1)) == 6
    assert "T017" in _defns(e, "bz", 1)
    assert "T001" not in _defns(e, "bz", 1)


def test_pilot623_cards_spell_face_evolution_only(rules):
    """対照: 進化クリーチャーしかいなければ
    シールド化の対象が無く、何も起きない。"""
    e = setup(rules,
              {"hand": [HYDRA], "mana": ["T030"] * 3,
               "shield": ["T001"] * 5},
              {"bz": ["T017"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _drive(e, "main", f"play:{HYDRA}:1", [])
    assert "T017" in _defns(e, "bz", 1)
    assert len(_defns(e, "shield", 1)) == 5
