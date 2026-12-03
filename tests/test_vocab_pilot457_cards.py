"""語彙パイロット第457弾（cards 側）:
leave_bz_replacement_vs_opponent_spells — 対象は
pure 2件全件:
dm17-013 ギガデウス /
dm17-s02 悪魔神ゲドラ。

「相手の呪文の効果でこのクリーチャーがバトル
ゾーンから離れる時、バトルゾーンから離れずに
とどまる」は第230弾で追加された mod no_leave の
辞書キー by_opp_spell（基盤B1の効果帰属 by /
cause_kind で照合）の確立形
static {affects: self, mod: {no_leave:
{by_opp_spell: true}}} で表せる＝ドリフト
（追加語彙なし）。第230弾の proto T617 は同文面、
ラウンド266で同文面の実カード5件が登録済み。
rejects 側の partial の notes（「原因で絞る置換が
書けない」）は第230弾以前の古い記録。

提出形はいずれも partial の骨格（text 公式全文、
dm17-s02 は evolve_from・keywords 完備）に
static 1件を足し、unsupported を外したもの。

**補完あり: 両件とも abilities のみ**
（text・keywords・evolve_from の補完なし）。

alias: dm17-013 は promoy4-035（identity 実測で
canon は対象自身、aliases_for はこの1件で partial
の source.aliases と一致、rejects に独自行なし）。
dm17-s02 は alias 無し（canon は対象自身）。
登録ブロッカーの確認: rule_convert.split は
dm17-013 で None、dm17-s02 で（['double_breaker'],
条項文, []）を返し、定型所有はキーワードのみ＝
ツール側ブロッカーなし。

ラウンド491で2件とも新規登録済み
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
from tests.test_vocab_pilot457 import (  # noqa: E402
    FORM_A, FORM_B, NAME_A, NAME_B, STATIC, TEXT_A, TEXT_B)

CONVERTED = cardstore.converted_path(DATA)

ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "leave_bz_replacement_vs_opponent_spells"
CASES = (
    ("dm17-013", FORM_A, NAME_A, TEXT_A, "T1271", "17",
     ["promoy4-035"], "クリーチャー"),
    ("dm17-s02", FORM_B, NAME_B, TEXT_B, "T1272", "17",
     [], "進化クリーチャー"),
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
    assert fam == []  # ラウンド491でファミリー完全解消
    for target, form, name, text, tid, product, aliases, ctype in CASES:
        assert target not in ids  # 漏れ0
        c = find(CONVERTED, target)
        assert c is not None
        # 登録形 == 提出形（source 以外の全フィールド）
        assert {k: v for k, v in c.items()
                if k not in ("id", "source")} == form
        # 書かれた形の abilities は static 1件ちょうど
        assert c["abilities"] == [STATIC]
        assert c["text"] == text  # text は公式全文
        assert not (c.get("source") or {}).get("unsupported")
        assert (c.get("source") or {}).get("aliases") == (
            aliases or None)
    # dm17-013 は keywords が付かない
    assert not find(CONVERTED, "dm17-013").get("keywords")
    # dm17-s02 は keywords・evolve_from を保持
    cs02 = find(CONVERTED, "dm17-s02")
    assert cs02["keywords"] == ["double_breaker"]
    assert cs02["evolve_from"] == {"races": ["デーモン・コマンド"]}


def test_alias_and_canon():
    rows = _reject_rows()
    ids = {r["id"] for r in rows}
    for target, form, name, text, tid, product, aliases, ctype in CASES:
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
    for target, form, name, text, tid, product, aliases, ctype in CASES:
        submit = {"id": target, **form}
        d = parse_card(copy.deepcopy(submit), TABLES)
        # 書かれた形の abilities は static 1件ちょうど
        assert form["abilities"] == [STATIC]
        statics = [ab for ab in d.abilities
                   if ab["kind"] == "static"
                   and "no_leave" in ab.get("mod", {})]
        assert len(statics) == 1
        assert statics[0]["mod"] == {"no_leave": {"by_opp_spell": True}}
        proto = proto_card(tid)
        for k in ("name", "types", "civs", "cost", "power", "races",
                  "mana", "text", "abilities"):
            assert proto[k] == form[k], (tid, k)
        for k in ("keywords", "evolve_from"):
            assert proto.get(k) == form.get(k), (tid, k)


def test_official_row_consistency():
    for target, form, name, text, tid, product, aliases, ctype in CASES:
        rows = [json.loads(x) for x in
                (ROOT / f"data/cards/raw/by_product/{product}.jsonl")
                .read_text(encoding="utf-8").splitlines() if x.strip()]
        off = next(r for r in rows if r["id"] == target)
        assert off["name"] == name
        assert off["text"] == text
        assert int(off["cost"]) == form["cost"]
        assert off["card_type"] == ctype
        assert "相手の呪文の効果で" in off["text"]
