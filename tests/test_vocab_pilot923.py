# -*- coding: utf-8 -*-
"""第923弾: dm26ex4-015 DREAMの逆転撃の超次元出し＋ウエポン装備＋唱えられなくする効果の無視。

選定（2026-12-19 再開、main 9d8358b 基点）:
- rejects 残り9件のうち dm26ex4-015。逆転撃 declare とバトル部分は
  ラウンド253の partial で実装済み。残る律速2点:
  (1) ignore_deny_cast: dmex18-025 の完全同型先例（static zone: hand、
      affects: self、mod: {ignore_deny: [cast]}）を写す。新規語彙なし。
  (2) 「コスト7以下のエレメントを1つ、自分の超次元ゾーンから出す。
      それがウエポンなら、自分のクリーチャーに装備する」。
      hyper からの move（reason: put）は先例157件。ウエポン判定は
      dm25ex2-030 の cross_free gear フィルタ（not_types: [creature,
      fortress, tamaseed]）を写す。proto 確認点は cross_free の to に
      選択した自分のクリーチャーを渡せること（先例は {ref: self} のみ。
      op_cross_free は to が参照系でなければ select で選ぶ）。
- エレメントのフィルタ判定: エレメントは永久物（クリーチャー・
  タマシード・フィールド・ドラグハート等）を指し、呪文を含まない。
  hyper に入るのはサイキック・クリーチャー（types に creature）と
  ドラグハート（weapon / fortress）が主で、filter は
  types: [creature, dragheart, fortress, tamaseed, field, cross_gear,
  artifact] とする（サイキック呪文の面は spell のみで含まない）。

設計:
- proto T2070（ウエポン・ドラグハート）／T2071（フォートレス・
  ドラグハート）／T2072（015型の呪文）／T2073（呪文詠唱禁止の常在型）／
  T2074（コスト8クリーチャー）。実カード dm26ex4-015 は提出ラウンド840で
  登録する（partial の declare＋バトルに本弾の2点を足す）。
- テスト: (1) ウエポンは出て装備される。(2) フォートレスは出るが
  装備されない。(3) サイキック・クリーチャーは出るが装備されない。
  (4) コスト8は出せない。(5) 詠唱禁止を無視して唱えられる（対照の
  通常呪文は唱えられない）。(6) 装備後にバトルまで進む。

結論:
- proto T2070〜T2074。次の番号: パイロット924／プロト T2075。
- エンジン変更なし（既存語彙のみ）。Rust 同期は不要。
"""
import copy
import json
import os
import pathlib

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()
ROOT = pathlib.Path(__file__).resolve().parent.parent

ELEMENT_TYPES = ["creature", "dragheart", "fortress", "tamaseed", "field",
                 "cross_gear", "artifact"]

FORMS = {
    "T2070": {"id": "T2070", "name": "試験・ウエポン",
              "types": ["dragheart"], "civs": ["fire"], "cost": 3,
              "text": ""},
    "T2071": {"id": "T2071", "name": "試験・フォートレス",
              "types": ["dragheart", "fortress"], "civs": ["fire"], "cost": 4,
              "text": ""},
    "T2072": {"id": "T2072", "name": "試験・逆転撃型呪文",
              "types": ["spell"], "civs": ["fire"], "cost": 4,
              "text": "この呪文を唱えられなくする効果を無視する。コスト7以下のエレメントを1つ、自分の超次元ゾーンから出す。それがウエポンなら、自分のクリーチャーに装備する。その後、自分と相手のクリーチャーを1体ずつ選んでもよい。その2体をバトルさせる。",
              "abilities": [{"kind": "static", "affects": "self", "zone": "hand",
                             "mod": {"ignore_deny": ["cast"]}}],
              "spell": [
                  {"op": "move",
                   "select": {"zone": "hyper", "owner": "you",
                              "filter": {"types": ELEMENT_TYPES, "cost_le": 7},
                              "count": 1},
                   "to": "bz", "reason": "put", "as": "e"},
                  {"op": "cross_free",
                   "gear": {"ref": "e", "filter": {"not_types": ["creature", "fortress", "tamaseed"]}},
                   "to": {"zone": "bz", "owner": "you",
                          "filter": {"types": ["creature"]}, "count": 1}},
                  {"op": "may", "body": [
                      {"op": "force_battle",
                       "a": {"zone": "bz", "owner": "you",
                             "filter": {"types": ["creature"]}, "count": 1},
                       "b": {"zone": "bz", "owner": "opp",
                             "filter": {"types": ["creature"]}, "count": 1}}]}]},
    "T2073": {"id": "T2073", "name": "試験・詠唱禁止獣",
              "types": ["creature"], "civs": ["darkness"], "cost": 4,
              "power": 4000, "races": ["テスト"],
              "text": "相手は呪文を唱えられない。",
              "abilities": [{"kind": "static",
                             "affects": {"zone": "hand", "owner": "opp",
                                         "filter": {"types": ["spell"]}},
                             "mod": {"deny": [{"action": "cast"}]}}]},
    "T2074": {"id": "T2074", "name": "試験・コスト8クリーチャー",
              "types": ["creature"], "civs": ["water"], "cost": 8,
              "power": 8000, "races": ["テスト"], "text": ""},
}


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _cid(e, zone, p, defn):
    for c in e.zlist(zone, p):
        if e.s.cards[c].defn == defn:
            return c
    raise AssertionError(f"{defn} not in {zone} of {p}")


def _opt_defn(o):
    parts = (o.get("key") or "").split(":")
    return parts[1] if len(parts) > 1 else None


def _answer(e, d, st):
    keys = [o["key"] for o in d["options"]]
    k = d["kind"]
    if k == "main":
        played = st.setdefault("played", [])
        if len(played) < st.get("play_times", 1):
            hit = [key for key in st.get("play_keys", []) if key in keys]
            if hit:
                played.append(hit[0])
                e.answer([keys.index(hit[0])])
                return
        e.answer([keys.index("pass")]) if "pass" in keys else e.answer([])
    elif k == "pay_mana":
        e.answer([0])
    elif k == "yes_no":
        e.answer([keys.index("yes" if st.get("battle") else "no")])
    elif k == "choose_cards":
        wants = st.get("choose_queue") or []
        if wants:
            want = wants.pop(0)
            idxs = [j for j, o in enumerate(d["options"])
                    if _opt_defn(o) == want][:1]
            e.answer(idxs if idxs else list(range(d.get("min", 1))))
            return
        e.answer(list(range(d.get("min", 1))))
    elif k == "attack":
        e.answer([keys.index("pass")]) if "pass" in keys else e.answer([])
    elif k == "block":
        e.answer([keys.index("no_block")]) if "no_block" in keys else e.answer([0])
    elif "pass" in keys:
        e.answer([keys.index("pass")])
    elif d.get("min", 0) == 0:
        e.answer([])
    else:
        e.answer(list(range(d["min"])))


def _drive(e, st, stop=None, maxn=1200):
    for _ in range(maxn):
        if e.s.result is not None:
            return "result"
        if stop and stop(e):
            return "stop"
        d = e.advance()
        if d is None:
            return "done"
        _answer(e, d, st)
    raise AssertionError("drive did not settle")


def _setup_cast(rules, hyper, bz=None, opp_bz=None):
    return setup(rules, {"bz": bz or ["T001"], "hyper": hyper,
                         "hand": ["T2072"], "mana": ["T1659"] * 4,
                         "shield": ["T001"]},
                 {"bz": opp_bz or [], "shield": ["T001"]}, seed=923)


# ---------- 形 ----------

def test_pilot923_proto_form():
    for did, form in FORMS.items():
        assert {k: v for k, v in find(PROTO, did).items()
                if k != "source"} == form


def test_pilot923_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot923_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (ROOT / "data" / "schema" / "card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    for form in FORMS.values():
        errs = list(v.iter_errors(copy.deepcopy(form)))
        assert not errs, [str(e)[:200] for e in errs]


def test_pilot923_bad_forms_rejected():
    bad = copy.deepcopy(FORMS["T2070"])
    bad["types"] = ["bogus"]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 挙動 ----------

def test_weapon_equips(rules):
    """ウエポンは超次元ゾーンから出て、自分のクリーチャーに装備される。"""
    e = _setup_cast(rules, ["T2070"])
    st = {"play_keys": ["play:T2072"], "play_times": 1}
    _drive(e, st, stop=lambda e_: "T2072" in _defns(e_, "graveyard", 0))
    gear = _cid(e, "bz", 0, "T2070")
    host = _cid(e, "bz", 0, "T001")
    assert e.s.cards[gear].crossed and e.s.cards[gear].crossed[0] == host


def test_fortress_not_equipped(rules):
    """フォートレスは出るが装備されない。"""
    e = _setup_cast(rules, ["T2071"])
    st = {"play_keys": ["play:T2072"], "play_times": 1}
    _drive(e, st, stop=lambda e_: "T2072" in _defns(e_, "graveyard", 0))
    gear = _cid(e, "bz", 0, "T2071")
    assert not e.s.cards[gear].crossed


def test_psychic_creature_not_equipped(rules):
    """サイキック・クリーチャーは出るが装備されない。"""
    e = _setup_cast(rules, ["T2061"])
    st = {"play_keys": ["play:T2072"], "play_times": 1}
    _drive(e, st, stop=lambda e_: "T2072" in _defns(e_, "graveyard", 0))
    assert "T2061" in _defns(e, "bz", 0)


def test_cost_over_7_not_put(rules):
    """コスト8のエレメントは出せない。"""
    e = _setup_cast(rules, ["T2074"])
    st = {"play_keys": ["play:T2072"], "play_times": 1}
    _drive(e, st, stop=lambda e_: "T2072" in _defns(e_, "graveyard", 0))
    assert "T2074" in _defns(e, "hyper", 0)
    assert "T2074" not in _defns(e, "bz", 0)


def test_ignore_deny_cast(rules):
    """詠唱禁止を無視して唱えられる。通常呪文は唱えられない。"""
    e = setup(rules, {"hand": ["T2072", "T003"], "mana": ["T1659"] * 4,
                      "shield": ["T001"]},
              {"bz": ["T2073"], "shield": ["T001"]}, seed=923)
    keys = [o["key"] for o in e._play_options(0)]
    assert "play:T2072" in keys
    assert "play:T003" not in keys


def test_battle_after_equip(rules):
    """装備の後にバトルまで進む。負けたクリーチャーは墓地へ行き、
    ウエポンはバトルゾーンに残る。"""
    e = _setup_cast(rules, ["T2070"], opp_bz=["T2063"])
    st = {"play_keys": ["play:T2072"], "play_times": 1, "battle": True,
          "choose_queue": ["T001", "T2063"]}
    _drive(e, st, stop=lambda e_: "T001" in _defns(e_, "graveyard", 0))
    assert "T2070" in _defns(e, "bz", 0)
    assert "T2063" in _defns(e, "bz", 1)
