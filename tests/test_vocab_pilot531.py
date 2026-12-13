"""第531弾: j_o_e（J・O・E の付与形＋自身形）。

自身の J・O・E は確立形（static {affects: self, zone: hand,
mod: {opt_reduce: {amount: 2, then: deck_bottom_draw}}}。dmex02-037 等）。
本弾の新規点は「手札にある火のジョーカーズすべてに J・O・E を与える」
付与形で、affects {zone: hand, owner: you, filter} の static から
opt_reduce を渡す。chars 集約は affects 経由の mod も合算するため
（第525弾 sac_reduce 付与と同型）、エンジン変更なしで効くはずという
設計を実挙動で検証する。

- T1415 ドンドド・ドラ息子型（dm25ex2-009）: J・O・E 付与＋CIP で
  山札の上4枚を公開し、ジョーカーズを1枚手札へ、残りを山札の下へ。
- T1416 ゴートッＱ型（promoy16-090）: 自身 J・O・E 2＋スピード
  アタッカー＋W・ブレイカー＋攻撃時にブロッカー破壊。
"""

from tests.conftest import setup
from dmsim.base.workspace import load_rules


def _rules():
    return load_rules()


def _keys(d):
    return [o["key"] for o in d["options"]]


def _in_zone(e, zone, player, defn):
    return any(e.s.cards[c].defn == defn for c in e.zlist(zone, player))


def _cid(e, zone, player, defn):
    return next(c for c in e.zlist(zone, player)
                if e.s.cards[c].defn == defn)


def _drive(e, stop, play_defn=None):
    for _ in range(600):
        if stop(e):
            return
        d = e.advance()
        assert d is not None, "対戦が想定外に終了した"
        keys = _keys(d)
        kind = d["kind"]
        if kind == "main" and play_defn \
                and f"play:{play_defn}" in keys:
            e.answer([keys.index(f"play:{play_defn}")])
        elif kind == "choose_cards" and "reduce" in keys:
            e.answer([keys.index("reduce")])
        elif kind == "pay_mana":
            e.answer(list(range(len(keys))))
        elif kind == "yes_no" and "yes" in keys:
            e.answer([keys.index("yes")])
        elif kind not in ("main", "charge", "attack", "block",
                          "pay_mana"):
            e.answer(list(range(d.get("min", 0))))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("drive did not finish")


# ---------- parse / validation ----------

def test_pilot531_protos_parse():
    rules = _rules()
    t = rules.cards["T1415"]
    assert len(t.abilities) == 2
    st = t.abilities[0]
    assert st["kind"] == "static"
    assert st["affects"]["zone"] == "hand"
    assert st["affects"]["filter"] == {
        "types": ["creature"], "civs": ["fire"], "race_has": "ジョーカーズ"}
    assert st["mod"] == {"opt_reduce": {"amount": 2,
                                        "then": "deck_bottom_draw"}}
    trig = t.abilities[1]
    assert trig["when"] == {"event": "move", "to": "bz", "subject": "self"}
    ops = [o["op"] for o in trig["effect"]]
    assert ops == ["choose", "may", "move"]
    q = rules.cards["T1416"]
    joe = [ab for ab in q.abilities
           if (ab.get("mod") or {}).get("opt_reduce")]
    assert len(joe) == 1
    assert joe[0]["mod"] == {
        "opt_reduce": {"amount": 2, "then": "deck_bottom_draw"}}
    assert joe[0]["affects"] == "self"
    assert joe[0]["zone"] == "hand"
    assert set(q.keywords) == {"speed_attacker", "double_breaker"}


# ---------- 付与の特性値（chars） ----------

def test_t1415_grants_joe_to_hand_jokers():
    e = setup(_rules(), {
        "bz": ["T1415"],
        "hand": ["T519", "T001"],
        "deck": ["T001"] * 10}, {})
    granted = e.chars(_cid(e, "hand", 0, "T519"))
    assert granted["opt_reduce"] == {"amount": 2,
                                     "then": "deck_bottom_draw"}
    plain = e.chars(_cid(e, "hand", 0, "T001"))
    assert plain["opt_reduce"] is None      # 対象外（自然・非ジョーカーズ）


def test_no_grant_without_granter():
    e = setup(_rules(), {
        "hand": ["T519"],
        "deck": ["T001"] * 10}, {})
    assert e.chars(_cid(e, "hand", 0, "T519"))["opt_reduce"] is None
    e2 = setup(_rules(), {
        "hand": ["T1416"],
        "deck": ["T001"] * 10}, {})
    # 自身 J・O・E は付与者がいなくても効く
    assert e2.chars(_cid(e2, "hand", 0, "T1416"))["opt_reduce"] == {
        "amount": 2, "then": "deck_bottom_draw"}


# ---------- 付与された J・O・E の実挙動 ----------

def test_t1415_granted_joe_plays_cheap_and_bottoms():
    e = setup(_rules(), {
        "bz": ["T1415"],
        "hand": ["T519"],
        "mana": ["T005"],
        "deck": ["T001"] * 10}, {})
    # コスト3が軽減で1になるので、マナ1枚で召喚できる
    _drive(e, stop=lambda e: _in_zone(e, "bz", 0, "T519"),
           play_defn="T519")
    paid = [c for c in e.zlist("mana", 0) if e.s.cards[c].tapped]
    assert len(paid) == 1
    # ターン終わりに山札の一番下へ置かれ、1枚引く
    _drive(e, stop=lambda e: _in_zone(e, "deck", 0, "T519"))
    deck = e.zlist("deck", 0)
    assert e.s.cards[deck[-1]].defn == "T519"     # 山札の一番下
    assert len(e.zlist("hand", 0)) == 1            # 置いたら1ドロー


# ---------- T1415 の CIP（上4枚公開） ----------

def test_t1415_cip_takes_jokers_from_top4():
    e = setup(_rules(), {
        "hand": ["T1415"],
        "mana": ["T005"] * 4,
        "deck": ["T001"] * 10}, {}, filler="T1416")
    _drive(e, stop=lambda e: _in_zone(e, "hand", 0, "T1416"),
           play_defn="T1415")
    assert _in_zone(e, "bz", 0, "T1415")
    assert not _in_zone(e, "graveyard", 0, "T1416")


def test_t1415_cip_no_jokers_takes_nothing():
    e = setup(_rules(), {
        "hand": ["T1415"],
        "mana": ["T005"] * 4,
        "deck": ["T001"] * 10}, {})
    deck0 = None
    turn0 = None
    # T1415 を出し、CIP が解決しきって自分のターンが終わったら止める
    for _ in range(600):
        if _in_zone(e, "bz", 0, "T1415"):
            if deck0 is None:
                deck0 = len(e.zlist("deck", 0))   # CIP 直前（初期ドロー後）
                turn0 = e.s.turn
            if e.s.turn > turn0:
                break
            d = e.advance()
            assert d is not None
            keys = _keys(d)
            if d["kind"] == "yes_no" and "yes" in keys:
                e.answer([keys.index("yes")])
            elif d["kind"] == "charge":
                e.answer([keys.index("pass")] if "pass" in keys
                         else list(range(d.get("min", 0))))
            else:
                e.answer(list(range(d.get("min", 0))))
            continue
        d = e.advance()
        assert d is not None
        keys = _keys(d)
        if d["kind"] == "main" and "play:T1415" in keys:
            e.answer([keys.index("play:T1415")])
        elif d["kind"] == "pay_mana":
            e.answer(list(range(len(keys))))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    else:
        raise AssertionError("CIP did not resolve")
    assert len(e.zlist("hand", 0)) == 0        # 何も加わらない
    assert len(e.zlist("deck", 0)) == deck0    # 4枚とも山札へ戻る
