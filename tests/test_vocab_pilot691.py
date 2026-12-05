# -*- coding: utf-8 -*-
"""第691弾: dm26rp3-td003 王道の弾丸 ジョリー・ザ・ジョニー —
ジョーカーズ数ぶんのコスト軽減＋他のジョーカーズ +4000＋
出現ターン攻撃＋CIP の文明選択・唱え禁止。

対象: dm26rp3-td003（ゼロ / コスト11 / パワー16000、ジョーカーズ。
by_product 26rp3.jsonl）。名前は "(DM26RP3 TD3/TD5)" 付きのまま
（dm26rp3-td005「正義全帝」(DM26RP3 TD5/TD5) の前例）。

新語彙なし。形は既存語彙の組み合わせ:
- コスト軽減: SMANAGER（dm26rp3-067）の bz＋マナのジョーカーズ数
  sum の確立形を cost mod の count に使ったもの（count_of が sum
  式を評価する。defs.py の count_spec は sum を式として通す）。
- 他のジョーカーズ +4000: other: true の static（dm23bd5-032 等）。
- 出現ターン攻撃: dm26sd1-n009 の allow [attack_player] 形。
- CIP: choose_civ（as: c）＋ modify dynamic deny [cast]
 （select {owner: opp, zone: hand, filter: {types: [spell],
  civs: {declared: c}}}、duration end_of_turn。生成時にベイク）。
- G・ストライク / T・ブレイカーは keywords [g_strike,
  triple_breaker]（dm26rp3-td005 と同形）。

テスト上の注意:
- pay_cost の測定は setup 直後の e.chars_ro(cid)["pay_cost"]。
- CIP は setup 配置では発火しないため、軽減でコスト1まで下げて
  実際に召喚して観測する（マナはゼロ1枚＋ジョーカーズ7枚。
  ゼロ文明コストの支払いにはゼロ文明マナが1枚要る）。軽減源は
  bz の別コピーの T1638（手札の自分自身の static は bz に
  無ければ働かない。第690弾のクリスタと同じく、bz 起点の
  static は手札の自分自身には及ばない）。
- 支払いの組み合わせが1通りしかないと pay_mana 決定自体が出ない
  ため、ドライバは決定の kind で分岐する。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

JOKERS_SUM = {"sum": [{"count": {"zone": "bz", "owner": "you",
                                 "filter": {"races": ["ジョーカーズ"]}}},
                      {"count": {"zone": "mana", "owner": "you",
                                 "filter": {"races": ["ジョーカーズ"]}}}]}

FORM_T1638 = {
    "id": "T1638", "name": "ジョリー型",
    "types": ["creature"], "civs": ["zero"],
    "cost": 11, "power": 16000, "mana": 1,
    "races": ["ジョーカーズ"],
    "keywords": ["g_strike", "triple_breaker"],
    "abilities": [
        {"kind": "static",
         "affects": {"owner": "you", "zone": "hand",
                     "filter": {"types": ["creature"],
                                "race_has": "ジョーカーズ"}},
         "mod": {"cost": {"amount": -1, "count": copy.deepcopy(JOKERS_SUM)},
                 "cost_min": 1}},
        {"kind": "static",
         "affects": {"owner": "you", "zone": "bz",
                     "filter": {"types": ["creature"],
                                "race_has": "ジョーカーズ"},
                     "other": True},
         "mod": {"power": 4000}},
        {"kind": "static",
         "affects": {"ref": "self"},
         "mod": {"allow": ["attack_player"]}},
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "if": {"cmp": [copy.deepcopy(JOKERS_SUM), ">=", 5]},
         "effect": [
             {"op": "choose_civ", "as": "c"},
             {"op": "modify", "dynamic": True,
              "select": {"owner": "opp", "zone": "hand",
                         "filter": {"types": ["spell"],
                                    "civs": {"declared": "c"}}},
              "duration": "end_of_turn",
              "mod": {"deny": ["cast"]}},
         ]},
    ],
    "text": ("{GS} G・ストライク\n"
             "自分の、ジョーカーズとマナゾーンにあるジョーカーズ・カード１つにつき、"
             "このクリーチャーの召喚コストを１少なくする。ただしコストは０以下にならない。\n"
             "自分の他のジョーカーズすべてのパワーを+4000する。\n"
             "このクリーチャーは、出たターンに相手プレイヤーを攻撃できる。\n"
             "T・ブレイカー\n"
             "このクリーチャーが出た時、自分の、ジョーカーズとマナゾーンにあるジョーカーズ・"
             "カードが合計５つ以上なら、文明を１つ選ぶ。このターン、相手はその文明を持つ呪文を唱えられない。"),
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _hand_cid(e, defn, player=0):
    return next(c for c in e.zlist("hand", player)
                if e.s.cards[c].defn == defn)


def _bz_cid(e, defn, player=0):
    return next(c for c in e.zlist("bz", player)
                if e.s.cards[c].defn == defn)


def test_pilot691_parse():
    d = find(PROTO, "T1638")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1638
    parse_card(d, TABLES)


def test_pilot691_form_matches_json_schema():
    import json
    import pathlib
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (pathlib.Path(__file__).resolve().parent.parent
         / "data/schema/card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_T1638)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot691_invalid_forms():
    bad = copy.deepcopy(FORM_T1638)
    bad["abilities"][0]["mod"]["cost"]["amount"] = "bad"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad2 = copy.deepcopy(FORM_T1638)
    bad2["abilities"][3]["effect"][1]["mod"] = {"deny": ["not_an_action"]}
    with pytest.raises(DefError):
        parse_card(bad2, TABLES)


def test_pilot691_pay_cost_jokers_count(rules):
    """bz の別コピーの T1638 の static が、手札の T1638 のコストを
    ジョーカーズ数ぶん軽減する。bz 3＋マナ 2＝5体で 11→6。
    軽減源が bz に無ければ 11。13体で下限 1。"""
    e = setup(rules,
              {"bz": ["T1638", "T1639", "T1639"],
               "mana": ["T1639", "T1639"],
               "hand": ["T1638"], "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    assert e.chars_ro(_hand_cid(e, "T1638"))["pay_cost"] == 6
    e2 = setup(rules,
               {"hand": ["T1638"], "shield": ["T001"] * 5},
               {"shield": ["T001"] * 5},
               filler="T001", deck_size=20)
    assert e2.chars_ro(_hand_cid(e2, "T1638"))["pay_cost"] == 11
    e3 = setup(rules,
               {"bz": ["T1638"] + ["T1639"] * 5, "mana": ["T1639"] * 7,
                "hand": ["T1638"], "shield": ["T001"] * 5},
               {"shield": ["T001"] * 5},
               filler="T001", deck_size=20)
    assert e3.chars_ro(_hand_cid(e3, "T1638"))["pay_cost"] == 1


def test_pilot691_other_jokers_power(rules):
    """他のジョーカーズ T1639 は 2000→6000。T1638 自身は
    16000 のまま。"""
    e = setup(rules,
              {"bz": ["T1638", "T1639"], "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    assert e.chars_ro(_bz_cid(e, "T1639"))["power"] == 6000
    assert e.chars_ro(_bz_cid(e, "T1638"))["power"] == 16000
    assert "attack_player" in e.chars_ro(_bz_cid(e, "T1638"))["allow"]
    assert e.chars_ro(_bz_cid(e, "T1638"))["breaks"] == 3


def test_pilot691_cip_choose_civ_denies_cast(rules):
    """軽減でコスト1まで下げて召喚。CIP で文明を選ぶと、その文明の
    相手呪文は唱えられなくなり、他文明の呪文は唱えられる。"""
    e = setup(rules,
              {"bz": ["T1638"] + ["T1639"] * 4,
               "mana": ["T1641"] + ["T1639"] * 7,
               "hand": ["T1638"], "shield": ["T001"] * 5},
              {"hand": ["T1640", "T003"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    assert e.chars_ro(_hand_cid(e, "T1638"))["pay_cost"] == 1
    chosen = False
    for _ in range(60):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge" and "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "main" and "play:T1638" in keys:
            e.answer([keys.index("play:T1638")])
        elif kind == "pay_mana":
            # ゼロ文明マナ T1641 だけをタップする
            idx = next(i for i, o in enumerate(d["options"])
                       if o.get("cid") is not None
                       and e.s.cards[o["cid"]].defn == "T1641")
            e.answer([idx])
        elif kind == "choose_civ":
            e.answer([keys.index("civ:fire")])
            chosen = True
            # 回答は次の advance() で消費され、後続の modify が実行される。
            # その次の決定（main の再提示）で止めて照合する。
        elif chosen:
            break
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert chosen, "choose_civ が出なかった"
    assert "T1638" in [e.s.cards[c].defn for c in e.zlist("bz", 0)]
    fire_cid = _hand_cid(e, "T1640", 1)
    water_cid = _hand_cid(e, "T003", 1)
    assert e.permits(fire_cid, "cast") is False
    assert e.permits(water_cid, "cast") is True
