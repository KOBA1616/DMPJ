# -*- coding: utf-8 -*-
"""第716弾: declare_race（光器ペトローバ型）

対象: T1698 光器ペトローバ型（光、コスト5、パワー3500、
メカ・デル・ソル）。
「このクリーチャーが出た時、メカ・デル・ソル以外の種族を１つ選ぶ。
その種族を持つクリーチャーすべてのパワーを+4000する。
相手がクリーチャーを選ぶ時、このクリーチャーは選べない。」

形: 新語彙2点（エンジン変更）。
- choose_race に exclude 引き数（選べない種族名の列。文字列1つでも可）。
  選んだ種族は env["races"] に加え GameState.declares にも入れる。
- static の race_has {declared: 名前} で CIP で選んだ種族を読む。
  パンプ部分は誘発ではなく常在型として扱う（デュエマ Wiki の裁定:
  「このクリーチャーがバトルゾーンにある限り、+4000の継続的効果は
  持続する」「一度指定した種族名は、バトルゾーンから離れない限り変更
  できない」。後から出たクリーチャーにも及び、ペトローバが離れれば
  消える。相手のクリーチャーも対象）。
- declares のキーは面ごとに分けること。ペトローバの CIP は
  as: petro_race、呪文面の choose_race は dm19-016 の確立形のまま
  as: kind。同じキーだと、別コピーの呪文面を唱えた時に CIP の宣言が
  上書きされてパンプ対象が変わってしまう（declares は名前だけの
  グローバルな辞書）。
- 「選べない」は static self deny: [be_chosen]（確立形）。
- race_has は部分一致のため、宣言した「ドラゴン」はアーマード・
  ドラゴンにも当たる（種族カテゴリのルール。Wiki の裁定と同一）。
- 未宣言の {declared:} は 0 を返すため、filter_match の race_has /
  not_race_has は文字列でない値を「一致しない」として扱う（ガード。
  CIP 解決前に特性計算が走っても TypeError にならない）。

T1698 の実挙動: (1) CIP の choose_race の選択肢にメカ・デル・ソル
が出ない。「ドラゴン」を選ぶと、自分の T532（ドラゴン）と
dm23rp1-066（アーマード・ドラゴン）、相手の dm23rp1-066 が
+4000 される。T001（テスト種族）とペトローバ自身は変わらない。
(2) 選択後に召喚したドラゴンにも即座に +4000 が付く（常在型）。
(3) CIP 前（bz 配置直後）は未宣言で何も起きず、特性計算も落ちない。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

DRAGON = "dm23rp1-066"  # ボルザード・バーンエッジ（火5、6000、アーマード・ドラゴン）

FORM_T1698 = {
    "id": "T1698", "name": "光器ペトローバ型",
    "types": ["creature"], "civs": ["light"],
    "cost": 5, "power": 3500, "races": ["メカ・デル・ソル"], "mana": 1,
    "text": ("このクリーチャーが出た時、メカ・デル・ソル以外の種族を１つ選ぶ。"
             "その種族を持つクリーチャーすべてのパワーを+4000する。\n"
             "相手がクリーチャーを選ぶ時、このクリーチャーは選べない。"),
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "choose_race", "as": "petro_race",
              "exclude": ["メカ・デル・ソル"]},
         ]},
        {"kind": "static",
         "affects": {"zone": "bz", "owner": "any",
                     "filter": {"types": ["creature"],
                                "race_has": {"declared": "petro_race"}}},
         "mod": {"power": 4000}},
        {"kind": "static",
         "affects": "self",
         "mod": {"deny": ["be_chosen"]}},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot716_parse():
    d = find(PROTO, "T1698")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1698
    parsed = parse_card(d, TABLES)
    assert parsed.types == ["creature"]
    assert len(parsed.abilities) == 3
    assert parsed.abilities[0]["kind"] == "trigger"
    assert parsed.abilities[1]["kind"] == "static"
    assert parsed.abilities[2]["kind"] == "static"


def test_pilot716_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_T1698)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot716_invalid_forms():
    bad = copy.deepcopy(FORM_T1698)
    del bad["abilities"][0]["effect"][0]["as"]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_T1698)
    bad["abilities"][0]["effect"][0]["excludes"] = ["メカ・デル・ソル"]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_T1698)
    # race_has の dict 値は filter() の検証対象外（FILTER_EXPR_KEYS に
    # 無い）のため parse では弾かれない。invalid 題材は別手段で取る
    # （第664弾・第700弾と同一。once: "yes" は未知の能力キー）。
    bad["abilities"][0]["once"] = "yes"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _bz_cid(e, player, defn):
    return next(c for c in e.bz_tops(player)
                if e.s.cards[c].defn == defn)


def _run_summon(rules, max_steps=400):
    """T1698 を手札から召喚し、CIP で「ドラゴン」を選ぶ。自分の攻撃
    決定で止めて返す。"""
    e = setup(rules,
              {"hand": ["T1698", DRAGON],
               "mana": ["T004"] * 5 + ["T005"] * 5,
               "bz": ["T532", "T001"]},
              {"bz": [DRAGON]},
              filler="T001", deck_size=20)
    chose = {}
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "attack" and d.get("player") == 0:
            return e, chose
        if kind == "charge":
            e.answer([keys.index("pass")])
        elif kind == "main" and d.get("player") == 0:
            if "play:T1698" in keys:
                e.answer([keys.index("play:T1698")])
            elif f"play:{DRAGON}" in keys:
                e.answer([keys.index(f"play:{DRAGON}")])
            else:
                e.answer([keys.index("pass")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "choose_race":
            names = [o["name"] for o in d["options"]]
            assert "メカ・デル・ソル" not in names, names
            assert "ドラゴン" in names, names
            chose["race"] = "ドラゴン"
            e.answer([names.index("ドラゴン")])
        elif kind in ("declare_strigger", "declare_sback"):
            e.answer([])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("自分の攻撃決定に到達しなかった")


def test_pilot716_cip_pumps_declared_race_both_sides(rules):
    """CIP で「ドラゴン」を選ぶと、両プレイヤーのドラゴンが +4000。
    テスト種族とペトローバ自身は変わらない。"""
    e, chose = _run_summon(rules)
    assert chose.get("race") == "ドラゴン"
    assert e.chars(_bz_cid(e, 0, "T532"))["power"] == 5000, \
        "T532（ドラゴン 1000）が +4000 されていない"
    assert e.chars(_bz_cid(e, 0, DRAGON))["power"] == 10000, \
        "自分のドラゴン（6000）が +4000 されていない"
    assert e.chars(_bz_cid(e, 1, DRAGON))["power"] == 10000, \
        "相手のドラゴン（6000）が +4000 されていない"
    assert e.chars(_bz_cid(e, 0, "T001"))["power"] == 2000, \
        "テスト種族がパンプされている"
    assert e.chars(_bz_cid(e, 0, "T1698"))["power"] == 3500, \
        "ペトローバ自身がパンプされている"


def test_pilot716_later_entrant_is_pumped(rules):
    """選択後に召喚したドラゴンにも即座に +4000 が付く（常在型）。
    _run_summon は2体目のドラゴンを同じターンに召喚してから止まる。"""
    e, _ = _run_summon(rules)
    assert e.chars(_bz_cid(e, 0, DRAGON))["power"] == 10000


def test_pilot716_undeclared_no_crash_no_pump(rules):
    """CIP 前（bz 配置直後）は未宣言で何も起きない。特性計算が
    TypeError で落ちないこと（race_has の非文字列ガード）。"""
    e = setup(rules,
              {"bz": ["T1698", "T532", DRAGON]},
              {"bz": [DRAGON]},
              filler="T001", deck_size=20)
    assert e.chars(_bz_cid(e, 0, "T532"))["power"] == 1000
    assert e.chars(_bz_cid(e, 0, DRAGON))["power"] == 6000
    assert e.chars(_bz_cid(e, 0, "T1698"))["power"] == 3500


def test_pilot716_cannot_be_chosen(rules):
    """ペトローバは相手に選ばれない（deny be_chosen）。"""
    e = setup(rules, {"bz": ["T1698", "T001"]}, {},
              filler="T001", deck_size=20)
    assert e.permits(_bz_cid(e, 0, "T1698"), "be_chosen") is False
    assert e.permits(_bz_cid(e, 0, "T001"), "be_chosen") is True
