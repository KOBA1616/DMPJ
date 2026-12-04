"""語彙パイロット第643弾: reveal_until_creature_power_compare
（《緑神龍ディルガベジーダ / 偶発と弾幕の要塞》の呪文面「自分の
山札の上から、クリーチャーが出るまでカードを表向きにする。その
クリーチャーよりパワーが小さいクリーチャーをすべて破壊する。
表向きにしたカードをすべて墓地に置く」、pure 1件）。

新規語彙なし。既存部品の組み合わせで完結する。
- ツインパクトは faces 形（第633弾の dm23bd6-026 と同型。
  top-level text は「面名: 面文 ／ 面名: 面文」の合成形）。
- クリーチャー面: keywords [quad_breaker]（Q・ブレイカー＝
  static breaks: 4）。「破壊される時、墓地に置くかわりに山札に
  加えてシャッフルする」は kind: replace（when {event: move,
  from: bz, to: graveyard, reason: destroy, subject: self}、
  instead [move {select: {ref: event.subject}, to: deck,
  reason: put}、shuffle]。dm33-018／dm35-031 の置換＋
  シャッフル先例と同型。「山札に加える」は reason: put
  （dm23bd6-012 と同型）。必須置換のため optional は付けない）。
- 呪文面: reveal_until {filter: {types: [creature]}, as: hit,
  rest_as: rest}（第503弾と同型。公開したカードは山札に残る
  ため行き先は後続の op が決める）＋destroy {select: {zone: bz,
  owner: any, filter: {types: [creature], power_le: {sum: [{power_of:
  {ref: hit}}, -1]}}, count: all}}（第640弾の power_of 式
  フィルタと同型。「すべて」のため owner: any＝両方の
  プレイヤーのクリーチャーが対象。select の owner 既定は you
  なので付け忘れると自分の場だけになる）＋move {ref: hit／rest,
  count: all, to: graveyard, reason: put}（第503弾と同型）。
- 山札の指定順序は逆順でトップになる（scenario.build が指定
  カードを1枚ずつ山札の上へ移すため）。トップを [T003, T142]
  にするには deck を ["T001"]*13 + ["T142", "T003"] と書く。
- T1568 ディルガベジーダ型: dm22ex1-070 と同形。
踏み台: T142（13000）＝公開されるクリーチャー、T003（呪文）
＝公開される非クリーチャー、T1076（スレイヤー）＝置換の発火役。
ツインパクトの面選択は play:T1568:0（クリーチャー面）／
play:T1568:1（呪文面）。Q・ブレイカーの choose_shields は
min 枚まとめて選ぶ（第631弾の教訓と同型）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1568 = ("緑神龍ディルガベジーダ: Q・ブレイカー（このクリーチャーは"
             "シールドを４つブレイクする）\nこのクリーチャーが破壊される時、"
             "墓地に置くかわりに山札に加えてシャッフルする。 ／ 偶発と弾幕の"
             "要塞: 自分の山札の上から、クリーチャーが出るまでカードを表向き"
             "にする。そのクリーチャーよりパワーが小さいクリーチャーをすべて"
             "破壊する。表向きにしたカードをすべて墓地に置く。")

FORM_1568 = {
    "id": "T1568", "name": "T1568 ディルガベジーダ型",
    "mana": 1, "text": TEXT_1568,
    "faces": [
        {"name": "T1568 緑神龍型",
         "types": ["creature"], "civs": ["nature"],
         "cost": 9, "power": 23000, "races": ["アース・ドラゴン"],
         "keywords": ["quad_breaker"],
         "abilities": [
             {"kind": "replace",
              "when": {"event": "move", "from": "bz", "to": "graveyard",
                       "reason": "destroy", "subject": "self"},
              "instead": [
                  {"op": "move",
                   "select": {"ref": "event.subject", "count": 1},
                   "to": "deck", "reason": "put"},
                  {"op": "shuffle"}]},
         ]},
        {"name": "T1568 弾幕要塞型",
         "types": ["spell"], "civs": ["water", "fire"], "cost": 5,
         "spell": [
             {"op": "reveal_until",
              "filter": {"types": ["creature"]},
              "as": "hit", "rest_as": "rest"},
             {"op": "destroy",
              "select": {"zone": "bz", "owner": "any",
                         "filter": {"types": ["creature"],
                                    "power_le": {"sum": [
                                        {"power_of": {"ref": "hit"}},
                                        -1]}},
                         "count": "all"}},
             {"op": "move",
              "select": {"ref": "hit", "count": "all"},
              "to": "graveyard", "reason": "put"},
             {"op": "move",
              "select": {"ref": "rest", "count": "all"},
              "to": "graveyard", "reason": "put"},
         ]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot643_parse_and_skeleton():
    d = find(PROTO, "T1568")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1568
    parse_card(d, TABLES)


def test_pilot643_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_1568)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot643_invalid_forms():
    bad = {**FORM_1568,
           "faces": [{**FORM_1568["faces"][1],
                      "spell": [{**FORM_1568["faces"][1]["spell"][0],
                                 "as": 5}]}]}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _in_zone(e, zone, player, defn):
    return any(e.s.cards[c].defn == defn
               for c in e.zlist(zone, player))


def _zone_defns(e, zone, player):
    return [e.s.cards[c].defn for c in e.zlist(zone, player)]


def _drive(e, play=None, attack_plan=(), stop=None, limit=600):
    """charge は pass。play が指定されればターン1の main で
    その面を出す（play:T1568:0／:1）。攻撃は attack_plan の順。
    choose_shields は min 枚まとめて選ぶ。"""
    state = {"played": False, "attacked": 0}
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "main" and play is not None \
                and not state["played"] and play in keys:
            state["played"] = True
            e.answer([keys.index(play)])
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
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "yes_no":
            e.answer([keys.index("yes")])
        elif kind == "choose_cards":
            e.answer([0])
        elif kind == "choose_shields":
            e.answer(list(range(d.get("min", 0))))
        elif kind in ("charge", "main"):
            e.answer([keys.index("pass")] if "pass" in keys else [0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop and stop(e):
            break
    return state


def test_pilot643_spell_reveals_destroys_smaller_and_mills(rules):
    """呪文面: 山札の上から T003（呪文・rest）→T142（13000・hit）
    と公開し、パワー13000未満のクリーチャーを両プレイヤーとも
    すべて破壊し、公開した2枚を墓地に置く。"""
    e = setup(rules,
              {"hand": ["T1568"],
               "mana": ["T133", "T133", "T133", "T143", "T143"],
               "bz": ["T001"], "shield": ["T001"] * 5,
               "deck": ["T001"] * 13 + ["T142", "T003"]},
              {"bz": ["T001", "T002"], "shield": ["T001"] * 5},
              filler="T001")
    st = _drive(e, play="play:T1568:1",
                stop=lambda e: _in_zone(e, "graveyard", 0, "T142"))
    assert st["played"]
    # 公開された2枚は墓地へ
    assert _in_zone(e, "graveyard", 0, "T142")
    assert _in_zone(e, "graveyard", 0, "T003")
    assert "T142" not in _zone_defns(e, "deck", 0)
    assert "T003" not in _zone_defns(e, "deck", 0)
    # 13000未満は両プレイヤーとも破壊される
    assert _in_zone(e, "graveyard", 0, "T001")
    assert _in_zone(e, "graveyard", 1, "T001")
    assert _in_zone(e, "graveyard", 1, "T002")


def test_pilot643_creature_face_quad_breaks(rules):
    """クリーチャー面: 召喚して攻撃すると Q・ブレイカーで
    シールドを4つブレイクする。"""
    e = setup(rules,
              {"hand": ["T1568"], "mana": ["T001"] * 9,
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001")
    st = _drive(e, play="play:T1568:0",
                attack_plan=((0, "T1568", "player"),),
                stop=lambda e: len(e.zlist("shield", 1)) == 1)
    assert st["played"]
    assert st["attacked"] == 1
    assert len(e.zlist("shield", 1)) == 1
    assert _in_zone(e, "bz", 0, "T1568")


def test_pilot643_destroy_replaced_by_deck_shuffle(rules):
    """クリーチャー面の置換: スレイヤーに破壊されると墓地へは
    行かず山札に加えてシャッフルされる。"""
    e = setup(rules,
              {"bz": ["T1568"], "shield": ["T001"] * 5},
              {"bz": ["T1076"], "shield": ["T001"] * 5},
              filler="T001")
    e.s.cards[_bz_cid(e, 1, "T1076")].tapped = True
    st = _drive(e, attack_plan=((0, "T1568", "T1076"),),
                stop=lambda e: _in_zone(e, "deck", 0, "T1568"))
    assert st["attacked"] == 1
    assert _in_zone(e, "deck", 0, "T1568")
    assert not _in_zone(e, "graveyard", 0, "T1568")
    assert _in_zone(e, "graveyard", 1, "T1076")


def test_pilot643_no_spell_no_destroy(rules):
    """対照: 呪文面を唱えなければ何も破壊されない。"""
    e = setup(rules,
              {"hand": ["T1568"],
               "mana": ["T133", "T133", "T133", "T143", "T143"],
               "bz": ["T001"], "shield": ["T001"] * 5,
               "deck": ["T001"] * 13 + ["T142", "T003"]},
              {"bz": ["T001", "T002"], "shield": ["T001"] * 5},
              filler="T001")
    st = _drive(e, play=None,
                stop=lambda e: e.s.turn >= 2)
    assert not st["played"]
    assert _in_zone(e, "bz", 0, "T001")
    assert _in_zone(e, "bz", 1, "T001")
    assert _in_zone(e, "bz", 1, "T002")
    assert _in_zone(e, "deck", 0, "T142")
