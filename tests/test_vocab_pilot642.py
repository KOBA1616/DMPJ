"""語彙パイロット第642弾: attacker_cost_reference_put
（《蒼き王道 ドギラゴン超》のハイパー面能力「自分の多色
クリーチャーが攻撃する時、その多色クリーチャーよりコストが
小さいクリーチャーを１体、自分のマナゾーンから出してもよい」、
pure 1件）。

新規語彙なし。既存部品の組み合わせで完結する。
- ハイパー面限定は trigger に if: {hyper: true}（第629弾の
  battle_win 誘発と同型。partial 構築済みの hyper static
  （power +7000／triple_breaker 付与／全員 speed_attacker）と
  同じ top-level 形）。
- 自分の多色クリーチャーの攻撃は when {event: attack,
  subject: {owner: you, filter: {multicolor: true, types:
  [creature]}}}（第611弾の attack 観測形と同型。multicolor
  は filter キー）。
- 「その多色クリーチャーよりコストが小さい」は move の
  select の filter {cost_le: {sum: [{cost_of: {ref:
  event.subject}}, -1]}}（第640弾の power_of 式フィルタの
  cost 版。FILTER_EXPR_KEYS は cost_le の値に式を取れる。
  trigger の effect では env に event が入る）。
- 「マナゾーンから出してもよい」は may [move {select:
  {zone: mana, owner: you, ...}, to: bz, reason: put}]
  （第611弾の「マナゾーンから出してもよい」と同型。
  原文に召喚が無いため put）。
- T1567 ドギラゴン超型: dm24ex3-rp1dm1 のハイパー面と同形
  （W・ブレイカー／出た時マナ置き／ハイパー時 power +7000・
  T・ブレイカー・全員スピードアタッカーは partial 構築済み）。
踏み台: T133（光/水・コスト5・パワー4000＝多色の攻撃役）、
T142（自然のみ・コスト7・パワー13000＝非多色の対照役）、
T002（コスト2）＝ハイパー解放のタップ役（攻撃役をタップしては
ならないため別途用意する。タップ役の choose_cards は T002 を
部分一致で選ぶ）、T004（コスト3）＝マナから出す役、
T143（コスト5）＝出せない役（攻撃者コスト5と同値）。
ハイパー解放はターン1の main で hyper:T1567 を選ぶ。
なお choose_cards は選択肢が一意なら決定が出ないため、タップ役
が T002 1体だけの時は自動でタップされる。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1567 = ("W・ブレイカー\nこのクリーチャーが出た時、相手の"
             "クリーチャーを１体選び、持ち主のマナゾーンに置く。\n"
             "ハイパー化：自分の他のクリーチャーを１体タップする。"
             "（自分のメインステップ中に、ハイパーモードを解放できる。"
             "ハイパーモードは次の自分のターンのはじめまで続く）")

FORM_1567 = {
    "id": "T1567", "name": "T1567 ドギラゴン超型",
    "types": ["creature"], "civs": ["fire", "nature"],
    "cost": 6, "power": 6000,
    "races": ["メガ・コマンド・ドラゴン", "超化獣"],
    "mana": 1, "keywords": ["double_breaker"], "hyper": True,
    "text": TEXT_1567,
    "abilities": [
        {"kind": "static", "affects": "self",
         "mod": {"power": 7000}, "if": {"hyper": True}},
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [{"op": "move",
                     "select": {"zone": "bz", "owner": "opp", "count": 1,
                                "filter": {"types": ["creature"]}},
                     "to": "mana", "reason": "put"}]},
        {"kind": "static", "affects": "self",
         "mod": {"grant": ["triple_breaker"]}, "if": {"hyper": True}},
        {"kind": "static",
         "affects": {"zone": "bz", "owner": "you", "count": "all",
                     "filter": {"types": ["creature"]}},
         "mod": {"grant": ["speed_attacker"]}, "if": {"hyper": True}},
        {"kind": "trigger", "if": {"hyper": True},
         "when": {"event": "attack",
                  "subject": {"owner": "you",
                              "filter": {"multicolor": True,
                                         "types": ["creature"]}}},
         "effect": [{"op": "may",
                     "body": [{"op": "move",
                               "select": {"zone": "mana", "owner": "you",
                                          "filter": {"types": ["creature"],
                                                     "cost_le": {"sum": [
                                                         {"cost_of": {"ref": "event.subject"}},
                                                         -1]}},
                                          "count": 1},
                               "to": "bz", "reason": "put"}]}]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot642_parse_and_skeleton():
    d = find(PROTO, "T1567")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1567
    parse_card(d, TABLES)


def test_pilot642_form_matches_json_schema():
    import copy
    import json
    import pathlib
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (pathlib.Path(__file__).resolve().parent.parent
         / "data/schema/card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_1567)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot642_invalid_forms():
    bad = {**FORM_1567,
           "abilities": [{**FORM_1567["abilities"][4],
                          "when": {"event": "nope",
                                   "subject": {"owner": "you"}}}]}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _in_zone(e, zone, player, defn):
    return any(e.s.cards[c].defn == defn
               for c in e.zlist(zone, player))


def _drive(e, attack_plan=(), stop=None, release_hyper=False,
           limit=600):
    """charge は pass。release_hyper が真ならターン1の main で
    hyper:T1567 を解放する（タップ役の choose_cards は先頭）。
    攻撃は attack_plan の順に行う。may は yes。"""
    state = {"attacked": 0, "released": False, "may_asked": 0}
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if release_hyper and not state["released"] \
                and kind == "main" and d.get("player") == 0 \
                and e.s.turn == 1 and "hyper:T1567" in keys:
            state["released"] = True
            e.answer([keys.index("hyper:T1567")])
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
        elif kind == "yes_no":
            state["may_asked"] += 1
            e.answer([keys.index("yes")])
        elif kind == "choose_cards":
            # ハイパー解放のタップ役は T002 を選ぶ（攻撃役 T133／
            # T142 をタップしてはならない）。
            idx = next((i for i, k in enumerate(keys)
                        if "T002" in k), 0)
            e.answer([idx])
        elif kind == "choose_shields":
            e.answer([0])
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


def _setup(e_rules, own_bz, own_mana, opp_bz=("T001",)):
    e = setup(e_rules,
              {"bz": own_bz, "mana": own_mana,
               "shield": ["T001"] * 5},
              {"bz": list(opp_bz), "shield": ["T001"] * 5},
              filler="T001")
    for defn in own_bz:
        e.s.cards[_bz_cid(e, 0, defn)].entered_turn = -1
    return e


def test_pilot642_hyper_multicolor_attack_puts_from_mana(rules):
    """ハイパー解放後、多色クリーチャーの攻撃時にコストの小さい
    クリーチャーをマナから出せる。T1567 自身もハイパーで
    パワー13000になる。"""
    e = _setup(rules, ["T1567", "T133", "T002"], ["T004", "T143"])
    st = _drive(e, attack_plan=((0, "T133", "player"),),
                stop=lambda e: _in_zone(e, "bz", 0, "T004"),
                release_hyper=True)
    assert st["released"]
    assert st["attacked"] == 1
    assert st["may_asked"] == 1
    assert _in_zone(e, "bz", 0, "T004")
    assert _in_zone(e, "bz", 0, "T002")
    assert _in_zone(e, "mana", 0, "T143")
    assert e.chars_ro(_bz_cid(e, 0, "T1567"))["power"] == 13000


def test_pilot642_no_hyper_no_put(rules):
    """対照: ハイパーでなければ多色クリーチャーの攻撃時にも
    マナから出せない。"""
    e = _setup(rules, ["T1567", "T133", "T002"], ["T004"])
    st = _drive(e, attack_plan=((0, "T133", "player"),),
                stop=lambda e: len(e.zlist("shield", 1)) == 4,
                release_hyper=False)
    assert not st["released"]
    assert st["attacked"] == 1
    assert st["may_asked"] == 0
    assert _in_zone(e, "mana", 0, "T004")
    assert _in_zone(e, "bz", 0, "T133")
    assert e.chars_ro(_bz_cid(e, 0, "T1567"))["power"] == 6000


def test_pilot642_non_multicolor_attack_no_put(rules):
    """対照: 単色クリーチャーの攻撃時には発火しない。"""
    e = _setup(rules, ["T1567", "T142", "T002"], ["T004"])
    st = _drive(e, attack_plan=((0, "T142", "player"),),
                stop=lambda e: len(e.zlist("shield", 1)) == 4,
                release_hyper=True)
    assert st["released"]
    assert st["attacked"] == 1
    assert st["may_asked"] == 0
    assert _in_zone(e, "mana", 0, "T004")


def test_pilot642_no_smaller_creature_no_put(rules):
    """マナに攻撃者よりコストの小さいクリーチャーがいない時は
    yes と答えても何も出ない（エラーにならない）。"""
    e = _setup(rules, ["T1567", "T133", "T002"], ["T143"])
    st = _drive(e, attack_plan=((0, "T133", "player"),),
                stop=lambda e: len(e.zlist("shield", 1)) == 4,
                release_hyper=True)
    assert st["released"]
    assert st["attacked"] == 1
    assert st["may_asked"] == 1
    assert _in_zone(e, "mana", 0, "T143")
    assert not _in_zone(e, "bz", 0, "T143")
