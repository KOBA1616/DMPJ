"""語彙パイロット第565弾: shield_count_tiers（自分のシールド枚数で
ドロー枚数が段階的に変わる形、pure 1件）。

新規語彙は足さない: 「シールドが0枚なら3枚、1枚なら2枚、2枚なら
1枚引く」は op if の cmp 連鎖（{count: {zone: shield, owner: you}}
との等値照合）で表せる。残っていた dm32-079 アストラル・ラッシュは
進化（evolve_from {race_has: サイバー}）＋ CIP 誘発
（when {event: move, to: bz, reason: summon, subject: self}）＋
その後のバウンス may（op bounce の確立形）で足り、gap は split が
段階照合を組まなかっただけのドリフトだった。
- T1481 アストラル型: dm32-079 と同形。
- T1482 進化元役: サイバー・ウイルス。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1481 = ("進化-自分の「サイバー」と種族にあるクリーチャー１体の"
             "上に置く。\n"
             "このクリーチャーをバトルゾーンに出した時、自分の"
             "シールドが１枚もなければカードを３枚引き、１枚だけ"
             "あれば２枚引き、２枚ちょうどあれば１枚引く。その後、"
             "バトルゾーンのクリーチャーを１体選び、持ち主の手札に"
             "戻してもよい。")

_SHIELD_COUNT = {"count": {"zone": "shield", "owner": "you"}}


def _tier(n, draw):
    return {"op": "if",
            "cond": {"cmp": [dict(_SHIELD_COUNT), "==", n]},
            "then": [{"op": "draw", "count": draw}]}


FORM_1481 = {
    "id": "T1481", "name": "T1481 アストラル型",
    "types": ["creature", "evolution"], "civs": ["water"], "cost": 4,
    "power": 5000, "races": ["サイバー・ウイルス"], "mana": 1,
    "evolve_from": {"race_has": "サイバー"},
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             _tier(0, 3), _tier(1, 2), _tier(2, 1),
             {"op": "may",
              "body": [{"op": "bounce",
                        "select": {"zone": "bz", "owner": "any",
                                   "filter": {"types": ["creature"]},
                                   "count": 1}}]}]}],
    "text": TEXT_1481,
}


def test_pilot565_parse_and_skeleton():
    d = find(PROTO, "T1481")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1481
    parse_card(d, TABLES)


def _play_1481(e, bounce_key=None):
    """T1481 を進化で出し、CIP の may まで進める。
    bounce_key が None なら may を断る。戻り値: may 時点の自分の手札数。"""
    played = False
    for _ in range(200):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if not played and d["kind"] == "main" and "play:T1481" in keys:
            e.answer([keys.index("play:T1481")])
            played = True
        elif d["kind"] == "yes_no":
            hand_at_may = len(e.zlist("hand", 0))
            if bounce_key is None:
                e.answer([keys.index("no")])
                return hand_at_may
            e.answer([keys.index("yes")])   # バウンスの選択へ進む
        elif d["kind"] == "choose_cards" and bounce_key is not None:
            e.answer([keys.index(bounce_key)])
            e.advance()   # バウンスの適用は次の決定で反映される
            return len(e.zlist("hand", 0))
        elif d["kind"] in ("choose_evo_source", "pay_mana"):
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("CIP の may に到達しなかった")


def _setup_with_shields(n):
    return ({"bz": ["T1482"], "hand": ["T1481"], "mana": ["T1482"] * 4,
             "shield": ["T001"] * n},
            {"bz": ["T001"], "shield": ["T001"] * 5})


def test_pilot565_zero_shields_draws_three(rules):
    """シールド0枚なら3枚引く。"""
    p0, p1 = _setup_with_shields(0)
    e = setup(rules, p0, p1)
    assert _play_1481(e) == 3
    assert len(e.zlist("deck", 0)) == 17


def test_pilot565_one_shield_draws_two(rules):
    """シールド1枚なら2枚引く。"""
    p0, p1 = _setup_with_shields(1)
    e = setup(rules, p0, p1)
    assert _play_1481(e) == 2
    assert len(e.zlist("deck", 0)) == 18


def test_pilot565_two_shields_draws_one(rules):
    """シールド2枚ちょうどなら1枚引く。"""
    p0, p1 = _setup_with_shields(2)
    e = setup(rules, p0, p1)
    assert _play_1481(e) == 1
    assert len(e.zlist("deck", 0)) == 19


def test_pilot565_three_plus_shields_no_draw_and_bounce(rules):
    """シールド3枚以上では引かない。その後のバウンスで相手の
    クリーチャーを持ち主の手札に戻せる。"""
    p0, p1 = _setup_with_shields(5)
    e = setup(rules, p0, p1)
    assert _play_1481(e, bounce_key="bz:T001:0") == 0
    assert len(e.bz_tops(1)) == 0             # 相手の場が空いた
    assert len(e.zlist("hand", 1)) == 1        # 相手の手札に戻った
    assert len(e.zlist("deck", 0)) == 20       # 引いていない
