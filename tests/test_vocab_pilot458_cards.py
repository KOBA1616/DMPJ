"""語彙パイロット第458弾（cards 側）:
look_reorder — 対象は pure 2件全件:
dmc55-071 パルピィ・ゴービー /
dmrp06-071 エターナル・ブレイン。

「自分の山札の上からN枚を見る。その後、それを
好きな順序で（元に）戻す」は、choose
{from_top: N, look: true, count: all, as: pile}
で見て束縛し、move {ref: pile, count: all,
to: deck, reason: return, position: top,
order: choose} で好きな順序で上に戻す確立形で
表せる＝ドリフト（追加語彙なし）。同文面の
登録先例 dmr19-015 も choose ＋ move
{to: deck, position: top} の形。rejects 側の
notes（「見るだけの並べ替えを表す語彙が無い」）
は確立形以前の古い記録。

提出形:
- dmc55-071 は partial の骨格（text 公式全文、
  keywords [blocker, cannot_attack] 完備）に
  trigger 1件を足し、unsupported を外したもの。
  **補完あり: abilities のみ**。
- dmrp06-071 は partial の骨格（text は第2条項
  の断片のみ、spell 未構築）に spell＋
  resolve_to: hand を足し、text を公式全文に
  したもの。**補完あり: text＋spell＋
  resolve_to**。partial の unsupported は
  self_return（「置くかわりに自分の手札に
  戻す」）だが、これは resolve_to の直接書きで
  変換可能と行の error に明記済み（ラウンド
  189で確認）で、語彙として未解決なのは
  gaps の look_reorder だけである。

alias: dmc55-071 は dm13-039 / dmc34-040、
dmrp06-071 は dmr08-043（identity 実測で
canon はいずれも対象自身、aliases_for は
partial の source.aliases と一致、rejects に
独自行なし）。登録ブロッカーの確認:
rule_convert.split は dmc55-071 で
（['blocker', 'cannot_attack'], 条項文, []）＝
定型所有はキーワードのみ、dmrp06-071 で
None＝ツール側ブロッカーなし。

ラウンド492で2件とも新規登録済み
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
from tests.test_vocab_pilot458 import (  # noqa: E402
    FORM_A, FORM_B, LOOK_MOVE, NAME_A, NAME_B, SPELL_B,
    TEXT_A, TEXT_B)

CONVERTED = cardstore.converted_path(DATA)

ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "look_reorder"
CASES = (
    ("dmc55-071", FORM_A, NAME_A, TEXT_A, "T1273", "c55",
     ["dm13-039", "dmc34-040"], "クリーチャー"),
    ("dmrp06-071", FORM_B, NAME_B, TEXT_B, "T1274", "rp06",
     ["dmr08-043"], "呪文"),
)


def _reject_rows():
    return [json.loads(x) for x in
            (ROOT / "data/cards/raw/rejects.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]


def test_targets_registered():
    rows = _reject_rows()
    ids = {r["id"] for r in rows}
    fam = sorted(r["id"] for r in rows
                 if (r.get("gaps") or []) == [GAP])
    assert fam == []  # ラウンド492でファミリー完全解消
    for target, form, name, text, tid, product, aliases, \
            ctype in CASES:
        assert target not in ids  # 漏れ0
        c = find(CONVERTED, target)
        assert c is not None
        # 登録形 == 提出形（source 以外の全フィールド）
        assert {k: v for k, v in c.items()
                if k not in ("id", "source")} == form
        assert c["text"] == text  # text は公式全文
        assert not (c.get("source") or {}).get("unsupported")
        assert (c.get("source") or {}).get("aliases") == aliases
    # dmc55-071: abilities は trigger 1件ちょうど、
    # keywords [blocker, cannot_attack]
    ca = find(CONVERTED, "dmc55-071")
    assert ca["abilities"] == FORM_A["abilities"]
    assert [a["kind"] for a in ca["abilities"]] == ["trigger"]
    assert ca["keywords"] == ["blocker", "cannot_attack"]
    # dmrp06-071: spell は op 2件ちょうど、resolve_to: hand
    # 保持、keywords は付かない
    cb = find(CONVERTED, "dmrp06-071")
    assert cb["spell"] == SPELL_B
    assert len(cb["spell"]) == 2
    assert cb["resolve_to"] == "hand"
    assert not cb.get("keywords")


def test_alias_and_canon():
    rows = _reject_rows()
    ids = {r["id"] for r in rows}
    for target, form, name, text, tid, product, aliases, \
            ctype in CASES:
        assert canon_id(target) == target
        assert aliases_for(name, target) == aliases
        # real 系・proto には未登録（登録先は converted のみ）
        for f in ("data/cards/real.yaml",
                  "data/cards/real_akashic.yaml",
                  "data/cards/real_vocab.yaml",
                  "data/cards/real_zone.yaml"):
            assert find(str(ROOT / f), target) is None, f
        assert find(str(PROTO), target) is None
        assert find(CONVERTED, target) is not None
        for alias in aliases:
            assert canon_id(alias) == target
            assert alias not in ids  # alias に独自行なし
            assert find(CONVERTED, alias) is None
    assert rows  # rejects は読めている


def test_submit_forms_parse_and_match_proto():
    for target, form, name, text, tid, product, aliases, \
            ctype in CASES:
        d = parse_card(copy.deepcopy({"id": target, **form}),
                       TABLES)
        proto = proto_card(tid)
        for k in ("name", "types", "civs", "cost", "mana",
                  "text"):
            assert proto[k] == form[k], (tid, k)
        for k in ("power", "races", "keywords", "abilities",
                  "resolve_to", "spell"):
            assert proto.get(k) == form.get(k), (tid, k)
    # 書かれた形の照合
    assert FORM_A["abilities"][0]["effect"] == LOOK_MOVE
    assert FORM_B["spell"] == SPELL_B
    assert FORM_B["resolve_to"] == "hand"
    db = parse_card(copy.deepcopy(
        {"id": "dmrp06-071", **FORM_B}), TABLES)
    assert db.spell == SPELL_B
    assert db.resolve_to == "hand"


def test_official_row_consistency():
    for target, form, name, text, tid, product, aliases, \
            ctype in CASES:
        rows = [json.loads(x) for x in
                (ROOT / f"data/cards/raw/by_product/{product}.jsonl")
                .read_text(encoding="utf-8").splitlines()
                if x.strip()]
        off = next(r for r in rows if r["id"] == target)
        assert off["name"] == name
        assert off["text"] == text
        assert int(off["cost"]) == form["cost"]
        assert off["card_type"] == ctype
        assert "好きな順序で" in off["text"]
