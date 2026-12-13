"""第528弾: filter_keyword_pattern_keywords（キーワード定型能力のフィルタ）。

対象は rejects の pure gap 家族 filter_keyword_pattern_keywords の2件:
- dm22bd2-004 その子供、可憐につき: 自分のコスト4以上のクリーチャー
  すべてに「スピードアタッカー」を与える。相手の進化クリーチャーと、
  「スピードアタッカー」または「マッハファイター」を持つ相手の
  クリーチャーはタップして出る
- dmex03-g03 ビギニング・ザ・メラビート: マスター・メラビート
  （召喚によって出た時、「J・O・E」能力を持つジョーカーズを1体、
  手札から出してもよい。このターンの終わりに、それを山札の一番下に
  置く。下に置いたら、カードを1枚引く）

設計:
- 「スピードアタッカー」を持つは既存の filter {keyword: speed_attacker}
  （実効キーワードで判定）。進化クリーチャーは {evolution: true}。
  しかしマッハファイターと J・O・E は keywords.yaml のキーワードでは
  なく keyword_patterns.yaml の定型能力（展開形がカード定義に直接
  書かれる）ため、keyword フィルタでは指せない。
- そこで filter に新キー pattern を追加した（defs の FILTER_KEYS＋
  検証／schema は FILTER_KEYS から自動生成／selectors の filter_match／
  Rust の filter_ok に同判定をソース同期）。値は定型能力名で、判定は
  sforce（第509弾）・partner と同型にカード定義を見る:
  - mach_fighter: move→bz・subject: self の誘発で、自分に
    attack_creature の other {tapped: false} を許可する形
    （静的な同許可「タップされていないクリーチャーを攻撃できる」は
    誘発でないので当たらない）
  - joe: 手札の常在型 opt_reduce で then: deck_bottom_draw の形
- その子供の第2文は第 dmex19-m20 の先例（static・affects
  {zone: bz, owner: opp, filter}＋mod {grant: [enters_tapped]}）に
  any_of フィルタを組み合わせたもの。
- メラビートの遅延処理は ninja_strike 定型（出した後に
  delayed_trigger {when: turn_end} で山札の下へ）の形で、置けた
  ことは as: putback の exists で判定してから引く。
"""

from pathlib import Path

import jsonschema
import pytest
import yaml

from dmsim.cards import schema
from dmsim.cards.defs import DefError, load_tables, parse_card
from dmsim.base.workspace import load_rules
from tests.conftest import setup

rules = load_rules()
TABLES = load_tables()
SCHEMA = schema.build()
T = rules.cards
PROTO = {c["id"]: c for c in yaml.safe_load(
    (Path(__file__).resolve().parents[1]
     / "data/cards/proto.yaml").read_text(encoding="utf-8"))["cards"]}

OPP_FILTER = {"any_of": [{"evolution": True},
                         {"keyword": "speed_attacker"},
                         {"pattern": "mach_fighter"}]}


def _keys(d):
    return [o["key"] for o in d["options"]]


def _cid(e, zone, player, defn):
    return next(c for c in e.zlist(zone, player)
                if e.s.cards[c].defn == defn)


def _in_zone(e, zone, player, defn):
    return any(e.s.cards[c].defn == defn for c in e.zlist(zone, player))


def test_parse_pilot528_protos():
    for tid in ("T1410", "T1411"):
        assert tid in T
        jsonschema.validate(PROTO[tid], SCHEMA)


def test_pattern_validation():
    base = {"id": "X528", "name": "x", "types": ["creature"],
            "civs": ["fire"], "cost": 3, "power": 1000}
    for name in ("mach_fighter", "joe"):
        ok = dict(base, abilities=[
            {"kind": "static",
             "affects": {"zone": "bz", "owner": "opp",
                         "filter": {"pattern": name}},
             "mod": {"grant": ["enters_tapped"]}}])
        parse_card(ok, TABLES)
    bad = dict(base, abilities=[
        {"kind": "static",
         "affects": {"zone": "bz", "owner": "opp",
                     "filter": {"pattern": "ninja_strike"}},
         "mod": {"grant": ["enters_tapped"]}}])
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def test_pattern_filter_match():
    """定義判定: T1092（マッハファイター定型）は pattern: mach_fighter
    に当たり、T1346（J・O・E 定型）は pattern: joe に当たる。
    T005（素のスピードアタッカー）はどちらにも当たらない。"""
    e = setup(rules, {"bz": ["T1092", "T1346", "T005", "T017", "T001"]},
              {}, seed=528)
    mf = _cid(e, "bz", 0, "T1092")
    joe = _cid(e, "bz", 0, "T1346")
    sa = _cid(e, "bz", 0, "T005")
    evo = _cid(e, "bz", 0, "T017")
    plain = _cid(e, "bz", 0, "T001")
    assert e.filter_match(mf, {"pattern": "mach_fighter"})
    assert not e.filter_match(mf, {"pattern": "joe"})
    assert e.filter_match(joe, {"pattern": "joe"})
    assert not e.filter_match(joe, {"pattern": "mach_fighter"})
    assert not e.filter_match(sa, {"pattern": "mach_fighter"})
    assert not e.filter_match(sa, {"pattern": "joe"})
    # その子供の第2文の any_of フィルタ: 進化・SA・マッハファイターが
    # 当たり、無地のクリーチャーは当たらない
    for cid in (mf, sa, evo):
        assert e.filter_match(cid, OPP_FILTER)
    assert not e.filter_match(plain, OPP_FILTER)
    # T1346 はスピードアタッカー持ちでもあるので any_of には当たる
    assert e.filter_match(joe, OPP_FILTER)


def test_kodom_grants_speed_attacker():
    """自分のコスト4以上のクリーチャー（T092）にだけ
    スピードアタッカーが付く。コスト2の T001 には付かない。"""
    e = setup(rules, {"bz": ["T1410", "T092", "T001"]}, {}, seed=529)
    big = _cid(e, "bz", 0, "T092")
    small = _cid(e, "bz", 0, "T001")
    assert "speed_attacker" in e.chars(big)["keywords"]
    assert "speed_attacker" not in e.chars(small)["keywords"]


def _drive(e, stop, play_defn=None):
    plays = 0
    for _ in range(600):
        if stop(e):
            return plays
        d = e.advance()
        assert d is not None, "対戦が想定外に終了した"
        keys = _keys(d)
        kind = d["kind"]
        if kind == "main" and play_defn \
                and f"play:{play_defn}" in keys:
            e.answer([keys.index(f"play:{play_defn}")])
            plays += 1
        elif kind == "pay_mana":
            e.answer(list(range(len(keys))))
        elif kind == "yes_no" and "yes" in keys:
            e.answer([keys.index("yes")])
        elif kind not in ("main", "charge", "attack", "block",
                          "pay_mana"):
            e.answer(list(range(d.get("min", 0))))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("drive did not finish")


def test_opponent_sa_enters_tapped():
    """相手のスピードアタッカー（T005）はタップして出る。"""
    e = setup(rules, {"bz": ["T1410"]},
              {"hand": ["T005"], "mana": ["T005"] * 3}, seed=530)
    _drive(e, stop=lambda e: _in_zone(e, "bz", 1, "T005"),
           play_defn="T005")
    assert e.s.cards[_cid(e, "bz", 1, "T005")].tapped


def test_opponent_mach_fighter_enters_tapped():
    """相手のマッハファイター（T1092）はタップして出る。"""
    e = setup(rules, {"bz": ["T1410"]},
              {"hand": ["T1092"], "mana": ["T001"] * 4}, seed=531)
    _drive(e, stop=lambda e: _in_zone(e, "bz", 1, "T1092"),
           play_defn="T1092")
    assert e.s.cards[_cid(e, "bz", 1, "T1092")].tapped


def test_opponent_evolution_enters_tapped():
    """相手の進化クリーチャー（T017）はタップして出る。"""
    e = setup(rules, {"bz": ["T1410"]},
              {"bz": ["T001"], "hand": ["T017"], "mana": ["T001"] * 2},
              seed=532)
    _drive(e, stop=lambda e: _in_zone(e, "bz", 1, "T017"),
           play_defn="T017")
    assert e.s.cards[_cid(e, "bz", 1, "T017")].tapped


def test_opponent_plain_enters_untapped():
    """どれでもない相手のクリーチャー（T001）はアンタップで出る。"""
    e = setup(rules, {"bz": ["T1410"]},
              {"hand": ["T001"], "mana": ["T001"] * 2}, seed=533)
    _drive(e, stop=lambda e: _in_zone(e, "bz", 1, "T001"),
           play_defn="T001")
    assert not e.s.cards[_cid(e, "bz", 1, "T001")].tapped


def test_merabeat_puts_joe_jokers_and_returns():
    """メラビートを召喚すると、手札の J・O・E ジョーカーズ
    （T1346）を出せる。ターンの終わりにそれは山札の一番下へ
    置かれ、1枚引く。"""
    e = setup(rules, {"hand": ["T1411", "T1346"], "mana": ["T005"] * 6,
                      "deck": ["T001"] * 10}, {}, seed=534)
    _drive(e, stop=lambda e: _in_zone(e, "bz", 0, "T1346"),
           play_defn="T1411")
    hand_after_put = len(e.zlist("hand", 0))
    _drive(e, stop=lambda e: e.s.turn >= 2)
    assert not _in_zone(e, "bz", 0, "T1346")
    deck = e.zlist("deck", 0)
    assert e.s.cards[deck[-1]].defn == "T1346"   # 山札の一番下
    assert len(e.zlist("hand", 0)) == hand_after_put + 1   # 下に置いたら1ドロー


def test_merabeat_ignores_jokers_without_joe():
    """J・O・E を持たないジョーカーズ（T408）は対象にならず、
    手札に残る（ターン終わりの処理も起きない）。"""
    e = setup(rules, {"hand": ["T1411", "T408"], "mana": ["T005"] * 6,
                      "deck": ["T001"] * 10}, {}, seed=535)
    _drive(e, stop=lambda e: e.s.turn >= 2, play_defn="T1411")
    assert _in_zone(e, "bz", 0, "T1411")
    assert _in_zone(e, "hand", 0, "T408")
    assert not _in_zone(e, "deck", 0, "T408")
