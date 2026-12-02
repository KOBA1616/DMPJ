"""語彙パイロット第460弾（cards 側）:
entry_leave_protection — 対象は pure 2件全件:
dmrp19-013 青守銀 ヘイサン /
dmex19-m8 鬼ヶ覇王 ジャオウガ。

「このクリーチャーは、出たターン（召喚された
ターン）、離れない」は、登録済み dmx02-027 の
static の if {exists: {ref: self, filter: {...}}}
（第439弾で再確認）と第134弾のフィルタ
entered_this_turn と第49弾の mod
{no_leave: true} の組み合わせで表せる
＝ドリフト（追加語彙なし）。

提出形:
- dmrp19-013 は partial の骨格（text 公式全文、
  keywords [s_trigger, blocker] 完備、abilities
  未構築）に static {affects: self, if: {exists:
  {ref: self, filter: {entered_this_turn: true}}},
  mod: {no_leave: true}} 1件。
  **補完あり: abilities のみ**。
- dmex19-m8 は partial の骨格（text 公式全文、
  keywords [speed_attacker, triple_breaker]、
  鬼タイム static と全体破壊 trigger 構築済み）
  の2件の間に同じ static を挿入し、書かれた形で
  abilities 3件（鬼タイム static → 離脱保護
  static → 全体破壊 trigger）。
  **補完あり: abilities のみ**。

alias: dmrp19-013 は無し。dmex19-m8 は
dmrp13-km2 / promoy19-005（partial の
source.aliases と一致、rejects に独自行なし）。
登録ブロッカーの確認: rule_convert.split は
両件とも定型所有はキーワードのみ
＝ツール側ブロッカーなし。

ラウンド494で2件とも新規登録済み
（ファミリー完全解消）。本ファイルは登録形の
固定に書き換えた。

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
from tests.test_vocab_pilot460 import (  # noqa: E402
    CIP_TRIGGER, FORM_A, FORM_B, NAME_A, NAME_B, ONI_STATIC,
    STATIC, TEXT_A, TEXT_B)

CONVERTED = cardstore.converted_path(DATA)

ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "entry_leave_protection"
ALIASES_A = []
ALIASES_B = ["dmrp13-km2", "promoy19-005"]
CASES = (
    ("dmrp19-013", FORM_A, NAME_A, TEXT_A, "T1277", "rp19",
     ALIASES_A),
    ("dmex19-m8", FORM_B, NAME_B, TEXT_B, "T1278", "ex19",
     ALIASES_B),
)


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
    fam = sorted(r["id"] for r in rows
                 if (r.get("gaps") or []) == [GAP])
    assert fam == []  # ラウンド494でファミリー完全解消
    for target, form, name, text, tid, product, aliases \
            in CASES:
        assert target not in ids  # 漏れ0
        c = find(CONVERTED, target)
        assert c is not None
        # 登録形 == 提出形（source 以外の全フィールド）
        assert {k: v for k, v in c.items()
                if k not in ("id", "source")} == form
        assert c["text"] == text  # text は公式全文
        assert not (c.get("source") or {}).get("unsupported")
        assert ((c.get("source") or {}).get("aliases")
                or []) == aliases
    # dmrp19-013: 書かれた形で abilities は static
    # 1件ちょうど、keywords [s_trigger, blocker]、
    # alias は付かない
    ca = find(CONVERTED, "dmrp19-013")
    assert ca["abilities"] == [STATIC]
    assert ca["keywords"] == ["s_trigger", "blocker"]
    assert not (ca.get("source") or {}).get("aliases")
    # dmex19-m8: 書かれた形で abilities は3件
    # ちょうど（鬼タイム static → 離脱保護 static
    # → 全体破壊 trigger の順）、keywords
    # [speed_attacker, triple_breaker]
    cb = find(CONVERTED, "dmex19-m8")
    assert cb["abilities"] == [ONI_STATIC, STATIC,
                               CIP_TRIGGER]
    assert cb["keywords"] == ["speed_attacker",
                              "triple_breaker"]


def test_alias_and_canon():
    rows = _reject_rows()
    ids = {r["id"] for r in rows}
    entries = _converted_entries()
    conv_ids = {c["id"] for c in entries}
    conv_aliases = {a for c in entries
                    for a in (c.get("source") or {})
                    .get("aliases") or []}
    for target, form, name, text, tid, product, aliases \
            in CASES:
        assert canon_id(target) == target
        assert aliases_for(name, target) == aliases
        # real 系・proto のいずれにも未登録
        # （登録先は converted のみ）
        for f in ("data/cards/real.yaml",
                  "data/cards/real_akashic.yaml",
                  "data/cards/real_vocab.yaml",
                  "data/cards/real_zone.yaml"):
            assert find(str(ROOT / f), target) is None, f
        assert find(str(PROTO), target) is None
        assert target in conv_ids
        assert target not in conv_aliases
        for alias in aliases:
            assert canon_id(alias) == target
            assert alias not in ids  # alias に独自行なし
    assert rows  # rejects は読めている


def test_submit_forms_parse_and_match_proto():
    for target, form, name, text, tid, product, aliases \
            in CASES:
        d = parse_card(copy.deepcopy({"id": target, **form}),
                       TABLES)
        proto = proto_card(tid)
        for k in ("name", "types", "civs", "cost", "mana",
                  "text"):
            assert proto[k] == form[k], (tid, k)
        for k in ("power", "races", "keywords", "abilities"):
            assert proto.get(k) == form.get(k), (tid, k)
    # 書かれた形の照合
    assert FORM_A["abilities"] == [STATIC]
    assert FORM_A["keywords"] == ["s_trigger", "blocker"]
    assert FORM_B["abilities"] == [ONI_STATIC, STATIC,
                                    CIP_TRIGGER]
    assert FORM_B["keywords"] == ["speed_attacker",
                                  "triple_breaker"]


def test_official_row_consistency():
    for target, form, name, text, tid, product, aliases \
            in CASES:
        rows = [json.loads(x) for x in
                (ROOT / f"data/cards/raw/by_product/{product}.jsonl")
                .read_text(encoding="utf-8").splitlines()
                if x.strip()]
        off = next(r for r in rows if r["id"] == target)
        assert off["name"] == name
        assert off["text"] == text
        assert int(off["cost"]) == form["cost"]
        assert off["card_type"] == "クリーチャー"
        assert "離れない" in off["text"]
