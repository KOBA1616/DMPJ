"""語彙パイロット第640弾: attack_time_power_comparison_trigger
（《調和と暴動の混乱》の呪文効果「自分の山札の上から１枚目を
シールド化する。このターン、クリーチャーが攻撃する時、その
クリーチャーよりパワーが小さい相手のクリーチャーを１体選び、
破壊する」、pure 1件）。

新規語彙なし。既存部品の組み合わせで完結する。
- シールド化は move {select: {zone: deck, owner: you,
  from_top: 1}, to: shield, reason: charge}（第629弾と同型）。
- このターンの攻撃時誘発は delayed_trigger（duration 既定
  end_of_turn、once: false。第630弾と同型）。when は第三者
  観測形 {event: attack, subject: {filter: {types:
  [creature]}}}（第611弾の attack 観測形と同型。owner を
  付けないので自分の攻撃・相手の攻撃の両方で発火する）。
- 「そのクリーチャーよりパワーが小さい」は choose の filter
  {power_le: {sum: [{power_of: {ref: event.subject}}, -1]}}
  （第116・126弾の filter 式と同型。FILTER_EXPR_KEYS は
  power_le の値に式を取れる。delayed_trigger の発火時に
  env に event=rec が入るため event.subject が解決できる。
  前弾の見送り理由だった「式対応フィルタの新設」は不要で、
  choose-then-destroy で足りた）。
- 破壊は op: destroy（move へのマクロ。dm11-051 の登録先例
  と同型）。
- T1565 調和混乱型: dm24bd6-040 の呪文効果と同形（S・トリガー
  の宣言は partial 構築済みのため本弾の対象外）。
踏み台: T142（13000）が T001（2000）・T002（1000）に勝つ。
呪文は光2・闇2・火1のマナ5枚で唱える（T004×2・T053×2・T143）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1565 = ("S・トリガー\n自分の山札の上から１枚目をシールド化する。\n"
             "このターン、クリーチャーが攻撃する時、そのクリーチャーより"
             "パワーが小さい相手のクリーチャーを１体選び、破壊する。")

FORM_1565 = {
    "id": "T1565", "name": "T1565 調和混乱型",
    "types": ["spell"], "civs": ["light", "darkness", "fire"],
    "cost": 5, "mana": 1, "keywords": ["s_trigger"],
    "text": TEXT_1565,
    "spell": [
        {"op": "move",
         "select": {"zone": "deck", "owner": "you", "from_top": 1},
         "to": "shield", "reason": "charge"},
        {"op": "delayed_trigger",
         "when": {"event": "attack",
                  "subject": {"filter": {"types": ["creature"]}}},
         "effect": [
             {"op": "choose",
              "select": {"zone": "bz", "owner": "opp",
                         "filter": {"types": ["creature"],
                                    "power_le": {"sum": [
                                        {"power_of": {"ref": "event.subject"}},
                                        -1]}},
                         "count": 1},
              "as": "victim"},
             {"op": "destroy", "select": {"ref": "victim"}},
         ],
         "once": False},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot640_parse_and_skeleton():
    d = find(PROTO, "T1565")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1565
    parse_card(d, TABLES)


def test_pilot640_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_1565)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot640_invalid_forms():
    bad = {**FORM_1565,
           "spell": [{**FORM_1565["spell"][1], "once": "yes"}]}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _in_zone(e, zone, player, defn):
    return any(e.s.cards[c].defn == defn
               for c in e.zlist(zone, player))


def _drive(e, attack_plan=(), victims=(), stop=None, cast=True,
           limit=600):
    """charge は pass、main で T1565 を唱える（cast が真の時のみ）。
    pay_mana は先頭、victim の choose_cards は victims の順に
    部分一致で選ぶ。攻撃は attack_plan の順に行う。"""
    state = {"cast": False, "attacked": 0, "victim_i": 0,
             "shield_charged": False}
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge":
            e.answer([keys.index("pass")])
        elif kind == "main":
            play = next((k for k in keys if k.startswith("play:T1565")),
                        None)
            if cast and play is not None and not state["cast"]:
                state["cast"] = True
                e.answer([keys.index(play)])
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer([0])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "choose_cards":
            want = victims[state["victim_i"]] \
                if state["victim_i"] < len(victims) else None
            state["victim_i"] += 1
            idx = next((i for i, k in enumerate(keys)
                        if want is not None and want in k), 0)
            e.answer([idx])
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
            e.answer([keys.index("yes")])
        elif kind == "choose_shields":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop and stop(e):
            break
    return state


def _setup(e_rules, opp_bz, opp_tapped=()):
    e = setup(e_rules,
              {"hand": ["T1565"],
               "mana": ["T004", "T004", "T053", "T053", "T143"],
               "bz": ["T142", "T143"], "shield": ["T001"] * 5},
              {"bz": opp_bz, "shield": ["T001"] * 5},
              filler="T001")
    for defn in opp_tapped:
        e.s.cards[_bz_cid(e, 1, defn)].tapped = True
    return e


def test_pilot640_shield_charge_and_destroy_on_own_attack(rules):
    """唱えると山札の上から1枚がシールド化され、自分の攻撃時に
    攻撃者よりパワーの小さい相手クリーチャーを破壊する。
    2体の攻撃で delayed_trigger が2回発火する（once: false）。"""
    e = _setup(rules, ["T001", "T002"], opp_tapped=["T001", "T002"])
    deck_before = len(e.zlist("deck", 0))
    st = _drive(e, attack_plan=((0, "T142", "player"),
                                (0, "T143", "player")),
                victims=("T001", "T002"),
                stop=lambda e: _in_zone(e, "graveyard", 1, "T001")
                and _in_zone(e, "graveyard", 1, "T002"))
    assert st["cast"]
    assert st["attacked"] == 2
    # 2回目の victim 選択は候補が T002 1枚だけのため決定が出ず
    # 自動選択される（単一候補の選択は決定を出さない）。
    assert st["victim_i"] == 1
    # シールド化: 唱えた直後にシールド5→6・山札-1
    assert len(e.zlist("shield", 0)) == 6
    assert len(e.zlist("deck", 0)) == deck_before - 1
    assert _in_zone(e, "graveyard", 1, "T001")
    assert _in_zone(e, "graveyard", 1, "T002")


def test_pilot640_no_smaller_creature_no_destroy(rules):
    """攻撃者よりパワーの小さい相手クリーチャーがいない時は
    何も破壊せず、エラーにもならない。"""
    e = _setup(rules, ["T143"], opp_tapped=["T143"])
    st = _drive(e, attack_plan=((0, "T142", "player"),),
                stop=lambda e: len(e.zlist("shield", 1)) == 4)
    assert st["cast"]
    assert st["attacked"] == 1
    assert _in_zone(e, "bz", 1, "T143")
    assert not _in_zone(e, "graveyard", 1, "T143")


def test_pilot640_opponent_attack_next_turn_no_trigger(rules):
    """相手ターン（次のターン）の攻撃では発火しない。delayed_trigger
    の duration は end_of_turn（このターン限り）で、唱えたターンの
    終了時に消える。相手の攻撃で自分のシールドが1枚割られても
    T001 は破壊されない。"""
    e = _setup(rules, ["T142", "T001"], opp_tapped=["T001"])
    # 唱える前はシールド5枚・T142 アンタップのため、攻撃解決後
    # （シールド5枚・T142 タップ）で止まる。唱える直後の
    # シールド6枚では止まらない。
    st = _drive(e, attack_plan=((1, "T142", "player"),),
                victims=("T001",),
                stop=lambda e: len(e.zlist("shield", 0)) == 5
                and e.s.cards[_bz_cid(e, 1, "T142")].tapped)
    assert st["cast"]
    assert st["attacked"] == 1
    assert st["victim_i"] == 0
    assert _in_zone(e, "bz", 1, "T001")
    assert _in_zone(e, "bz", 1, "T142")


def test_pilot640_no_spell_no_destroy(rules):
    """対照: 呪文を唱えなければ攻撃しても何も破壊しない。"""
    e = _setup(rules, ["T001", "T002"], opp_tapped=["T001", "T002"])
    st = _drive(e, attack_plan=((0, "T142", "player"),),
                stop=lambda e: len(e.zlist("shield", 1)) == 4,
                cast=False)
    assert not st["cast"]
    assert st["attacked"] == 1
    assert _in_zone(e, "bz", 1, "T001")
    assert _in_zone(e, "bz", 1, "T002")
