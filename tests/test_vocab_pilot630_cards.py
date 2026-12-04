"""第630弾 battle_win_opponent_filter の実カードテスト。
dmr09-101《無法秘伝 悪・即・斬》の登録形照合と実挙動。
プロトテスト（tests/test_vocab_pilot630.py）とは別 invocation
で実行すること。登録形は提出形と一致（source.aliases 1件は
submit が canon 照合で自動追加）。
実挙動は T1555 型と同形で、実カードで次を確認する。
- ゴッド相手のバトル勝利 → アンタップ
- ゴッド以外相手のバトル初勝利 → アンタップ
- ゴッド以外相手のバトル2度目の勝利 → アンタップしない
- 呪文を使わなければ何も起きない
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = __import__("pathlib").Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REAL_Y = ROOT / "data" / "cards" / "real.yaml"

TABLES = load_tables()

CARD = "dmr09-101"
CHOSEN = "T142"
GOD = "T053"

TEXT_101 = ("アタック・チャンス-アウトレイジ（自分のアウトレイジが攻撃する時、"
            "この呪文をコストを支払わずに唱えてもよい）バトルゾーンにある自分の"
            "クリーチャーを１体選ぶ。このターン、そのクリーチャーがゴッド相手の"
            "バトルに勝った時、そのクリーチャーをアンタップする。そのクリーチャーが"
            "ゴッド以外のクリーチャー相手のバトルにこのターンはじめて勝った時、"
            "そのクリーチャーをアンタップする。")

FORM_101 = {
    "id": CARD, "name": "無法秘伝 悪・即・斬",
    "types": ["spell"], "civs": ["fire"], "cost": 4, "mana": 1,
    "text": TEXT_101,
    "abilities": [
        {"kind": "declare", "zone": "hand",
         "when": {"event": "attack",
                  "subject": {"owner": "you",
                              "filter": {"race_has": "アウトレイジ"}}},
         "effect": [{"op": "may",
                     "body": [{"op": "play_free",
                               "select": {"ref": "self"}}]}]},
    ],
    "spell": [
        {"op": "choose",
         "select": {"zone": "bz", "owner": "you",
                    "filter": {"types": ["creature"]}, "count": 1},
         "as": "chosen"},
        {"op": "delayed_trigger",
         "when": {"event": "battle_win",
                  "subject": {"ref": "chosen"},
                  "opponent": {"filter": {"race_has": "ゴッド"}}},
         "effect": [{"op": "untap", "select": {"ref": "chosen"}}],
         "once": False},
        {"op": "delayed_trigger",
         "when": {"event": "battle_win",
                  "subject": {"ref": "chosen"},
                  "opponent": {"filter": {"not_race_has": "ゴッド"}}},
         "effect": [{"op": "if",
                     "cond": {"not": {"self_marked": "aku_soku_zan_first"}},
                     "then": [{"op": "mark",
                               "name": "aku_soku_zan_first",
                               "of_self": True},
                              {"op": "untap",
                               "select": {"ref": "chosen"}}]}],
         "once": False},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot630_cards_parse(rules):
    d = find(CONV, CARD)
    assert {k: v for k, v in d.items() if k != "source"} == FORM_101
    assert d["source"]["aliases"] == ["dmr09-101m"]
    parse_card(d, TABLES)
    assert find(REAL_Y, CARD) is None


def _in_zone(e, zone, player, defn):
    return any(e.s.cards[c].defn == defn
               for c in e.zlist(zone, player))


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _drive(e, attack_plan=(), stop=None, limit=400,
           on_decision=None):
    state = {"cast": False, "attacked": 0,
             "untapped_before": []}
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        if on_decision:
            on_decision(e, d)
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge":
            e.answer([keys.index("pass")])
        elif kind == "main":
            play = next((k for k in keys if k.startswith(f"play:{CARD}")),
                        None)
            if play is not None and not state["cast"]:
                state["cast"] = True
                e.answer([keys.index(play)])
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer([0])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "choose_cards":
            e.answer([next((i for i, k in enumerate(keys)
                            if CHOSEN in k), 0)])
        elif kind == "attack" and state["attacked"] < len(attack_plan):
            p, atk, tgt = attack_plan[state["attacked"]]
            if d.get("player") == p:
                want = f"attack:{atk}:{tgt}"
                if want in keys:
                    state["untapped_before"].append(
                        not e.s.cards[_bz_cid(e, 0, CHOSEN)].tapped)
                    e.answer([keys.index(want)])
                    state["attacked"] += 1
                elif "pass" in keys:
                    e.answer([keys.index("pass")])
                else:
                    e.answer(list(range(d.get("min", 0))))
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif kind == "yes_no":
            e.answer([keys.index("yes")])
        elif kind == "choose_shields":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop and stop(e):
            break
    return state


def test_pilot630_cards_god_and_first_nongod_untap(rules):
    """実カード: ゴッド勝利→アンタップ、非ゴッド初勝利→アンタップ、
    非ゴッド2度目→アンタップしない。"""
    e = setup(rules,
              {"hand": [CARD], "mana": ["T143"] * 4, "bz": [CHOSEN],
               "shield": ["T001"] * 5},
              {"bz": [GOD, "T001", "T002"], "shield": ["T001"] * 5},
              filler="T001")
    for defn in (GOD, "T001", "T002"):
        e.s.cards[_bz_cid(e, 1, defn)].tapped = True
    st = _drive(e, attack_plan=((0, CHOSEN, GOD),
                                (0, CHOSEN, "T001"),
                                (0, CHOSEN, "T002")),
                stop=lambda e: _in_zone(e, "graveyard", 1, GOD)
                and _in_zone(e, "graveyard", 1, "T001")
                and _in_zone(e, "graveyard", 1, "T002")
                and e.s.cards[_bz_cid(e, 0, CHOSEN)].tapped)
    assert st["cast"]
    assert st["attacked"] == 3
    assert st["untapped_before"] == [True, True, True]
    assert _in_zone(e, "graveyard", 1, GOD)
    assert _in_zone(e, "graveyard", 1, "T001")
    assert _in_zone(e, "graveyard", 1, "T002")
    assert e.s.cards[_bz_cid(e, 0, CHOSEN)].tapped


def test_pilot630_cards_no_spell_no_untap(rules):
    """実カード: 呪文を使わなければ3回攻撃できない（1回で止まる）。"""
    e = setup(rules,
              {"bz": [CHOSEN], "shield": ["T001"] * 5},
              {"bz": [GOD, "T001", "T002"], "shield": ["T001"] * 5},
              filler="T001")
    for defn in (GOD, "T001", "T002"):
        e.s.cards[_bz_cid(e, 1, defn)].tapped = True
    st = _drive(e, attack_plan=((0, CHOSEN, GOD),
                                (0, CHOSEN, "T001"),
                                (0, CHOSEN, "T002")),
                stop=lambda e: _in_zone(e, "graveyard", 1, GOD)
                and e.s.turn >= 2)
    assert not st["cast"]
    assert st["attacked"] == 1
    assert st["untapped_before"] == [True]
    assert _in_zone(e, "graveyard", 1, GOD)
    assert e.s.cards[_bz_cid(e, 0, CHOSEN)].tapped
