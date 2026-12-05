# -*- coding: utf-8 -*-
"""第711弾: destroy_replacement_by_own_creature — このクリーチャーまたは
自分の進化クリーチャーが破壊される時、かわりに自分の他のクリーチャー
を１体破壊してもよい。

対象: dmrp02-s06 マキャベリ・シュバルツ（闇 / コスト6、パワー7000、
NEO進化）。text は公式行に一致。NEO攻撃誘発（相手の手札を１枚捨て
させる）は partial 済みで、そのまま残す。

新語彙なし。形は dm24bd4-006 の確立形（破壊置換の instead で destroy
{select: {zone: bz, owner: you, filter, other: true, count: 1}}）に、
subject の除外を足したもの。ただし「このクリーチャーまたは自分の
進化クリーチャー」は1個の置換では表せない: NEO進化クリーチャーは
通常召喚だと進化クリーチャーとして扱われず（core.py の _chars_calc
が、下にカードがある NEO／墓地進化にだけ types へ evolution を足す。
カード文の「クリーチャーが下にあれば、これをNEO進化クリーチャー
として扱う」と同義）、filter {evolution: true} だけでは通常召喚の
自身を拾えない。そのため置換を2個に分ける:
- (a) subject: self（自身は進化の有無を問わず対象）。
- (b) subject: {owner: you, filter: {evolution: true}}（他の自分の
  進化クリーチャー）。置換の走査は _replacement がコントローラーの
  bz_tops を見るため、他の自分の進化クリーチャーの破壊でもこの
  カードの置換が諮問される。自身が進化している時は両方が一致し、
  選択肢が2個出る（どちらを選んでも instead は同一）。
- instead は共通で destroy {select: {zone: bz, owner: you, filter:
  {types: [creature]}, other: true, exclude: {ref: event.subject},
  count: 1}}。other: true は発生源自身を、exclude は破壊される
  subject を候補から引く（exclude はゾーン経路の候補にだけ働くが、
  ここは zone: bz 経路なので有効。第629弾の教訓）。

テスト上の注意:
- 破壊役は試験用破壊呪文 T056（闇コスト3、相手のクリーチャー１体を
  破壊）。相手ターン1に唱えさせる。マナは T056×3（闇）で、支払い
  組み合わせが1通りなら pay_mana 決定は出ない。
- 自分のターン1は charge / main / attack をすべて pass する（手札
  は空で、攻撃決定は pass のみ）。
- 身代わりの候補を2枚（T001×2）にしておく。候補が1枚だけだと選択
  決定が出ず、exclude の効き目（選択肢に subject が無いこと）を
  観測できない。
- 置換の諮問は choose_replacement 決定（key は replace:<defn>:<idx>
  か decline）。ability の添字はキーワード展開で変わるため、前方
  一致で選ぶ。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_T1693 = {
    "id": "T1693", "name": "マキャベリ・シュバルツ型",
    "types": ["creature"], "civs": ["darkness"],
    "cost": 6, "power": 7000, "races": ["マフィ・ギャング"], "mana": 1,
    "neo": True, "evolve_from": {"civs": ["darkness"]},
    "text": "NEO進化：自分の闇のクリーチャー１体の上に置いてもよい。（クリーチャーが下にあれば、これをNEO進化クリーチャーとして扱う）W・ブレイカー自分のNEOクリーチャーが攻撃する時、相手の手札を１枚見ないで選び、捨てさせる。このクリーチャーまたは自分の進化クリーチャーが破壊される時、かわりに自分の他のクリーチャーを１体破壊してもよい。",
    "keywords": ["double_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "attack",
                  "subject": {"filter": {"neo": True, "types": ["creature"]},
                              "owner": "you"}},
         "effect": [{"op": "discard",
                     "select": {"count": 1, "owner": "opp", "zone": "hand"}}]},
        {"kind": "replace", "optional": True,
         "when": {"event": "move", "from": "bz", "to": "graveyard",
                  "reason": "destroy", "subject": "self"},
         "instead": [{"op": "destroy",
                      "select": {"zone": "bz", "owner": "you",
                                 "filter": {"types": ["creature"]},
                                 "other": True,
                                 "exclude": {"ref": "event.subject"},
                                 "count": 1}}]},
        {"kind": "replace", "optional": True,
         "when": {"event": "move", "from": "bz", "to": "graveyard",
                  "reason": "destroy",
                  "subject": {"owner": "you",
                              "filter": {"evolution": True}}},
         "instead": [{"op": "destroy",
                      "select": {"zone": "bz", "owner": "you",
                                 "filter": {"types": ["creature"]},
                                 "other": True,
                                 "exclude": {"ref": "event.subject"},
                                 "count": 1}}]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot711_parse():
    d = find(PROTO, "T1693")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1693
    parse_card(d, TABLES)


def test_pilot711_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    import json
    import pathlib
    schema = json.loads(
        (pathlib.Path(__file__).resolve().parent.parent
         / "data/schema/card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_T1693)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot711_invalid_forms():
    bad = copy.deepcopy(FORM_T1693)
    bad["abilities"][1]["instead"][0]["op"] = "frobnicate_op"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_T1693)
    bad["abilities"][1]["when"]["reason"] = "frobnicate_reason"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _defns(e, zone, player=0):
    return [e.s.cards[c].defn for c in e.zlist(zone, player)]


def _bz_defns(e, player=0):
    return [e.s.cards[c].defn for c in e.bz_tops(player)]


def _run(rules, target_defn, replace=True, card_id="T1693",
         own_bz=("T1693", "T077", "T001", "T001"), max_steps=500):
    """相手ターン1に T056 を唱えさせ、target_defn を破壊対象に選ぶ。
    replace=True なら置換を適用し、身代わりに T001 を選ぶ。自分の
    ターン2（turn 3）の最初の決定で返し、観測した決定の記録も返す。"""
    e = setup(rules,
              {"bz": list(own_bz), "shield": ["T001"] * 5},
              {"hand": ["T056"], "mana": ["T056"] * 3,
               "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    cast = False
    seen = {"replacement": False, "victim_options": None}
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        if e.s.turn >= 3:
            return e, cast, seen
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge":
            e.answer([keys.index("pass")])
            continue
        if kind == "main" and e.s.active == 1 and not cast:
            hit = next((i for i, k in enumerate(keys)
                        if k == "play:T056"), None)
            assert hit is not None, keys
            e.answer([hit])
            cast = True
            continue
        if kind == "main":
            e.answer([keys.index("pass")] if "pass" in keys
                     else list(range(d.get("min", 0))))
            continue
        if kind == "pay_mana":
            e.answer(list(range(d["min"])))
            continue
        if kind == "attack":
            e.answer([keys.index("pass")] if "pass" in keys
                     else list(range(d.get("min", 0))))
            continue
        if kind == "choose_cards" and not seen["replacement"] \
                and cast and seen["victim_options"] is None:
            # T056 の破壊対象の選択か、身代わりの選択かは、置換の諮問を
            # 見たかどうかで区別する。最初は破壊対象の選択。
            hit = next((i for i, k in enumerate(keys)
                        if k.startswith(f"bz:{target_defn}:")), None)
            assert hit is not None, keys
            e.answer([hit])
            continue
        if kind == "choose_replacement":
            seen["replacement"] = True
            if replace:
                hit = next((i for i, k in enumerate(keys)
                            if k.startswith(f"replace:{card_id}:")), None)
                assert hit is not None, keys
                e.answer([hit])
            else:
                assert "decline" in keys, keys
                e.answer([keys.index("decline")])
            continue
        if kind == "choose_cards":
            # 身代わりの選択。選択肢に subject（破壊対象）と発生源自身
            # が含まれていないことを記録する。
            seen["victim_options"] = list(keys)
            hit = next((i for i, k in enumerate(keys)
                        if k.startswith("bz:T001:")), None)
            assert hit is not None, keys
            e.answer([hit])
            continue
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("ターン3に到達しなかった")


def test_pilot711_replace_saves_evolution(rules):
    """他の自分の進化クリーチャー（T077）が破壊される時、置換で
    T001 を身代わりにし、T077 が場に残る。身代わりの選択肢に
    T077（subject）と T1693（発生源自身）は出ない。"""
    e, cast, seen = _run(rules, "T077", replace=True)
    assert cast, "T056 を唱えられなかった"
    assert seen["replacement"] is True, seen
    assert seen["victim_options"] is not None, seen
    assert not any(k.startswith("bz:T077:") for k in seen["victim_options"]), seen
    assert not any(k.startswith("bz:T1693:") for k in seen["victim_options"]), seen
    assert _bz_defns(e, 0) == ["T1693", "T077", "T001"], _bz_defns(e, 0)
    assert _defns(e, "graveyard", 0) == ["T001"], _defns(e, "graveyard", 0)
    # T056 は唱えた呪文なので、相手の墓地へ行く。
    assert _defns(e, "graveyard", 1) == ["T056"], _defns(e, "graveyard", 1)


def test_pilot711_decline_destroys_evolution(rules):
    """置換を断ると T077 が破壊され、T001 は場に残る。"""
    e, cast, seen = _run(rules, "T077", replace=False)
    assert cast, "T056 を唱えられなかった"
    assert seen["replacement"] is True, seen
    assert seen["victim_options"] is None, seen
    assert _bz_defns(e, 0) == ["T1693", "T001", "T001"], _bz_defns(e, 0)
    assert _defns(e, "graveyard", 0) == ["T077"], _defns(e, "graveyard", 0)


def test_pilot711_replace_saves_self(rules):
    """発生源自身（T1693）が破壊される時も置換が諮問され、身代わりに
    T001 を破壊して T1693 が場に残る。"""
    e, cast, seen = _run(rules, "T1693", replace=True)
    assert cast, "T056 を唱えられなかった"
    assert seen["replacement"] is True, seen
    assert seen["victim_options"] is not None, seen
    assert not any(k.startswith("bz:T1693:") for k in seen["victim_options"]), seen
    assert _bz_defns(e, 0) == ["T1693", "T077", "T001"], _bz_defns(e, 0)
    assert _defns(e, "graveyard", 0) == ["T001"], _defns(e, "graveyard", 0)


def test_pilot711_no_replace_for_non_evolution(rules):
    """非進化クリーチャー（T001）が破壊される時は置換は諮問されず、
    そのまま破壊される。"""
    e, cast, seen = _run(rules, "T001", replace=True,
                         own_bz=("T1693", "T077", "T001"))
    assert cast, "T056 を唱えられなかった"
    assert seen["replacement"] is False, seen
    assert seen["victim_options"] is None, seen
    assert _bz_defns(e, 0) == ["T1693", "T077"], _bz_defns(e, 0)
    assert _defns(e, "graveyard", 0) == ["T001"], _defns(e, "graveyard", 0)
