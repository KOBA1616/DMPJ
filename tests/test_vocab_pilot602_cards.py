"""第602弾の実カード parse テスト: dm26ex2-mc003
伝説の正体 ギュウジン丸（genius_sympathy、pure 1件。
aliases: dmex15-a008 / dmr20-l02 / dmrp10-g01）。

登録形の照合（source を除く完全一致）と、実カードでの
再確認（天才シンパシーで 71-70=1 になること／召喚時
CIP で相手の場をすべて山札に戻し、6体以上で勝利）。
proto 側の検証は test_vocab_pilot602.py。
"""
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()
ROOT = Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
CID = "dm26ex2-mc003"

TEXT = ("天才シンパシー：自分の水のクリーチャー"
        "（このカードの実行コストを、自分の水の"
        "クリーチャー１体につき10少なくする。"
        "ただしコストは０以下にならない）\n"
        "ワールド・ブレイカー\n"
        "このクリーチャーが召喚によって出た時、"
        "相手は自身のクリーチャーをすべて山札に"
        "加えてシャッフルする。こうして相手が"
        "６体以上山札に加えたら、自分はゲームに勝つ。")

FORM = {
    "id": CID, "name": "伝説の正体 ギュウジン丸",
    "types": ["creature"], "civs": ["water"], "cost": 71,
    "power": 71000, "races": ["ジ・アンサー"], "mana": 1,
    "keywords": ["world_breaker"], "text": TEXT,
    "abilities": [
        {"kind": "static", "zone": "hand", "affects": "self",
         "mod": {"cost": {"amount": -10,
                          "count": {"zone": "bz", "owner": "you",
                                    "filter": {"types": ["creature"],
                                               "civs": ["water"]}}},
                 "cost_min": 0}},
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz",
                  "reason": "summon", "subject": "self"},
         "effect": [
             {"op": "move",
              "select": {"zone": "bz", "owner": "opp",
                         "filter": {"types": ["creature"]},
                         "count": "all"},
              "to": "deck", "reason": "return",
              "as": "returned"},
             {"op": "shuffle", "player": "opp"},
             {"op": "if",
              "cond": {"cmp": [{"var": "returned"}, ">=", 6]},
              "then": [{"op": "win"}]}]}],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_dm26ex2_mc003_form():
    d = find(CONV, CID)
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    parse_card(d, TABLES)
    assert d["source"]["aliases"] == ["dmex15-a008",
                                       "dmr20-l02",
                                       "dmrp10-g01"]


def test_dm26ex2_mc003_not_registered_elsewhere():
    for name in ("real.yaml", "real_vocab.yaml", "real_zone.yaml"):
        assert find(ROOT / "data" / "cards" / name, CID) is None


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _play_real(rules, opp_bz):
    """実カードを水クリーチャー7体（71-70=1）＋水マナ1枚で
    召喚し、CIP が解決した局面を返す。"""
    e = setup(rules,
              {"hand": [CID], "mana": ["T009"],
               "bz": ["T009"] * 7, "shield": ["T001"] * 5},
              {"bz": opp_bz, "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    played = False
    for _ in range(600):
        if e.s.result:
            break
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if played and d["kind"] == "attack" and d["player"] == 0:
            break
        if not played and d["kind"] == "main" \
                and d["player"] == 0 and f"play:{CID}" in keys:
            e.answer([keys.index(f"play:{CID}")])
            played = True
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert played
    return e


def test_dm26ex2_mc003_cip_win_with_six(rules):
    """実カード: 相手の6体を山札に戻して勝利する。"""
    e = _play_real(rules, ["T001"] * 6)
    assert e.s.result and e.s.result["winner"] == 0
    assert _defns(e, "bz", 1) == []


def test_dm26ex2_mc003_cip_no_win_with_five(rules):
    """実カード対照: 5体では勝たない（相手の場は空になる）。"""
    e = _play_real(rules, ["T001"] * 5)
    assert not e.s.result
    assert _defns(e, "bz", 1) == []
