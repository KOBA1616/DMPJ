"""第744弾パイロット: cost_sum_of_revealed（墓地に置いた2枚のコスト合計より小さい相手クリーチャーを破壊）。

実カード:
- dmsd17-001 ボルシャック・大和・モモキング（alias promoy20-022）:
  攻撃時「自分の山札の上から2枚を墓地に置く。その2枚のコストの合計
  よりコストが小さい相手のクリーチャーを1体破壊する」
- dm23sp1-003 ソファ＝ソフティソニア（ツインパクト）:
  タップした時「自分の山札の上から2枚を墓地に置く。その2枚のコストの
  合計よりコストが少なくなるように、相手のクリーチャーを2体まで
  選び、破壊する」

rejects では「墓地に置いた2枚のコスト合計を参照する式が無い」と
されていたが、第743弾（スピーカー）で使った式 total_cost と、
move の as（移動後の新しいオブジェクトを変数に入れる）で書ける:
- 上2枚は choose {from_top: 2, look: true, count: all} で pile に取る。
- move {ref: pile} で墓地に置き、as: milled で移動後のオブジェクトを
  束ね直す（ゾーン移動で gen が変わるため、pile のままでは合計を
  引けない）。
- 破壊側の filter は cost_le に式 {sum: [{total_cost: {ref: milled}}, -1]}
  を渡す（「合計より小さい」＝合計−1 以下。第763弾の cost 式フィルタ
  の先例）。

T1727 大和型 / T1728 ソファ型で検証する:
(1) 大和型: 上2枚が T004+T004（合計6）→ 合計未満（5以下）の
    T001（コスト2）を破壊でき、同値域の T1726（コスト4）も候補だが
    1体だけ選ぶ。落ちた2枚は自分の墓地にある。
(2) 大和型（対照）: 上2枚が T001+T001（合計4）→ コスト4の T1726 は
    「合計より小さい」に当たらず破壊されない。
(3) ソファ型: 攻撃でタップ → 上2枚 T004+T001（合計5）→ 4以下の
    T001 と T1726 の2体まで破壊でき、コスト7の T1723 は残る。
(4) ソファ型（対照）: 上2枚が T001+T001（合計4）→ コスト4の
    T1726 は破壊されない。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402

TABLES = load_tables()


def _mill_destroy(count, up_to=False):
    sel = {"zone": "bz", "owner": "opp",
           "filter": {"types": ["creature"],
                      "cost_le": {"sum": [{"total_cost": {"ref": "milled"}}, -1]}},
           "count": count}
    if up_to:
        sel["up_to"] = True
    return [
        {"op": "choose",
         "select": {"zone": "deck", "owner": "you", "from_top": 2,
                    "look": True, "count": "all"},
         "as": "pile"},
        {"op": "move",
         "select": {"ref": "pile", "count": "all"},
         "to": "graveyard", "reason": "put", "as": "milled"},
        {"op": "move", "select": sel,
         "to": "graveyard", "reason": "destroy"}]


_ATK_ABILITY = {"kind": "trigger",
                "when": {"event": "attack", "subject": "self"},
                "effect": _mill_destroy(1)}

_TAP_ABILITY = {"kind": "trigger",
                "when": {"event": "tap", "subject": "self"},
                "effect": _mill_destroy(2, up_to=True)}

FORM_DMSD17_001 = {
    "id": "dmsd17-001",
    "name": "ボルシャック・大和・モモキング",
    "types": ["creature", "evolution"], "civs": ["fire"], "cost": 6,
    "power": 7000,
    "races": ["ジョーカーズ", "アーマード・ドラゴン", "レクスターズ"],
    "mana": 1, "star": True,
    "evolve_from": {"any_of": [{"race_has": "レクスターズ"},
                               {"civs": ["fire"]}]},
    "keywords": ["powered_breaker"],
    "abilities": [
        {"kind": "static", "affects": "self",
         "mod": {"power_when": {"amount": 2000, "when": "attacking",
                                "count": {"zone": "graveyard", "owner": "you",
                                          "filter": {"civs": ["fire"]}}}}},
        _ATK_ABILITY],
    "text": "スター進化：レクスターズまたは火のクリーチャー１体の上に置く。（このクリーチャーが離れる時、かわりに一番上のカードが離れる）\nパワード・ブレイカー（このクリーチャーは、そのパワー6000ごとにシールドをさらに１つブレイクする）\nこのクリーチャーが攻撃する時、自分の山札の上から２枚を墓地に置く。その２枚のコストの合計よりコストが小さい相手のクリーチャーを１体破壊する。\n攻撃中、このクリーチャーのパワーを、自分の墓地にある火のカード１枚につき+2000する。",
    "source": {"official": "dmsd17-001", "review": "pending",
               "aliases": ["promoy20-022"]},
}

FORM_DM23SP1_003 = {
    "id": "dm23sp1-003",
    "name": "ソファ＝ソフティソニア / 「どんな夢がお望みだ？」",
    "faces": [
        {"name": "ソファ＝ソフティソニア",
         "types": ["creature"], "civs": ["darkness"], "cost": 8,
         "power": 14000, "races": ["アビスロイヤル"],
         "keywords": ["abyss_rush", "blocker", "triple_breaker"],
         "abilities": [_TAP_ABILITY]},
        {"name": "「どんな夢がお望みだ？」",
         "types": ["spell"], "civs": ["darkness"], "cost": 4,
         "spell": [
             {"op": "move",
              "select": {"zone": "graveyard", "owner": "you",
                         "filter": {"types": ["creature"],
                                    "race_has": "アビス"},
                         "count": 2, "up_to": True},
              "to": "hand", "reason": "return"}]}],
    "mana": 1,
    "text": "ソファ＝ソフティソニア: アビスラッシュ ブロッカー T・ブレイカー このクリーチャーがタップした時、自分の山札の上から２枚を墓地に置く。その２枚のコストの合計よりコストが少なくなるように、相手のクリーチャーを２体まで選び、破壊する。／「どんな夢がお望みだ？」: アビス・クリーチャーを２体まで、自分の墓地から手札に戻す。",
    "source": {"official": "dm23sp1-003", "review": "pending"},
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot744_parse():
    parse_card(copy.deepcopy(FORM_DMSD17_001), TABLES)
    parse_card(copy.deepcopy(FORM_DM23SP1_003), TABLES)
    parse_card(find(PROTO, "T1727"), TABLES)
    parse_card(find(PROTO, "T1728"), TABLES)


def test_pilot744_form_matches_json_schema():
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
    for form in (FORM_DMSD17_001, FORM_DM23SP1_003):
        errs = list(v.iter_errors(copy.deepcopy(form)))
        assert not errs, [str(e)[:200] for e in errs]


def test_pilot744_invalid_forms():
    bad = copy.deepcopy(FORM_DMSD17_001)
    bad["abilities"][1]["effect"][0]["select"]["zone"] = "moon"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_DM23SP1_003)
    bad["faces"][0]["abilities"][0]["effect"][2]["to"] = "moon"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _drive(e, attack_key=None, pick_defns=None):
    s = e.s
    for _ in range(300):
        d = e.advance()
        if d is None or s.result is not None:
            return
        kind = d["kind"]
        opts = d["options"]
        keys = [o["key"] for o in opts]
        if kind == "attack" and attack_key and attack_key in keys:
            e.answer([keys.index(attack_key)])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "yes_no":
            e.answer([keys.index("yes")])
        elif kind == "choose_cards":
            idxs = []
            if pick_defns:
                for i, o in enumerate(opts):
                    if ("cid" in o
                            and e.s.cards[o["cid"]].defn in pick_defns
                            and len(idxs) < d["max"]):
                        idxs.append(i)
            if not idxs or len(idxs) < d["min"]:
                idxs = list(range(d["min"]))
            e.answer(idxs)
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if s.active == 1:
            return


def _defns(e, zone, p=0):
    return [e.s.cards[c].defn for c in e.s.zones[zone][p]]


def _bz(e, p):
    return [e.s.cards[c].defn for c in e.s.zones["bz"][0]
            if e.s.cards[c].owner == p]


def _setup(rules, attacker, deck, opp_bz):
    return scenario.build(rules, {
        "p0": {"bz": [attacker], "mana": ["T008"] * 3,
               "deck": deck, "shield": ["T001"]},
        "p1": {"bz": opp_bz,
               "shield": ["T001"] * 3, "deck": ["T001"] * 8},
        "seed": 5})


def test_pilot744_yamato_destroys_below_total(rules):
    e = _setup(rules, "T1727",
               ["T001"] * 6 + ["T004", "T004"],   # 山札指定は末尾が上
               ["T001", "T1726"])
    _drive(e, attack_key="attack:T1727:player", pick_defns={"T001"})
    assert "T001" in _defns(e, "graveyard", p=1)     # 合計6未満の T001 を破壊
    assert "T1726" in _bz(e, 1)                       # 1体だけなので残る
    assert _defns(e, "graveyard").count("T004") == 2  # 落ちた2枚は自分の墓地


def test_pilot744_yamato_equal_cost_survives(rules):
    e = _setup(rules, "T1727",
               ["T004"] * 6 + ["T001", "T001"],
               ["T1726"])
    _drive(e, attack_key="attack:T1727:player")
    assert "T1726" in _bz(e, 1)          # コスト4は合計4と同値で破壊されない
    assert _defns(e, "graveyard").count("T001") == 2


def test_pilot744_sofa_destroys_up_to_two(rules):
    e = _setup(rules, "T1728",
               ["T001"] * 6 + ["T001", "T004"],
               ["T001", "T1726", "T1723"])
    _drive(e, attack_key="attack:T1728:player",
           pick_defns={"T001", "T1726"})
    gy1 = _defns(e, "graveyard", p=1)
    assert "T001" in gy1 and "T1726" in gy1   # 合計5未満（4以下）を2体まで
    assert "T1723" in _bz(e, 1)               # コスト7は残る
    gy0 = _defns(e, "graveyard")
    assert "T004" in gy0 and "T001" in gy0    # 落ちた2枚は自分の墓地


def test_pilot744_sofa_equal_cost_survives(rules):
    e = _setup(rules, "T1728",
               ["T004"] * 6 + ["T001", "T001"],
               ["T1726"])
    _drive(e, attack_key="attack:T1728:player")
    assert "T1726" in _bz(e, 1)          # コスト4は合計4と同値で破壊されない
    assert _defns(e, "graveyard").count("T001") == 2
