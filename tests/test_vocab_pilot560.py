"""語彙パイロット第560弾: reveal_count_effect（見せた進化クリーチャーの
枚数に応じた回数、相手クリーチャーを選んでパワー低下）。

新規語彙は足さない: 「自分の手札にある進化クリーチャーを好きな数
見せる」は choose {zone: hand, filter: {types: [creature],
evolution: true}, count: any, reveal: true} ＋ as 束縛（第557弾の
reveal_count_draw と同基盤）。「見せたクリーチャー１体につき、相手の
クリーチャーを１体選ぶ」は op repeat の over 形（第233弾: 束縛した
カード1枚ずつに body を適用）で表し、各反復で独立に選び直すため
「同じクリーチャーを２回以上選んでもよい」も自然に満たす。
パワー低下は modify {power: -2000} duration: end_of_turn の確立形。
- T1472 ヤミノゼキア型: dm32-025 死神獣ヤミノゼキアと同形。
- T1473 進化役: 手札に置く進化クリーチャーの踏み台。

観察上の注意: bz は共有ゾーンなので相手のクリーチャーは
e.bz_tops(1) で取る。end_of_turn の mod はターン終了で消えるため、
パワーの照合は CIP 解決直後の自分の攻撃決定の時点で行う
（攻撃できる T001 を自軍に置いて攻撃決定を残す）。
"""
import os
from collections import Counter

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1472 = ("ブロッカー\n"
             "このクリーチャーをバトルゾーンに出した時、自分の手札にある"
             "進化クリーチャーを好きな数見せる。こうして見せたクリーチャー"
             "１体につき、相手のクリーチャーを１体バトルゾーンから選ぶ。"
             "選んだ相手クリーチャーのパワーは、ターンの終わりまで"
             "-2000される。同じクリーチャーを２回以上選んでもよい。")

FORM_1472 = {
    "id": "T1472", "name": "T1472 ヤミノゼキア型",
    "types": ["creature"], "civs": ["darkness"], "cost": 5,
    "power": 3000, "races": ["ダーク・モンスター"],
    "mana": 1, "keywords": ["blocker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "choose",
              "select": {"zone": "hand", "owner": "you",
                         "filter": {"types": ["creature"],
                                    "evolution": True},
                         "count": "any"},
              "reveal": True, "as": "shown"},
             {"op": "repeat", "over": "shown", "body": [
                 {"op": "modify",
                  "select": {"zone": "bz", "owner": "opp",
                             "filter": {"types": ["creature"]},
                             "count": 1},
                  "mod": {"power": -2000},
                  "duration": "end_of_turn"}]}]}],
    "text": TEXT_1472,
}


def test_pilot560_parse_and_skeleton():
    d = find(PROTO, "T1472")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1472
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return Counter(e.s.cards[c].defn for c in e.zlist(zone, p))


def _setup_stage(rules, hand=None):
    return setup(rules,
                 {"bz": ["T001"],
                  "hand": hand or ["T1472", "T1473", "T1473", "T1473",
                                   "T001"],
                  "mana": ["T1472"] * 5,
                  "shield": ["T001"] * 5},
                 {"bz": ["T017", "T017"], "shield": ["T001"] * 5})


def _play_1472(e):
    """T1472 を召喚する（CIP の決定は呼び出し側で処理する）。"""
    for _ in range(120):
        d = e.advance()
        if d is None:
            return False
        if any(e.s.cards[c].defn == "T1472" for c in e.zlist("bz", 0)):
            return True
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and "play:T1472" in keys:
            e.answer([keys.index("play:T1472")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    return False


def _drive_cip(e, reveal, target_cids):
    """CIP の決定列に答え、CIP 解決直後の自分の攻撃決定で止まる。
    target_cids は反復ごとの対象 cid の列。戻り値: 対象選択の回数。"""
    picks = 0
    revealed = False
    for _ in range(200):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if revealed and picks >= len(target_cids) \
                and d["kind"] == "attack" and d["player"] == 0:
            break                       # CIP 解決済み。パワー照合はここ
        if d["kind"] == "choose_cards":
            hand_idx = [i for i, o in enumerate(d["options"])
                        if o.get("cid") is not None
                        and e.s.cards[o["cid"]].zone == "hand"]
            if hand_idx:
                evo = [i for i in hand_idx
                       if e.s.cards[d["options"][i]["cid"]].defn
                       == "T1473"]
                assert len(evo) == 3            # 進化3枚だけが候補
                e.answer(evo[:reveal])
                revealed = True
                continue
            bz_idx = [i for i, o in enumerate(d["options"])
                      if o.get("cid") is not None
                      and e.s.cards[o["cid"]].zone == "bz"
                      and e.s.cards[o["cid"]].controller == 1]
            if bz_idx:
                want = target_cids[picks]
                pick = next(i for i in bz_idx
                            if d["options"][i]["cid"] == want)
                e.answer([pick])
                picks += 1
                continue
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    return picks


def test_pilot560_reveal_two_same_target(rules):
    """進化2枚を見せ、同じ相手を2回選ぶとパワーは 6000→2000。"""
    e = _setup_stage(rules)
    targets = e.bz_tops(1)
    assert len(targets) == 2
    assert _play_1472(e)
    picks = _drive_cip(e, reveal=2, target_cids=[targets[0], targets[0]])
    assert picks == 2
    assert e.chars(targets[0])["power"] == 2000
    assert e.chars(targets[1])["power"] == 6000
    assert _defns(e, "hand", 0)["T1473"] == 3   # 見せた進化は手札に残る


def test_pilot560_reveal_two_split_targets(rules):
    """進化2枚を見せ、別々の相手を選ぶとそれぞれ 6000→4000。"""
    e = _setup_stage(rules)
    targets = e.bz_tops(1)
    assert _play_1472(e)
    picks = _drive_cip(e, reveal=2, target_cids=[targets[0], targets[1]])
    assert picks == 2
    assert e.chars(targets[0])["power"] == 4000
    assert e.chars(targets[1])["power"] == 4000


def test_pilot560_reveal_none(rules):
    """1枚も見せなければ、対象選択は起きずパワーも変わらない。"""
    e = _setup_stage(rules)
    targets = e.bz_tops(1)
    assert _play_1472(e)
    picks = _drive_cip(e, reveal=0, target_cids=[])
    assert picks == 0
    assert e.chars(targets[0])["power"] == 6000
    assert e.chars(targets[1])["power"] == 6000
