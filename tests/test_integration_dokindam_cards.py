# -*- coding: utf-8 -*-
"""統合移植（2026-12-12）の実カード側: dmd35-005《ドキンダム・チャンス》、
dmd35-006《轟烈X ベガスダラー》、dmd35-002《ドキンダムBLACK》、
dmd35-003《轟獣X ゲリランチャー》。resync 側の第765弾＋第767弾／
ラウンド799・801の内容を main cc7917d4 へ移植したもの。

ラウンド799で登録予定。登録形 == 提出形（FORM_001 / FORM_002）と、
提出形がパイロット形（T1893 / T1894）と一致することの確認。
実カードでの実挙動テストはラウンド799の登録後に追加した
（full_rules は converted.yaml から読むため）。
dmd35-002 はラウンド799で追加登録（FORM_003、T1758 鏡像）。
dmd35-003 は同ラウンドで差し戻し（侵略ZEROの新ギャップ）したが、
ラウンド801で登録された（第767弾の提出形、tests/test_vocab_pilot767_cards.py 参照）。
"""
import copy
import json
import os
import pathlib

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()
ROOT = pathlib.Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REJECTS = ROOT / "data" / "cards" / "raw" / "rejects.jsonl"

FORM_001 = {
    "id": "dmd35-005", "name": "ドキンダム・チャンス",
    "types": ["spell"], "civs": ["fire"],
    "cost": 3, "mana": 1,
    "keywords": ["s_trigger"],
    "spell": [
        {"op": "gacha", "kind": "dokindam", "times": 2},
    ],
    "text": ("S・トリガー（この呪文をシールドゾーンから手札に加える時、コストを支払わずにすぐ唱えてもよい）"
             "ドキンダム・ガチャを２度回す。回すたびに、その能力を使う。"),
    "source": {"official": "dmd35-005", "review": "pending"},
}

FORM_002 = {
    "id": "dmd35-006", "name": "轟烈X ベガスダラー",
    "types": ["creature"], "civs": ["darkness", "fire"],
    "cost": 3, "power": 4000,
    "races": ["ソニック・コマンド", "マジック・コマンド", "イニシャルズ"],
    "mana": 1,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [{"op": "gacha", "kind": "dokindam", "times": 1}]},
    ],
    "text": ("マナゾーンに置く時、このカードはタップして置く。"
             "このクリーチャーがバトルゾーンに出た時、ドキンダム・ガチャを１度回して、その能力を使う。"),
    "source": {"official": "dmd35-006", "review": "pending"},
}


def test_integration_dokindam_cards_parse():
    assert parse_card(copy.deepcopy(FORM_001), TABLES) is not None
    assert parse_card(copy.deepcopy(FORM_002), TABLES) is not None


def test_integration_dokindam_cards_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (ROOT / "data/schema/card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    for form in (FORM_001, FORM_002):
        errs = list(v.iter_errors(copy.deepcopy(form)))
        assert not errs, [str(e)[:200] for e in errs]


def test_integration_dokindam_cards_form_matches_proto():
    """提出形（FORM_001 / FORM_002）はパイロット形（T1893 / T1894）と
    id / name / source 以外が一致する。ラウンド799 はこの形をそのまま提出する。
    T1894 は dmd35-006 の多色・タップイン（一般則で処理されるため面項目なし）
    まで含めた完全な鏡像。"""
    strip = ("id", "name", "source")
    proto1 = find(PROTO, "T1893")
    assert {k: v for k, v in FORM_001.items() if k not in strip} == \
        {k: v for k, v in proto1.items() if k not in strip}
    proto2 = find(PROTO, "T1894")
    assert {k: v for k, v in FORM_002.items() if k not in strip} == \
        {k: v for k, v in proto2.items() if k not in strip}


# ---------- ラウンド799: 登録形（実カード） ----------

# dmd35-002 の登録形。text は submit 時の |- 書式が converted.yaml で
# 段落区切り（単一の \n）になったものと一致させる。T1758 と id / name /
# source / text 以外が一致する。
FORM_003 = {
    "id": "dmd35-002", "name": "ドキンダムBLACK",
    "types": ["creature"], "civs": ["darkness", "fire"],
    "cost": 6, "power": 6000,
    "races": ["禁断ソニック・コマンド", "マスター・イニシャルズ"],
    "mana": 1,
    "keywords": ["speed_attacker", "double_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self"},
         "effect": [
             {"op": "gacha", "kind": "dokindam", "times": 1},
             {"op": "if",
              "cond": {"exists": {"zone": "bz", "owner": "you",
                                  "filter": {"types": ["field"]}}},
              "then": [{"op": "gacha", "kind": "dokindam",
                        "times": 1}]},
         ]},
    ],
    "text": ("マナゾーンに置く時、このカードはタップして置く。\n"
             "スピードアタッカー\nW・ブレイカー\n"
             "このクリーチャーが攻撃する時、ドキンダム・ガチャを１度回して、その能力を使う。"
             "その後、自分のフィールドがバトルゾーンにあれば、もう１度ドキンダム・ガチャを回して、その能力を使う。"),
    "source": {"official": "dmd35-002", "review": "pending"},
}

# dmd35-006 の登録形。FORM_002 と text の段落区切りだけが違う
#（submit 時の |- 書式が converted.yaml では単一の \n になった。
# YAML の single-quoted scalar では空行が 1 つの \n に畳まれる）。
FORM_002_REGISTERED = dict(FORM_002)
FORM_002_REGISTERED["text"] = (
    "マナゾーンに置く時、このカードはタップして置く。\n"
    "このクリーチャーがバトルゾーンに出た時、ドキンダム・ガチャを１度回して、その能力を使う。")


def test_integration_dokindam_registered_forms():
    """ラウンド799の登録形: 005 は FORM_001、006 は FORM_002
    （text の段落区切りを除く）、002 は FORM_003 と一致する。"""
    d005 = find(CONV, "dmd35-005")
    assert d005 is not None
    assert {k: v for k, v in d005.items() if k != "source"} == \
        {k: v for k, v in FORM_001.items() if k != "source"}
    d006 = find(CONV, "dmd35-006")
    assert d006 is not None
    assert {k: v for k, v in d006.items() if k != "source"} == \
        {k: v for k, v in FORM_002_REGISTERED.items() if k != "source"}
    d002 = find(CONV, "dmd35-002")
    assert d002 is not None
    assert {k: v for k, v in d002.items() if k != "source"} == \
        {k: v for k, v in FORM_003.items() if k != "source"}
    for d in (d005, d006, d002):
        parse_card(copy.deepcopy(d), TABLES)


def test_integration_dokindam_003_now_registered_in_round801():
    """dmd35-003 はラウンド799で差し戻されたが、ラウンド801で登録された
    （第767弾の提出形 FORM_767）。rejects に残っていないことと、
    登録形が FORM_767 と一致することは下の test で確認する。"""
    rows = [json.loads(l) for l in
            REJECTS.read_text(encoding="utf-8").splitlines()]
    assert not any(r["id"] in ("dmd35-002", "dmd35-003", "dmd35-005",
                               "dmd35-006") for r in rows)
    assert find(CONV, "dmd35-003") is not None


# ---------- ラウンド799: 実カードの実挙動 ----------

_NAMES = {1: "grave", 2: "replenish", 3: "recycle", 4: "forget",
          5: "weaken", 6: "revive"}


def _pick_target(e, d):
    for want in ("T741", "T001"):
        idx = [i for i, o in enumerate(d["options"])
               if e.s.cards[o["cid"]].defn == want]
        if idx:
            return idx[:1]
    return None


def _gacha_done(n):
    def stop(e):
        recs = [r for r in e.s.pub if r["kind"] == "gacha"]
        return (len(recs) == n
                and not any(t.get("t") == "gacha" for t in e.s.tasks))
    return stop


def _drive(e, stop, play_key=None, attack_key=None, limit=800):
    for _ in range(limit):
        d = e.advance()
        assert d is not None, "game ended"
        if stop(e):
            return
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "choose_cards":
            ans = _pick_target(e, d)
            e.answer(ans if ans is not None
                     else list(range(d.get("min", 0))))
        elif kind == "main" and play_key is not None:
            e.answer([keys.index(play_key)] if play_key in keys
                     else [keys.index("pass")])
        elif kind == "attack" and attack_key is not None \
                and attack_key in keys:
            e.answer([keys.index(attack_key)])
        elif kind == "attack":
            e.answer([keys.index("pass")] if "pass" in keys
                     else list(range(d.get("min", 0))))
        elif kind == "block":
            e.answer([keys.index("no_block")] if "no_block" in keys
                     else list(range(d.get("min", 0))))
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "yes_no":
            e.answer([0])
        elif kind in ("declare_strigger", "declare_sback"):
            e.answer([])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("limit reached")


def _gacha_recs(e):
    return [r for r in e.s.pub if r["kind"] == "gacha"]


def test_005_spell_spins_twice():
    """実カード: ドキンダム・チャンスは呪文でガチャ2度、呪文は墓地へ。"""
    rules = full_rules()
    e = setup(rules, {"hand": ["dmd35-005"], "bz": ["T001"],
                      "mana": ["T005", "T005", "T005", "T001"]},
              {"bz": ["T001", "T001", "T741"]})
    seen = {}
    _drive(e, _gacha_done(2), play_key="play:dmd35-005")
    seen["recs"] = _gacha_recs(e)
    assert len(seen["recs"]) == 2
    assert all(1 <= r["result"] <= 6 for r in seen["recs"])
    assert all(r["name"] == _NAMES[r["result"]] for r in seen["recs"])
    assert "dmd35-005" in [e.s.cards[c].defn
                           for c in e.zlist("graveyard", 0)]
    assert not any(t.get("t") == "gacha" for t in e.s.tasks)


def test_006_cip_spins_once():
    """実カード: ベガスダラーは CIP でガチャ1度。"""
    rules = full_rules()
    e = setup(rules, {"hand": ["dmd35-006"], "bz": ["T001"],
                      "mana": ["T1497", "T005", "T005"],
                      "graveyard": ["T001"]},
              {"bz": ["T001", "T741"], "hand": ["T001", "T001"]})
    _drive(e, _gacha_done(1), play_key="play:dmd35-006")
    recs = _gacha_recs(e)
    assert len(recs) == 1
    assert 1 <= recs[0]["result"] <= 6
    assert recs[0]["name"] == _NAMES[recs[0]["result"]]
    assert not any(t.get("t") == "gacha" for t in e.s.tasks)


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_002_attack_spins_twice_with_field(seed):
    """実カード: ドキンダムBLACKは攻撃時ガチャ1度＋自分のフィールドが
    あればもう1度（計2度）。"""
    rules = full_rules()
    e = setup(rules, {"bz": ["dmd35-002", "T193"],
                      "graveyard": ["T001", "T001", "T001"],
                      "shield": ["T001"] * 5},
              {"bz": ["T741"], "hand": ["T001", "T001"],
               "shield": ["T001"] * 5}, seed=seed)
    _drive(e, _gacha_done(2), attack_key="attack:dmd35-002:player")
    recs = _gacha_recs(e)
    assert len(recs) == 2
    assert all(1 <= r["result"] <= 6 for r in recs)
    assert all(r["name"] == _NAMES[r["result"]] for r in recs)


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_002_attack_spins_once_without_field(seed):
    """実カード対照: フィールドがなければ攻撃時ガチャは1度だけ。"""
    rules = full_rules()
    e = setup(rules, {"bz": ["dmd35-002"],
                      "graveyard": ["T001", "T001", "T001"],
                      "shield": ["T001"] * 5},
              {"bz": ["T741"], "hand": ["T001", "T001"],
               "shield": ["T001"] * 5}, seed=seed)
    _drive(e, _gacha_done(1), attack_key="attack:dmd35-002:player")
    recs = _gacha_recs(e)
    assert len(recs) == 1
    assert 1 <= recs[0]["result"] <= 6


# ---------- dmd35-003 の登録形（第767弾 FORM_767） ----------

FORM_767 = {
    "id": "dmd35-003", "name": "轟獣X ゲリランチャー",
    "types": ["creature"], "civs": ["darkness"],
    "cost": 5, "power": 5000,
    "races": ["ソニック・コマンド", "ゲリラ・コマンド", "イニシャルズ"],
    "mana": 1,
    "abilities": [
        {"kind": "trigger", "zone": "hand",
         "when": {"event": "turn_end"},
         "if": {"all": [
             {"is_turn": "opp"},
             {"cmp": [{"turn_count": {"kind": "enter_unpaid", "owner": "opp",
                                     "filter": {"types": ["creature"]}}},
                     ">=", 1]}]},
         "effect": [{"op": "may",
                     "body": [{"op": "move", "select": {"ref": "self"},
                               "to": "bz", "reason": "put"}]}]},
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self"},
         "effect": [{"op": "gacha", "kind": "dokindam", "times": 1}]},
    ],
    "text": ("侵略ZERO：相手のターンの終わりに、そのターン相手がコストを支払わずに"
             "クリーチャーをバトルゾーンに出していたら、このクリーチャーを自分の手札"
             "からバトルゾーンに出してもよい。このクリーチャーが攻撃する時、"
             "ドキンダム・ガチャを１度回して、その能力を使う。"),
    "source": {"official": "dmd35-003", "review": "pending"},
}


def test_integration_dokindam_003_form_matches():
    """dmd35-003 の登録形 == FORM_767（source を除く）。"""
    card = find(CONV, "dmd35-003")
    assert card is not None
    assert {k: v for k, v in card.items() if k != "source"} == \
        {k: v for k, v in FORM_767.items() if k != "source"}
    parse_card(copy.deepcopy(card), TABLES)
