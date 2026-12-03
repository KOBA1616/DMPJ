"""語彙パイロット第450弾（cards 側）:
draw_up_to — 対象は dm24ex3-rp2dm1
聖霊超王 H・アルカディアス（ファミリー pure 2件のうち1件）。

提出形は partial の骨格（光/水 / コスト6 / パワー6500 /
種族 エンジェル・コマンド/超化獣、mana 1、keywords
[blocker, double_breaker]、hyper: true、abilities
4件構築済み、text は通常面の公式全文）に、CIP ドロー
trigger 1件をジャストダイバー trigger の直後へ挿入し、
unsupported を外したもの:
- trigger {when: {event: move, to: bz, subject: self},
  effect: [repeat {times: 3, body: [may [draw
  {count: 1}]]}]}
  （登録済み dm21-040 / dm22ex1-128 の確立形）
＝ドリフト（追加語彙なし）。

**補完あり: abilities（CIP trigger 1件のみ。
text・keywords の補完なし）**。

alias は dm24ex3-rp2dmsec1 / dm24rp2-dm1 /
dm24rp2-secdm1（identity 実測で canon は対象自身、
aliases_for はこの3件、rejects に独自行なし＝
ラウンドで source.aliases に入る）。
登録ブロッカーの確認: rule_convert.split（対象行）
は None を返し定型所有は無い＝ツール側ブロッカー
なし。ファミリーのもう1件 dmr09-v01 神人類 ヨミは
partial の text が断片のみ・シールド保護の replace が
instead: [] の未完成 placeholder・中央G・リンクの
複合のため残置（ファミリーは解消しない）。

ラウンド484で登録済み（reopen の出力は対象2件
ちょうど、登録形は提出形と完全一致〔source 以外の
全フィールド〕、abilities は書かれた形で5件ちょうど、
keywords [blocker, double_breaker]、hyper: true 保持、
alias 3件は source.aliases に入った。dmr09-v01 は
unsupported を残した partial のまま差し戻され、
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
from tests.test_vocab_pilot450 import (  # noqa: E402
    ABILITIES, BUILT4, CIP_TRIGGER, FORM, NAME, TEXT)

CONVERTED = cardstore.converted_path(DATA)

ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "draw_up_to"
TARGET = "dm24ex3-rp2dm1"
SIBLING = "dmr09-v01"  # 複合・未完成 partial のため残置
ALIASES = ["dm24ex3-rp2dmsec1", "dm24rp2-dm1", "dm24rp2-secdm1"]

SUBMIT = {"id": TARGET, **FORM}


def _reject_rows():
    return [json.loads(x) for x in
            (ROOT / "data/cards/raw/rejects.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]


def test_target_registered_and_sibling_remains():
    rows = _reject_rows()
    mine = {r["id"]: r for r in rows}
    # ラウンド484で登録済み: 対象行は rejects から解消
    assert TARGET not in mine
    # 登録形 == 提出形（source 以外の全フィールド）
    c = find(CONVERTED, TARGET)
    assert c is not None
    assert {k: v for k, v in c.items() if k != "source"} == SUBMIT
    # abilities は書かれた形で5件ちょうど（順序固定）
    assert c["abilities"] == ABILITIES
    assert c["keywords"] == ["blocker", "double_breaker"]
    assert c["hyper"] is True
    assert c["text"] == TEXT  # text は通常面の公式全文
    assert not (c.get("source") or {}).get("unsupported")
    # alias 3件は source.aliases に入る
    assert (c.get("source") or {}).get("aliases") == ALIASES
    # ファミリーは解消しない: dmr09-v01 が差し戻され、
    # gaps・partial 無傷で rejects に残留する
    fam = sorted(r["id"] for r in rows
                 if (r.get("gaps") or []) == [GAP])
    assert fam == [SIBLING]
    sib = mine[SIBLING]
    assert sib["gaps"] == [GAP]
    assert sib.get("reason") == "vocab"
    sp = sib["partial"]
    assert sp["text"] == "G・リンク"
    assert sp["abilities"][0]["kind"] == "replace"
    assert sp["abilities"][0]["instead"] == []
    assert [u["need"] for u in sp["source"]["unsupported"]] == [GAP]
    assert find(CONVERTED, SIBLING) is None


def test_alias_and_canon():
    assert canon_id(TARGET) == TARGET
    assert aliases_for(NAME, TARGET) == ALIASES
    rows = _reject_rows()
    ids = {r["id"] for r in rows}
    for a in ALIASES:
        assert a not in ids  # alias に独自行は無い
    # real 系・proto のいずれにも未登録（登録先は converted のみ）
    for f in ("data/cards/real.yaml", "data/cards/real_akashic.yaml",
              "data/cards/real_vocab.yaml", "data/cards/real_zone.yaml"):
        assert find(str(ROOT / f), TARGET) is None, f
        for a in ALIASES:
            assert find(str(ROOT / f), a) is None, (f, a)
    assert find(str(PROTO), TARGET) is None
    for a in ALIASES:
        assert find(CONVERTED, a) is None, a


def test_submit_form_parse_and_match_proto():
    d = parse_card(copy.deepcopy(SUBMIT), TABLES)
    assert d.name == NAME and d.power == 6500
    assert CIP_TRIGGER in d.abilities
    proto = proto_card("T1242")
    for k in ("name", "types", "civs", "cost", "power", "races",
              "mana", "text", "keywords", "hyper", "abilities"):
        assert proto[k] == SUBMIT[k], k
    # 提出形の abilities は partial の4件＋CIP trigger
    assert ABILITIES == BUILT4[:2] + [CIP_TRIGGER] + BUILT4[2:]


def test_official_row_consistency():
    rows = [json.loads(x) for x in
            (ROOT / "data/cards/raw/by_product/24ex3.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]
    off = next(r for r in rows if r["id"] == TARGET)
    assert off["name"] == NAME
    assert off["card_type"] == "ドリーム・クリーチャー"
    assert off["civilization"] == "光/水"
    assert int(off["cost"]) == 6
    assert int(off["power"]) == 6500
    assert off["race"] == "エンジェル・コマンド/超化獣"
    assert int(off["mana"]) == 1
    assert off["text"] == TEXT
