"""語彙パイロット第550弾: draw_up_to（「カードをN枚まで引いてもよい」）。

新規語彙は足さない: 「N枚まで引く」は op repeat（times: N）の body に
op may＋op draw（count: 1）を入れる確立形で表せる（第532弾ザノウハウの
登録形が同型）。gap 名 draw_up_to は、この確立形が未適用だった
dmr09-v01 のために残っていた。
- T1455 神人類型: dmr09-v01 神人類 ヨミと同形。召喚CIP の up-to-3 ドロー
  （when に reason: summon）＋中央G・リンク＋「カード3枚でリンクして
  いれば、自分のシールドはブレイクされない」。
- シールド保護は第146弾の統一形 kind: replace＋when {event: break,
  player: you}＋if {link_count >= 3}＋instead: [] で表す。partial に
  残っていた when {event: move, from: shield, reason: break} の形は
  ブレイク諮問（_break_candidates）が拾わないため採用しない。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1455 = ("このクリーチャーを召喚してバトルゾーンに出した時、カードを"
             "３枚まで引いてもよい。\nT・ブレイカー\n中央G・リンク（この"
             "クリーチャーまたは自分の他のゴッドをバトルゾーンに出す時、"
             "自分の好きな数のゴッドからカードを１枚ずつリンクを外しても"
             "よい。その後、このクリーチャーを、「右G・リンク」または"
             "「左G・リンク」を持つゴッドにリンクしてもよい）\nこの"
             "クリーチャーがカード３枚でリンクしていれば、自分のシールドは"
             "ブレイクされない。")

FORM_1455 = {
    "id": "T1455", "name": "T1455 神人類型",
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
    "text": TEXT_1455,
}


def test_pilot550_parse_and_skeleton():
    d = find(PROTO, "T1455")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1455
    parse_card(d, TABLES)


def _play_god(e, defn, link_prefix=None, draw_answers=()):
    """手札の defn を召喚し、リンク手順と CIP の may ドローに答える。
    draw_answers: CIP の yes_no への回答列（True=引く）。尽きたら no。
    戻り値: CIP で出た yes_no の回数。"""
    answers = list(draw_answers)
    yes_no = 0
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
            yes_no += 1
            want = answers.pop(0) if answers else False
            e.answer([keys.index("yes" if want else "no")])
        elif entered and d["kind"] not in ("pay_mana",):
            break
        elif d["kind"] == "main" and f"play:{defn}" in keys:
            e.answer([keys.index(f"play:{defn}")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    return yes_no


def test_pilot550_draw_up_to_three(rules):
    """召喚時、3回まで「引いてもよい」が諮問され、途中で止められる。"""
    e = setup(rules, {"hand": ["T1455"], "mana": ["T1455"] + ["T008"] * 11,
                      "shield": ["T001"]},
              {"shield": ["T001"] * 5})
    n = _play_god(e, "T1455", draw_answers=[True, True, False])
    assert n == 3
    hand = e.zlist("hand", 0)
    assert len(hand) == 2          # 2回だけ引いた（3回目は断った）


def test_pilot550_draw_all_three(rules):
    """3回とも引けば3枚増える。"""
    e = setup(rules, {"hand": ["T1455"], "mana": ["T1455"] + ["T008"] * 11,
                      "shield": ["T001"]},
              {"shield": ["T001"] * 5})
    n = _play_god(e, "T1455", draw_answers=[True, True, True])
    assert n == 3
    assert len(e.zlist("hand", 0)) == 3


def _drive_attack(e, attacker_key):
    """相手の attacker_key の攻撃を1回通し、自分の次の charge まで進める。
    置換候補が単独・必須の場合は ask が自動適用して決定は出ないため、
    諮問の有無ではなくシールドの実体（cid）の移動で判定する。"""
    state = {"attacked": False}
    for _ in range(300):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "attack" and not state["attacked"] \
                and attacker_key in keys:
            e.answer([keys.index(attacker_key)])
            state["attacked"] = True
        elif d["kind"] == "choose_replacement":
            hit = next((i for i, k in enumerate(keys)
                        if k.startswith("replace:")), None)
            e.answer([hit if hit is not None else 0])
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
        if state["attacked"] and d["kind"] == "charge" \
                and d["player"] == 0:
            break


def test_pilot550_linked_shields_not_broken(rules):
    """3枚リンク中は自分のシールドがブレイクされない（置換で取り消し）。"""
    e = setup(rules, {"bz": ["T203"], "hand": ["T1455", "T205"],
                      "mana": ["T1455"] + ["T008"] * 14, "shield": ["T001"] * 5},
              {"bz": ["T005"], "shield": ["T001"] * 5})
    _play_god(e, "T1455", link_prefix="bz:T203")
    _play_god(e, "T205", link_prefix="bz:T1455")
    yomi = next(c for c in e.zlist("bz", 0)
                if e.s.cards[c].defn == "T1455")
    assert e.s.cards[yomi].link != 0
    shield_cids = set(e.zlist("shield", 0))
    _drive_attack(e, "attack:T005:player")
    # ブレイク対象に選ばれたシールドも含め、全てシールドゾーンに残る
    assert set(e.zlist("shield", 0)) == shield_cids
    assert not (shield_cids & set(e.zlist("hand", 0)))


def test_pilot550_unlinked_shield_breaks(rules):
    """リンクしていなければ通常どおりブレイクされる（W・ブレイカーで2枚）。"""
    e = setup(rules, {"bz": ["T1455"], "shield": ["T001"] * 5},
              {"bz": ["T005"], "shield": ["T001"] * 5})
    shield_cids = set(e.zlist("shield", 0))
    _drive_attack(e, "attack:T005:player")
    moved = shield_cids & set(e.zlist("hand", 0))
    assert len(moved) == 2
    assert len(e.zlist("shield", 0)) == len(shield_cids) - 2
