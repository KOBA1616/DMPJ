"""語彙パイロット第506弾:
face_down_shield（裏向きにして、新しいシールド
として持ち主のシールドゾーンに置く、pure 2件
全件）— ドリフト（move {to: shield, reason:
charge}＋replace {when: move to graveyard}）。

gap 名 face_down_shield と partial の注記
「裏向きシールド化を表す語彙が無い」は古い
記録で、部品はすべて確立済みだった:

- 「相手のクリーチャーを裏向きにして、新しい
  シールドとして持ち主のシールドゾーンに置く」
  は move {select: {zone: bz, owner: opp,
  filter: {types: [creature], tapped: false}},
  to: shield, reason: charge}。bz→shield の
  移動は dm23bd7-043 魂と記憶の盾（シールド化
  する＝reason: charge）／dmc68-009 ホワイト・
  ヘヴン（裏向きにして持ち主のシールドに加える）
  の確立形で、裏向きはシールドの既定。
  「アンタップしている」は filter {tapped:
  false}。
- 「自分の他のクリーチャーが破壊される時、
  墓地に置くかわりに裏向きにして、新しい
  シールドとして自分のシールドゾーンに置く」
  は dmr06-020 献身の守護者ヤーラ・セ・ナイス
  の replace {when: {event: move, to:
  graveyard, subject: {zone: bz, owner: you,
  other: true, filter: {types: [creature]}}},
  instead: [move {select: {ref: subject},
  to: shield, reason: charge}]} と同型で、
  条件「バトルゾーンにある自分のクリーチャー
  の数が相手より多ければ」は if {cmp:
  [{count: {zone: bz, owner: you, filter:
  {types: [creature]}}}, ">", {count:
  {zone: bz, owner: opp, filter: {types:
  [creature]}}}]} を足したもの。第189弾時点で
  「バトルゾーンからシールドゾーンへの着地
  整備（U66）が未確認」と残置されたが、その後
  bz→shield の move は上記先例で確立した。

対象は pure 2件全件:
- dmrp05-035 グリングル・バインドル（光 /
  コスト6 呪文、proto T1371 型、alias 無し）
- dmrp06-013 久遠の戦い 蒸解（光 / コスト6 /
  パワー6000 / メタリカ、proto T1372 型、
  alias 無し）
対象とも real.yaml / real_akashic.yaml /
real_vocab.yaml / real_zone.yaml / proto.yaml /
converted.yaml のいずれにも未登録（選定段階で
実測。canon は両件とも自身と一致することも
確認済み）。text は公式行（by_product）に一致。

センサス（rejects 1,763件）: pure 1,617件 /
multi 128件 / 空 gaps 18件。

注意: conftest を import すると
DMSIM_SKIP_CONVERTED が復活するので
scenario.build を直接使う（第319弾以降の作法）。
"""
import copy
import json
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_rules, load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import proto_card  # noqa: E402

TABLES = load_tables()

FORM_GURINGURU = {
    "id": "dmrp05-035", "name": "グリングル・バインドル",
    "types": ["spell"], "civs": ["light"],
    "cost": 6, "mana": 1,
    "text": ("S・トリガー（この呪文をシールドゾーンから手札に加える時、コストを支払わずにすぐ唱えてもよい）\n"
             "相手のアンタップしているクリーチャーを１体選び、裏向きにして、新しいシールドとして持ち主のシールドゾーンに置く。"),
    "keywords": ["s_trigger"],
    "spell": [
        {"op": "move",
         "select": {"zone": "bz", "owner": "opp",
                    "filter": {"types": ["creature"],
                               "tapped": False},
                    "count": 1},
         "to": "shield", "reason": "charge"}]}

FORM_JOKAI = {
    "id": "dmrp06-013", "name": "久遠の戦い 蒸解",
    "types": ["creature"], "civs": ["light"],
    "cost": 6, "power": 6000,
    "races": ["メタリカ"],
    "mana": 1,
    "text": ("ブロッカー（このクリーチャーをタップして、相手クリーチャーの攻撃先をこのクリーチャーに変更してもよい）\n"
             "W・ブレイカー（このクリーチャーはシールドを２つブレイクする）\n"
             "自分の他のクリーチャーが破壊される時、バトルゾーンにある自分のクリーチャーの数が相手より多ければ、墓地に置くかわりに裏向きにして、新しいシールドとして自分のシールドゾーンに置く。"),
    "keywords": ["blocker", "double_breaker"],
    "abilities": [
        {"kind": "replace",
         "when": {"event": "move", "to": "graveyard",
                  "subject": {"zone": "bz", "owner": "you",
                              "other": True,
                              "filter": {"types": ["creature"]}}},
         "if": {"cmp": [
             {"count": {"zone": "bz", "owner": "you",
                        "filter": {"types": ["creature"]}}},
             ">",
             {"count": {"zone": "bz", "owner": "opp",
                        "filter": {"types": ["creature"]}}}]},
         "instead": [
             {"op": "move", "select": {"ref": "subject"},
              "to": "shield", "reason": "charge"}]}]}

FORMS = {"dmrp05-035": FORM_GURINGURU, "dmrp06-013": FORM_JOKAI}
PROTO_OF = {"dmrp05-035": "T1371", "dmrp06-013": "T1372"}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def _zone_defns(e, zone, player):
    return [e.s.cards[c].defn for c in e.zlist(zone, player)]


def _cid(e, player, defn, zone="bz"):
    return next(c for c in e.zlist(zone, player)
                if e.s.cards[c].defn == defn)


def _drive(e, play=None, attack=None, stop=None, max_steps=1500):
    """汎用ドライバ。play は出す defn、attack は
    (攻撃側 defn, 対象 defn) の組。stop(e) が
    真になったら止める。"""
    state = {}
    for _ in range(max_steps):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        if stop and stop(e):
            break
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if play and not state.get("played") and kind == "main" \
                and f"play:{play}" in keys:
            e.answer([keys.index(f"play:{play}")])
            state["played"] = True
        elif attack and not state.get("attacked") \
                and kind == "attack" \
                and any(k.startswith(f"attack:{attack[0]}:")
                        and attack[1] in k for k in keys):
            hit = next(k for k in keys
                       if k.startswith(f"attack:{attack[0]}:")
                       and attack[1] in k)
            e.answer([keys.index(hit)])
            state["attacked"] = True
        elif kind == "choose_cards":
            state.setdefault("choose_options", []).append(
                [o.get("cid") for o in d["options"]])
            e.answer(list(range(d.get("min", 0))))
        elif "yes" in keys:
            e.answer([keys.index("yes")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "declare_strigger":
            e.answer([])
        else:
            e.answer(list(range(d.get("min", 0))))
    return state


# ---------- parse / validation ----------

def test_pilot506_proto_parse(rules):
    for cid, form in FORMS.items():
        c = proto_card(PROTO_OF[cid])
        for k in ("name", "types", "civs", "cost", "power",
                  "races", "mana", "text", "abilities",
                  "spell", "keywords"):
            if k in form:
                assert c[k] == form[k], (PROTO_OF[cid], k)
        d = rules.cards[PROTO_OF[cid]]
        if "abilities" in form:
            assert d.abilities[-len(form["abilities"]):] == \
                form["abilities"]
        if "spell" in form:
            assert d.spell == form["spell"]


def test_pilot506_forms_raw_parse():
    for form in FORMS.values():
        d = parse_card(copy.deepcopy(form), TABLES)
        if "abilities" in form:
            assert d.abilities[-len(form["abilities"]):] == \
                form["abilities"]
        if "spell" in form:
            assert d.spell == form["spell"]


def test_pilot506_forms_match_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    from pathlib import Path
    schema = json.loads(
        (Path(__file__).resolve().parents[1]
         / "data/schema/card.schema.json")
        .read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    for form in FORMS.values():
        errs = [e.message[:200] for e in
                v.iter_errors(copy.deepcopy(form))][:2]
        assert not errs, errs


def test_pilot506_invalid_forms():
    bad = copy.deepcopy(FORM_GURINGURU)
    bad["spell"][0]["bogus"] = 1
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_JOKAI)
    bad["abilities"][0]["if"]["cmp"][1] = ">>"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def test_pilot506_guringuru_shields_untapped_only(rules):
    """グリングル型: 相手のアンタップしている
    クリーチャー（T001）だけが候補になり、
    選んだ1体が持ち主のシールドになる。
    タップしている T002 は候補に出ない。"""
    e = _build(rules,
               {"hand": ["T1371"], "mana": ["T004"] * 6,
                "deck": ["T001"] * 15},
               {"bz": ["T001", "T002"], "deck": ["T001"] * 15})
    tapped_cid = _cid(e, 1, "T002")
    e.s.cards[tapped_cid].tapped = True
    n_shields = len(e.zlist("shield", 1))
    state = _drive(e, play="T1371",
                   stop=lambda e: len(e.zlist("shield", 1))
                   > n_shields)
    assert state.get("played")
    assert len(e.zlist("shield", 1)) == n_shields + 1
    assert "T001" not in _zone_defns(e, "bz", 1)
    assert "T002" in _zone_defns(e, "bz", 1)
    seen = [cid for opts in state.get("choose_options", [])
            for cid in opts]
    assert tapped_cid not in seen


def test_pilot506_jokai_replaces_destroy_with_shield(rules):
    """蒸解型: 防御側（プレイヤー1）のクリーチャー
    2体 > 攻撃側1体。攻撃側 T001（パワー2000）が
    防御側のタップした T002（パワー1000）を攻撃
    して破壊する時、T002 は墓地ではなく防御側の
    シールドになる。タップ指定は攻撃側のターン
    （防御側のアンタップステップ前）に効く
    （第505弾と同じ構図）。"""
    e = _build(rules,
               {"bz": ["T001"], "deck": ["T001"] * 15},
               {"bz": ["T1372", "T002"], "deck": ["T001"] * 15})
    victim = _cid(e, 1, "T002")
    e.s.cards[victim].tapped = True
    n_shields = len(e.zlist("shield", 1))
    state = _drive(e, attack=("T001", "T002"),
                   stop=lambda e: len(e.zlist("shield", 1))
                   > n_shields
                   or "T002" in _zone_defns(e, "graveyard", 1))
    assert state.get("attacked")
    assert len(e.zlist("shield", 1)) == n_shields + 1
    assert "T002" not in _zone_defns(e, "graveyard", 1)
    assert "T002" not in _zone_defns(e, "bz", 1)
    assert "T1372" in _zone_defns(e, "bz", 1)


def test_pilot506_jokai_no_replace_when_not_outnumbering(rules):
    """蒸解型の対照: 防御側2体 = 攻撃側2体では
    「相手より多い」を満たさず、T002 は通常
    どおり墓地に置かれる。"""
    e = _build(rules,
               {"bz": ["T001", "T005"], "deck": ["T001"] * 15},
               {"bz": ["T1372", "T002"], "deck": ["T001"] * 15})
    victim = _cid(e, 1, "T002")
    e.s.cards[victim].tapped = True
    n_shields = len(e.zlist("shield", 1))
    state = _drive(e, attack=("T001", "T002"),
                   stop=lambda e: len(e.zlist("shield", 1))
                   > n_shields
                   or "T002" in _zone_defns(e, "graveyard", 1))
    assert state.get("attacked")
    assert "T002" in _zone_defns(e, "graveyard", 1)
    assert len(e.zlist("shield", 1)) == n_shields
