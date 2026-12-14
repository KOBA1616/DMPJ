# -*- coding: utf-8 -*-
"""第888弾: ignore_deny_cast（唱えられなくする効果の無視）— ドリフト（新規語彙なし）。

選定（rejects 635件を再センサス。統合後の新 main 6178ce05 基点）:
- 大半は範囲外: gr_summon 150、aura 109、hyperdimensional_zone 106(+7)、
  dragheart 45、hyperdimensional_summon 42、psychic_filter 27、out_of_game 23、
  duelist_link 20、outside_game 12、pandora_shift 4。
- victory_icon_filter / climax_dorongo は rejects から消滅（並行トラックで解消済み）。
- copy_abilities (2) / wd_field (1) / negate 系は見送り継続。
- master_j_tornado (2): GR召喚3回を含むため登録には gr_summon が要る＝範囲外で見送り。
- rarity_filter (2): rarity は converted に無く、実行時カードに載せるには
  データ模型の追加が要るため本弾では見送り（専用ステージ案件）。
- copy_creature (2) + copy_become (1): 「選んだクリーチャーになる」は特性コピー
  の新機構で、最小語彙ではないため見送り。
- king_cell (2): 新カードタイプ＋合体召喚で見送り。
- ignore_deny_cast (2): dmex19-025「正義ノ裁キ」は partial 完成済みで残り1条項のみ。
  dm26ex4-015 は超次元つき多重ギャップで対象外。

結論（ドリフト。既存語彙のみ）:
- 第820弾の mod `ignore_deny: [cast]`（deny の action 単位の無視）＋
  dmrp08-s02 の確立形（zone: shield＋if {face_up: true}＋affects {zone: hand,
  owner: you, filter: {types: [spell], races: [裁きの紋章]}}）の組み合わせ。
  シールド由来の常在型は _chars_calc_body の sh_list 経路で集約され、
  if は _static_cond（face_up 原子あり）で評価される。
- defs/schema/エンジン/Rust の変更なし。

プロト:
- T1895 正義ノ裁キ型（FORM_888。partial＋シールド常在型）
- T1896 裁キ詠唱封じ獣（deny cast の対照用）
- T1897 裁キの小呪文（唱える側の裁きの紋章呪文）
"""
import copy
import json
import os
import pathlib

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()
ROOT = pathlib.Path(__file__).resolve().parent.parent

TEXT_1895 = ("カードを１枚引く。 / この呪文を自分の手札から唱えた後、墓地に置くかわりに、"
             "表向きのままシールド１つの上に置く。 / このカードがシールドゾーンに表向きであれば、"
             "自分は、裁きの紋章を唱えられなくする効果を無視する。（第888弾）")

FORM_1895 = {
    "id": "T1895", "name": "試験・正義ノ裁キ型",
    "types": ["spell"], "civs": ["light"],
    "cost": 2, "races": ["裁きの紋章"], "mana": 1,
    "text": TEXT_1895,
    "spell": [{"op": "draw", "player": "you", "count": 1}],
    "abilities": [
        {"kind": "replace", "zone": "hold",
         "when": {"event": "move", "subject": "self", "to": "graveyard",
                  "reason": "resolve"},
         "instead": [{"op": "move", "select": {"ref": "self"}, "to": "shield",
                      "reason": "put", "face_up": True,
                      "stack_on": {"zone": "shield", "owner": "you", "count": 1}}]},
        {"kind": "static", "zone": "shield", "if": {"face_up": True},
         "affects": {"zone": "hand", "owner": "you",
                     "filter": {"types": ["spell"], "races": ["裁きの紋章"]}},
         "mod": {"ignore_deny": ["cast"]}},
    ],
}

FORM_1896 = {
    "id": "T1896", "name": "試験・裁キ詠唱封じ獣",
    "types": ["creature"], "civs": ["darkness"],
    "cost": 3, "power": 3000, "races": ["試験"], "mana": 1,
    "text": "相手は裁きの紋章を唱えられない。（第888弾の対照用）",
    "abilities": [
        {"kind": "static",
         "affects": {"zone": "hand", "owner": "opp",
                     "filter": {"types": ["spell"], "races": ["裁きの紋章"]}},
         "mod": {"deny": [{"action": "cast"}]}},
    ],
}

FORM_1897 = {
    "id": "T1897", "name": "試験・裁キの小呪文",
    "types": ["spell"], "civs": ["light"],
    "cost": 1, "races": ["裁きの紋章"], "mana": 1,
    "text": "カードを１枚引く。（第888弾）",
    "spell": [{"op": "draw", "player": "you", "count": 1}],
}


def _cid(e, zone, p, defn):
    return next(c for c in e.zlist(zone, p) if e.cdef(c).id == defn)


def _to_main(e):
    """p0 の main 決定まで進め、その Decision と option keys を返す。charge は pass。"""
    for _ in range(300):
        d = e.advance()
        assert d is not None, "game ended before main"
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d["player"] == 0:
            return d, keys
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("no main decision")


def _drive(e, stop, maxn=400):
    """stop(e) が真になるまで決定に答えながら進める。pass があれば pass、無ければ先頭選択。"""
    for _ in range(maxn):
        if stop(e):
            return
        d = e.advance()
        assert d is not None, "game ended before stop"
        keys = [o["key"] for o in d["options"]]
        if d["kind"] in ("declare_strigger", "declare_sback"):
            e.answer([])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("drive limit reached")


# ---------- 形 ----------

def test_pilot888_proto_form():
    for tid, form in (("T1895", FORM_1895), ("T1896", FORM_1896),
                      ("T1897", FORM_1897)):
        assert {k: v for k, v in find(PROTO, tid).items()
                if k != "source"} == form


def test_pilot888_parse():
    for form in (FORM_1895, FORM_1896, FORM_1897):
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot888_forms_match_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (ROOT / "data" / "schema" / "card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    for form in (FORM_1895, FORM_1896, FORM_1897):
        errs = list(v.iter_errors(copy.deepcopy(form)))
        assert not errs, [str(e)[:200] for e in errs]


# ---------- 実挙動 ----------

def test_pilot888_denied_without_face_up_shield(rules):
    """対照: 封じ獣がいて裁キが裏向きシールドの間、裁きの紋章呪文は唱えられない。
    （main の決定自体が唱えられるカードが無い時に省略されるため、
    turn.py:113 と同じ permits で直接確認する）"""
    e = setup(rules, {"hand": ["T1897"], "mana": ["T004"], "shield": ["T1895"]},
              {"bz": ["T1896"], "shield": ["T001"]}, seed=888)
    c = _cid(e, "shield", 0, "T1895")
    assert e.s.cards[c].face_up is False
    t1897 = _cid(e, "hand", 0, "T1897")
    assert e.permits(t1897, "cast") is False
    # ignore_deny キーは付与された時だけ chars に現れる（第820弾の集約形）
    assert e.chars(t1897).get("ignore_deny", []) == []


def test_pilot888_face_up_shield_ignores_deny(rules):
    """表向きシールドの裁キがあれば、封じ獣がいても裁きの紋章呪文を唱えられる。"""
    e = setup(rules, {"hand": ["T1897"], "mana": ["T004"], "shield": ["T1895"]},
              {"bz": ["T1896"], "shield": ["T001"]}, seed=889)
    c = _cid(e, "shield", 0, "T1895")
    # scenario には表向き指定が無いため、表向きシールドとして直接立てる
    e.s.cards[c].face_up = True
    t1897 = _cid(e, "hand", 0, "T1897")
    assert e.permits(t1897, "cast") is True
    assert e.chars(t1897)["ignore_deny"] == ["cast"]
    _, keys = _to_main(e)
    assert "play:T1897" in keys
    e.answer([keys.index("play:T1897")])
    _drive(e, stop=lambda e: e.s.cards[t1897].zone == "graveyard")
    assert e.s.cards[t1897].zone == "graveyard"


def test_pilot888_cast_puts_face_up_on_shield_and_grants_ignore(rules):
    """T1895 を唱えると表向きでシールドに重なり、手札の裁きの紋章呪文に
    ignore_deny [cast] が付く（置換＋シールド常在型の通し試験）。"""
    e = setup(rules, {"hand": ["T1895", "T1897"], "mana": ["T004", "T004"],
                      "shield": ["T001"]},
              {"shield": ["T001"]}, seed=890)
    _, keys = _to_main(e)
    assert "play:T1895" in keys
    e.answer([keys.index("play:T1895")])
    t1895 = _cid(e, "hand", 0, "T1895")
    _drive(e, stop=lambda e: e.s.cards[t1895].zone == "shield"
           and e.s.cards[t1895].face_up)
    c = e.s.cards[t1895]
    assert c.zone == "shield" and c.face_up is True
    t1897 = _cid(e, "hand", 0, "T1897")
    assert e.chars(t1897)["ignore_deny"] == ["cast"]
    assert e.permits(t1897, "cast") is True
