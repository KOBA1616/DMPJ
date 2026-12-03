"""語彙パイロット第464弾（cards 側）:
opponent_shield_placement_replacement（pure 2件）— 対象:
- dm23rp4x-036 ピッピ・修・ピヨッコ（火 / コスト2 /
  パワー3000 / 種族 アーマード・ファイアー・バード、
  mana 1、keywords なし、alias dm23rp4-036）
- dmrp20-007 ディダノス ＜デスフェニ.Star＞
  （闇・自然 / コスト5 / パワー11000 / 種族
  ジャイアント・ドラゴン, フェニックス,
  レクスターズ、mana 1、star: true、
  evolve_from {any_of: [レクスターズ, 闇, 自然]}、
  keywords [double_breaker]、alias なし）

形（登録済み dmrp08-046 バイクロ・チュリスへの
ドリフト。追加語彙・エンジン・defs・スキーマ
変更なし）:
- 「相手のターン中に、相手が自身のシールドゾーンに
  カードを置く時、かわりに墓地に置く」= replace
  {when: {event: move, to: shield, subject:
  {owner: opp}}, if: {is_turn: opp}, instead:
  [move {select: {ref: event.subject}, to:
  graveyard, reason: put}]}（dmrp08-046 と完全に
  同形。文面は dm23rp4x-036 と完全に同文）。
- dmrp20-007 は置き先がマナゾーンに変わるだけの
  同型変種（instead の to: mana）。離脱時の
  「相手は自身の手札をすべて捨てる」trigger は
  partial で構築済みの形をそのまま使う。
- 置換は任意ではないため optional は付けない
  （dmrp08-046 と同じ）。

提出形:
- dm23rp4x-036: partial は骨格完備（text は公式
  全文、abilities 未構築、unsupported は本 gap
  のみ）。**補完は abilities のみ**（replace
  1件）。keywords は無し。alias は dm23rp4-036
  が validate で自動付与される見込み。
- dmrp20-007: partial は trigger 構築済み。
  **補完は abilities のみ**（replace を trigger
  の前に挿入し、書かれた形で2件）。keywords は
  [double_breaker]（partial のまま）。alias は
  無し（validate の自動付与もなし）。

ラウンド498で登録済み（reopen の出力は対象2件
ちょうど＝巻き込みなし、登録形は提出形と完全一致
〔source 以外の全フィールド〕、書かれた形で
abilities は dm23rp4x-036 が replace 1件ちょうど・
keywords なし、dmrp20-007 が replace → trigger の
2件ちょうど・keywords [double_breaker]・star /
evolve_from 維持、text は両件とも公式全文、
dm23rp4x-036 は source.aliases に dm23rp4-036 が
入り、dmrp20-007 は alias が付かない）。
本ファイルは登録形に書き換え済み。
登録ブロッカーの確認: rule_convert.split は
dm23rp4x-036 が None、dmrp20-007 は
(['double_breaker'], 残文, [])＝定型所有は
キーワードのみで partial と一致。identity 実測で
両対象とも canon は自身、aliases_for は
dm23rp4x-036 が [dm23rp4-036]、dmrp20-007 が []。

注意: conftest を import すると DMSIM_SKIP_CONVERTED が
復活するので _conv_cache を直接使う（第319弾以降の作法）。
"""
import copy
import json
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards import cardstore  # noqa: E402
from dmsim.cards.defs import DATA, load_tables, parse_card  # noqa: E402
from dmsim.cards.identity import aliases_for, canon_id  # noqa: E402
from tests._conv_cache import PROTO, find, proto_card  # noqa: E402
from tests.test_vocab_pilot464 import (  # noqa: E402
    DISCARD_TRIGGER, FORM_A, FORM_B, NAME_A, NAME_B,
    REPLACE_GY, REPLACE_MANA)

CONVERTED = cardstore.converted_path(DATA)

ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "opponent_shield_placement_replacement"
TARGETS = ["dm23rp4x-036", "dmrp20-007"]


def _reject_rows():
    return [json.loads(x) for x in
            (ROOT / "data/cards/raw/rejects.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]


def test_targets_registered():
    rows = _reject_rows()
    ids = {r["id"] for r in rows}
    # ラウンド498で登録済み: ファミリーは完全解消
    fam = sorted(r["id"] for r in rows
                 if (r.get("gaps") or []) == [GAP])
    assert fam == []
    for tid in TARGETS:
        assert tid not in ids
    # dm23rp4x-036: replace 1件ちょうど、keywords なし、
    # alias は validate が自動付与
    a = find(CONVERTED, "dm23rp4x-036")
    assert a is not None
    assert {k: v for k, v in a.items() if k != "source"} == \
        {"id": "dm23rp4x-036", **FORM_A}
    assert a["abilities"] == [REPLACE_GY]
    assert "keywords" not in a
    assert a["text"] == FORM_A["text"]  # text は公式全文
    assert not (a.get("source") or {}).get("unsupported")
    assert (a.get("source") or {}).get("aliases") == ["dm23rp4-036"]
    # dmrp20-007: replace → trigger の2件ちょうど、
    # keywords・star・evolve_from は partial のまま、alias なし
    b = find(CONVERTED, "dmrp20-007")
    assert b is not None
    assert {k: v for k, v in b.items() if k != "source"} == \
        {"id": "dmrp20-007", **FORM_B}
    assert b["abilities"] == [REPLACE_MANA, DISCARD_TRIGGER]
    assert b["keywords"] == ["double_breaker"]
    assert b["star"] is True
    assert b["evolve_from"] == FORM_B["evolve_from"]
    assert b["text"] == FORM_B["text"]
    assert not (b.get("source") or {}).get("unsupported")
    assert not (b.get("source") or {}).get("aliases")


def test_not_registered_anywhere_else():
    for tid in TARGETS + ["dm23rp4-036"]:
        for f in ("data/cards/real.yaml",
                  "data/cards/real_akashic.yaml",
                  "data/cards/real_vocab.yaml",
                  "data/cards/real_zone.yaml"):
            assert find(str(ROOT / f), tid) is None, (f, tid)
        assert find(str(PROTO), tid) is None


def test_identity_and_split():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "rule_convert", str(ROOT / "tools/rule_convert.py"))
    rc = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rc)
    assert canon_id("dm23rp4x-036") == "dm23rp4x-036"
    assert aliases_for(NAME_A, "dm23rp4x-036") == ["dm23rp4-036"]
    assert canon_id("dmrp20-007") == "dmrp20-007"
    assert aliases_for(NAME_B, "dmrp20-007") == []
    # split は rejects 行に対して働くため、登録後は
    # 行が無く切り分け自体は第464弾実施時に実測済み
    # （dm23rp4x-036 は None、dmrp20-007 は定型所有
    # キーワードのみ）
    assert rc is not None


def test_submit_form_parse_and_match_proto():
    d = parse_card(copy.deepcopy(
        {"id": "dm23rp4x-036", **FORM_A}), TABLES)
    assert REPLACE_GY in d.abilities
    assert d.keywords == []
    proto = proto_card("T1284")
    for k in ("name", "types", "civs", "cost", "power",
              "races", "mana", "text", "abilities"):
        assert proto[k] == FORM_A[k], ("T1284", k)
    assert "keywords" not in proto
    d = parse_card(copy.deepcopy(
        {"id": "dmrp20-007", **FORM_B}), TABLES)
    assert REPLACE_MANA in d.abilities
    assert d.keywords == ["double_breaker"]
    proto = proto_card("T1285")
    for k in ("name", "types", "civs", "cost", "power",
              "races", "mana", "text", "abilities",
              "keywords", "star", "evolve_from"):
        assert proto[k] == FORM_B[k], ("T1285", k)


def test_official_row_consistency():
    rows23 = [json.loads(x) for x in
              (ROOT / "data/cards/raw/by_product/23rp4x.jsonl")
              .read_text(encoding="utf-8").splitlines() if x.strip()]
    off = next(r for r in rows23 if r["id"] == "dm23rp4x-036")
    assert off["name"] == FORM_A["name"]
    assert off["text"] == FORM_A["text"]
    assert int(off["cost"]) == FORM_A["cost"]
    assert int(off["power"]) == FORM_A["power"]
    assert int(off["mana"]) == FORM_A["mana"]
    assert off["card_type"] == "クリーチャー"
    assert off["civilization"] == "火"
    assert off["race"] == "/".join(FORM_A["races"])
    rows20 = [json.loads(x) for x in
              (ROOT / "data/cards/raw/by_product/rp20.jsonl")
              .read_text(encoding="utf-8").splitlines() if x.strip()]
    off = next(r for r in rows20 if r["id"] == "dmrp20-007")
    assert off["name"] == FORM_B["name"]
    assert off["text"] == FORM_B["text"]
    assert int(off["cost"]) == FORM_B["cost"]
    assert int(off["power"]) == FORM_B["power"]
    assert int(off["mana"]) == FORM_B["mana"]
    assert off["civilization"] == "闇/自然"
    assert off["race"] == "/".join(FORM_B["races"])
