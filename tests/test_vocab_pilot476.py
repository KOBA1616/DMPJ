"""語彙パイロット第476弾: cost_reduce_per_element
（このクリーチャーの召喚コストを、自分の
エレメント１つにつき１少なくする、pure 2件の
うち正本1件＋alias 1件）— ドリフト
（count {zone: bz, owner: you} のフィルタ無し形）。

「自分のエレメント１つにつき」は新規語彙では
なく、count {zone: bz, owner: you}（フィルタ
無し＝バトルゾーンにある自分のカードすべて＝
エレメント）で数えられる。登録済み dm26rp1-075
インビンシブル・タワーが「自分のコスト３以下の
エレメント１つにつき３少なくする」を count
{zone: bz, owner: you, filter: {cost_le: 3}} で
登録済みで、フィルタを外せば本件の数え方になる。
自己軽減の形は確立 static {affects: self,
zone: hand, mod: {cost: {amount: -1, count:
{...}}, cost_min: 0}}（第474弾 STATIC_REDUCE
等）。前提検証（申し送り）: count 式は既存
count で書けることを実測で確認した（本弾の
pay_cost 実挙動テスト）。

残り条項もすべて確立形:
- 「自分のジョーカーズまたはビートジョッキー
  すべてにスピードアタッカーを与える」は
  static grant の確立形（種族の OR は filter の
  any_of ＋ race_has の部分一致）。
- 攻撃時「カードを１枚引き、手札を１枚捨てる。
  その後、相手のパワー9000以下を破壊」は
  draw → move {reason: discard, as: dropped} →
  destroy {filter: {power_le: 9000}}。
- 「こうしてジョーカーズまたはビートジョッキー
  を捨てたら、そのカードの出た時能力を１つ
  使ってもよい」は確立 op use_entry_abilities
  （登録済み dm26ex4-cho005 が同型の
  ドロー→捨てる→if {exists: {ref: dropped,
  filter}} → may use_entry_abilities を
  登録済み）。

センサス（rejects 1,831件を取り直し）: pure
1,685件（949家族）/ multi 128件 / 空 gaps 18件。
範囲外の内訳は第468弾の記録と同じ。在範囲の
pure 家族はすべて4件以下。第450〜475弾で個別
評価して見送った候補群と残置群は覆す根拠が無く
再提案しない。

対象は pure 2件のうち正本 dm26ex4-007
切札電融 ”銃銃銃“ジョランド（火 / コスト7 /
パワー10000 / ディスペクター, ジョーカーズ・
ドラゴン, ビートジョッキー、keywords
[ex_life, double_breaker]、partial は骨格＋
keywords のみで abilities は全面構築）。
もう1件の dm26ex4-sec017 は同名の alias 印刷
（identity 実測: canon は dm26ex4-007、
aliases [dm26ex4-sec017]）で、登録時に
畳み込まれる想定。対象・alias とも real.yaml /
real_akashic.yaml / real_vocab.yaml /
real_zone.yaml / proto.yaml / converted.yaml
のいずれにも未登録（選定段階で実測）。

proto T1304（dm26ex4-007 型）。判別役:
T718（ジョーカーズの出た時ドロー）/
T068（ジョーカーズ素体）/ T001（自然素体）/
T1033（パワー14000の破壊対象外判別役）。

注意: conftest を import すると DMSIM_SKIP_CONVERTED
が復活するので scenario.build を直接使う
（第319弾以降の作法）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_rules, load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import proto_card  # noqa: E402

TABLES = load_tables()

TEXT = ("このクリーチャーの召喚コストを、自分のエレメント１つにつき１少なくする。ただしコストは０以下にならない。\n"
        "EXライフ\n"
        "W・ブレイカー\n"
        "自分のジョーカーズまたはビートジョッキーすべてに「スピードアタッカー」を与える。\n"
        "このクリーチャーが攻撃する時、カードを１枚引き、自分の手札を１枚捨てる。その後、相手のパワー9000以下のクリーチャーを１体選び、破壊する。こうしてジョーカーズ・クリーチャーまたはビートジョッキー・クリーチャーを捨てたら、そのカードの「このクリーチャーが出た時」で始まる能力を１つ使ってもよい。")

RACES_OR = {"any_of": [{"race_has": "ジョーカーズ"},
                       {"race_has": "ビートジョッキー"}]}
REDUCE = {"kind": "static", "affects": "self", "zone": "hand",
          "mod": {"cost": {"amount": -1,
                           "count": {"zone": "bz", "owner": "you"}},
                  "cost_min": 0}}
GRANT_SA = {"kind": "static",
            "affects": {"owner": "you", "zone": "bz",
                        "filter": {"types": ["creature"], **RACES_OR}},
            "mod": {"grant": ["speed_attacker"]}}
ATK = {"kind": "trigger",
       "when": {"event": "attack", "subject": "self"},
       "effect": [
           {"op": "draw", "count": 1},
           {"op": "move",
            "select": {"zone": "hand", "owner": "you", "count": 1},
            "to": "graveyard", "reason": "discard", "as": "dropped"},
           {"op": "destroy",
            "select": {"zone": "bz", "owner": "opp",
                       "filter": {"types": ["creature"],
                                  "power_le": 9000},
                       "count": 1}},
           {"op": "if",
            "cond": {"exists": {"ref": "dropped",
                                "filter": {"types": ["creature"],
                                           **RACES_OR}}},
            "then": [{"op": "may",
                      "body": [{"op": "use_entry_abilities",
                                "select": {"ref": "dropped"},
                                "count": 1}]}]}]}
FORM = {"id": "dm26ex4-007", "name": "切札電融 ”銃銃銃“ジョランド",
        "types": ["creature"], "civs": ["fire"],
        "cost": 7, "power": 10000,
        "races": ["ディスペクター", "ジョーカーズ・ドラゴン",
                  "ビートジョッキー"],
        "mana": 1, "text": TEXT,
        "keywords": ["ex_life", "double_breaker"],
        "abilities": [REDUCE, GRANT_SA, ATK]}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def _defns(e, zone, p=0):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _norm(abilities):
    """destroy op は parse で move {to: graveyard,
    reason: destroy} に正規化される。"""
    out = copy.deepcopy(abilities)
    for ab in out:
        for op in ab.get("effect", []):
            if op.get("op") == "destroy":
                op["op"] = "move"
                op["to"] = "graveyard"
                op["reason"] = "destroy"
    return out


# ---------- parse / validation ----------

def test_pilot476_proto_parse(rules):
    c = proto_card("T1304")
    for k in ("name", "types", "civs", "cost", "power",
              "races", "mana", "text", "keywords", "abilities"):
        assert c[k] == FORM[k], k
    d = rules.cards["T1304"]
    assert d.abilities[-3:] == _norm(FORM["abilities"])


def test_pilot476_form_raw_parse():
    d = parse_card(copy.deepcopy(FORM), TABLES)
    assert d.abilities[-3:] == _norm(FORM["abilities"])
    assert d.keywords == ["ex_life", "double_breaker"]


def test_pilot476_invalid_forms():
    bad = copy.deepcopy(FORM)
    bad["abilities"] = [dict(REDUCE,
                             mod={"cost": {"amount": -1,
                                           "count": {"zone": "nowhere",
                                                     "owner": "you"}},
                                  "cost_min": 0})]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM)
    bad["abilities"] = [dict(GRANT_SA, mod={"grant": ["fly_now"]})]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def test_pilot476_cost_reduce_per_element(rules):
    """自分のエレメント数だけ召喚コストが下がり、
    0以下にはならない。相手のエレメントは数えない。"""
    e = _build(rules,
               {"hand": ["T1304"], "bz": ["T001", "T001", "T068"],
                "deck": ["T001"] * 15},
               {"bz": ["T001", "T001"], "deck": ["T001"] * 15})
    cid = e.zlist("hand", 0)[0]
    assert e.chars(cid)["pay_cost"] == 4  # 7 - 自分の3つ
    e = _build(rules,
               {"hand": ["T1304"], "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    cid = e.zlist("hand", 0)[0]
    assert e.chars(cid)["pay_cost"] == 7  # エレメント無し
    e = _build(rules,
               {"hand": ["T1304"], "bz": ["T001"] * 9,
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    cid = e.zlist("hand", 0)[0]
    assert e.chars(cid)["pay_cost"] == 0  # 下限0


def test_pilot476_speed_attacker_grant(rules):
    """自分のジョーカーズ／ビートジョッキー（自身を
    含む）にスピードアタッカーが付く。相手と
    無関係の種族には付かない。"""
    e = _build(rules,
               {"bz": ["T1304", "T068", "T001"],
                "deck": ["T001"] * 15},
               {"bz": ["T068"], "deck": ["T001"] * 15})
    mine = {e.s.cards[c].defn: c for c in e.zlist("bz", 0)
            if e.s.cards[c].controller == 0}
    assert "speed_attacker" in e.chars_ro(mine["T1304"])["keywords"]
    assert "speed_attacker" in e.chars_ro(mine["T068"])["keywords"]
    assert "speed_attacker" not in e.chars_ro(mine["T001"])["keywords"]
    opp = next(c for c in e.zlist("bz", 1)
               if e.s.cards[c].controller == 1)
    assert "speed_attacker" not in e.chars_ro(opp)["keywords"]


def _drive_attack(e, discard_defn, stop, limit=800,
                  attacker="T1304"):
    """attacker でプレイヤー攻撃し、捨てる札は
    discard_defn を優先して選ぶ汎用ドライバ。"""
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if stop(e):
            return
        if kind == "attack" and f"attack:{attacker}:player" in keys:
            e.answer([keys.index(f"attack:{attacker}:player")])
        elif kind == "choose_cards":
            hit = next((i for i, o in enumerate(d["options"])
                        if e.s.cards[o["cid"]].defn == discard_defn),
                       None)
            e.answer([hit] if hit is not None
                     else list(range(d.get("min", 0))))
        elif kind == "block":
            e.answer([keys.index("no_block")])
        elif kind == "pay_mana":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif "no" in keys:
            e.answer([keys.index("no")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop(e):
            return
    raise AssertionError("limit reached")


def test_pilot476_attack_trigger_uses_discarded_entry(rules):
    """攻撃時: 1ドロー→T718 を捨てる→相手の
    パワー9000以下を破壊→捨てた T718 の出た時
    ドローを使う（手札は引いた2枚）。パワー
    14000 の相手クリーチャーは破壊対象にならない。"""
    e = _build(rules,
               {"bz": ["T1304"], "hand": ["T718"],
                "deck": ["T001"] * 15},
               {"bz": ["T001", "T1033"], "deck": ["T001"] * 15})
    _drive_attack(e, "T718",
                  stop=lambda e: "T718" in _defns(e, "graveyard", 0)
                  and len(_defns(e, "hand", 0)) == 2)
    assert "T718" in _defns(e, "graveyard", 0)      # 捨てた
    assert "T001" in _defns(e, "graveyard", 1)      # 破壊された
    assert "T1033" in _defns(e, "bz", 1)            # 9000超は残る
    assert _defns(e, "hand", 0) == ["T001", "T001"]  # 攻撃時1＋出た時1


def test_pilot476_attack_trigger_no_entry_for_non_jokers(rules):
    """ジョーカーズでない札を捨てた時は出た時
    能力を使わない（手札は攻撃時のドローのみ）。"""
    e = _build(rules,
               {"bz": ["T1304"], "hand": ["T001"],
                "deck": ["T001"] * 15},
               {"bz": ["T001"], "deck": ["T001"] * 15})
    _drive_attack(e, "T001",
                  stop=lambda e: "T001" in _defns(e, "graveyard", 1))
    assert _defns(e, "hand", 0) == ["T001"]  # 攻撃時ドロー1枚だけ
