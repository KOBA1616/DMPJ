"""語彙パイロット第465弾（cards 側）:
entering_replacement_dynamic_cost（pure 2件・
同一カード2版）— 対象:
- dm26ex4-cho027 PP-「P」（**正本**。自然 /
  コスト3 / パワー3000 / 種族 ハンター,
  エイリアン, テクノ・サムライ、mana 1、
  keywords なし。aliases_for は
  [dm25ex3-rp3006, dm25rp3-006, promoy25-116]）
- dm25ex3-rp3006 PP-「P」（alias 行。canon は
  dm26ex4-cho027、aliases_for は []。partial の
  source.aliases は [dm25rp3-006,
  promoy25-116]）

形（登録済み 26-s003 聖鎧亜キング・
アルカディアス / dm26sd1-i011 単騎連射
マグナムの出場置換へのドリフト。追加語彙・
エンジン・defs・スキーマ変更なし）:
- 「相手のマナゾーンにあるカードの枚数より
  コストが大きい相手のクリーチャーが出る時、
  相手はかわりにそのクリーチャーをマナゾーンに
  置く」= replace {when: {event: move, to: bz,
  subject: {owner: opp, filter: {types:
  [creature]}}}, if: {cmp: [{cost_of:
  event.subject}, '>', {count: {zone: mana,
  owner: opp}}]}, instead: [move {select:
  {ref: event.subject}, to: mana, reason:
  put}]}。partial の注記「cost_of が
  event.subject を引けない」は expr-event-ref
  基盤以前の古い記録（selectors._expr_refs は
  event.<キー> 参照に正式対応済み）。
- 超魂X の付与 trigger（相手ターン終わりに
  相手のタップクリーチャーが無ければ山札上
  2枚をマナに置いてもよく、マナから1枚手札に
  戻す）は partial で構築済みの形をそのまま
  使う（choukon: true）。
- 置換は任意ではないため optional は付けない
  （26-s003 と同じ）。

提出形:
- 両行とも partial は骨格完備（text は公式
  全文、trigger 構築済み、unsupported は本
  gap のみ）。**補完は abilities のみ**
  （replace を文面順どおり trigger の前に
  挿入し、書かれた形で2件）。keywords は
  無し（partial のまま）。

ラウンド499で登録済み（正本 dm26ex4-cho027 のみ
提出し、dm25ex3-rp3006 は alias 畳み込み。
+1新規 +1畳み込み → converted 10,458 /
rejects 1,849、ファミリー完全解消。登録形は
提出形と完全一致〔source 以外の全フィールド〕、
書かれた形で abilities は replace → trigger の
2件ちょうど・trigger の choukon: true 維持・
keywords なし、text は公式全文、source.aliases に
[dm25ex3-rp3006, dm25rp3-006, promoy25-116] が
入った）。dm25rp3-006 / promoy25-116 には
rejects の独自行は無い。本ファイルは登録形に
書き換え済み。
- 公式データの種族表記順は版で異なり、
  partial も版ごとの公式順に従う
  （25ex3: エイリアン/ハンター/テクノ・
  サムライ、26ex4: ハンター/エイリアン/
  テクノ・サムライ）。提出形は正本
  dm26ex4-cho027 の partial の順を使う。

登録ブロッカーの確認: rule_convert.split は
両行とも None（定型所有なし）。identity
実測は上記のとおり。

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
from tests.test_vocab_pilot465 import (  # noqa: E402
    FORM, NAME, REPLACE, TRIGGER)

CONVERTED = cardstore.converted_path(DATA)

ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "entering_replacement_dynamic_cost"
CANON = "dm26ex4-cho027"
ALIAS_ROW = "dm25ex3-rp3006"
TARGETS = [CANON, ALIAS_ROW]
ALIASES = ["dm25ex3-rp3006", "dm25rp3-006", "promoy25-116"]
CLAUSE = ("相手のマナゾーンにあるカードの枚数よりコストが"
          "大きい相手のクリーチャーが出る時、相手はかわりに"
          "そのクリーチャーをマナゾーンに置く。")


def _reject_rows():
    return [json.loads(x) for x in
            (ROOT / "data/cards/raw/rejects.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]


def test_targets_registered():
    rows = _reject_rows()
    ids = {r["id"] for r in rows}
    # ラウンド499で登録済み: ファミリーは完全解消
    fam = sorted(r["id"] for r in rows
                 if (r.get("gaps") or []) == [GAP])
    assert fam == []
    for tid in TARGETS:
        assert tid not in ids  # alias 行も畳み込みで消滅
    # 正本: 登録形 == 提出形、abilities は
    # replace → trigger の2件ちょうど
    a = find(CONVERTED, CANON)
    assert a is not None
    assert {k: v for k, v in a.items() if k != "source"} == \
        {"id": CANON, **FORM}
    assert a["abilities"] == [REPLACE, TRIGGER]
    assert a["abilities"][1]["choukon"] is True
    assert "optional" not in a["abilities"][0]
    assert "keywords" not in a
    assert a["text"] == FORM["text"]  # text は公式全文
    assert not (a.get("source") or {}).get("unsupported")
    # alias 3件は validate が source.aliases に自動付与
    assert (a.get("source") or {}).get("aliases") == ALIASES


def test_not_registered_anywhere_else():
    for tid in TARGETS + ["dm25rp3-006", "promoy25-116"]:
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
    assert canon_id(CANON) == CANON
    assert aliases_for(NAME, CANON) == ALIASES
    assert canon_id(ALIAS_ROW) == CANON
    assert aliases_for(NAME, ALIAS_ROW) == []
    # split は rejects 行に対して働くため、登録後は
    # 行が無く切り分け自体は第465弾実施時に実測済み
    # （両行とも None＝定型所有なし）
    assert rc is not None


def test_submit_form_parse_and_match_proto():
    d = parse_card(copy.deepcopy({"id": CANON, **FORM}), TABLES)
    assert REPLACE in d.abilities
    trigs = [a for a in d.abilities if a["kind"] == "trigger"]
    assert len(trigs) == 1 and trigs[0]["choukon"] is True
    assert d.keywords == []
    proto = proto_card("T1286")
    for k in ("name", "types", "civs", "cost", "power",
              "races", "mana", "text", "abilities"):
        assert proto[k] == FORM[k], ("T1286", k)
    assert "keywords" not in proto


def test_official_row_consistency():
    rows25 = [json.loads(x) for x in
              (ROOT / "data/cards/raw/by_product/25ex3.jsonl")
              .read_text(encoding="utf-8").splitlines() if x.strip()]
    off = next(r for r in rows25 if r["id"] == "dm25ex3-rp3006")
    assert off["name"] == FORM["name"]
    assert off["text"] == FORM["text"]
    assert int(off["cost"]) == FORM["cost"]
    assert int(off["power"]) == FORM["power"]
    assert int(off["mana"]) == FORM["mana"]
    assert off["card_type"] == "クリーチャー"
    assert off["civilization"] == "自然"
    assert off["race"] == "エイリアン/ハンター/テクノ・サムライ"
    rows26 = [json.loads(x) for x in
              (ROOT / "data/cards/raw/by_product/26ex4.jsonl")
              .read_text(encoding="utf-8").splitlines() if x.strip()]
    off = next(r for r in rows26 if r["id"] == "dm26ex4-cho027")
    assert off["name"] == "PP-「P」(DM26EX4 超27/超50)"
    assert off["text"] == FORM["text"]
    assert int(off["cost"]) == FORM["cost"]
    assert int(off["power"]) == FORM["power"]
    assert int(off["mana"]) == FORM["mana"]
    assert off["card_type"] == "クリーチャー"
    assert off["civilization"] == "自然"
    assert off["race"] == "/".join(FORM["races"])
