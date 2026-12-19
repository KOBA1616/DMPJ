# -*- coding: utf-8 -*-
"""第924弾: パンドラ・シフト（超次元ゾーン配置＋超次元ゾーンからの召喚＋置かれた時誘発）。

選定（2026-12-19 再開、main 9d8358b 基点）:
- rejects 残り9件のうち pandora_shift 4件（dm25ex4-t07・t10・tr21、
  dm26sd1-w004）。律速3点と本弾の解法:
  (1) 手札→超次元ゾーンへの直接配置の実行代替が無い。
      alt_cost に to（実行の行き先ゾーン）を追加し、to: hyper の代替実行は
      召喚ではなく reason: put の移動として解決する。
  (2) 超次元ゾーンからの通常召喚許可が無い。alt_cost をリスト形に拡張し、
      from_zone: hyper の要素（印刷コスト）で召喚できるようにする
      （第864弾の from_zone ループを hyper へ一般化）。単一 dict 形の
      既存カードはキー・挙動とも不変。
  (3) 「このカードが自分の超次元ゾーンに置かれた時」の自己誘発。
      zone: hyper の trigger は zone_trigger_defs 経由で発生源になるため、
      既存語彙で表せる（proto で固定）。
- tr21 の進化Vの超次元ゾーンからの出しは、zone: hyper の誘発＋
  move stack_evo（put_stacked の進化V対応）で表す。攻撃誘発の
  「好きな数のエイリアン・カードを超次元ゾーンに置く」は count: any。

設計:
- proto T2075（パンドラ型: alt_cost 2要素、出た時／置かれた時ドロー）／
  T2076（エイリアン素材）／T2077（進化V型: alt_cost 1要素 to: hyper、
  エイリアン登場で超次元ゾーンから重ね出し、攻撃誘発で手札エイリアンを
  置いて同数ドロー＋同数ブレイク）。実カード4件は提出ラウンド841で登録。
- テスト: (1) alt0 で超次元ゾーンへ置かれ、置かれた時誘発が発火する
  （召喚ではない）。(2) 通常召喚では出た時誘発のみ。(3) alt1 で超次元
  ゾーンから召喚できる。(4) 文明不足では alt0 が提示されない。
  (5) 進化V: エイリアン2体が揃えば重ねて出る。(6) 素材不足では出ない。
  (7) 攻撃誘発: 置いた数だけ引いて同じ数ブレイクする。

結論:
- proto T2075〜T2077。次の番号: パイロット925／プロト T2078。
- エンジン変更: defs.py（alt_cost リスト形＋to の検証、alt_entries）、
  turn.py（alt 選択肢の要素対応、from_zone: hyper、to への移動）、
  ability_features.py・speed_bound.py（リスト形追従）。Rust 同期が要る。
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

FORMS = {
    "T2075": {"id": "T2075", "name": "試験・パンドラ獣",
              "types": ["creature"], "civs": ["light", "water"], "cost": 4,
              "power": 3000, "races": ["エイリアン"],
              "text": "パンドラ・シフト：このカードを実行するコストのかわりに、光1、水1を支払ってこのカードを自分の超次元ゾーンに置いてもよい。このクリーチャーを自分の超次元ゾーンから召喚してもよい。このクリーチャーが出た時またはこのカードが自分の超次元ゾーンに置かれた時、カードを1枚引く。",
              "alt_cost": [{"cost": 2, "civs": ["light", "water"], "to": "hyper"},
                           {"cost": 4, "civs": ["light", "water"], "from_zone": "hyper"}],
              "abilities": [
                  {"kind": "trigger", "when": {"event": "move", "to": "bz", "subject": "self"},
                   "effect": [{"op": "draw", "count": 1}]},
                  {"kind": "trigger", "zone": "hyper",
                   "when": {"event": "move", "to": "hyper", "subject": "self"},
                   "effect": [{"op": "draw", "count": 1}]}]},
    "T2076": {"id": "T2076", "name": "試験・エイリアン素材",
              "types": ["creature"], "civs": ["water"], "cost": 2,
              "power": 2000, "races": ["エイリアン"], "text": ""},
    "T2077": {"id": "T2077", "name": "試験・進化Vパンドラ獣",
              "types": ["creature", "evolution"],
              "civs": ["light", "water", "darkness", "fire"], "cost": 999,
              "power": 9000, "races": ["エイリアン"], "keywords": ["triple_breaker"],
              "evolve_from": [{"races": ["エイリアン"]}, {"races": ["エイリアン"]}],
              "text": "パンドラ・シフト：このカードを実行するコストのかわりに、1を支払ってこのカードを自分の超次元ゾーンに置いてもよい。自分のエイリアンが出た時、このクリーチャーを超次元ゾーンから出してもよい。進化V：エイリアン・クリーチャー2体を重ねた上に置く。このクリーチャーが攻撃する時、自分の手札から好きな数のエイリアン・カードを超次元ゾーンに置いてもよい。こうして置かれたエイリアン・カードの数、カードを引き、その後、このクリーチャーは相手のシールドを同じ数ブレイクする。",
              "alt_cost": [{"cost": 1, "civs": [], "to": "hyper"}],
              "abilities": [
                  {"kind": "trigger", "zone": "hyper",
                   "when": {"event": "move", "to": "bz",
                            "subject": {"owner": "you", "filter": {"race_has": "エイリアン"}}},
                   "effect": [{"op": "may", "body": [
                       {"op": "move", "select": {"ref": "self"}, "to": "bz",
                        "reason": "put", "stack_evo": True}]}]},
                  {"kind": "trigger", "when": {"event": "attack", "subject": "self"},
                   "effect": [
                       {"op": "move",
                        "select": {"zone": "hand", "owner": "you",
                                   "filter": {"race_has": "エイリアン"}, "count": "any"},
                        "to": "hyper", "reason": "put", "as": "placed"},
                       {"op": "draw", "count": {"count": {"ref": "placed"}}},
                       {"op": "break", "player": "opp",
                        "count": {"count": {"ref": "placed"}}}]}]},
}


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _cid(e, zone, p, defn):
    for c in e.zlist(zone, p):
        if e.s.cards[c].defn == defn:
            return c
    raise AssertionError(f"{defn} not in {zone} of {p}")


def _tapped_mana(e, p):
    return sum(1 for c in e.zlist("mana", p) if e.s.cards[c].tapped)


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
        e.answer([keys.index("yes")])
    elif k == "choose_cards":
        idxs = [j for j, o in enumerate(d["options"])
                if _opt_defn(o) == "T2076"]
        e.answer(idxs if idxs else list(range(d.get("min", 1))))
    elif k == "choose_evo_source":
        e.answer([0])
    elif k == "attack":
        want = st.get("attack_keys") or []
        hit = [key for key in want if key in keys]
        if hit:
            want.remove(hit[0])
            e.answer([keys.index(hit[0])])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer([])
    elif k == "block":
        e.answer([keys.index("no_block")]) if "no_block" in keys else e.answer([0])
    elif "pass" in keys:
        e.answer([keys.index("pass")])
    elif d.get("min", 0) == 0:
        e.answer([])
    else:
        e.answer(list(range(d["min"])))


def _drive(e, st, stop=None, maxn=1500):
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


# ---------- 形 ----------

def test_pilot924_proto_form():
    for did, form in FORMS.items():
        assert {k: v for k, v in find(PROTO, did).items()
                if k != "source"} == form


def test_pilot924_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot924_form_matches_json_schema():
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


def test_pilot924_bad_forms_rejected():
    bad = copy.deepcopy(FORMS["T2075"])
    bad["alt_cost"][0]["to"] = "bogus"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad2 = copy.deepcopy(FORMS["T2075"])
    bad2["alt_cost"] = [{"from_zone": "hyper"}]
    with pytest.raises(DefError):
        parse_card(bad2, TABLES)


# ---------- 挙動 ----------

def test_shift_to_hyper(rules):
    """alt0: 2マナで超次元ゾーンへ置かれ、置かれた時誘発で1枚引く。
    バトルゾーンには出ない（召喚ではない）。"""
    e = setup(rules, {"hand": ["T2075"], "mana": ["T1670", "T1671"],
                      "shield": ["T001"]}, {"shield": ["T001"]}, seed=924)
    keys = [o["key"] for o in e._play_options(0)]
    assert "play:T2075:alt0" in keys
    st = {"play_keys": ["play:T2075:alt0"], "play_times": 1}
    _drive(e, st, stop=lambda e_: "T2075" in _defns(e_, "hyper", 0)
           and len(_defns(e_, "hand", 0)) == 1)
    assert "T2075" not in _defns(e, "bz", 0)
    assert _tapped_mana(e, 0) == 2


def test_normal_summon_from_hand(rules):
    """通常召喚: バトルゾーンに出て出た時誘発で1枚引く（置かれた時誘発は
    発火しない）。"""
    e = setup(rules, {"hand": ["T2075"], "mana": ["T1670", "T1670", "T1671", "T1671"],
                      "shield": ["T001"]}, {"shield": ["T001"]}, seed=924)
    st = {"play_keys": ["play:T2075"], "play_times": 1}
    _drive(e, st, stop=lambda e_: "T2075" in _defns(e_, "bz", 0)
           and len(_defns(e_, "hand", 0)) == 1)
    assert "T2075" not in _defns(e, "hyper", 0)
    assert _tapped_mana(e, 0) == 4


def test_summon_from_hyper(rules):
    """alt1: 超次元ゾーンから印刷コストで召喚できる。"""
    e = setup(rules, {"hyper": ["T2075"], "mana": ["T1670", "T1670", "T1671", "T1671"],
                      "shield": ["T001"]}, {"shield": ["T001"]}, seed=924)
    keys = [o["key"] for o in e._play_options(0)]
    assert "play:T2075:alt1" in keys
    st = {"play_keys": ["play:T2075:alt1"], "play_times": 1}
    _drive(e, st, stop=lambda e_: "T2075" in _defns(e_, "bz", 0)
           and len(_defns(e_, "hand", 0)) == 1)
    assert _tapped_mana(e, 0) == 4


def test_shift_needs_civs(rules):
    """光マナが無ければ alt0 は提示されない。"""
    e = setup(rules, {"hand": ["T2075"], "mana": ["T1671", "T1671"],
                      "shield": ["T001"]}, {"shield": ["T001"]}, seed=924)
    keys = [o["key"] for o in e._play_options(0)]
    assert "play:T2075:alt0" not in keys


def test_evolve_v_put_from_hyper(rules):
    """進化V: 自分のエイリアンが出た時、超次元ゾーンからエイリアン2体の
    上に重ねて出せる。"""
    e = setup(rules, {"bz": ["T2076"], "hyper": ["T2077"], "hand": ["T2076"],
                      "mana": ["T1671", "T1671"], "shield": ["T001"]},
              {"shield": ["T001"]}, seed=924)
    st = {"play_keys": ["play:T2076"], "play_times": 1}
    _drive(e, st, stop=lambda e_: "T2077" in _defns(e_, "bz", 0))
    cid = _cid(e, "bz", 0, "T2077")
    assert len(e.s.cards[cid].under) == 2
    assert "T2077" not in _defns(e, "hyper", 0)


def test_evolve_v_needs_two_materials(rules):
    """素材が1体だけでは出ない（超次元ゾーンに残る）。"""
    e = setup(rules, {"hyper": ["T2077"], "hand": ["T2076"],
                      "mana": ["T1671", "T1671"], "shield": ["T001"]},
              {"shield": ["T001"]}, seed=924)
    st = {"play_keys": ["play:T2076"], "play_times": 1}
    _drive(e, st, stop=lambda e_: "T2076" in _defns(e_, "bz", 0)
           and e_.s.turn >= 2)
    assert "T2077" in _defns(e, "hyper", 0)
    assert "T2077" not in _defns(e, "bz", 0)


def test_attack_trigger_place_draw_break(rules):
    """攻撃誘発: 手札のエイリアン2枚を超次元ゾーンへ置き、2枚引いて
    相手シールドを2つブレイクする（その後の通常ブレイクで残りも割れる）。"""
    e = setup(rules, {"bz": ["T2077"], "hand": ["T2076", "T2076", "T001"],
                      "shield": ["T001"] * 3},
              {"shield": ["T001"] * 3}, seed=924)
    st = {"play_keys": [], "attack_keys": []}
    _drive(e, st, stop=lambda e_: e_.s.turn >= 3 and e_.s.active == 0)
    hand_before = len(_defns(e, "hand", 0))
    st["attack_keys"] = ["attack:T2077:player"]
    _drive(e, st, stop=lambda e_: len(_defns(e_, "shield", 1)) == 0)
    assert _defns(e, "hyper", 0).count("T2076") == 2
    assert len(_defns(e, "hand", 0)) == hand_before  # -2（置く）+2（引く）
