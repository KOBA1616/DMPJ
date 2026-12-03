"""語彙パイロット第459弾（cards 側）:
turn_wide_attack_restriction — 対象は pure 2件全件:
dmr09-037 高飛車姫プリン /
dm26ex4-cho033 終止の時計 ザ・ミュート。

「そのターン、相手（の他の）クリーチャーは
攻撃できない」は、登録済み dm26ex3-045
（スローリー・チェーン）と同名カードの登録済み
dm26sd1-f007 が使う modify {mod: {deny:
[attack_player, attack_creature]}, duration:
end_of_turn} の確立形で表せる＝ドリフト
（追加語彙なし）。

提出形:
- dmr09-037 は trigger {when: {event: attack,
  subject: {owner: opp}}, effect: [modify
  {select: {..., exclude: {ref: subject}},
  mod: {deny: [...]}, duration: end_of_turn}]}
  1件。**補完あり: text（公式全文。partial は
  断片のみ）＋abilities（partial に無し）**。
- dm26ex4-cho033 は partial の骨格（text 公式
  全文、keywords [s_trigger_plus]、ドロー誘発
  構築済み）に stp: true の制限誘発を先頭へ
  挿入したもの。**補完あり: abilities のみ**。
  書かれた abilities は trigger 2件ちょうど
  （パース後は s_trigger_plus の static が
  先行して3件になる。照合は書かれた形で）。

alias: dmr09-037 は dmr09-037m / promoy12-069
（rejects に独自行なし）。dm26ex4-cho033 は
identity 実測で13件（dm23rp2-015 ほか）で、
うち dm26sd1-f007 は同名カードの登録済み
canon 自身 — cho033 はその source.aliases に
含まれず、canon は対象自身（別バージョンと
して独立）。登録ブロッカーの確認:
rule_convert.split は dmr09-037 で None、
dm26ex4-cho033 で（['s_trigger_plus'], 条項文,
[]）＝定型所有はキーワードのみ＝ツール側
ブロッカーなし。

ラウンド493で2件とも新規登録済み
（ファミリー完全解消）。本ファイルは登録形の
固定に書き換えた。alias 競合の扱い: validate
（convert_cards.validate）は aliases_for の
13件をそのまま source.aliases に付ける標準
機構で、登録済み id が alias に含まれる状態は
converted 内に既存先例が多数ある（AliasDict は
実キーである alias を引かないため、f007 自身の
解決は従来どおり）。よって cho033 は alias を
除かずに登録し、f007 は独立エントリのまま
無変更で残ることを本ファイルで固定する。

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
from tests.test_vocab_pilot459 import (  # noqa: E402
    FORM_A, FORM_B, NAME_A, NAME_B, TEXT_A, TEXT_B,
    TRIGGER_A, TRIGGER_B_DRAW, TRIGGER_B_RESTRICT)

CONVERTED = cardstore.converted_path(DATA)

ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "turn_wide_attack_restriction"
ALIASES_A = ["dmr09-037m", "promoy12-069"]
ALIASES_B = ["dm23rp2-015", "dm23rp2-13a", "dm23rp2-15b",
             "dm23rp2x-015", "dm23rp2x-13a", "dm23rp2x-15b",
             "dm25ex3-td20", "dm26rp1-std003",
             "dm26rp1-stdchosec003", "dm26rp1-stdsec003",
             "dm26sd1-f007", "dmart17-003", "promoy22-081"]
CASES = (
    ("dmr09-037", FORM_A, NAME_A, TEXT_A, "T1275", "r09",
     ALIASES_A),
    ("dm26ex4-cho033", FORM_B, NAME_B, TEXT_B, "T1276",
     "26ex4", ALIASES_B),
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
    assert fam == []  # ラウンド493でファミリー完全解消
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
        assert (c.get("source") or {}).get("aliases") == aliases
    # dmr09-037: 書かれた形で abilities は trigger
    # 1件ちょうど、keywords は付かない
    ca = find(CONVERTED, "dmr09-037")
    assert ca["abilities"] == [TRIGGER_A]
    assert not ca.get("keywords")
    # dm26ex4-cho033: 書かれた形で abilities は
    # trigger 2件ちょうど（制限→ドローの順）、
    # keywords [s_trigger_plus]。alias 13件には
    # 登録済み dm26sd1-f007 自身が含まれる
    cb = find(CONVERTED, "dm26ex4-cho033")
    assert cb["abilities"] == [TRIGGER_B_RESTRICT,
                               TRIGGER_B_DRAW]
    assert cb["keywords"] == ["s_trigger_plus"]
    assert "dm26sd1-f007" in \
        (cb.get("source") or {})["aliases"]


def test_alias_and_canon():
    rows = _reject_rows()
    ids = {r["id"] for r in rows}
    entries = _converted_entries()
    conv_ids = {c["id"] for c in entries}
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
        for alias in aliases:
            assert canon_id(alias) == target
            assert alias not in ids  # alias に独自行なし
    # dm26sd1-f007 は同名カードの登録済み canon 自身
    # として独立に残り、その source.aliases に
    # cho033 は含まれない（非対称のまま）。
    # cho033 側の alias に f007 が入っても、実キー
    # である f007 の解決は従来どおり f007 自身。
    f007 = next(c for c in entries if c["id"] == "dm26sd1-f007")
    assert "dm26ex4-cho033" not in \
        ((f007.get("source") or {}).get("aliases") or [])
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
    assert FORM_A["abilities"] == [TRIGGER_A]
    assert FORM_B["abilities"] == [TRIGGER_B_RESTRICT,
                                    TRIGGER_B_DRAW]
    assert FORM_B["keywords"] == ["s_trigger_plus"]


def test_official_row_consistency():
    for target, form, name, text, tid, product, aliases \
            in CASES:
        rows = [json.loads(x) for x in
                (ROOT / f"data/cards/raw/by_product/{product}.jsonl")
                .read_text(encoding="utf-8").splitlines()
                if x.strip()]
        off = next(r for r in rows if r["id"] == target)
        # 26ex4 の公式 name は収録情報の接尾辞つき
        assert off["name"] == name or \
            off["name"].startswith(name + "(")
        assert off["text"] == text
        assert int(off["cost"]) == form["cost"]
        assert off["card_type"] == "クリーチャー"
        assert "攻撃できない" in off["text"]
