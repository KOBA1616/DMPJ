"""第513弾 discard_replacement_summon: 手札から捨てられる時の置換で出す。

T1384 = 翔竜提督ザークピッチ型。能力は2つ:
(1) CIP「山札の上から3枚を表向きにし、その中から指定種族をすべて手札に
加え、残りを好きな順序で山札の下に置く。表向きにしたカードがすべて
ドラゴンなら、このターン、このクリーチャーにスピードアタッカーを与える」
——dm21-006/015 の確立形（choose look で束 pile を作り、種族で手札へ、
残りを山札へ）に、「すべてドラゴンなら」の判定を足したもの。判定は
移動の前に置く: ref の世代が進むと移動済みのカードは束から外れるため、
移動後に数えると「残り」だけを数えてしまう。ドラゴンの判定は
not_race_has の部分一致（ファイアー・バードはドラゴンを含まない）。
(2) 「相手のターン中に、このクリーチャーが自分の手札から捨てられる時、
墓地に置くかわりに出してもよい」——dm21-006/015 と同文の確立形
（replace, zone: hand, optional, when move/to graveyard/reason discard/
subject self, if is_turn opp, instead move self to bz reason summon）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_rules, load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import proto_card  # noqa: E402

R = load_rules()
TABLES = load_tables()
P = {"T1384": proto_card("T1384")}

CIP = [
    {"op": "choose",
     "select": {"zone": "deck", "owner": "you", "from_top": 3,
                "look": True, "count": "all"},
     "as": "pile"},
    {"op": "if",
     "cond": {"cmp": [{"count": {"ref": "pile",
                                 "filter": {"not_race_has": "ドラゴン"}}},
                      "==", 0]},
     "then": [{"op": "modify", "select": {"ref": "self"},
             "mod": {"grant": ["speed_attacker"]},
             "duration": "end_of_turn"}]},
    {"op": "move",
     "select": {"ref": "pile",
                "filter": {"races": ["アーマード・ドラゴン", "ファイアー・バード"]},
                "count": "all"},
     "to": "hand", "reason": "return"},
    {"op": "move",
     "select": {"ref": "pile", "count": "all"},
     "to": "deck", "reason": "put", "order": "choose", "position": "bottom"},
]
TRIG = {"kind": "trigger",
        "when": {"event": "move", "to": "bz", "subject": "self"},
        "effect": CIP}
REPLACE = {
    "kind": "replace", "zone": "hand", "optional": True,
    "when": {"event": "move", "to": "graveyard", "reason": "discard",
             "subject": "self"},
    "if": {"is_turn": "opp"},
    "instead": [{"op": "move", "select": {"ref": "self", "count": 1},
                 "to": "bz", "reason": "summon"}],
}


def _raw(**kw):
    d = {"id": "TX", "name": "試験", "types": ["creature"], "civs": ["fire"],
         "cost": 8, "power": 6000,
         "races": ["アーマード・ドラゴン", "ファイアー・バード"], "mana": 1,
         "keywords": ["double_breaker"],
         "abilities": [TRIG, REPLACE],
         "text": "x"}
    d.update(kw)
    return d


def test_parse():
    d = parse_card(_raw(), TABLES)
    assert d.abilities[-2:] == [TRIG, REPLACE]


def test_bad_forms():
    bad = _raw()
    bad["abilities"] = [copy.deepcopy(TRIG)]
    bad["abilities"][0]["effect"][1]["cond"]["cmp"][0]["count"]["filter"] = \
        {"bogus_key": 1}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad2 = _raw()
    bad2["abilities"] = [copy.deepcopy(TRIG)]
    bad2["abilities"][0]["effect"][1]["then"][0]["duration"] = "forever"
    with pytest.raises(DefError):
        parse_card(bad2, TABLES)
    bad3 = _raw()
    bad3["abilities"] = [copy.deepcopy(REPLACE)]
    bad3["abilities"][0]["when"] = {"event": "move", "to": "graveyard",
                                    "reason": "bogus", "subject": "self"}
    with pytest.raises(DefError):
        parse_card(bad3, TABLES)


def _settle_to_main(e):
    """チャージまで進めてメインの決定を返す（パイロット512の作法）。"""
    d = e.advance()
    for _ in range(60):
        if d is None:
            raise AssertionError("ゲームが終わった")
        if d["kind"] == "main":
            return d
        if d["kind"] == "attack":
            e.answer([[o["key"] for o in d["options"]].index("pass")])
        elif d["kind"] == "charge":
            e.answer([[o["key"] for o in d["options"]].index("pass")])
        else:
            e.answer([0])
        d = e.advance()
    raise AssertionError("main に届かない")


def _play(e, key):
    d = _settle_to_main(e)
    keys = [o["key"] for o in d["options"]]
    assert key in keys, keys
    e.answer([keys.index(key)])
    return e.advance()


def _answer_pending(e, d, limit=40):
    """出た時能力の解決中の決定（順序づけ等）を先頭で答え切る。"""
    for _ in range(limit):
        if d is None:
            return None
        if d["kind"] in ("main", "attack", "charge", "block", "result"):
            return d
        e.answer([0])
        d = e.advance()
    return d


def _stack_top(e, cids_top_first):
    """山札の上を cids_top_first の順（先頭が一番上）に積む。"""
    for cid in reversed(cids_top_first):
        e._raw_move(cid, "deck", position="top")


def _summon_with_top(top_ids, top_zone="graveyard"):
    """T1384 を召喚し、出た時能力を解決する。top_ids は山札の上の順。"""
    spec = {"p0": {"hand": ["T1384"], "mana": ["T005"] * 8,
                   "bz": ["T005"], top_zone: list(top_ids)},
            "p1": {"bz": ["T001"]}, "seed": 11}
    e = scenario.build(R, spec)
    top = []
    for tid in top_ids:
        top.append(next(c for c in e.s.zones[top_zone][0]
                        if e.cdef(c).id == tid and c not in top))
    _stack_top(e, top)
    d = _play(e, "play:T1384")
    d = _answer_pending(e, d)
    me = next(c for c in e.s.zones["bz"][0] if e.cdef(c).id == "T1384")
    return e, me, top


def test_cip_all_dragons_grants_speed_attacker():
    e, me, top = _summon_with_top(["T1384", "T1384", "T1384"])
    hand = {e.cdef(c).id for c in e.s.zones["hand"][0]}
    assert hand == {"T1384"}
    assert len(e.s.zones["hand"][0]) == 3        # 表向き3枚すべて手札へ
    assert "speed_attacker" in e.chars(me)["keywords"]


def test_cip_mixed_no_grant_and_rest_to_bottom():
    e, me, top = _summon_with_top(["T1384", "T001", "T1384"])
    assert len(e.s.zones["hand"][0]) == 2        # ドラゴン2枚だけ手札へ
    deck = e.s.zones["deck"][0]
    assert deck[-1] == top[1]                    # 残り（T001）は山札の一番下
    assert "speed_attacker" not in e.chars(me)["keywords"]


def _answer_default(e, d, yes_players=()):
    """既定回答（第512弾の作法）。yes_no は yes_players の
    プレイヤーだけ yes。yes_no が提示されたプレイヤーを返す。"""
    keys = [o["key"] for o in d["options"]]
    kind = d["kind"]
    if kind == "yes_no":
        p = d["player"]
        if p in yes_players:
            e.answer([keys.index("yes")] if "yes" in keys else [0])
        else:
            e.answer([keys.index("no")] if "no" in keys else [1])
        return p
    if kind == "choose_replacement":
        p = d["player"]
        rep = [i for i, k in enumerate(keys) if k.startswith("replace:")]
        if p in yes_players and rep:
            e.answer(rep[:1])
        else:
            e.answer([keys.index("decline")] if "decline" in keys else [0])
        return p
    if kind == "block":
        e.answer([keys.index("no_block")] if "no_block" in keys else [0])
    elif kind == "pay_mana":
        e.answer([0])
    elif "pass" in keys:
        e.answer([keys.index("pass")])
    else:
        e.answer(list(range(d.get("min", 0))))
    return None


def _run_ops(e, ops, you=0, yes_players=()):
    """効果を直接実行し、ゲーム側の決定（main/attack/charge）が
    来たら止める。yes_no が提示されたプレイヤーの一覧を返す。"""
    e.s.tasks.append(e._child(ops, {"you": you, "self": None, "vars": {}}))
    seen = []
    for _ in range(200):
        d = e.advance()
        assert d is not None
        if d["kind"] in ("main", "attack", "charge"):
            return seen
        p = _answer_default(e, d, yes_players=yes_players)
        if p is not None:
            seen.append(p)
    raise AssertionError("ops did not settle")


def _discard_t1384(first_player):
    spec = {"p0": {"hand": ["T1384"]},
            "p1": {"bz": ["T001"]}, "seed": 12}
    e = scenario.build(R, spec, first_player=first_player)
    card = e.s.zones["hand"][0][0]
    if first_player == 1:
        # 相手（p1）のターン中に、p1 の効果で p0 の手札を捨てさせる
        seen = _run_ops(e, [{"op": "move",
                             "select": {"zone": "hand", "owner": "opp",
                                        "count": 1},
                             "to": "graveyard", "reason": "discard"}],
                        you=1, yes_players=(0,))
    else:
        # 自分のターン中に自分の手札を捨てる（対照）
        seen = _run_ops(e, [{"op": "move",
                             "select": {"zone": "hand", "owner": "you",
                                        "count": 1},
                             "to": "graveyard", "reason": "discard"}],
                        you=0, yes_players=(0,))
    return e, card, seen


def test_discard_replacement_on_opponent_turn():
    e, card, seen = _discard_t1384(first_player=1)
    assert seen == [0]                           # 置換の提示は持ち主（p0）へ
    assert e.s.cards[card].zone == "bz"          # 墓地ではなくバトルゾーンへ
    assert e.s.zones["graveyard"][0] == []


def test_no_replacement_on_own_turn():
    e, card, seen = _discard_t1384(first_player=0)
    assert seen == []                            # 置換の提示なし
    assert e.s.cards[card].zone == "graveyard"   # 自分のターン中は置換しない
