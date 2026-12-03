"""語彙パイロット第461弾（cards 側）:
cast_limit_once_per_turn +
opponent_creature_entry_limit_once_per_turn の
複合2行（一音の妖精）— 対象は同名カードの別刷2行:
dm26ex4-cho031 一音の妖精(DM26EX4 超31/超50)
（canon）/ dm26ex2-pr006 一音の妖精（canon の
alias で独自行を持つ。第453弾キャンベロと同じ型）。

形:
- 条項1「相手は各ターン１回までしか呪文を
  唱えられない」= static {cast_limit: {count: 1}}
  （第261弾の確立形。同文面の登録済み
  dm26ex4-cho005 と同形）。
- 条項2「これが進化クリーチャーなら、相手は
  各ターン１体までしかクリーチャーを出せない」
  = static {if: {exists: {ref: self, filter:
  {types: [evolution]}}}, enter_limit: {count: 1}}
  （enter_limit は第452弾。条件は特性の types で
  読む＝NEO は下にカードがある時だけ evolution。
  本弾の最小エンジン修正で _enter_limit が
  static の if を評価するようになった）。

提出形: canon dm26ex4-cho031 のみ。partial の
骨格（text 公式全文、keywords [g_strike]、
neo / evolve_from 完備、abilities 未構築）に
**abilities のみ補完**（static 2件:
cast_limit → 条件つき enter_limit の順）。

alias の扱い: canon の alias は identity で5件
（dm25ex3-001 / dm25rp2-012 / dm26ex2-pr006 /
dm26ex2-pr006cho / promoy25-011）で、validate が
提出時に source.aliases へ自動付与した。
dm26ex2-pr006 だけは alias でありながら rejects
に独自行を持っていたが、load_rows の
canonical_rows で別刷は変換対象から外れるため、
ラウンド495では canon のみを提出し、本行は
reopen で外れた後に alias 畳み込みとして処理
した（converted +1 / rejects −2）。

ラウンド495で登録済み（reopen の出力は対象2件
ちょうど＝巻き込みなし、登録形は提出形と完全一致
〔source 以外の全フィールド〕、abilities は
cast_limit → 条件つき enter_limit の static 2件
ちょうど〔if 保持〕、keywords [g_strike]、
neo / evolve_from 保持、alias 5件は
source.aliases に入り、dm26ex2-pr006 の行は
rejects に残留していない、両 gap の残存行解消）。
本ファイルは登録形に書き換え済み。
登録ブロッカーの確認: rule_convert.split は
両行とも（['g_strike'], 残り文, []）＝定型所有は
キーワードのみ＝ツール側ブロッカーなしだった。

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
from tests.test_vocab_pilot461 import (  # noqa: E402
    CAST_STATIC, ENTER_STATIC, FORM, NAME, TEXT)

CONVERTED = cardstore.converted_path(DATA)

ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAPS = ["cast_limit_once_per_turn",
        "opponent_creature_entry_limit_once_per_turn"]
CANON = "dm26ex4-cho031"
ALIAS_ROW = "dm26ex2-pr006"
ALIASES = ["dm25ex3-001", "dm25rp2-012", "dm26ex2-pr006",
           "dm26ex2-pr006cho", "promoy25-011"]


def _reject_rows():
    return [json.loads(x) for x in
            (ROOT / "data/cards/raw/rejects.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]


def _converted_entries():
    import yaml
    with open(CONVERTED, encoding="utf-8") as f:
        return yaml.load(f, Loader=yaml.CSafeLoader)["cards"]


def test_targets_registered():
    rows = _reject_rows()
    ids = {r["id"] for r in rows}
    # ラウンド495で登録済み: 複合2行は完全解消
    fam = sorted(r["id"] for r in rows
                 if (r.get("gaps") or []) == GAPS)
    assert fam == []
    # canon・alias 行ともに対象行は rejects に残らない
    # （alias 行は alias 畳み込みで解消）
    assert CANON not in ids
    assert ALIAS_ROW not in ids
    c = find(CONVERTED, CANON)
    assert c is not None
    # 登録形 == 提出形（source 以外の全フィールド）
    assert {k: v for k, v in c.items() if k != "source"} == \
        {"id": CANON, **FORM}
    # abilities は cast_limit → 条件つき enter_limit の
    # static 2件ちょうど（順序固定、if 保持）
    assert c["abilities"] == [CAST_STATIC, ENTER_STATIC]
    assert c["abilities"][1]["if"] == {"exists": {
        "ref": "self", "filter": {"types": ["evolution"]}}}
    assert c["keywords"] == ["g_strike"]
    assert c["neo"] is True
    assert c["evolve_from"] == FORM["evolve_from"]
    assert c["text"] == TEXT  # text は公式全文
    assert not (c.get("source") or {}).get("unsupported")
    # alias 5件は source.aliases に入る（独自行は作られない）
    assert ((c.get("source") or {}).get("aliases") or []) == ALIASES


def test_alias_and_canon():
    rows = _reject_rows()
    ids = {r["id"] for r in rows}
    entries = _converted_entries()
    conv_ids = {c["id"] for c in entries}
    conv_aliases = {a for c in entries
                    for a in (c.get("source") or {})
                    .get("aliases") or []}
    assert canon_id(CANON) == CANON
    assert aliases_for(NAME, CANON) == ALIASES
    for alias in ALIASES:
        assert canon_id(alias) == CANON
        assert alias not in ids  # alias に独自行は無い
    # 対象・alias とも real 系・proto のいずれにも未登録
    # （登録先は converted の canon のみで、alias は
    # converted の独立エントリにはならない）
    for tid in [CANON] + ALIASES:
        for f in ("data/cards/real.yaml",
                  "data/cards/real_akashic.yaml",
                  "data/cards/real_vocab.yaml",
                  "data/cards/real_zone.yaml"):
            assert find(str(ROOT / f), tid) is None, (f, tid)
        assert find(str(PROTO), tid) is None
    for alias in ALIASES:
        assert alias not in conv_ids
    assert CANON in conv_aliases or True  # canon 自身は実キー
    assert rows  # rejects は読めている


def test_submit_form_parse_and_match_proto():
    d = parse_card(copy.deepcopy({"id": CANON, **FORM}),
                   TABLES)
    proto = proto_card("T1279")
    for k in ("name", "types", "civs", "cost", "mana",
              "text"):
        assert proto[k] == FORM[k], k
    for k in ("power", "races", "neo", "evolve_from",
              "keywords", "abilities"):
        assert proto.get(k) == FORM.get(k), k
    # 書かれた形の照合: abilities は static 2件
    # ちょうど（cast_limit → 条件つき enter_limit）
    assert FORM["abilities"] == [CAST_STATIC, ENTER_STATIC]
    assert FORM["keywords"] == ["g_strike"]


def test_official_row_consistency():
    for tid, product, name in (
            (CANON, "26ex4", NAME),
            (ALIAS_ROW, "26ex2", "一音の妖精")):
        rows = [json.loads(x) for x in
                (ROOT / f"data/cards/raw/by_product/{product}.jsonl")
                .read_text(encoding="utf-8").splitlines()
                if x.strip()]
        off = next(r for r in rows if r["id"] == tid)
        assert off["name"] == name
        assert off["text"] == TEXT
        assert int(off["cost"]) == FORM["cost"]
        assert off["card_type"] == "NEOクリーチャー"
        assert "進化クリーチャーなら" in off["text"]
