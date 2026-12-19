# -*- coding: utf-8 -*-
"""第919〜924弾で登録した実カード7件の挙動確認（ラウンド837〜840）。

- dm26ex4-015: 超次元出し＋ウエポン装備。
- dmex19-ms10: マスターG・O・D・S軽減＋GR召喚3回。
- dmex19-ms09: マスターJGR集約＋シールド置換。
- dm25ex4-t07 / dm26sd1-w004: パンドラ・シフト配置→置かれた時誘発→召喚。
- dm25ex4-t10: 置かれた時誘発でコスト4以下のエイリアンを出す。
- dm25ex4-tr21: エイリアン登場で進化Vを重ね出し。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from tests.conftest import setup  # noqa: E402


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _cid(e, zone, p, defn):
    for c in e.zlist(zone, p):
        if e.s.cards[c].defn == defn:
            return c
    raise AssertionError(f"{defn} not in {zone} of {p}")


def _tapped_mana(e, p):
    return sum(1 for c in e.zlist("mana", p) if e.s.cards[c].tapped)


def _opt_defn(o):
    parts = (o.get("key") or "").split(":")
    return parts[1] if len(parts) > 1 else None


def _answer(e, d, st):
    keys = [o["key"] for o in d["options"]]
    k = d["kind"]
    if k == "main":
        played = st.setdefault("played", [])
        if len(played) < st.get("play_times", 1):
            hit = [key for key in st.get("play_keys", []) if key in keys]
            if hit:
                played.append(hit[0])
                e.answer([keys.index(hit[0])])
                return
        e.answer([keys.index("pass")]) if "pass" in keys else e.answer([])
    elif k == "pay_mana":
        e.answer([0])
    elif k == "yes_no":
        e.answer([keys.index("yes")])
    elif k == "choose_cards":
        if "reduce" in keys:
            e.answer([keys.index("reduce")])
            return
        idxs = [j for j, o in enumerate(d["options"])
                if _opt_defn(o) in ("T001", "T2076")][:1]
        e.answer(idxs if idxs else list(range(d.get("min", 1))))
    elif k == "choose_evo_source":
        e.answer([0])
    elif k == "attack":
        want = st.get("attack_keys") or []
        hit = [key for key in want if key in keys]
        if hit:
            want.remove(hit[0])
            e.answer([keys.index(hit[0])])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer([])
    elif k == "block":
        e.answer([keys.index("no_block")]) if "no_block" in keys else e.answer([0])
    elif "pass" in keys:
        e.answer([keys.index("pass")])
    elif d.get("min", 0) == 0:
        e.answer([])
    else:
        e.answer(list(range(d["min"])))


def _drive(e, st, stop=None, maxn=2000):
    for _ in range(maxn):
        if e.s.result is not None:
            return "result"
        if stop and stop(e):
            return "stop"
        d = e.advance()
        if d is None:
            return "done"
        _answer(e, d, st)
    raise AssertionError("drive did not settle")


def test_dm26ex4_015_weapon_equip(rules):
    e = setup(rules, {"bz": ["T001"], "hyper": ["T2070"], "hand": ["dm26ex4-015"],
                      "mana": ["T1670", "T1671", "T1659", "T002", "T1670", "T1671", "T1659"],
                      "shield": ["T001"]}, {"shield": ["T001"]}, seed=840)
    st = {"play_keys": ["play:dm26ex4-015"], "play_times": 1}
    _drive(e, st, stop=lambda e_: "dm26ex4-015" in _defns(e_, "graveyard", 0))
    gear = _cid(e, "bz", 0, "T2070")
    host = _cid(e, "bz", 0, "T001")
    assert e.s.cards[gear].crossed and e.s.cards[gear].crossed[0] == host


def test_dmex19_ms10_reduction_and_gr(rules):
    e = setup(rules, {"hand": ["dmex19-ms10", "T001"], "mana": ["T1659"] * 4,
                      "gr": ["T2051"] * 3, "shield": ["T001"]},
              {"shield": ["T001"]}, seed=840)
    st = {"play_keys": ["play:dmex19-ms10"], "play_times": 1}
    _drive(e, st, stop=lambda e_: _defns(e_, "bz", 0).count("T2051") == 3)
    assert _tapped_mana(e, 0) == 4


def test_dmex19_ms09_jgr_and_replace(rules):
    e = setup(rules, {"bz": ["dmex19-ms09"], "gr": ["T2051"] * 4,
                      "shield": ["T001"] * 3},
              {"bz": ["T2069"], "shield": ["T001"] * 3}, seed=840)
    st = {"play_keys": [], "attack_keys": []}
    _drive(e, st, stop=lambda e_: e_.s.active == 1 and e_.s.turn == 2)
    st["attack_keys"] = ["attack:T2069:player"]
    _drive(e, st, stop=lambda e_: len(_defns(e_, "shield", 1)) == 2
           and _defns(e_, "bz", 0).count("T2051") == 2)
    assert len(_defns(e, "shield", 0)) == 3


def test_dm25ex4_t07_shift_and_summon(rules):
    e = setup(rules, {"hand": ["dm25ex4-t07"], "mana": ["T1670", "T1671"],
                      "shield": ["T001"]}, {"shield": ["T001"]}, seed=840)
    for c in e.zlist("deck", 0)[:3]:
        pass
    st = {"play_keys": ["play:dm25ex4-t07:alt0"], "play_times": 1}
    _drive(e, st, stop=lambda e_: "dm25ex4-t07" in _defns(e_, "hyper", 0))
    assert _tapped_mana(e, 0) == 2


def test_dm26sd1_w004_shift_draw_discard(rules):
    e = setup(rules, {"hand": ["dm26sd1-w004"], "mana": ["T1671", "T1659"],
                      "shield": ["T001"]}, {"shield": ["T001"]}, seed=840)
    st = {"play_keys": ["play:dm26sd1-w004:alt0"], "play_times": 1}
    _drive(e, st, stop=lambda e_: "dm26sd1-w004" in _defns(e_, "hyper", 0)
           and len(_defns(e_, "hand", 0)) == 1)
    assert len(_defns(e, "graveyard", 0)) == 1  # 2ドロー→1捨て


def test_dm25ex4_t10_shift_puts_alien(rules):
    e = setup(rules, {"hand": ["dm25ex4-t10"], "hyper": ["T2076"],
                      "mana": ["T1662", "T1659", "T1662"], "shield": ["T001"]},
              {"shield": ["T001"]}, seed=840)
    st = {"play_keys": ["play:dm25ex4-t10:alt0"], "play_times": 1}
    _drive(e, st, stop=lambda e_: "T2076" in _defns(e_, "bz", 0))
    assert "dm25ex4-t10" in _defns(e, "hyper", 0)


def test_dm25ex4_tr21_evolve_v_put(rules):
    e = setup(rules, {"bz": ["T2076"], "hyper": ["dm25ex4-tr21"],
                      "hand": ["T2076"], "mana": ["T1671", "T1671"],
                      "shield": ["T001"]}, {"shield": ["T001"]}, seed=840)
    st = {"play_keys": ["play:T2076"], "play_times": 1}
    _drive(e, st, stop=lambda e_: "dm25ex4-tr21" in _defns(e_, "bz", 0))
    cid = _cid(e, "bz", 0, "dm25ex4-tr21")
    assert len(e.s.cards[cid].under) == 2
