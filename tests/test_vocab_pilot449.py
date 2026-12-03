"""語彙パイロット第449弾: 「相手のシールドが４枚以上の時、
相手は自分自身の「S・トリガー」を使えない」
（s_trigger_suppression のうち dm28-025 ヤミノリミット）。

選定経緯: 本ファミリーは第435弾で形を組んだが、境界
（相手シールド4枚から1枚ブレイクしたケース）で宣言時点の
シールド数が公式と食い違い不成立となり、復活条件として
「ブレイク処理に待機状態のシールド数え分け（113.6a）を
実装する専用ステージが先行すること」が課された。その
専用ステージは新ツリーへ移植済み（コミット 96a213f、
tests/test_stage_1136a.py の判別6件が全通過）で、復活
条件を満たしたため本弾で再実施する。第448弾では移植前に
本カードを新エンジンで実測し、判別2件だけが失敗する
（113.6a 未実装）ことを確認して残置した経緯もある。

センサス（rejects 1,882件を取り直し）: pure 1,734件
（972家族）/ multi 130件 / 空 gaps 18件。pure の大半は
範囲外（gr_summon 147 / aura 108＝除外確定 /
hyperdimensional_zone 105 / dragheart 45 /
psychic_filter 45 / hyperdimensional_summon 41 /
out_of_game 23 / duelist_link 20 / outside_game 12 /
pandora_shift 4）か評価済み却下・残置群。

結論はドリフト（追加語彙・エンジン・defs・スキーマ
変更なし）。形は第435弾の確立形そのもの: static
{affects: {zone: shield, owner: opp}, if: {cmp:
[{count: {zone: shield, owner: opp}}, ">=", 4]},
mod: {deny: [s_trigger]}}。部品はいずれも登録先例
あり: affects {zone: shield, owner: opp}＋deny
[s_trigger] は第374弾の登録形 dm23rp1-t2（条件違い）、
count {zone: shield, owner: opp} の cmp は登録済み
dmr19-077（「相手のシールドが２つ以下なら」）。

対象は dm28-025 のみ。ファミリーのもう1件 dm27-051
無双霊樹メサイダグラス（「このクリーチャーがブレイク
するシールドの S・トリガー」）は発生源紐づけ
（broken_shields_no_s_trigger 側）の別機構で、本弾
では扱わない（残置。ファミリーは解消しない）。

proto は 113.6a 専用ステージが採番した T1241
（dm28-025 型）を流用する（新規 proto は採らない）。
判別役: T006（S・トリガー呪文＝パワー4000以下を
破壊）/ T1107（パワー2000・1ブレイク）/ T005
（W・ブレイカー・パワー3000・2ブレイク）/ T001（盾役）。

113.6a の判別は本弾でも固定する: 宣言時点のシールド数は
ブレイクされた分を除いて数える（4枚から1ブレイク→
3枚で宣言可／5枚から1ブレイク→4枚で抑制のまま／
5枚から2枚同時ブレイク→3枚で宣言可／6枚から2枚同時
→4枚で抑制のまま。公式 Q&A 44581 の同時ブレイク）。

注意: conftest を import すると DMSIM_SKIP_CONVERTED が
復活するので scenario.build を直接包む（第319弾以降の作法）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import (  # noqa: E402
    DefError, load_rules, load_tables, parse_card)
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import proto_card  # noqa: E402

TABLES = load_tables()

NAME = "ヤミノリミット"
TEXT = "相手のシールドが４枚以上の時、相手は自分自身の「S・トリガー」を使えない。"

STATIC = {"kind": "static",
          "affects": {"zone": "shield", "owner": "opp"},
          "if": {"cmp": [{"count": {"zone": "shield", "owner": "opp"}},
                         ">=", 4]},
          "mod": {"deny": ["s_trigger"]}}
FORM = {"id": "dm28-025", "name": NAME,
        "types": ["creature"], "civs": ["darkness"],
        "cost": 4, "power": 4000,
        "races": ["ダーク・モンスター"],
        "mana": 1, "text": TEXT,
        "abilities": [STATIC]}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T002", "seed": 1,
                                  "deck_size": 20})


def _defns(e, zone, p):
    if zone == "bz":
        return sorted(e.cdef(c).id for c in e.bz_tops(p))
    return sorted(e.cdef(c).id for c in e.zlist(zone, p))


def _find(e, zone, p, defn, skip=0):
    hits = [c for c in e.zlist(zone, p) if e.cdef(c).id == defn]
    return hits[skip]


# ---------- parse / validation ----------

def test_pilot449_proto_parse(rules):
    c = proto_card("T1241")
    assert c["abilities"] == [STATIC]
    assert c["types"] == ["creature"] and c["civs"] == ["darkness"]
    assert c["cost"] == 4 and c["power"] == 4000
    assert c["races"] == ["ダーク・モンスター"]
    d = rules.cards["T1241"]
    assert STATIC in d.abilities
    for tid in ("T006", "T1107", "T005", "T001"):
        parse_card(proto_card(tid), TABLES)


def test_pilot449_form_raw_parse():
    d = parse_card(copy.deepcopy(FORM), TABLES)
    assert d.name == NAME and d.power == 4000
    assert STATIC in d.abilities


def test_pilot449_def_errors():
    bad_zone = copy.deepcopy(STATIC)
    bad_zone["affects"] = {"zone": "nowhere", "owner": "opp"}
    bad_deny = copy.deepcopy(STATIC)
    bad_deny["mod"] = {"deny": ["explode"]}
    bad_op = copy.deepcopy(STATIC)
    bad_op["if"] = {"cmp": [{"count": {"zone": "shield",
                                       "owner": "opp"}}, "=>", 4]}
    for bad in (bad_zone, bad_deny, bad_op):
        card = {"id": "TX449", "name": "x", "types": ["creature"],
                "civs": ["darkness"], "cost": 4, "power": 4000,
                "abilities": [bad]}
        with pytest.raises(DefError):
            parse_card(card, TABLES)


# ---------- 特性レベル（ブレイク処理の外） ----------

def test_chars_denied_at_4_not_at_3(rules):
    """窓の外（特性レベル）: 相手シールド4枚では deny が
    付き、3枚では付かない。"""
    e = _build(rules, {"bz": ["T1241"]},
               {"shield": ["T006", "T001", "T001", "T001"]})
    assert "s_trigger" in e.chars(_find(e, "shield", 1, "T006"))["deny"]
    e = _build(rules, {"bz": ["T1241"]},
               {"shield": ["T006", "T001", "T001"]})
    assert "s_trigger" not in e.chars(_find(e, "shield", 1, "T006"))["deny"]


def test_chars_own_shields_unaffected(rules):
    """affects は owner: opp のため、自分のシールドが
    4枚あっても自分の S・トリガーは抑制されない。"""
    e = _build(rules, {"bz": ["T1241"],
                       "shield": ["T006", "T001", "T001", "T001"]},
               {"shield": ["T001"]})
    assert "s_trigger" not in e.chars(_find(e, "shield", 0, "T006"))["deny"]


# ---------- 実挙動（宣言時点の数え方＝113.6a 判別） ----------

def _drive(e, attacker, player, break_defns, use_strigger=False):
    """player の attacker でプレイヤーを攻撃し、break_defns
    の順でシールドを選んでブレイクする。declare_strigger
    の判断ログを返す（test_stage_1136a と同型）。"""
    log = []
    attacked = False
    for _ in range(1500):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if kind == "attack" and d.get("player") == player and not attacked:
            hit = [i for i, k in enumerate(keys)
                   if k == f"attack:{attacker}:player"]
            if hit:
                attacked = True
                e.answer([hit[0]])
                continue
        if kind == "choose_shields" and break_defns:
            shields = e.zlist("shield", 1 - player)
            want = list(break_defns)
            idx = []
            for i, c in enumerate(shields):
                if e.cdef(c).id in want:
                    idx.append(i)
                    want.remove(e.cdef(c).id)
            e.answer(idx)
            continue
        if kind == "declare_strigger":
            log.append((kind, d.get("player"), keys))
            e.answer(list(range(len(keys))) if use_strigger else [])
            continue
        if kind == "choose_cards":
            hit = [i for i, k in enumerate(keys) if attacker in k]
            if hit:
                e.answer(hit[:1])
                continue
        if kind == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
            continue
        if "pass" in keys:
            e.answer([keys.index("pass")])
            continue
        e.answer(list(range(d.get("min", 0))))
        if attacked and kind == "main" and d.get("player") == player:
            break
    return log


def test_break_from_4_usable(rules):
    """判別: 相手シールド4枚から1枚ブレイク → 宣言時点は
    3枚で条件不成立となり、S・トリガーを宣言できる。
    使えば攻撃側（パワー2000）が破壊される。"""
    e = _build(rules,
               {"bz": ["T1241", "T1107"]},
               {"shield": ["T006", "T006", "T001", "T001"]})
    log = _drive(e, "T1107", 0, ["T006"], use_strigger=True)
    st = [x for x in log if x[0] == "declare_strigger"]
    assert st and st[0][1] == 1 and "strigger:T006" in st[0][2]
    assert "T1107" in _defns(e, "graveyard", 0)
    assert "T006" in _defns(e, "graveyard", 1)
    assert len(e.zlist("shield", 1)) == 3
    rest = _find(e, "shield", 1, "T006")
    assert "s_trigger" not in e.chars(rest)["deny"]


def test_break_from_5_denied(rules):
    """対照: 相手シールド5枚から1枚ブレイク → 宣言時点は
    4枚で条件成立のまま、宣言判断自体が出ずカードは手札へ。"""
    e = _build(rules,
               {"bz": ["T1241", "T1107"]},
               {"shield": ["T006", "T001", "T001", "T001", "T001"]})
    log = _drive(e, "T1107", 0, ["T006"], use_strigger=True)
    assert not [x for x in log if x[0] == "declare_strigger"]
    assert "T006" in _defns(e, "hand", 1)
    assert "T1107" in _defns(e, "bz", 0)
    assert len(e.zlist("shield", 1)) == 4


def test_break_two_from_5_usable(rules):
    """判別（同時ブレイク）: W・ブレイカーで5枚から2枚
    同時ブレイク → 宣言時点は3枚で条件不成立、宣言できる。"""
    e = _build(rules,
               {"bz": ["T1241", "T005"]},
               {"shield": ["T006", "T001", "T001", "T001", "T001"]})
    log = _drive(e, "T005", 0, ["T006", "T001"], use_strigger=True)
    st = [x for x in log if x[0] == "declare_strigger"]
    assert st and st[0][1] == 1 and "strigger:T006" in st[0][2]
    assert "T005" in _defns(e, "graveyard", 0)
    assert len(e.zlist("shield", 1)) == 3


def test_break_two_from_6_denied(rules):
    """対照（同時ブレイク）: 6枚から2枚同時ブレイク →
    宣言時点は4枚で条件成立のまま、宣言できない。"""
    e = _build(rules,
               {"bz": ["T1241", "T005"]},
               {"shield": ["T006", "T001", "T001", "T001", "T001", "T001"]})
    log = _drive(e, "T005", 0, ["T006", "T001"], use_strigger=True)
    assert not [x for x in log if x[0] == "declare_strigger"]
    assert "T006" in _defns(e, "hand", 1)
    assert len(e.zlist("shield", 1)) == 4
