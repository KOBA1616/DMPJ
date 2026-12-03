"""語彙パイロット第534弾: s_back_grant（S・バックの付与、pure 2件）。

対象家族 s_back_grant は2枚とも「手札のカードに S・バックを与える」
常在型で、不足していたのは付与の受け口:

- S・バックそのものは第52弾で面項目 s_back（文明名か filter）として
  実装済みだが、combat の宣言判定は印刷値（cdef）しか見ておらず、
  他のカードから与える手段が無かった。本弾で mod キー `s_back` を
  新設し（defs MOD_KEYS＋Checker.mod 検証＋schema.py／
  card.schema.json）、chars に集約して（core）、combat の宣言判定は
  chars の付与値を印刷値より優先する。
- 値域は面項目と同じ（文明名／filter）に、付与専用の "same"（この
  カードと共通の文明を持つカードを捨てる。リュウイーソウの
  「S・バック-同文明」）を加えた。
- リュウイーソウ型: 手札の呪文すべてに {s_back: "same"} を付与。
  自分が呪文を唱えた時の may ドローは cast 誘発の確立形。
- コレクター型: 手札のツインパクトカードに {s_back: {twinpact: true}}
  を付与。ジャストダイバーと呪文面は partial の確立形そのまま。

proto:
- T1421（リュウイーソウ型）
- T1422（コレクター型）
"""
import copy
import json
from pathlib import Path

import pytest

from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()

FORM_1421 = {
    "id": "T1421", "name": "リュウイーソウ型",
    "types": ["creature"], "civs": ["water"], "cost": 6,
    "power": 7000, "races": ["クリスタル・コマンド・ドラゴン"],
    "mana": 1,
    "keywords": ["double_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "cast",
                  "subject": {"owner": "you",
                              "filter": {"types": ["spell"]}}},
         "effect": [{"op": "may", "body": [{"op": "draw", "count": 1}]}]},
        {"kind": "static",
         "affects": {"zone": "hand", "owner": "you",
                     "filter": {"types": ["spell"]}},
         "mod": {"s_back": "same"}},
    ],
    "text": ("W・ブレイカー\n"
             "自分が呪文を唱えた時、カードを１枚引いてもよい。"
             "自分の手札にある呪文はすべて「S・バック-同文明」を得る。"
             "（その呪文と同じ文明のカードを自分のシールドゾーンから手札に加える時、"
             "そのカードを捨ててもよい。そうした場合、コストを支払わずにその呪文を唱える）"),
}

FORM_1422 = {
    "id": "T1422",
    "name": "マジック・H・コレクター / ♪マジソンを 集めて早し ストリーム",
    "mana": 1,
    "text": ("ジャストダイバー\n"
             "W・ブレイカー\n"
             "自分の手札にあるツインパクトカードに、「S・バック：ツインパクト」を与える。"
             "（ツインパクトカードを自分のシールドゾーンから手札に加える時、そのカードを捨ててもよい。"
             "そうしたら、自分の手札からツインパクトカード１枚の片側を、コストを支払わずに使う）\n"
             "／ 自分の山札の上から３枚を見る。その中からツインパクトカードを好きな枚数選んで"
             "相手に見せ、手札に加える。残りを好きな順序で山札の下に置く。"),
    "faces": [
        {"name": "マジック・H・コレクター",
         "types": ["creature"], "civs": ["water"], "cost": 5,
         "power": 6000, "races": ["マジック・サイバー・コマンド"],
         "keywords": ["double_breaker"],
         "abilities": [
             {"kind": "trigger",
              "when": {"event": "move", "to": "bz", "subject": "self"},
              "effect": [
                  {"op": "modify", "select": {"ref": "self"},
                   "mod": {"deny": ["be_chosen", "be_attacked"]},
                   "duration": "until_next_own_turn_start"}]},
             {"kind": "static",
              "affects": {"zone": "hand", "owner": "you",
                          "filter": {"twinpact": True}},
              "mod": {"s_back": {"twinpact": True}}},
         ]},
        {"name": "♪マジソンを 集めて早し ストリーム",
         "types": ["spell"], "civs": ["water"], "cost": 3,
         "races": ["マジック・ソング"],
         "spell": [
             {"op": "choose",
              "select": {"zone": "deck", "owner": "you", "from_top": 3,
                         "look": True, "count": "all"},
              "as": "a"},
             {"op": "move",
              "select": {"ref": "a", "filter": {"twinpact": True},
                         "count": "any"},
              "to": "hand", "reason": "draw"},
             {"op": "move",
              "select": {"ref": "a", "count": "all"},
              "to": "deck", "reason": "put", "position": "bottom",
              "order": "choose"},
         ]},
    ],
}


def test_parse_and_skeleton_1421():
    d = find(PROTO, "T1421")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1421


def test_parse_and_skeleton_1422():
    d = find(PROTO, "T1422")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1422


def test_pilot534_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (ROOT / "data/schema/card.schema.json")
        .read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    for form in (FORM_1421, FORM_1422):
        errs = list(v.iter_errors(copy.deepcopy(form)))
        assert not errs, [str(e)[:200] for e in errs]


def test_pilot534_invalid_forms():
    bad = copy.deepcopy(FORM_1421)
    bad["abilities"][1]["mod"] = {"s_back": "bogus"}   # 未知の文明名
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_1421)
    bad["abilities"][1]["mod"] = {"s_back": 3}         # 文字列か filter だけ
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_1421)
    bad["abilities"][1]["mod"] = {"s_back": {"bogus_key": True}}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def _drive(e, plan=None, limit=800, stop=None, seen=None):
    plan = plan or {}
    for _ in range(limit):
        if e.s.result is not None:
            return
        if stop is not None and stop(e):
            return
        d = e.advance()
        if d is None:
            return
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        pl = d.get("player")
        if seen is not None:
            seen.append((kind, keys))
        if kind == "attack" and plan.get("attacks", {}).get(pl) in keys:
            e.answer([keys.index(plan["attacks"][pl])])
        elif kind == "declare_sback":
            hit = next((i for i, k in enumerate(keys)
                        if k.startswith("sback:")), None)
            e.answer([hit] if hit is not None and plan.get("sback")
                     else [])
        elif kind == "declare_strigger":
            e.answer([])
        elif kind == "block":
            if "no_block" in keys:
                e.answer([keys.index("no_block")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif kind == "yes_no":
            e.answer([keys.index("no")] if "no" in keys else [0])
        elif kind == "choose_replacement":
            e.answer([keys.index("decline")] if "decline" in keys else [0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("drive limit exceeded")


def _zone_defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def test_chars_granted_s_back_same(rules):
    """T1421: 場にいる間、手札の呪文は chars で s_back: same を得る。"""
    e = setup(rules, {"bz": ["T1421"], "hand": ["T003"]}, {"bz": []})
    hand = next(c for c in e.zlist("hand", 0)
                if e.s.cards[c].defn == "T003")
    assert e.chars(hand)["s_back"] == "same"


def test_chars_no_grant_without_source(rules):
    """対照: 付与者がいなければ s_back は付かない。"""
    e = setup(rules, {"bz": ["T001"], "hand": ["T003"]}, {"bz": []})
    hand = next(c for c in e.zlist("hand", 0)
                if e.s.cards[c].defn == "T003")
    assert e.chars(hand)["s_back"] is None


def test_chars_granted_s_back_twinpact(rules):
    """T1422: 手札のツインパクトカードだけが s_back: {twinpact} を得る。"""
    e = setup(rules, {"bz": ["T1422"], "hand": ["T430", "T003"]},
              {"bz": []})
    tp = next(c for c in e.zlist("hand", 0)
              if e.s.cards[c].defn == "T430")
    sp = next(c for c in e.zlist("hand", 0)
              if e.s.cards[c].defn == "T003")
    assert e.chars(tp)["s_back"] == {"twinpact": True}
    assert e.chars(sp)["s_back"] is None


def test_granted_s_back_free_cast(rules):
    """T1421: 水のシールドが割れて手札に加わった時、それを捨てて
    手札の水呪文（T003）をコストを支払わずに唱える。"""
    e = setup(rules,
              {"bz": ["T1421"], "hand": ["T003"], "shield": ["T003"]},
              {"bz": ["T004"]})
    seen = []
    _drive(e, {"attacks": {1: "attack:T004:player"}, "sback": True},
           limit=600, seen=seen,
           stop=lambda e: _zone_defns(e, "graveyard", 0).count("T003") >= 2)
    assert any(k == "declare_sback" and
               any(key.startswith("sback:T003") for key in keys)
               for k, keys in seen)
    # 捨てたシールドと、唱えた呪文の両方が墓地にある
    assert _zone_defns(e, "graveyard", 0).count("T003") == 2
    assert "T003" not in _zone_defns(e, "hand", 0)
    assert e.s.result is None


def test_no_s_back_when_civ_mismatch(rules):
    """対照: 割れたシールドが水でなければ（自然）S・バックは宣言できない。"""
    e = setup(rules,
              {"bz": ["T1421"], "hand": ["T003"], "shield": ["T001"]},
              {"bz": ["T004"]})
    seen = []
    _drive(e, {"attacks": {1: "attack:T004:player"}, "sback": True},
           limit=600, seen=seen,
           stop=lambda e: "T001" in _zone_defns(e, "hand", 0))
    assert not any(key.startswith("sback:")
                   for _, keys in seen for key in keys)
    assert "T003" in _zone_defns(e, "hand", 0)   # 呪文は手札に残る


def test_granted_s_back_twinpact_play(rules):
    """T1422: ツインパクトのシールドが割れた時、それを捨てて
    手札のツインパクトカード（T430）をコストを支払わずに使う。"""
    e = setup(rules,
              {"bz": ["T1422"], "hand": ["T430"], "shield": ["T431"]},
              {"bz": ["T004"]})
    seen = []
    _drive(e, {"attacks": {1: "attack:T004:player"}, "sback": True},
           limit=800, seen=seen,
           stop=lambda e: "T430" not in _zone_defns(e, "hand", 0)
           and "T431" in _zone_defns(e, "graveyard", 0))
    assert any(k == "declare_sback" and
               any(key.startswith("sback:T430") for key in keys)
               for k, keys in seen)
    assert "T431" in _zone_defns(e, "graveyard", 0)   # 捨てたシールド
    assert "T430" not in _zone_defns(e, "hand", 0)    # 使ったので手札に無い
