"""第655弾 battles_do_not_happen の実カードテスト。
dm24bd5-009《海遊妖精アルメリア / 「海中でなんだか歌が聞こえるね!!」》
の登録形照合と実挙動。プロトテスト（tests/test_vocab_pilot655.py）とは
別 invocation で実行すること。登録形は提出形と一致（source に aliases
は無い。同名別刷りなし）。

実挙動は T1580/T1581 型と同形で、実カードで次を確認する。
- クリーチャー面: 相手がマッハファイターでアンタップした自分の
  T004 へ攻撃すると、バトルは行われない
- 呪文面: 選んだ2体は次の自分のターンのはじめまで攻撃もブロックも
  できない（選ばれなかった相手の T002 は攻撃でき、自分のターン2の
  はじめに禁止が切れて自分の T001 も攻撃できる）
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

CARD = "dm24bd5-009"

TEXT_CARD = ("海遊妖精アルメリア: 自分のアンタップしているクリーチャーの"
             "バトルは行われない。 ／ 「海中でなんだか歌が聞こえるね!!」: "
             "S・トリガー（この呪文をシールドゾーンから手札に加える時、"
             "コストを支払わずにすぐ唱えてもよい）\nこのゲームに参加している"
             "プレイヤーの数まで、クリーチャーを選ぶ。次の自分のターンの"
             "はじめまで、それらは攻撃もブロックもできない。")

FORM_CARD = {
    "id": CARD,
    "name": "海遊妖精アルメリア / 「海中でなんだか歌が聞こえるね!!」",
    "mana": 1, "text": TEXT_CARD,
    "faces": [
        {"name": "海遊妖精アルメリア",
         "types": ["creature"], "civs": ["water"],
         "cost": 2, "power": 2000,
         "races": ["マジック・スノーフェアリー"],
         "abilities": [
             {"kind": "replace",
              "when": {"event": "battle_start",
                       "opponent": {"owner": "you",
                                    "filter": {"tapped": False}}},
              "instead": [{"op": "cancel_attack"}]},
         ]},
        {"name": "「海中でなんだか歌が聞こえるね!!」",
         "types": ["spell"], "civs": ["water"],
         "cost": 4, "keywords": ["s_trigger"],
         "spell": [
             {"op": "modify",
              "select": {"zone": "bz", "owner": "any",
                         "filter": {"types": ["creature"]},
                         "count": 2, "up_to": True},
              "mod": {"deny": ["attack_player", "attack_creature",
                               "block"]},
              "duration": "until_next_own_turn_start"},
         ]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot655_cards_parse(rules):
    d = find(CONV, CARD)
    assert {k: v for k, v in d.items() if k != "source"} == FORM_CARD
    assert "aliases" not in d["source"]
    parse_card(d, TABLES)
    assert find(REAL_Y, CARD) is None


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _in_zone(e, zone, player, defn):
    return any(e.s.cards[c].defn == defn
               for c in e.zlist(zone, player))


def _drive(e, plays=(), attack_plan=(), stop=None, limit=500):
    """plays は (player, play_key) の列。メイン決定で順に出す。
    攻撃計画は順に試し、選択肢に無い攻撃は飛ばして次を試す。
    ブロック決定は no_block。"""
    plays = list(plays)
    state = {"played": 0, "attacked": 0, "choose_cards": 0,
             "choose_replacement": 0}
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "main" and plays and d.get("player") == plays[0][0] \
                and plays[0][1] in keys:
            e.answer([keys.index(plays[0][1])])
            plays.pop(0)
            state["played"] += 1
        elif kind == "attack" and state["attacked"] < len(attack_plan):
            p, atk, tgt = attack_plan[state["attacked"]]
            if d.get("player") == p:
                want = f"attack:{atk}:{tgt}"
                if want in keys:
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
        elif kind == "block":
            e.answer([keys.index("no_block")])
        elif kind == "choose_replacement":
            state["choose_replacement"] += 1
            hit = [i for i, k in enumerate(keys) if k.startswith("replace:")]
            e.answer([hit[0]] if hit else [keys.index("decline")])
        elif kind == "choose_cards":
            state["choose_cards"] += 1
            want = [i for i, k in enumerate(keys)
                    if "T001" in k or "T004" in k]
            e.answer(want[:2] if want else [0])
        elif kind == "choose_shields":
            e.answer(list(range(d.get("min", 0))))
        elif kind == "yes_no":
            e.answer([keys.index("yes")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind in ("charge", "main"):
            e.answer([keys.index("pass")] if "pass" in keys else [0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop and stop(e):
            break
    return state


def test_pilot655_cards_creature_no_battle(rules):
    """実カード: クリーチャー面を召喚し、相手がマッハファイターで
    アンタップした自分の T004 へ攻撃すると、バトルは行われない。"""
    e = setup(rules,
              {"hand": [CARD], "mana": ["T1482"] * 2,
               "bz": ["T004"], "shield": ["T001"] * 5},
              {"hand": ["T1582"], "mana": ["T1482"] * 2,
               "shield": ["T001"] * 5},
              filler="T001")
    st = _drive(e, plays=((0, f"play:{CARD}:0"), (1, "play:T1582")),
                attack_plan=((1, "T1582", "T004"),),
                stop=lambda e: e.s.turn >= 3)
    assert st["played"] == 2
    assert st["attacked"] == 1
    assert st["choose_replacement"] == 0
    assert _in_zone(e, "bz", 0, CARD)
    assert _in_zone(e, "bz", 0, "T004")
    assert _in_zone(e, "bz", 1, "T1582")
    assert not _in_zone(e, "graveyard", 0, "T004")
    assert not _in_zone(e, "graveyard", 1, "T1582")
    assert len(e.zlist("shield", 0)) == 5
    assert len(e.zlist("shield", 1)) == 5


def test_pilot655_cards_spell_denies_attack(rules):
    """実カード: 呪文面を唱え、選んだ2体（自分の T001 と相手の T004）
    は次の自分のターンのはじめまで攻撃できない。選ばれなかった
    相手の T002 は攻撃でき、自分のターン2のはじめに禁止が切れて
    自分の T001 も攻撃できる。"""
    e = setup(rules,
              {"hand": [CARD], "mana": ["T1482"] * 4,
               "bz": ["T001"], "shield": ["T001"] * 5},
              {"bz": ["T004", "T002"], "shield": ["T001"] * 5},
              filler="T001")
    e.s.cards[_bz_cid(e, 0, "T001")].entered_turn = -1
    e.s.cards[_bz_cid(e, 1, "T002")].entered_turn = -1
    e.s.cards[_bz_cid(e, 1, "T004")].entered_turn = -1
    plan = [(1, "T004", "player"), (1, "T002", "player"),
            (0, "T001", "player")]
    consumed = [False, False, False]

    def drive_spell(e, stop=None, limit=500):
        for _ in range(limit):
            d = e.advance()
            if d is None or e.s.result is not None:
                break
            kind = d["kind"]
            keys = [o["key"] for o in d["options"]]
            if kind == "main" and d.get("player") == 0 \
                    and f"play:{CARD}:1" in keys:
                e.answer([keys.index(f"play:{CARD}:1")])
            elif kind == "attack":
                hit = None
                for i, (p, atk, tgt) in enumerate(plan):
                    if not consumed[i] and d.get("player") == p \
                            and f"attack:{atk}:{tgt}" in keys:
                        hit = i
                        break
                if hit is not None:
                    e.answer([keys.index(
                        f"attack:{plan[hit][1]}:{plan[hit][2]}")])
                    consumed[hit] = True
                elif "pass" in keys:
                    e.answer([keys.index("pass")])
                else:
                    e.answer(list(range(d.get("min", 0))))
            elif kind == "block":
                e.answer([keys.index("no_block")])
            elif kind == "choose_cards":
                want = [i for i, k in enumerate(keys)
                        if "T001" in k or "T004" in k]
                e.answer(want[:2])
            elif kind == "choose_shields":
                e.answer(list(range(d.get("min", 0))))
            elif kind == "yes_no":
                e.answer([keys.index("yes")])
            elif kind == "pay_mana":
                e.answer([0])
            elif kind in ("charge", "main"):
                e.answer([keys.index("pass")] if "pass" in keys else [0])
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d.get("min", 0))))
            if stop and stop(e):
                break

    drive_spell(e, stop=lambda e: len(e.zlist("shield", 1)) == 4)
    assert consumed == [False, True, True]  # T004 は攻撃できず
    assert len(e.zlist("shield", 0)) == 4  # T002 の攻撃で1枚ブレイク
    assert len(e.zlist("shield", 1)) == 4  # ターン2の T001 の攻撃で1枚
    assert _in_zone(e, "bz", 1, "T004")
    assert _in_zone(e, "bz", 1, "T002")
    assert _in_zone(e, "bz", 0, "T001")
