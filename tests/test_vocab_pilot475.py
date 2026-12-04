"""語彙パイロット第475弾: once_per_turn_graveyard_summon_permission
（自分のターン中、ディスペクターを１体、自分の墓地または
マナゾーンから召喚してもよい、pure 2件）— ドリフト
（allow 項目の once: true）。

「自分のターン中、ディスペクターを１体、自分の
墓地から召喚してもよい」は新規語彙ではなく、常在
static の mod allow 項目の **once: true** で表せる。
登録済み dm26rp3-040 が同一文面を static
{affects: {owner: you, zone: graveyard, filter:
{types: [creature], races: [ディスペクター]}},
if: {is_turn: you}, mod: {allow: [{action:
summon_from_graveyard, once: true}]}} で登録済み。
マナゾーン版も登録済み dmrp17-026 が同一文面
（進化クリーチャーを１体、自分のマナゾーンから
召喚してもよい）を allow {action: summon_from_mana,
once: true} で登録済み。partial の注記「回数制限
付きの召喚許可を表す語彙が無い」は allow の once
項目を見落とした古い記録＝ドリフト。

センサス（rejects 1,833件を取り直し）: pure
1,687件（950家族）/ multi 128件 / 空 gaps 18件。
範囲外の内訳は第468弾の記録と同じ。在範囲の
pure 家族はすべて4件以下。第450〜474弾で個別
評価して見送った候補群と残置群は覆す根拠が無く
再提案しない。本弾の申し送り候補の前提検証:
cip_trigger_double は modify 付与のタイミング
実測を別途行い、cost_reduce_per_element は
第476弾で扱う。

対象は pure 2件全件（同型ペア）:
- dm23bd1-011 覇王 スカール-1（光/闇 / コスト2 /
  パワー2000 / ダークロード, ディスタス、
  keywords [g_strike]、partial 骨格完備で
  abilities はササゲールの sac_reduce static のみ。
  墓地版の allow static を補完する）
- dm23bd1-012 妖精 ミンメイ-1（水/自然 / コスト2 /
  パワー2000 / スノーフェアリー, ディスタス、
  同上。マナ版の allow static を補完する）
両件とも「このカードを自分のマナゾーンに置いた時、
…多色カードを見せたらアンタップする」はマナ
チャージ時の処理としてエンジン側に委ねる
（登録済み dmex14-062 の notes の先例どおり
モデル化しない）。
identity 実測: canon はいずれも対象自身、
aliases は dm23bd1-011 が [dm23bd1-be008]、
dm23bd1-012 が [dm23bd1-be009]（いずれも
rejects に独自行なし）。対象・alias とも
real.yaml / real_akashic.yaml / real_vocab.yaml /
real_zone.yaml / proto.yaml / converted.yaml
のいずれにも未登録（選定段階で実測）。

proto T1302（dm23bd1-011 型）/ T1303
（dm23bd1-012 型）。判別役: T1033（試験用
ディスペクター）/ T001（自然素体・マナ役）。

注意: conftest を import すると DMSIM_SKIP_CONVERTED
が復活するので scenario.build を直接使う
（第319弾以降の作法）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card
from dmsim.base.workspace import load_rules  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import proto_card  # noqa: E402
from tests.test_vocab_pilot470 import _drive  # noqa: E402

TABLES = load_tables()

TEXT_A = ("{GS} G・ストライク（このクリーチャーを自分のシールドゾーンから手札に加える時、相手に見せ、相手のクリーチャーを１体選んでもよい。このターン、そのクリーチャーは攻撃できない）\n"
          "このカードを自分のマナゾーンに置いた時、自分の手札にある多色カードを１枚、相手に見せてもよい。そうしたら、このカードをアンタップする。\n"
          "自分のターン中、ディスペクターを１体、自分の墓地から召喚してもよい。\n"
          "ササゲール１（ディスペクターを召喚する時、コストを１少なくしてもよい。そうしたら、このクリーチャーを破壊する。そのディスペクターのコストは０以下にはならない）")
TEXT_B = ("{GS} G・ストライク（このクリーチャーを自分のシールドゾーンから手札に加える時、相手に見せ、相手のクリーチャーを１体選んでもよい。このターン、そのクリーチャーは攻撃できない）\n"
          "このカードを自分のマナゾーンに置いた時、自分の手札にある多色カードを１枚、相手に見せてもよい。そうしたら、このカードをアンタップする。\n"
          "自分のターン中、ディスペクターを１体、自分のマナゾーンから召喚してもよい。\n"
          "ササゲール１（ディスペクターを召喚する時、コストを１少なくしてもよい。そうしたら、このクリーチャーを破壊する。そのディスペクターのコストは０以下にはならない）")

ALLOW_A = {"kind": "static",
           "affects": {"owner": "you", "zone": "graveyard",
                       "filter": {"types": ["creature"],
                                  "races": ["ディスペクター"]}},
           "if": {"is_turn": "you"},
           "mod": {"allow": [{"action": "summon_from_graveyard",
                              "once": True}]}}
ALLOW_B = {"kind": "static",
           "affects": {"owner": "you", "zone": "mana",
                       "filter": {"types": ["creature"],
                                  "races": ["ディスペクター"]}},
           "if": {"is_turn": "you"},
           "mod": {"allow": [{"action": "summon_from_mana",
                              "once": True}]}}
SAC = {"kind": "static", "affects": "self", "mod": {"sac_reduce": 1}}

FORM_A = {"id": "dm23bd1-011", "name": "覇王 スカール-1",
          "types": ["creature"], "civs": ["light", "darkness"],
          "cost": 2, "power": 2000,
          "races": ["ダークロード", "ディスタス"], "mana": 1,
          "text": TEXT_A, "keywords": ["g_strike"],
          "abilities": [ALLOW_A, SAC]}
FORM_B = {"id": "dm23bd1-012", "name": "妖精 ミンメイ-1",
          "types": ["creature"], "civs": ["water", "nature"],
          "cost": 2, "power": 2000,
          "races": ["スノーフェアリー", "ディスタス"], "mana": 1,
          "text": TEXT_B, "keywords": ["g_strike"],
          "abilities": [ALLOW_B, SAC]}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def _defns(e, zone, p=0):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _main_keys(e, player=0, limit=400):
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d["player"] == player:
            return keys
        if "pass" in keys:
            e.answer([keys.index("pass")])
        elif d["kind"] == "block":
            e.answer([keys.index("no_block")])
        elif "no" in keys:
            e.answer([keys.index("no")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("main not reached")


# ---------- parse / validation ----------

def test_pilot475_proto_parse(rules):
    for tid, form in (("T1302", FORM_A), ("T1303", FORM_B)):
        c = proto_card(tid)
        for k in ("name", "types", "civs", "cost", "power",
                  "races", "mana", "text", "keywords", "abilities"):
            assert c[k] == form[k], (tid, k)
        d = rules.cards[tid]
        assert d.abilities[-2:] == form["abilities"]


def test_pilot475_form_raw_parse():
    for form in (FORM_A, FORM_B):
        d = parse_card(copy.deepcopy(form), TABLES)
        assert d.abilities[-2:] == form["abilities"]
        assert d.keywords == ["g_strike"]


def test_pilot475_invalid_forms():
    bad = copy.deepcopy(FORM_A)
    bad["abilities"] = [dict(ALLOW_A,
                             mod={"allow": [{"action": "summon_from_graveyard",
                                             "once": "yes"}]})]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_A)
    bad["abilities"] = [dict(ALLOW_A,
                             mod={"allow": [{"action": "fly_from_graveyard",
                                             "once": True}]})]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def test_pilot475_graveyard_summon_once(rules):
    """T1302 が場にあれば墓地のディスペクターを
    召喚でき、使った後は2体目の選択肢が出ない。"""
    e = _build(rules,
               {"bz": ["T1302"], "graveyard": ["T1033", "T1033"],
                "mana": ["T030", "T008"] + ["T001"] * 8, "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    keys = _main_keys(e)
    assert "play:T1033:rush" in keys
    _drive(e, play_key="play:T1033:rush",
           stop=lambda e: "T1033" in _defns(e, "bz"))
    assert "T1033" in _defns(e, "bz")
    keys = _main_keys(e)
    assert "play:T1033:rush" not in keys  # ターン1回を使い切った


def test_pilot475_graveyard_summon_discrimination(rules):
    """許可の発生源が無ければ墓地召喚の選択肢は
    出ず、ディスペクターでないカードにも出ない。"""
    e = _build(rules,
               {"graveyard": ["T1033"], "mana": ["T001"] * 10,
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    keys = _main_keys(e)
    assert "play:T1033:rush" not in keys
    e = _build(rules,
               {"bz": ["T1302"], "graveyard": ["T001"],
                "mana": ["T030", "T008"] + ["T001"] * 8, "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    keys = _main_keys(e)
    assert not any(k.endswith(":rush") for k in keys)


def test_pilot475_mana_summon_once(rules):
    """T1303 が場にあればマナゾーンのディスペクターを
    召喚できる（:msum の提示）。"""
    e = _build(rules,
               {"bz": ["T1303"],
                "mana": ["T1033", "T030", "T008"] + ["T001"] * 8,
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    keys = _main_keys(e)
    assert "play:T1033:msum" in keys
    e = _build(rules,
               {"mana": ["T1033", "T030", "T008"] + ["T001"] * 8,
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    keys = _main_keys(e)
    assert "play:T1033:msum" not in keys  # 発生源なしの判別
