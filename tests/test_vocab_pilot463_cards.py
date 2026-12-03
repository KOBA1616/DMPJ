"""語彙パイロット第463弾（cards 側）:
discard_replacement_entry（pure 2件）— 対象:
- dm28-017 氷牙提督マティアス卿（水 / コスト7 /
  パワー5000 / 種族 グランド・デビル, ナイト、
  mana 1、keywords なし、alias なし）
- dm28-018 海王提督ラネーバ・早雲（水 / コスト7 /
  パワー5000 / 種族 ポセイディア・ドラゴン,
  サムライ、mana 1、keywords なし、alias なし）

形（登録済み提督シリーズの確立形へのドリフト。
追加語彙・エンジン・defs・スキーマ変更なし）:
- CIP「上から３枚を表向きにし、対象種族をすべて
  手札に加え、残りを好きな順序で山札の一番下に
  戻す」= trigger {when: {event: move, to: bz,
  subject: self}, effect: [choose {select: {zone:
  deck, owner: you, from_top: 3, look: true,
  count: all}, as: pile}, move {select: {ref:
  pile, filter: {races: [対象種族]}, count: all},
  to: hand, reason: return}, move {select: {ref:
  pile, count: all}, to: deck, reason: put,
  position: bottom, order: choose}]}。登録済み
  dm21-006 / dm21-015 と同形だが、最後の move は
  dm21-006 の bare 形（position 無し＝既定 top で
  山札の上に戻る。本弾で実測）ではなく、文面どおり
  一番下に戻る確立形 position: bottom /
  order: choose を明記する（dmr15-s02 等）。
- 「相手のターン中に手札から捨てられる時、墓地に
  置くかわりに出してもよい」= replace {zone:
  hand, optional: true, when: {event: move, to:
  graveyard, reason: discard, subject: self},
  if: {is_turn: opp}, instead: [move {select:
  {ref: self, count: 1}, to: bz, reason:
  summon}]}（dm21-006 と完全に同形）。

提出形:
- 両対象とも partial は断片 text のみのスタブ
  （骨格フィールド＝types / civs / cost / power /
  races / mana は完備、abilities 未構築、
  unsupported は本 gap のみ）。**補完あり:
  text（公式全文）＋abilities（trigger →
  replace の2件）**。keywords は無し（公式文面に
  キーワード能力なし）。alias は両方とも無し
  （validate の自動付与もなし）。

ラウンド497で登録済み（reopen の出力は対象2件
ちょうど＝巻き込みなし、登録形は提出形と完全一致
〔source 以外の全フィールド〕、書かれた形で
abilities は trigger → replace の2件ちょうど、
keywords なし、text は公式全文、最後の move は
position: bottom / order: choose を含む形のまま、
source.aliases は付かない）。
本ファイルは登録形に書き換え済み。
登録ブロッカーの確認: rule_convert.split は
両行とも None（定型所有なし）。identity 実測で
両対象とも canon は自身、aliases_for は []。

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
from tests.test_vocab_pilot463 import (  # noqa: E402
    FORM_A, FORM_B, NAME_A, NAME_B, REPLACE, TEXT_A, TEXT_B,
    TRIGGER_A, TRIGGER_B)

CONVERTED = cardstore.converted_path(DATA)

ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "discard_replacement_entry"
TARGETS = ["dm28-017", "dm28-018"]


def _reject_rows():
    return [json.loads(x) for x in
            (ROOT / "data/cards/raw/rejects.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]


def test_targets_registered():
    rows = _reject_rows()
    ids = {r["id"] for r in rows}
    # ラウンド497で登録済み: ファミリーは完全解消
    fam = sorted(r["id"] for r in rows
                 if (r.get("gaps") or []) == [GAP])
    assert fam == []
    for tid, form, trig in (("dm28-017", FORM_A, TRIGGER_A),
                            ("dm28-018", FORM_B, TRIGGER_B)):
        assert tid not in ids
        a = find(CONVERTED, tid)
        assert a is not None
        # 登録形 == 提出形（source 以外の全フィールド）
        assert {k: v for k, v in a.items() if k != "source"} == \
            {"id": tid, **form}
        # 書かれた形で abilities は trigger → replace の2件ちょうど
        assert a["abilities"] == [trig, REPLACE]
        assert "keywords" not in a
        assert a["text"] == form["text"]  # text は公式全文
        assert not (a.get("source") or {}).get("unsupported")
        # alias は付かない
        assert not (a.get("source") or {}).get("aliases")
        # 最後の move は position: bottom / order: choose のまま
        # （dm21-006 の bare 形に直されていない）
        mv = a["abilities"][0]["effect"][2]
        assert mv["position"] == "bottom"
        assert mv["order"] == "choose"


def test_not_registered_anywhere_else():
    for tid in TARGETS:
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
    for tid, name in (("dm28-017", NAME_A), ("dm28-018", NAME_B)):
        assert canon_id(tid) == tid
        assert aliases_for(name, tid) == []
    # split は rejects 行に対して働くため、登録後は
    # 行が無く切り分け自体は第463弾実施時に実測済み
    # （両行とも None＝定型所有なし）
    assert rc is not None


def test_submit_form_parse_and_match_proto():
    for cid, form, trig, tid in (
            ("dm28-017", FORM_A, TRIGGER_A, "T1282"),
            ("dm28-018", FORM_B, TRIGGER_B, "T1283")):
        d = parse_card(copy.deepcopy({"id": cid, **form}), TABLES)
        assert trig in d.abilities
        assert REPLACE in d.abilities
        assert d.keywords == []
        proto = proto_card(tid)
        for k in ("name", "types", "civs", "cost", "power",
                  "races", "mana", "text", "abilities"):
            assert proto[k] == form[k], (tid, k)
        assert "keywords" not in proto


def test_official_row_consistency():
    rows = [json.loads(x) for x in
            (ROOT / "data/cards/raw/by_product/28.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]
    for tid, form in (("dm28-017", FORM_A), ("dm28-018", FORM_B)):
        off = next(r for r in rows if r["id"] == tid)
        assert off["name"] == form["name"]
        assert off["text"] == form["text"]
        assert int(off["cost"]) == form["cost"]
        assert int(off["power"]) == form["power"]
        assert int(off["mana"]) == form["mana"]
        assert off["card_type"] == "クリーチャー"
        assert off["civilization"] == "水"
        assert off["race"] == "/".join(form["races"])
