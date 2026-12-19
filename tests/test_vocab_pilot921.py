# -*- coding: utf-8 -*-
"""第921弾: dmex19-ms10 マスター・ゴッズ・シークレットの代替コスト。

選定（2026-12-19 再開、main 9d8358b 基点）:
- rejects 残り9件のうち dmex19-ms10。律速は「自分の手札を1枚捨てても
  よい。そうしたら、このターン中に捨てた自分の手札1枚につき、この呪文の
  コストを2少なくする」の表現。GR召喚3回は第919弾で定型の意味が確定済み。
- 既存語彙: opt_reduce の amount 式（第518弾）＋ turn_count {kind: discard}
  （hist:discard は reason: discard の墓地移動で記録される。opt_reduce の
  do の move_to: graveyard は reason: discard になる）。do の min: 1 で
  「捨てたら軽減が効く」順序を守る（捨てずに過去の捨て札だけでは効かない）。
- 残る差分1点（proto で固定）: 事前見積もり _opt_reduced は amount 式を
  do 実行前に評価するため、当該捨て札分（-2）を見積もれず、マナ4枚では
  実行選択肢が出なかった。本弾で _opt_reduced の式評価時に do の捨て札分を
  hist へ一時加算して評価する（評価後に戻す）。実際の軽減量 _opt_amount は
  do 実行後に評価されるため従来どおり正しい。

設計:
- proto T2067（コスト6呪文、opt_reduce amount: {mul: [2, {turn_count:
  {kind: discard, owner: you}}]}、do: 手札1枚を墓地へ、floor: 0、効果は
  1枚引く）。実カード dmex19-ms10 は提出ラウンド838で登録する。
- テスト: (1) 事前捨て札0・マナ4で実行でき支払いは4。(2) 2回目詠唱は
  捨て札累計2でコスト2。(3) 軽減を断れば捨てずに6支払う。(4) 累計4枚で
  コスト0（floor）。(5) 相手の捨て札は数えない。(6) 捨てる手札が無ければ
  軽減は得られず通常コストで唱える。

結論:
- proto T2067。次の番号: パイロット922／プロト T2068。
- エンジン変更: turn.py _opt_reduced（式 amount の事前見積もりに do の
  捨て札分を一時加算）。Rust 同期が要る（tools/rust_sync.py）。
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
    "T2067": {"id": "T2067", "name": "試験・捨て札連動軽減呪文",
              "types": ["spell"], "civs": ["water"], "cost": 6,
              "text": "自分の手札を1枚捨ててもよい。そうしたら、このターン中に捨てた自分の手札1枚につき、この呪文のコストを2少なくする。カードを1枚引く。",
              "abilities": [{"kind": "static", "zone": "hand", "affects": "self",
                             "mod": {"opt_reduce": {
                                 "amount": {"mul": [2, {"turn_count": {"kind": "discard", "owner": "you"}}]},
                                 "do": {"select": {"zone": "hand", "owner": "you"},
                                        "min": 1, "max": 1, "move_to": "graveyard"},
                                 "floor": 0}}}],
              "spell": [{"op": "draw", "count": 1}]},
}


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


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
    elif k == "choose_cards":
        if "reduce" in keys:
            want = "normal" if st.get("decline") else "reduce"
            e.answer([keys.index(want)])
            return
        idxs = [j for j, o in enumerate(d["options"])
                if _opt_defn(o) == "T001"][:1]
        e.answer(idxs if idxs else list(range(d.get("min", 1))))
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


# ---------- 形 ----------

def test_pilot921_proto_form():
    for did, form in FORMS.items():
        assert {k: v for k, v in find(PROTO, did).items()
                if k != "source"} == form


def test_pilot921_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot921_form_matches_json_schema():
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


def test_pilot921_bad_forms_rejected():
    bad = copy.deepcopy(FORMS["T2067"])
    bad["types"] = ["bogus"]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 挙動 ----------

def test_ms10_first_cast_cost4(rules):
    """事前捨て札0・マナ4: 当該捨て札分を見積もって実行選択肢が出て、
    支払いは4（本弾の事前見積もり修正が無いと選択肢が出ない）。"""
    e = setup(rules, {"hand": ["T2067", "T001"], "mana": ["T1671"] * 4,
                      "shield": ["T001"]}, {"shield": ["T001"]}, seed=921)
    st = {"play_keys": ["play:T2067"], "play_times": 1}
    _drive(e, st, stop=lambda e_: "T2067" in _defns(e_, "graveyard", 0))
    assert _tapped_mana(e, 0) == 4
    assert "T001" in _defns(e, "graveyard", 0)


def test_ms10_second_cast_cost2(rules):
    """2回目: 捨て札累計2（1回目の捨て札＋今回）でコスト2。"""
    e = setup(rules, {"hand": ["T2067", "T2067", "T001", "T001"],
                      "mana": ["T1671"] * 8, "shield": ["T001"]},
              {"shield": ["T001"]}, seed=921)
    st = {"play_keys": ["play:T2067"], "play_times": 2}
    _drive(e, st, stop=lambda e_: _defns(e_, "graveyard", 0).count("T2067") == 2)
    assert _tapped_mana(e, 0) == 6  # 4 + 2


def test_ms10_decline_pays_full(rules):
    """軽減を断る: 手札を捨てずに6支払う。"""
    e = setup(rules, {"hand": ["T2067", "T001"], "mana": ["T1671"] * 6,
                      "shield": ["T001"]}, {"shield": ["T001"]}, seed=921)
    st = {"play_keys": ["play:T2067"], "play_times": 1, "decline": True}
    _drive(e, st, stop=lambda e_: "T2067" in _defns(e_, "graveyard", 0))
    assert _tapped_mana(e, 0) == 6
    assert "T001" in _defns(e, "hand", 0)


def test_ms10_floor_zero(rules):
    """捨て札累計4枚（事前3＋今回）でコスト0（floor 0）。"""
    e = setup(rules, {"hand": ["T2067", "T001"], "mana": ["T1671"] * 2,
                      "shield": ["T001"]}, {"shield": ["T001"]}, seed=921)
    e.s.turn_counters["hist:discard:0"] = 3
    st = {"play_keys": ["play:T2067"], "play_times": 1}
    _drive(e, st, stop=lambda e_: "T2067" in _defns(e_, "graveyard", 0))
    assert _tapped_mana(e, 0) == 0


def test_ms10_opp_discards_not_counted(rules):
    """相手の捨て札は数えない（owner: you）。"""
    e = setup(rules, {"hand": ["T2067", "T001"], "mana": ["T1671"] * 4,
                      "shield": ["T001"]}, {"shield": ["T001"]}, seed=921)
    e.s.turn_counters["hist:discard:1"] = 2
    st = {"play_keys": ["play:T2067"], "play_times": 1}
    _drive(e, st, stop=lambda e_: "T2067" in _defns(e_, "graveyard", 0))
    assert _tapped_mana(e, 0) == 4


def test_ms10_no_fodder_no_reduction(rules):
    """捨てる手札が無ければ軽減は得られず、通常コスト6で唱える
    （事前捨て札があっても「捨てたら」条件を満たさない）。"""
    e = setup(rules, {"hand": ["T2067"], "mana": ["T1671"] * 6,
                      "shield": ["T001"]}, {"shield": ["T001"]}, seed=921)
    e.s.turn_counters["hist:discard:0"] = 1
    st = {"play_keys": ["play:T2067"], "play_times": 1}
    _drive(e, st, stop=lambda e_: "T2067" in _defns(e_, "graveyard", 0))
    assert _tapped_mana(e, 0) == 6
