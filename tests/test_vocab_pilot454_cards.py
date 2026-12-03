"""語彙パイロット第454弾（cards 側）:
gachinko_cost_bonus — 対象は pure 2件全件:
dmd07-002 超無双 ヤマタヘッド 8th G /
dmr05-s05 アクア・インテリジェンス 3rd G。

新規語彙は常在型 mod gachinko_cost 1つだけ
（int 形＝見せるカードすべてに +N、dict 形
{amount, filter?}＝filter に合う見せカードだけ）。
読み取りは op_gachinko のコスト比較でのみ。
提出形:
- dmd07-002: partial は骨格完備（text 公式全文、
  攻撃時誘発構築済み、keywords [triple_breaker]）だが
  evolve_from が無い。**補完あり: evolve_from
  {race_has: ドラゴン}（登録済み dm27-007 と同じ
  「進化-自分のドラゴン」の形）＋abilities**
  （static {gachinko_cost: {amount: 8, filter:
  {race_has: ドラゴン}}} 1件を誘発の後へ追加）。
- dmr05-s05: partial は骨格完備（text 公式全文、
  攻撃時誘発構築済み、keywords [double_breaker]）。
  **補完あり: abilities のみ**（static
  {gachinko_cost: 3} 1件を誘発の後へ追加）。

alias: どちらも無し（identity 実測で canon は
対象自身、aliases_for は空）。
登録ブロッカーの確認: rule_convert.split（対象行）は
いずれも（キーワード, 残り原文, []）を返し、定型所有は
キーワードのみ＝ツール側ブロッカーなし。

ラウンド488で2件とも登録済み（ファミリー完全解消）。
本ファイルは登録形の固定に書き換えた。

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
from tests.test_vocab_pilot454 import (  # noqa: E402
    FORM_A, FORM_B, NAME_A, NAME_B, STATIC_A, STATIC_B,
    TEXT_A, TEXT_B, TRIGGER_A, TRIGGER_B)

CONVERTED = cardstore.converted_path(DATA)

ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "gachinko_cost_bonus"
CASES = (
    ("dmd07-002", FORM_A, NAME_A, TEXT_A, "T1259", "d07",
     TRIGGER_A, STATIC_A),
    ("dmr05-s05", FORM_B, NAME_B, TEXT_B, "T1260", "r05",
     TRIGGER_B, STATIC_B),
)


def _reject_rows():
    return [json.loads(x) for x in
            (ROOT / "data/cards/raw/rejects.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]


def test_targets_registered():
    rows = _reject_rows()
    ids = {r["id"] for r in rows}
    # ラウンド488で登録済み: ファミリーは完全解消
    fam = sorted(r["id"] for r in rows
                 if (r.get("gaps") or []) == [GAP])
    assert fam == []
    for target, form, name, text, tid, product, trigger, static in CASES:
        assert target not in ids
        c = find(CONVERTED, target)
        assert c is not None
        # 登録形 == 提出形（source 以外の全フィールド）
        assert {k: v for k, v in c.items() if k != "source"} == form
        # abilities は trigger → static の2件ちょうど（順序固定）
        assert c["abilities"] == [trigger, static]
        assert c["keywords"] == form["keywords"]
        assert c["text"] == text  # text は公式全文
        assert not (c.get("source") or {}).get("unsupported")
        # alias は付かない
        assert not (c.get("source") or {}).get("aliases")
    # dmd07-002 は evolve_from {race_has: ドラゴン} を保持
    assert find(CONVERTED, "dmd07-002")["evolve_from"] == \
        {"race_has": "ドラゴン"}


def test_alias_and_canon():
    rows = _reject_rows()
    ids = {r["id"] for r in rows}
    for target, form, name, text, tid, product, trigger, static in CASES:
        assert canon_id(target) == target
        assert aliases_for(name, target) == []
        # real 系・proto のいずれにも未登録（登録先は converted のみ）
        for f in ("data/cards/real.yaml",
                  "data/cards/real_akashic.yaml",
                  "data/cards/real_vocab.yaml",
                  "data/cards/real_zone.yaml"):
            assert find(str(ROOT / f), target) is None, f
        assert find(str(PROTO), target) is None
        assert find(CONVERTED, target) is not None
    assert ids  # rejects は読めている


def test_submit_forms_parse_and_match_proto():
    for target, form, name, text, tid, product, trigger, static in CASES:
        d = parse_card(copy.deepcopy(form), TABLES)
        assert static in d.abilities
        proto = proto_card(tid)
        for k in ("name", "types", "civs", "cost", "power", "races",
                  "mana", "text", "keywords", "abilities"):
            assert proto[k] == form[k], (tid, k)
        if "evolve_from" in form:
            assert proto["evolve_from"] == form["evolve_from"]


def test_official_row_consistency():
    for target, form, name, text, tid, product, trigger, static in CASES:
        rows = [json.loads(x) for x in
                (ROOT / f"data/cards/raw/by_product/{product}.jsonl")
                .read_text(encoding="utf-8").splitlines() if x.strip()]
        off = next(r for r in rows if r["id"] == target)
        assert off["name"] == name
        assert off["text"] == text
        assert int(off["cost"]) == form["cost"]
        assert int(off["power"]) == form["power"]
        assert "ガチンコ・ジャッジ中" in off["text"]
