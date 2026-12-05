"""語彙パイロット第550弾の実カード parse テスト（ラウンド584で登録）。

draw_up_to 家族:
- dmr09-v01 神人類 ヨミ: 召喚CIP の「３枚まで引く」（repeat＋may＋draw）
  ＋中央G・リンク＋3枚リンク時のシールド保護（replace event: break）
実挙動は proto のリンク相手（T203/T205）と攻撃役（T005）で固定する。
"""
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402

TABLES = load_tables()
CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

FORM_V01 = {
    "id": "dmr09-v01", "name": "神人類 ヨミ",
    "types": ["creature"], "civs": ["zero"], "cost": 8,
    "power": 12000, "races": ["ゴッド・ノヴァ", "オラクル"],
    "mana": 1, "keywords": ["triple_breaker", "center_g_link"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "reason": "summon",
                  "subject": "self"},
         "effect": [{"op": "repeat", "times": 3,
                     "body": [{"op": "may",
                               "body": [{"op": "draw", "count": 1}]}]}]},
        {"kind": "replace",
         "when": {"event": "break", "player": "you"},
         "if": {"cmp": [{"link_count": "self"}, ">=", 3]},
         "instead": []},
    ],
    "text": ("このクリーチャーを召喚してバトルゾーンに出した時、カードを"
             "３枚まで引いてもよい。\nT・ブレイカー\n中央G・リンク"
             "（このクリーチャーまたは自分の他のゴッドをバトルゾーンに"
             "出す時、自分の好きな数のゴッドからカードを１枚ずつリンクを"
             "外してもよい。その後、このクリーチャーを、「右G・リンク」"
             "または「左G・リンク」を持つゴッドにリンクしてもよい）\n"
             "このクリーチャーがカード３枚でリンクしていれば、自分の"
             "シールドはブレイクされない。"),
}


def test_v01_parse_and_skeleton():
    d = find(CONV, "dmr09-v01")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_V01
    parse_card(d, TABLES)


def _play_god(e, defn, link_prefix=None):
    """手札の defn を召喚し、リンク手順に答える（CIP の may は全て断る）。"""
    entered = False
    for _ in range(80):
        d = e.advance()
        if d is None:
            break
        if any(e.s.cards[c].defn == defn for c in e.zlist("bz", 0)):
            entered = True
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "choose_unlink":
            e.answer([keys.index("done")])
        elif d["kind"] == "choose_link_target":
            if link_prefix:
                e.answer([next(i for i, k in enumerate(keys)
                               if k.startswith(link_prefix))])
            else:
                e.answer([keys.index("pass")])
        elif d["kind"] == "yes_no" and entered:
            e.answer([keys.index("no")])
        elif entered and d["kind"] not in ("pay_mana",):
            break
        elif d["kind"] == "main" and f"play:{defn}" in keys:
            e.answer([keys.index(f"play:{defn}")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))


def test_v01_linked_shields_not_broken():
    """実カード: 3枚リンク中はシールドがブレイクされない。"""
    rules = full_rules()
    e = scenario.build(rules, {
        "p0": {"bz": ["T203"], "hand": ["dmr09-v01", "T205"],
               "mana": ["dmr09-v01"] + ["T008"] * 14,
               "shield": ["T001"] * 5},
        "p1": {"bz": ["T005"], "shield": ["T001"] * 5},
        "seed": 584})
    _play_god(e, "dmr09-v01", link_prefix="bz:T203")
    _play_god(e, "T205", link_prefix="bz:dmr09-v01")
    yomi = next(c for c in e.zlist("bz", 0)
                if e.s.cards[c].defn == "dmr09-v01")
    assert e.s.cards[yomi].link != 0
    shield_cids = set(e.zlist("shield", 0))
    attacked = False
    for _ in range(300):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "attack" and not attacked \
                and "attack:T005:player" in keys:
            e.answer([keys.index("attack:T005:player")])
            attacked = True
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
        if attacked and d["kind"] == "charge" and d["player"] == 0:
            break
    assert attacked
    assert set(e.zlist("shield", 0)) == shield_cids
    assert not (shield_cids & set(e.zlist("hand", 0)))
