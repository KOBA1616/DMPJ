"""第529弾: evolve_onto_self_from_hand（手札からこの上に進化を置く）。

エンジン変更なし（ドリフト）。「手札からこの上に置く」は第337弾の
確立形（choose＋move stack_evo／evo_source: {ref: self}、
evolves_from: self）で発生源が hand でも書ける。鬼エンドは
declare {zone: hand}＋play_free（dm25ex2-037 先例）、敗北置換は
replace {optional: true, when: {event: lose}}（第283弾 S-MAX 形）。

- T1412 ウルの天宝型（dm25ex3-005）: 超魂X ブロッカー＋CIP で
  手札の NEO（cost≤6）を上に重ねる。
- T1413 一王二命三眼槍の封型（dm26ex2-034）: 鬼エンド＋CIP 破壊＋
  敗北置換で手札のデモニオ進化（cost≤5）を上に重ねる。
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


# ---------- parse / validation ----------

def test_pilot529_protos_parse():
    rules = _rules()
    t1412 = rules.cards["T1412"]
    choukon = [ab for ab in t1412.abilities if ab.get("choukon")]
    assert len(choukon) == 1
    assert choukon[0]["mod"] == {"grant": ["blocker"]}
    trig = [ab for ab in t1412.abilities if ab["kind"] == "trigger"]
    assert len(trig) == 1
    mv = trig[0]["effect"][0]["body"][1]
    assert mv["op"] == "move" and mv["stack_evo"] is True
    assert mv["evo_source"] == {"ref": "self"}
    t1413 = rules.cards["T1413"]
    kinds = [ab["kind"] for ab in t1413.abilities
             if ab["kind"] != "static"]   # shinka_rise の static 展開を除く
    assert kinds == ["declare", "trigger", "replace"]
    rep = [ab for ab in t1413.abilities if ab["kind"] == "replace"][0]
    assert rep["optional"] is True and rep["when"] == {"event": "lose"}
    assert rep["instead"][1]["stack_evo"] is True


# ---------- T1412: CIP で手札の NEO を上に重ねる ----------

def _drive(e, stop, play_defn=None):
    plays = 0
    for _ in range(600):
        if stop(e):
            return plays
        d = e.advance()
        assert d is not None, "対戦が想定外に終了した"
        keys = _keys(d)
        kind = d["kind"]
        if kind == "main" and play_defn \
                and f"play:{play_defn}" in keys:
            e.answer([keys.index(f"play:{play_defn}")])
            plays += 1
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


def test_t1412_stacks_neo_from_hand():
    e = setup(_rules(), {
        "hand": ["T1412", "T792"], "mana": ["T001", "T001", "T001", "T792"]},
        {})
    _drive(e, stop=lambda e: _in_zone(e, "bz", 0, "T792"),
           play_defn="T1412")
    top = e.s.cards[_cid(e, "bz", 0, "T792")]
    under = [e.s.cards[c].defn for c in top.under]
    assert under == ["T1412"]           # 天宝が下に敷かれている
    assert not _in_zone(e, "hand", 0, "T792")


def test_t1412_non_evolving_neo_not_offered():
    # T057 は evolve_from が闇文明のみ → 光の天宝からは進化できない
    e = setup(_rules(), {
        "hand": ["T1412", "T057"], "mana": ["T001", "T001", "T001", "T792"]},
        {})
    _drive(e, stop=lambda e: _in_zone(e, "bz", 0, "T1412")
           and not _in_zone(e, "hand", 0, "T1412")
           and e.s.turn >= 1 and not _in_zone(e, "bz", 0, "T057"),
           play_defn="T1412")
    # CIP は空振りし、T057 は手札に残る
    _drive(e, stop=lambda e: e.s.turn >= 2, play_defn=None)
    assert _in_zone(e, "hand", 0, "T057")
    assert not _in_zone(e, "bz", 0, "T057")


# ---------- T1413: 鬼エンド / CIP / 敗北置換 ----------

def _drive_combat(e, stop, declare_defn=None, seen=None):
    for _ in range(600):
        if stop(e):
            return
        d = e.advance()
        assert d is not None, "対戦が想定外に終了した"
        keys = _keys(d)
        kind = d["kind"]
        if kind in ("declare_attack", "declare_block"):
            if seen is not None:
                seen.extend(keys)
            hit = next((i for i, k in enumerate(keys)
                        if declare_defn
                        and k.startswith(f"declare:{declare_defn}")), None)
            e.answer([hit] if hit is not None else [])
        elif kind == "attack":
            atk = next((i for i, k in enumerate(keys)
                        if k.startswith("attack:T034")), None)
            if atk is not None and e.s.active == 1:
                e.answer([atk])
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d.get("min", 0))))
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


def test_t1413_oni_end_free_play():
    # P1 はシールド0。P0 のマナに闇・火・自然が揃っている
    e = setup(_rules(), {
        "hand": ["T1413"], "mana": ["T403", "T405", "T406"]},
        {"bz": ["T034"], "shield": []})
    seen = []
    _drive_combat(e, stop=lambda e: _in_zone(e, "bz", 0, "T1413"),
                  declare_defn="T1413", seen=seen)
    assert any(k.startswith("declare:T1413") for k in seen)
    assert _in_zone(e, "bz", 0, "T1413")
    assert not _in_zone(e, "hand", 0, "T1413")


def test_t1413_oni_end_needs_all_three_civs():
    # 自然マナが無い → 提示されない
    e = setup(_rules(), {
        "hand": ["T1413"], "mana": ["T405", "T406", "T406"]},
        {"bz": ["T034"], "shield": []})
    seen = []
    _drive_combat(e, stop=lambda e: e.s.turn >= 3,
                  declare_defn="T1413", seen=seen)
    assert not any(k.startswith("declare:T1413") for k in seen)
    assert _in_zone(e, "hand", 0, "T1413")


def test_t1413_cip_destroys_opponent_creature():
    # 3文明カードの支払いは文明ごとに1枚ずつ必要（ルール112.2a）
    e = setup(_rules(), {
        "hand": ["T1413"],
        "mana": ["T403", "T405", "T406", "T001", "T001"]},
        {"bz": ["T001"]})
    _drive(e, stop=lambda e: _in_zone(e, "graveyard", 1, "T001"),
           play_defn="T1413")
    assert _in_zone(e, "bz", 0, "T1413")


def _opp_direct_attack(e, on_lose):
    for _ in range(600):
        d = e.advance()
        assert d is not None, "対戦が想定外に終了した"
        keys = _keys(d)
        if d["kind"] == "lose_replace":
            on_lose(e, d)
            return
        if d["kind"] == "attack" and e.s.active == 1:
            atk = next((i for i, k in enumerate(keys)
                        if k.startswith("attack:T034")), None)
            if atk is not None:
                e.answer([atk])
                continue
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("lose_replace decision not reached")


def test_t1413_lose_replace_offered_and_decline_loses():
    e = setup(_rules(), {"bz": ["T1413"], "shield": []},
              {"bz": ["T034"], "mana": ["T001"] * 3}, filler="T002")
    seen = []

    def on_lose(e, d):
        seen.append(d)
        keys = _keys(d)
        assert any(k.startswith("lose_replace:T1413") for k in keys)
        e.answer([keys.index("decline")])

    _opp_direct_attack(e, on_lose)
    assert seen
    for _ in range(200):
        if e.s.result is not None:
            break
        d = e.advance()
        if d is None:
            break
        keys = _keys(d)
        e.answer([keys.index("pass")] if "pass" in keys
                 else list(range(d.get("min", 0))))
    assert e.s.result is not None and e.s.result["winner"] == 1
