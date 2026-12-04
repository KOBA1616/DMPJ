"""語彙パイロット第557弾: reveal_count_draw（見せた呪文の枚数に応じた
各プレイヤーのドロー）。

新規語彙は足さない: 「自分の手札から好きな枚数の呪文を見せてもよい」は
choose {zone: hand, filter: {types: [spell]}, count: any, reveal: true}
＋ as 束縛（第551弾の choose look と同基盤。reveal: true で束縛した
カードを全プレイヤーに公開する）。「見せた呪文１枚につきカードを１枚」
は式 {var: shown}（束縛したカードの枚数。第○弾 dm05-032 の確立形）で
draw の count に渡す。「各プレイヤーは引いてもよい」は自分の may と
相手の opp_may（第29弾で確立）を並べる。
- T1467 ヘルマー公型: dm29-010 氷牙バブル・ヘルマー公と同形。
"""
import os
from collections import Counter

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1467 = ("このクリーチャーをバトルゾーンに出した時、自分の手札から"
             "好きな枚数の呪文を見せてもよい。見せた呪文１枚につき"
             "カードを１枚、各プレイヤーは引いてもよい。")

FORM_1467 = {
    "id": "T1467", "name": "T1467 ヘルマー公型",
    "types": ["creature"], "civs": ["water"], "cost": 5,
    "power": 4000, "races": ["サイバー・ウイルス", "ナイト"],
    "mana": 1,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "may", "body": [
                 {"op": "choose",
                  "select": {"zone": "hand", "owner": "you",
                             "filter": {"types": ["spell"]},
                             "count": "any"},
                  "reveal": True, "as": "shown"},
                 {"op": "may", "body": [
                     {"op": "draw", "count": {"var": "shown"}}]},
                 {"op": "opp_may", "body": [
                     {"op": "draw", "count": {"var": "shown"}}]}]}]},
    ],
    "text": TEXT_1467,
}


def test_pilot557_parse_and_skeleton():
    d = find(PROTO, "T1467")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1467
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return Counter(e.s.cards[c].defn for c in e.zlist(zone, p))


def _setup_stage(rules):
    return setup(rules, {"hand": ["T1467", "T006", "T006", "T006", "T001"],
                         "mana": ["T1467", "T001", "T001", "T001", "T001"],
                         "shield": ["T001"] * 5},
                 {"hand": ["T001", "T001"], "shield": ["T001"] * 5})


def _play_1467(e):
    """T1467 を召喚する（リンク等の余分な決定は無い前提）。"""
    for _ in range(120):
        d = e.advance()
        if d is None:
            return False
        if any(e.s.cards[c].defn == "T1467" for c in e.zlist("bz", 0)):
            return True
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and "play:T1467" in keys:
            e.answer([keys.index("play:T1467")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    return False


def _drive_cip(e, reveal=2, own_draw=True, opp_draw=True):
    """CIP の決定列に答える。戻り値: (yes_no のプレイヤー列, 見せた枚数)。"""
    players = []
    shown = 0
    for _ in range(200):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "yes_no":
            players.append(d["player"])
            if len(players) == 1:
                e.answer([keys.index("yes")])            # 見せる
            elif d["player"] == 0:
                e.answer([keys.index("yes" if own_draw else "no")])
            else:
                e.answer([keys.index("yes" if opp_draw else "no")])
        elif d["kind"] == "choose_cards":
            idxs = [i for i, o in enumerate(d["options"])
                    if o.get("cid") is not None
                    and e.s.cards[o["cid"]].defn == "T006"
                    and e.s.cards[o["cid"]].zone == "hand"]
            assert len(idxs) == 3                        # 呪文3枚が候補
            pick = idxs[:reveal]
            shown = len(pick)
            e.answer(pick)
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
        if len(players) == 3:
            break
    return players, shown


def _next_decision(e):
    """CIP 解決後の最初の決定まで進める。トリガー解決が終わると自分の
    ターンは終了し、相手のターン開始ドロー（1枚）まで進んだ状態で
    最初の決定（相手の charge）が返る。照合はこの時点で行う。"""
    for _ in range(60):
        d = e.advance()
        if d is not None:
            return d
    return None


def test_pilot557_reveal_two_both_draw(rules):
    """呪文2枚を見せると、自分も相手も2枚引く（見せた呪文は手札に残る）。"""
    e = _setup_stage(rules)
    assert _play_1467(e)
    players, shown = _drive_cip(e, reveal=2, own_draw=True, opp_draw=True)
    assert players == [0, 0, 1]          # 外側 may→自分の may→相手の may
    assert shown == 2
    assert _next_decision(e) is not None
    assert len(e.zlist("hand", 0)) == 6        # 4＋CIP 2枚
    assert _defns(e, "hand", 0)["T006"] == 3   # 見せた呪文は手札に残る
    assert len(e.zlist("deck", 0)) == 18
    assert len(e.zlist("hand", 1)) == 5        # 2＋CIP 2枚＋ターン開始 1枚
    assert len(e.zlist("deck", 1)) == 17


def test_pilot557_decline_reveal(rules):
    """見せることを断れば、選択もドローも起きない。"""
    e = _setup_stage(rules)
    assert _play_1467(e)
    saw_choose = False
    for _ in range(120):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "choose_cards":
            saw_choose = True
        if d["kind"] == "yes_no":
            e.answer([keys.index("no")])
            break
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert not saw_choose
    assert len(e.zlist("hand", 0)) == 4        # T1467 を出しただけ
    assert len(e.zlist("deck", 0)) == 20
    assert len(e.zlist("hand", 1)) == 2
    assert len(e.zlist("deck", 1)) == 20


def test_pilot557_opp_only_draws(rules):
    """自分が引くのを断っても、相手は引いてよい。"""
    e = _setup_stage(rules)
    assert _play_1467(e)
    players, shown = _drive_cip(e, reveal=2, own_draw=False, opp_draw=True)
    assert players == [0, 0, 1]
    assert shown == 2
    assert _next_decision(e) is not None
    assert len(e.zlist("hand", 0)) == 4        # 自分は引いていない
    assert len(e.zlist("deck", 0)) == 20
    assert len(e.zlist("hand", 1)) == 5        # 2＋CIP 2枚＋ターン開始 1枚
    assert len(e.zlist("deck", 1)) == 17
