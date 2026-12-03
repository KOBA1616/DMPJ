"""語彙パイロット第449弾（cards 側）:
s_trigger_suppression — 対象は dm28-025
ヤミノリミット（ファミリー pure 2件のうち1件）。

提出形は partial の骨格（名称・文明・コスト4・
パワー4000・種族 ダーク・モンスター・マナ1、
keywords・abilities ともに無し）に公式全文の
text と確立形の abilities を足し、unsupported を
外したもの:
- static {affects: {zone: shield, owner: opp},
  if: {cmp: [{count: {zone: shield, owner: opp}},
  ">=", 4]}, mod: {deny: [s_trigger]}}
  （第374弾の deny 形＋登録済み dmr19-077 の
  count 条件の組み合わせ＝第435弾の確立形）
＝ドリフト（追加語彙なし）。宣言時点のシールド数の
数え方（113.6a）は専用ステージ移植済みで、本体
テストの判別4件（4枚から・5枚から・同時ブレイク
2通り）で成立を固定する。

**補完あり: text（公式全文。partial は条件部
「相手のシールドが４枚以上の時、」を落とした断片）
＋abilities**。

alias は無し（identity 実測で canon_id は対象自身、
aliases_for = []、rejects に独自行も無い）。
登録ブロッカーの確認: rule_convert.split（対象行）
は None を返し定型所有は無い＝ツール側ブロッカー
なし（新ツリーで再実測）。ファミリーのもう1件
dm27-051 は発生源紐づけの別機構で残置（ファミリー
は解消しない）。
ラウンド483で登録済み（reopen の出力は対象2件
ちょうど、登録形は提出形と完全一致〔source 以外の
全フィールド〕、abilities は static 1件ちょうど、
keywords は付かない、alias は付かない。dm27-051
は unsupported を残した partial のまま差し戻され、
rejects に gaps・partial 無傷で残留）。本ファイルは
登録形に書き換え済み。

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
from tests.test_vocab_pilot449 import FORM, NAME, STATIC, TEXT  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)

ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "s_trigger_suppression"
TARGET = "dm28-025"
SIBLING = "dm27-051"  # 発生源紐づけの別機構で残置

SUBMIT = {"id": TARGET, **FORM}


def _reject_rows():
    return [json.loads(x) for x in
            (ROOT / "data/cards/raw/rejects.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]


def test_target_registered_and_sibling_remains():
    rows = _reject_rows()
    mine = {r["id"]: r for r in rows}
    # ラウンド483で登録済み: 対象行は rejects から解消
    assert TARGET not in mine
    # 登録形 == 提出形（source 以外の全フィールド）
    c = find(CONVERTED, TARGET)
    assert c is not None
    assert {k: v for k, v in c.items() if k != "source"} == SUBMIT
    # abilities は static 1件ちょうど、keywords は付かない
    assert c["abilities"] == [STATIC]
    assert "keywords" not in c
    assert c["text"] == TEXT  # text は公式全文
    assert not (c.get("source") or {}).get("unsupported")
    assert not (c.get("source") or {}).get("aliases")
    # ファミリーは解消しない: dm27-051 が差し戻され、
    # gaps・partial 無傷で rejects に残留する
    fam = sorted(r["id"] for r in rows if GAP in (r.get("gaps") or []))
    assert fam == [SIBLING]
    row = mine[SIBLING]
    assert row["gaps"] == [GAP]
    assert row.get("reason") == "vocab"
    p = row["partial"]
    assert "keywords" not in p and "abilities" not in p
    assert p["text"] == "相手は、そのシールドの「S・トリガー」を使えない"
    assert [u["need"] for u in p["source"]["unsupported"]] == [GAP]
    assert find(CONVERTED, SIBLING) is None


def test_alias_and_canon():
    assert canon_id(TARGET) == TARGET
    assert aliases_for(NAME, TARGET) == []
    # real 系のいずれにも未登録（登録先は converted のみ）
    for f in ("data/cards/real.yaml", "data/cards/real_akashic.yaml",
              "data/cards/real_vocab.yaml", "data/cards/real_zone.yaml"):
        assert find(str(ROOT / f), TARGET) is None, f
    # proto には対象 id のカードは無い（T1241 は型カード）
    assert find(str(PROTO), TARGET) is None


def test_submit_form_parse_and_match_proto():
    d = parse_card(copy.deepcopy(SUBMIT), TABLES)
    assert d.name == NAME and d.power == 4000
    assert d.abilities == [STATIC]
    proto = proto_card("T1241")
    for k in ("name", "types", "civs", "cost", "power", "races",
              "mana", "text", "abilities"):
        assert proto[k] == SUBMIT[k], k


def test_official_row_consistency():
    rows = [json.loads(x) for x in
            (ROOT / "data/cards/raw/by_product/28.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]
    off = next(r for r in rows if r["id"] == TARGET)
    assert off["name"] == NAME
    assert off["card_type"] == "クリーチャー"
    assert off["civilization"] == "闇"
    assert int(off["cost"]) == 4
    assert int(off["power"]) == 4000
    assert off["race"] == "ダーク・モンスター"
    assert int(off["mana"]) == 1
    assert off["text"] == TEXT
