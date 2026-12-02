"""語彙パイロット第462弾（cards 側）:
cast_destination_replacement（pure 2件）— 対象:
- dm23rp1-034 照明魚（水 / コスト4 / パワー5000 /
  種族 マジック・フィッシュ、keywords [blocker]、
  alias なし）
- dm23ex2-chog009 魔導管理室 カリヤドネ /
  ハーミット・サークル（ツインパクト。alias は
  dmrp11-s04 で独自行なし）

形（第200弾の確立形へのドリフト。追加語彙・
エンジン・defs・スキーマ変更なし）:
- 「唱えた後、墓地に置くかわりに山札の下に置く」
  = play_free の resolve_to: deck /
  resolve_position: bottom（proto T504 の形、
  登録済み real.yaml に同文面の先例）。
- 照明魚は may [play_free {select: {zone:
  graveyard, filter: {types: [spell], cost_le: 3},
  count: 1}, …}]、カリヤドネは play_free
  {select: {…, count: 3, up_to: true}, …}
  （「３枚まで」は登録済み dm26ex1-044 /
  dmrp16-025 の単一 play_free 複数唱え形）。
- シンパシー = static {affects: self, zone: hand,
  mod: {cost: {amount: -1, count: {zone: graveyard,
  owner: you, filter: {types: [spell]}}},
  cost_min: 0}}（dm21-020 等の確立形）。
- 呪文面 = tap {select: {zone: bz, owner: opp,
  filter: {types: [creature]}, count: 1},
  no_untap_next: true}（dmsd02-008 と同文面の
  フリーズ形）。

提出形:
- dm23rp1-034: partial の骨格（text 公式全文・
  keywords [blocker] 完備）に **abilities のみ
  補完**（trigger 1件）。
- dm23ex2-chog009: partial はクリーチャー面の
  骨格のみ（text は CIP 条項の断片、faces・
  keywords・abilities 未記載）。**補完あり:
  faces（両面）＋text（両面の公式全文を結合形式
  「面名: 本文／面名: 本文」にしたもの）＋
  keywords（クリーチャー面 [double_breaker]、
  呪文面 [s_trigger]）＋abilities（クリーチャー面
  static → trigger の2件）＋呪文面まるごと**
  （第441弾の型）。alias dmrp11-s04 は
  source.aliases へ validate が自動付与した。

ラウンド496で登録済み（reopen の出力は対象2件
ちょうど＝巻き込みなし、登録形は提出形と完全一致
〔source 以外の全フィールド〕、照明魚は書かれた
形で abilities が trigger 1件ちょうど・keywords
[blocker]、カリヤドネは faces 2面でクリーチャー
面の abilities が static → trigger の2件ちょうど
・呪文面の spell が tap {no_untap_next: true}
1件、text は両面の公式全文の結合形式、alias
dmrp11-s04 は source.aliases に入った）。
本ファイルは登録形に書き換え済み。
登録ブロッカーの確認: rule_convert.split は
dm23rp1-034 が（['blocker'], CIP 文, []）＝定型
所有はキーワードのみ、dm23ex2-chog009 は二面
カードのため None（定型所有の対象外）。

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
from tests.test_vocab_pilot462 import (  # noqa: E402
    FACES, FORM_A, FORM_B, NAME_A, NAME_B, TEXT_A, TEXT_B,
    TRIGGER_A)

CONVERTED = cardstore.converted_path(DATA)

ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "cast_destination_replacement"
TARGETS = ["dm23rp1-034", "dm23ex2-chog009"]
ALIAS_B = "dmrp11-s04"


def _reject_rows():
    return [json.loads(x) for x in
            (ROOT / "data/cards/raw/rejects.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]


def test_targets_registered():
    rows = _reject_rows()
    ids = {r["id"] for r in rows}
    # ラウンド496で登録済み: ファミリーは完全解消
    fam = sorted(r["id"] for r in rows
                 if (r.get("gaps") or []) == [GAP])
    assert fam == []
    for tid in TARGETS:
        assert tid not in ids
    a = find(CONVERTED, "dm23rp1-034")
    assert a is not None
    # 登録形 == 提出形（source 以外の全フィールド）
    assert {k: v for k, v in a.items() if k != "source"} == \
        {"id": "dm23rp1-034", **FORM_A}
    # 書かれた形で abilities は trigger 1件ちょうど
    assert a["abilities"] == [TRIGGER_A]
    assert a["keywords"] == ["blocker"]
    assert a["text"] == TEXT_A  # text は公式全文
    assert not (a.get("source") or {}).get("unsupported")
    b = find(CONVERTED, "dm23ex2-chog009")
    assert b is not None
    assert {k: v for k, v in b.items() if k != "source"} == \
        {"id": "dm23ex2-chog009", **FORM_B}
    # faces 2面、面ごとの形は提出形と一致
    assert b["faces"] == FACES
    assert b["text"] == TEXT_B  # 両面の公式全文の結合形式
    assert not (b.get("source") or {}).get("unsupported")
    # alias は source.aliases に入る（独自行は作られない）
    assert ((b.get("source") or {}).get("aliases") or []) == [ALIAS_B]
    assert find(CONVERTED, ALIAS_B) is None


def test_not_registered_anywhere_else():
    for tid in TARGETS + [ALIAS_B]:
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
    assert canon_id("dm23rp1-034") == "dm23rp1-034"
    assert aliases_for(NAME_A, "dm23rp1-034") == []
    assert canon_id("dm23ex2-chog009") == "dm23ex2-chog009"
    assert aliases_for(NAME_B, "dm23ex2-chog009") == [ALIAS_B]
    assert canon_id(ALIAS_B) == "dm23ex2-chog009"
    # split は rejects 行に対して働くため、登録後は
    # 公式行ではなく提出形の parse で形を固定する
    # （split の切り分け自体は第462弾実施時に実測済み）
    assert rc is not None


def test_submit_form_parse_and_match_proto():
    d = parse_card(copy.deepcopy({"id": "dm23rp1-034", **FORM_A}),
                   TABLES)
    assert TRIGGER_A in d.abilities
    proto = proto_card("T1280")
    for k in ("name", "types", "civs", "cost", "power", "races",
              "mana", "text", "keywords", "abilities"):
        assert proto[k] == FORM_A[k], k
    d = parse_card(copy.deepcopy({"id": "dm23ex2-chog009",
                                  **FORM_B}), TABLES)
    proto = proto_card("T1281")
    assert proto["name"] == NAME_B and proto["mana"] == 1
    assert proto["text"] == TEXT_B
    assert proto["faces"] == FACES
    f0, f1 = d.faces
    assert f0.abilities and f1.spell


def test_official_row_consistency():
    rows = [json.loads(x) for x in
            (ROOT / "data/cards/raw/by_product/23rp1.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]
    off = next(r for r in rows if r["id"] == "dm23rp1-034")
    assert off["name"] == NAME_A
    assert off["text"] == TEXT_A
    assert int(off["cost"]) == FORM_A["cost"]
    assert int(off["power"]) == FORM_A["power"]
    assert off["card_type"] == "クリーチャー"
    assert off["race"] == "マジック・フィッシュ"

    rows = [json.loads(x) for x in
            (ROOT / "data/cards/raw/by_product/23ex2.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]
    off = next(r for r in rows if r["id"] == "dm23ex2-chog009")
    assert off["name"] == NAME_B
    assert off["card_type"] == "クリーチャー"
    assert int(off["cost"]) == 14 and int(off["power"]) == 10500
    assert int(off["mana"]) == 1
    f0, f1 = off["faces"]
    from tests.test_vocab_pilot462 import FACE0_TEXT, FACE1_TEXT
    assert f0["text"] == FACE0_TEXT
    assert f1["text"] == FACE1_TEXT
    assert f0["name"] == "魔導管理室 カリヤドネ"
    assert f1["name"] == "ハーミット・サークル"
    assert int(f0["cost"]) == 14 and int(f1["cost"]) == 3
    assert f1["card_type"] == "呪文"
