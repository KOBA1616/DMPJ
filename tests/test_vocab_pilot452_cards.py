"""語彙パイロット第452弾（cards 側）:
opponent_summon_limit_per_turn — 対象は pure 2件全件:
dm23rp1-027 星姫械 マリハダル / レプリカ・オークション /
dmbd15-be8 無双の縛り 達閃 / パシフィック・スパーク。

新規語彙は static キー enter_limit {count} のみ
（第261弾 cast_limit の対。defs 検証＋エンジンの
読み取り＋schema 再生成）。提出形:
- dm23rp1-027: partial はクリーチャー面の骨格のみ
  （光 / コスト2 / パワー2000 / 種族 メカ・デル・ステラ、
  mana 1、text は条項のみ、faces・abilities 無し）。
  **補完あり: faces（両面の構築）＋text（両面の公式
  全文）＋abilities**。クリーチャー面は static
  {enter_limit: {count: 2}} 1件、呪文面
  レプリカ・オークション（光/コスト5）は既存 op の
  spell（choose look pile → choose 1 → move to shield
  reason: charge → move to deck reason: put,
  order: choose）。
- dmbd15-be8: partial は faces 構築済み（クリーチャー面
  keywords [blocker, last_burst]、呪文面 spell
  構築済み、text は両面の公式全文）。
  **補完あり: abilities のみ**（クリーチャー面に
  static {enter_limit: {count: 1}} 1件）。

alias: dm23rp1-027 は無し。dmbd15-be8 は
dmbd15-se5 / dmex13-s05 / dmrp07-s01（identity 実測で
canon は対象自身、aliases_for は結合名で上記のとおり、
rejects に独自行なし＝ラウンドで source.aliases に入る）。
登録ブロッカーの確認: rule_convert.split（対象行）は
いずれも None（定型所有なし）＝ブロッカーなし。

ラウンド486で2件とも登録済み（reopen の出力は
対象2件ちょうど、登録形は提出形と完全一致
〔source 以外の全フィールド〕、クリーチャー面の
書かれた abilities は両件とも static 1件ちょうど、
dmbd15-be8 の alias 3件は source.aliases に入った、
ファミリー完全解消）。本ファイルは登録形に書き換え済み。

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
from tests.test_vocab_pilot452 import (  # noqa: E402
    FORM_A, FORM_B, NAME_A, NAME_B, SPELL_A, SPELL_B,
    STATIC_A, STATIC_B, TEXT_A, TEXT_B)

CONVERTED = cardstore.converted_path(DATA)

ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "opponent_summon_limit_per_turn"
CASES = (
    ("dm23rp1-027", FORM_A, NAME_A, TEXT_A, "T1253",
     [], "23rp1", [STATIC_A]),
    ("dmbd15-be8", FORM_B, NAME_B, TEXT_B, "T1254",
     ["dmbd15-se5", "dmex13-s05", "dmrp07-s01"], "bd15",
     [STATIC_B]),
)


def _reject_rows():
    return [json.loads(x) for x in
            (ROOT / "data/cards/raw/rejects.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]


def test_targets_registered():
    rows = _reject_rows()
    mine = {r["id"]: r for r in rows}
    # ラウンド486で登録済み: ファミリーは完全解消
    fam = sorted(r["id"] for r in rows
                 if (r.get("gaps") or []) == [GAP])
    assert fam == []
    for target, form, name, text, tid, aliases, product, \
            abilities in CASES:
        assert target not in mine
        c = find(CONVERTED, target)
        assert c is not None
        # 登録形 == 提出形（source 以外の全フィールド）
        assert {k: v for k, v in c.items() if k != "source"} == form
        # クリーチャー面の書かれた abilities は static 1件ちょうど
        assert c["faces"][0]["abilities"] == abilities
        assert c["text"] == text  # text は両面の公式全文
        assert not (c.get("source") or {}).get("unsupported")
        # alias は source.aliases に入る（独自行は作られない）
        assert ((c.get("source") or {}).get("aliases") or []) == aliases
    # dmbd15-be8 のクリーチャー面 keywords
    cb = find(CONVERTED, "dmbd15-be8")
    assert cb["faces"][0]["keywords"] == ["blocker", "last_burst"]


def test_alias_and_canon():
    rows = _reject_rows()
    ids = {r["id"] for r in rows}
    for target, form, name, text, tid, aliases, product, \
            abilities in CASES:
        assert canon_id(target) == target
        assert aliases_for(name, target) == aliases
        for a in aliases:
            assert canon_id(a) == target
            assert a not in ids  # alias に独自行は無い
        # real 系・proto のいずれにも未登録（登録先は converted のみ）
        for f in ("data/cards/real.yaml",
                  "data/cards/real_akashic.yaml",
                  "data/cards/real_vocab.yaml",
                  "data/cards/real_zone.yaml"):
            assert find(str(ROOT / f), target) is None, f
            for a in aliases:
                assert find(str(ROOT / f), a) is None, (f, a)
        assert find(str(PROTO), target) is None
        for a in aliases:
            assert find(CONVERTED, a) is None, a


def test_submit_forms_parse_and_match_proto():
    for target, form, name, text, tid, aliases, product, \
            abilities in CASES:
        submit = {"id": target, **form}
        d = parse_card(copy.deepcopy(submit), TABLES)
        for ab in abilities:
            assert ab in d.faces[0].abilities, (target, ab)
        assert d.faces[1].spell == form["faces"][1]["spell"]
        proto = proto_card(tid)
        for k in ("name", "mana", "text", "faces"):
            assert proto[k] == form[k], (target, k)


def test_official_row_consistency():
    for target, form, name, text, tid, aliases, product, \
            abilities in CASES:
        rows = [json.loads(x) for x in
                (ROOT / f"data/cards/raw/by_product/{product}.jsonl")
                .read_text(encoding="utf-8").splitlines() if x.strip()]
        off = next(r for r in rows if r["id"] == target)
        assert off["name"] == name
        f0, f1 = off["faces"]
        g0, g1 = form["faces"]
        assert f0["name"] == g0["name"] and f1["name"] == g1["name"]
        assert int(f0["cost"]) == g0["cost"]
        assert int(f0["power"]) == g0["power"]
        assert int(f1["cost"]) == g1["cost"]
        # 制限条項はクリーチャー面の公式全文に含まれる
        assert "出せない" in f0["text"]
