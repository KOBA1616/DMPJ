# -*- coding: utf-8 -*-
"""第888弾の実カード側: dmex19-025「正義ノ裁キ」。

次のラウンドで登録予定。登録前の確認（FORM_888 の parse＋schema＋
still_rejected＋static 一致）は本ファイルで行う。登録後は下部の
still_rejected 表明を登録済み表明へ更新する。
"""
import copy
import json
import os
import pathlib

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, all_cards  # noqa: E402

TABLES = load_tables()
ROOT = pathlib.Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REJECTS = ROOT / "data" / "cards" / "raw" / "rejects.jsonl"

TEXT_888 = ("カードを１枚引く。\n"
            "この呪文を自分の手札から唱えた後、墓地に置くかわりに、表向きのままシールド１つの上に置く。"
            "（そのシールドの束は１つと数える）\n"
            "このカードがシールドゾーンに表向きであれば、自分は、裁きの紋章を唱えられなくする効果を無視する。")

FORM_888 = {
    "id": "dmex19-025", "name": "正義ノ裁キ",
    "types": ["spell"], "civs": ["light"],
    "cost": 2, "races": ["裁きの紋章"], "mana": 1,
    "text": TEXT_888,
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
    "source": {"official": "dmex19-025", "review": "pending"},
}


def test_pilot888_cards_parse():
    assert parse_card(copy.deepcopy(FORM_888), TABLES) is not None


def test_pilot888_cards_forms_match_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (ROOT / "data" / "schema" / "card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_888)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot888_cards_static_matches_proto():
    """提出形のシールド常在型は T1895 の static と同一。
    次のラウンドはこの形をそのまま提出する。"""
    proto_static = find(PROTO, "T1895")["abilities"][1]
    assert FORM_888["abilities"][1] == proto_static


def test_pilot888_cards_still_rejected():
    """ラウンド806で登録した後は converted にあり、rejects に無い。
    alias promoy24-044 が source に自動付与される。"""
    import yaml
    conv = {"cards": all_cards(CONV)}  # 読み直し回避: _conv_cache（1プロセス1回パース）
    reg = [c for c in conv["cards"] if c["id"] == "dmex19-025"]
    assert len(reg) == 1
    assert reg[0]["abilities"] == FORM_888["abilities"]
    assert reg[0]["source"].get("aliases") == ["promoy24-044"]
    rows = [json.loads(l) for l in
            REJECTS.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert not any(r["id"] == "dmex19-025" for r in rows)


# ---------- 登録形の実挙動（ラウンド806） ----------

from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402


def _cid(e, zone, p, defn):
    return next(c for c in e.zlist(zone, p) if e.cdef(c).id == defn)


def _to_main(e):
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


def test_round806_registered_denied_without_face_up_shield():
    """登録形: 封じ獣がいて正義ノ裁キが裏向きシールドの間、裁きの紋章呪文は唱えられない。"""
    rules = full_rules()
    e = setup(rules, {"hand": ["T1897"], "mana": ["T004"], "shield": ["dmex19-025"]},
              {"bz": ["T1896"], "shield": ["T001"]}, seed=888)
    c = _cid(e, "shield", 0, "dmex19-025")
    assert e.s.cards[c].face_up is False
    t1897 = _cid(e, "hand", 0, "T1897")
    assert e.permits(t1897, "cast") is False
    assert e.chars(t1897).get("ignore_deny", []) == []


def test_round806_registered_face_up_shield_ignores_deny():
    """登録形: 表向きシールドの正義ノ裁キがあれば、封じ獣がいても唱えられる。"""
    rules = full_rules()
    e = setup(rules, {"hand": ["T1897"], "mana": ["T004"], "shield": ["dmex19-025"]},
              {"bz": ["T1896"], "shield": ["T001"]}, seed=889)
    c = _cid(e, "shield", 0, "dmex19-025")
    e.s.cards[c].face_up = True
    t1897 = _cid(e, "hand", 0, "T1897")
    assert e.permits(t1897, "cast") is True
    assert e.chars(t1897)["ignore_deny"] == ["cast"]
    _, keys = _to_main(e)
    assert "play:T1897" in keys
    e.answer([keys.index("play:T1897")])
    _drive(e, stop=lambda e: e.s.cards[t1897].zone == "graveyard")
    assert e.s.cards[t1897].zone == "graveyard"


def test_round806_registered_cast_puts_face_up_on_shield():
    """登録形: 正義ノ裁キを唱えると表向きでシールドに重なり、手札の裁きの紋章呪文に
    ignore_deny [cast] が付く。"""
    rules = full_rules()
    e = setup(rules, {"hand": ["dmex19-025", "T1897"], "mana": ["T004", "T004"],
                      "shield": ["T001"]},
              {"shield": ["T001"]}, seed=890)
    _, keys = _to_main(e)
    assert "play:dmex19-025" in keys
    e.answer([keys.index("play:dmex19-025")])
    card = _cid(e, "hand", 0, "dmex19-025")
    _drive(e, stop=lambda e: e.s.cards[card].zone == "shield"
           and e.s.cards[card].face_up)
    c = e.s.cards[card]
    assert c.zone == "shield" and c.face_up is True
    t1897 = _cid(e, "hand", 0, "T1897")
    assert e.chars(t1897)["ignore_deny"] == ["cast"]
    assert e.permits(t1897, "cast") is True
