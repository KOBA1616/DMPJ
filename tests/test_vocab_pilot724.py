# -*- coding: utf-8 -*-
"""第724弾: must_be_chosen（相手がクリーチャーを選ぶなら、
可能ならこのクリーチャーを選ぶ）

対象: T1706 同期の妖精 / ド浮きの動悸（水、ツインパクト）。
実カードは dm26ex2-039（reject 行）ほか10収録
（dm23rp3-013、dm24bd5-022、dm24ex2-cho025、dm26rp2-sp004、
dm26sd1-q009、dm26sd1-i008、dm26sd1-u007、dmart22-004、
promoy23-029、promoy23-076）が同名・同能力。

形: 新語彙なし（ラベル・ドリフトの解消）。mod
must_be_chosen: true は第199弾で実装済み（defs の MOD_KEYS、
chars 集約、セレクタの候補制限まで）。ツインパクトの形は
dm23rp3-034（蛙紙の聖沌 fr09）と T018 の確立形:
- クリーチャー面: keywords [mega_last_burst] ＋
  static {affects: self, mod: {must_be_chosen: true}}。
- 呪文面: keywords [s_trigger]、spell は bounce
  （相手1体を手札へ）＋ draw 1。

文面差: 収録により「相手が自分のクリーチャーを選ぶ時」
「相手がクリーチャーを選ぶ時」「相手がクリーチャーを選ぶ
なら」の3表記がある。現行セレクタは must_be_chosen を
持つ候補がいるコントローラーの他のクリーチャーを候補
から外す実装で、3表記とも同じ mod で受ける（第199弾の
登録先例 dmrp20-067 と同形）。

T1706 の実挙動: (1) 相手の単体破壊呪文（T056）は対象
選択が T1706 に自動で決まり、横の T001 は無事。
(2) 呪文面を唱えると相手クリーチャー1体が手札に戻り、
カードを1枚引く。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_T1706 = {
    "id": "T1706", "name": "同期の妖精 / ド浮きの動悸", "mana": 1,
    "text": ("同期の妖精: 相手がクリーチャーを選ぶなら、可能なら"
             "このクリーチャーを選ぶ。メガ・ラスト・バースト"
             "（このクリーチャーが離れて、手札、マナゾーン、または"
             "墓地に置かれた時、このカードの呪文側をコストを支払わずに"
             "唱えてもよい）／ド浮きの動悸: S・トリガー。"
             "相手のクリーチャーを１体選び、持ち主の手札に戻す。"
             "カードを１枚引く。"),
    "faces": [
        {"name": "同期の妖精", "types": ["creature"], "civs": ["water"],
         "cost": 2, "power": 2000, "races": ["ジャイアント・スノーフェアリー"],
         "keywords": ["mega_last_burst"],
         "abilities": [
             {"kind": "static", "affects": "self",
              "mod": {"must_be_chosen": True}},
         ]},
        {"name": "ド浮きの動悸", "types": ["spell"], "civs": ["water"],
         "cost": 4, "races": ["ジャイアント・スキル"],
         "keywords": ["s_trigger"],
         "spell": [
             {"op": "bounce",
              "select": {"zone": "bz", "owner": "opp",
                         "filter": {"types": ["creature"]}, "count": 1}},
             {"op": "draw", "player": "you", "count": 1},
         ]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot724_parse():
    d = find(PROTO, "T1706")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1706
    parsed = parse_card(d, TABLES)
    assert len(parsed.faces) == 2


def test_pilot724_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_T1706)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot724_invalid_forms():
    bad = copy.deepcopy(FORM_T1706)
    bad["faces"][0]["abilities"][0]["mod"]["must_be_chosen"] = {"x": 1}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_T1706)
    bad["faces"][1]["spell"][0]["op"] = "bogus_op"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _defns(e, zone, p=0):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def test_pilot724_must_be_chosen_restricts_opponent(rules):
    """相手の単体破壊（T056）は T1706 に自動で決まり、
    横の T001 は無事（第199弾と同じ観測法）。"""
    e = setup(rules, {"bz": ["T1706", "T001"]},
              {"hand": ["T056"], "mana": ["T082"] * 3, "bz": ["T001"]},
              filler="T002", deck_size=20)
    offered = "unset"
    for _ in range(200):
        d = e.advance()
        if d is None:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if "T1706" in _defns(e, "graveyard", 0) and kind in ("attack", "charge"):
            break
        if kind == "main" and d.get("player") == 1 and "play:T056" in keys:
            e.answer([keys.index("play:T056")])
        elif kind == "choose_cards":
            offered = list(keys)      # 提示されたら制限が効いていない
            e.answer(list(range(d["min"])))
        elif kind == "yes_no":
            e.answer([keys.index("no")])   # メガ・ラスト・バーストは使わない
        elif kind == "charge":
            e.answer([keys.index("pass")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind in ("declare_strigger", "declare_sback"):
            e.answer([])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert offered == "unset"          # 対象選択は提示されず自動解決
    assert "T1706" in _defns(e, "graveyard", 0)
    assert "T001" in _defns(e, "bz", 0)


def test_pilot724_spell_face_bounce_and_draw(rules):
    """呪文面: 相手の T004 を手札に戻し、1枚引く。"""
    e = setup(rules, {"hand": ["T1706"], "mana": ["T003"] * 5},
              {"bz": ["T004"]}, filler="T002", deck_size=20)
    hand0 = None
    for _ in range(200):
        d = e.advance()
        if d is None:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if "T1706" in _defns(e, "graveyard", 0):
            break
        if kind == "main" and d.get("player") == 0:
            face = next((k for k in keys if k.startswith("play:T1706")), None)
            if face is not None:
                hand0 = len(e.zlist("hand", 0))
                e.answer([keys.index(face if face.endswith(":1")
                                     else next(k for k in keys
                                               if k == "play:T1706:1"))])
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "choose_cards":
            idx = next(i for i, o in enumerate(d["options"])
                       if "cid" in o and e.s.cards[o["cid"]].defn == "T004")
            e.answer([idx])
        elif kind == "charge":
            e.answer([keys.index("pass")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind in ("declare_strigger", "declare_sback"):
            e.answer([])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert "T004" in _defns(e, "hand", 1)        # バウンスされた
    assert "T1706" in _defns(e, "graveyard", 0)  # 唱え終わって墓地へ
    assert hand0 is not None
    # 唱えた分 -1 ＋ ドロー +1（＋ターン開始ドロー等は hand0 計測後に無い）
    assert len(e.zlist("hand", 0)) == hand0
