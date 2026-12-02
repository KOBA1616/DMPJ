"""語彙パイロット第448弾（cards 側）:
end_of_attack_effect — 対象は dm25ex2-094
鬼星の絆 ウコン丸＆サコン丸（pure 1件）。
新ツリーで再実施（旧系統の第449弾 cards と同一内容を
現行エンジンで再検証）。

提出形は partial の骨格（名称・文明・コスト3・
パワー4000・種族・マナ1、keywords [blocker]）に
公式全文の text と確立形の abilities を足し、
unsupported を外したもの:
- trigger {event: attack, subject: self,
  if: {not: {exists: {zone: bz, owner: you,
  filter: {types: [tamaseed]}}}} → delayed_trigger
  {when: {event: attack_end, subject: self},
  duration: during_attack, effect: [destroy {ref: self}]}
  （第319弾形＋タマシード不在の if。if の形は
  登録済み dmrp21-072 と同一）
- trigger {event: block, subject: self, if: 同上}
  → delayed_trigger {when: {event: attack_end,
  target: self}, duration: during_attack,
  effect: [destroy {ref: self}]}（第319弾形）
- static {affects: {owner: you, zone: hand,
  filter: {types: [creature], race_has: デモニオ}},
  mod: {cost: -1}}（登録済み dm24bd2-016 と同文の
  軽減。ただし下限0はエンジン既定のため cost_min
  は付けない＝第346弾の確立形）
＝ドリフト（追加語彙なし）。

**補完あり: abilities のみ**（partial の text は
既に公式全文と同一のため text の補完は無い）。

alias は dmrp22-060 / promoy21-018（identity 実測で
canon_id は対象自身、aliases_for はこの2件と一致。
rejects に独自行は無い）。登録ブロッカーの確認:
rule_convert.split（対象行）は (['blocker'], 条項
テキスト, []) を返し、定型所有はキーワードのみで
part[2] の能力所有は空＝二重付着ブロッカー無し
（新ツリーで再実測）。
ラウンド482で登録済み（reopen の出力は対象1件
ちょうど、登録形は提出形と完全一致〔source
以外の全フィールド〕、alias は source.aliases に
validate が自動付与）。本ファイルは登録形に
書き換え済み。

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
from tests.test_vocab_pilot448 import FORM, NAME, TEXT  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)

ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "end_of_attack_effect"
TARGET = "dm25ex2-094"
ALIASES = ["dmrp22-060", "promoy21-018"]

SUBMIT = {"id": TARGET, **FORM}


def _reject_rows():
    return [json.loads(x) for x in
            (ROOT / "data/cards/raw/rejects.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]


def test_target_registered_and_family_cleared():
    rows = _reject_rows()
    mine = {r["id"]: r for r in rows}
    # ラウンド482で登録済み: 対象行は rejects から解消
    assert TARGET not in mine
    # ファミリー完全解消（pure 1件のみだった）
    fam = sorted(r["id"] for r in rows if GAP in (r.get("gaps") or []))
    assert fam == []
    # 登録形 == 提出形（source 以外の全フィールド）
    c = find(CONVERTED, TARGET)
    assert c is not None
    assert {k: v for k, v in c.items() if k != "source"} == SUBMIT
    # abilities は書かれた形で3件ちょうど
    # （trigger 2件＋static 1件。parse 時に blocker が
    # static へ展開されるのは展開後の数え方）
    assert [a["kind"] for a in c["abilities"]] == \
        ["trigger", "trigger", "static"]
    assert c["keywords"] == ["blocker"]
    assert c["text"] == TEXT  # text は公式全文
    assert not (c.get("source") or {}).get("unsupported")
    # alias は source.aliases にのみ入る
    assert sorted((c.get("source") or {}).get("aliases") or []) == ALIASES


def test_alias_canon_and_unregistered():
    assert canon_id(TARGET) == TARGET
    assert aliases_for(NAME, TARGET) == ALIASES
    for a in ALIASES:
        assert canon_id(a) == TARGET
    # alias に rejects の独自行は無い
    ids = {r["id"] for r in _reject_rows()}
    assert not (set(ALIASES) & ids)
    # real 系のいずれにも未登録（登録先は converted のみ）
    for f in ("data/cards/real.yaml", "data/cards/real_akashic.yaml",
              "data/cards/real_vocab.yaml", "data/cards/real_zone.yaml"):
        assert find(str(ROOT / f), TARGET) is None, f
        for a in ALIASES:
            assert find(str(ROOT / f), a) is None, (f, a)
    # alias は converted の独立エントリにはならない
    for a in ALIASES:
        assert find(CONVERTED, a) is None
    # proto には対象 id のカードは無い（T1239 は型カード）
    assert find(str(PROTO), TARGET) is None


def test_submit_form_parse_and_match_proto():
    d = parse_card(copy.deepcopy(SUBMIT), TABLES)
    assert d.name == NAME and d.power == 4000
    # blocker キーワードは parse 時に static 1件へ展開される
    # ため、展開後の abilities は確立形3件＋展開1件＝4件
    assert len(d.abilities) == 4
    assert {"kind": "static", "affects": "self",
            "mod": {"allow": ["block"]},
            "keyword": "blocker"} in d.abilities
    proto = proto_card("T1239")
    for k in ("name", "types", "civs", "cost", "power", "races",
              "mana", "text", "keywords", "abilities"):
        assert proto[k] == SUBMIT[k], k


def test_official_row_consistency():
    rows = [json.loads(x) for x in
            (ROOT / "data/cards/raw/by_product/25ex2.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]
    off = next(r for r in rows if r["id"] == TARGET)
    assert off["name"] == NAME
    assert off["card_type"] == "クリーチャー"
    assert off["civilization"] == "闇"
    assert int(off["cost"]) == 3
    assert int(off["power"]) == 4000
    assert off["race"] == "デモニオ/鬼レクスターズ"
    assert int(off["mana"]) == 1
    assert off["text"] == TEXT
