"""語彙パイロット第451弾（cards 側）:
shield_grant — 対象は pure 3件全件:
dmx11-003 ガイアール・ディエス /
dmx18-024 純白の翼 キグナシオン /
dmx19-s38 仰天無双 鬼セブン「勝」。

提出形はいずれも partial の骨格（text は公式全文、
keywords 完備、abilities は無し）に第451弾の確立形
abilities を足し、unsupported を外したもの
＝ドリフト（追加語彙なし）:
- dmx11-003: static {affects: {zone: shield,
  owner: you, filter: {civs: [fire], races:
  [ハンター], cost_le: 5}}, mod: {grant:
  [s_trigger]}} 1件のみ。**補完あり: abilities のみ**
- dmx18-024: trigger {when: {event: move,
  to: graveyard, reason: destroy, subject: self},
  if: {is_turn: opp}, effect: [modify {select:
  {zone: shield, owner: you, count: all}, mod:
  {grant: [s_trigger]}, dynamic: true, duration:
  end_of_turn}]} 1件のみ。**補完あり: abilities のみ**
- dmx19-s38: static {affects: {zone: shield,
  owner: you, filter: {types: [creature],
  cost_ge: 7}}, mod: {grant: [s_trigger]}} ＋
  trigger {when: {event: attack, subject: self},
  effect: [may [choose {select: {zone: shield,
  owner: you, chooser: opp, count: 1}, as: s},
  move {select: {ref: s, count: all}, to: hand,
  reason: break}]]} の2件。**補完あり: abilities のみ**

alias: dmx11-003 は promoy10-033、dmx18-024 は
dmr12-021 / dmr12-021m、dmx19-s38 は dmr07-s04
（identity 実測で canon はいずれも対象自身、
aliases_for はこのとおり、rejects に独自行なし＝
ラウンドで source.aliases に入る）。
登録ブロッカーの確認: rule_convert.split（対象行）
はいずれも（定型キーワード, 本 gap の条項文, []）を
返し、ツール側の定型所有はキーワードのみ
＝ブロッカーなし。

ラウンド485で3件とも登録済み（reopen の出力は
対象3件ちょうど、登録形は提出形と完全一致
〔source 以外の全フィールド〕、abilities は
dmx11-003 が static 1件・dmx18-024 が trigger 1件・
dmx19-s38 が2件〔static → trigger の順〕、alias は
source.aliases に入った、ファミリー完全解消）。
本ファイルは登録形に書き換え済み。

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
from tests.test_vocab_pilot451 import (  # noqa: E402
    FORM_A, FORM_B, FORM_C, NAME_A, NAME_B, NAME_C,
    STATIC_A, STATIC_C, TEXT_A, TEXT_B, TEXT_C,
    TRIGGER_B, TRIGGER_C)

CONVERTED = cardstore.converted_path(DATA)

ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "shield_grant"
CASES = (
    ("dmx11-003", FORM_A, NAME_A, TEXT_A, "T1243",
     ["promoy10-033"], "x11",
     [STATIC_A], ["speed_attacker", "double_breaker"]),
    ("dmx18-024", FORM_B, NAME_B, TEXT_B, "T1244",
     ["dmr12-021", "dmr12-021m"], "x18",
     [TRIGGER_B], ["blocker", "cannot_attack_player"]),
    ("dmx19-s38", FORM_C, NAME_C, TEXT_C, "T1245",
     ["dmr07-s04"], "x19",
     [STATIC_C, TRIGGER_C], ["double_breaker"]),
)


def _reject_rows():
    return [json.loads(x) for x in
            (ROOT / "data/cards/raw/rejects.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]


def test_targets_registered():
    rows = _reject_rows()
    mine = {r["id"]: r for r in rows}
    # ラウンド485で登録済み: ファミリーは完全解消
    fam = sorted(r["id"] for r in rows
                 if (r.get("gaps") or []) == [GAP])
    assert fam == []
    for target, form, name, text, tid, aliases, product, \
            abilities, keywords in CASES:
        assert target not in mine
        c = find(CONVERTED, target)
        assert c is not None
        # 登録形 == 提出形（source 以外の全フィールド）
        assert {k: v for k, v in c.items() if k != "source"} == form
        assert c["abilities"] == abilities
        assert c["keywords"] == keywords
        assert c["text"] == text  # text は公式全文
        assert not (c.get("source") or {}).get("unsupported")
        # alias は source.aliases に入る（独自行は作られない）
        assert (c.get("source") or {}).get("aliases") == aliases


def test_alias_and_canon():
    rows = _reject_rows()
    ids = {r["id"] for r in rows}
    for target, form, name, text, tid, aliases, product, \
            abilities, keywords in CASES:
        assert canon_id(target) == target
        assert aliases_for(name, target) == aliases
        for a in aliases:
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
            abilities, keywords in CASES:
        submit = {"id": target, **form}
        d = parse_card(copy.deepcopy(submit), TABLES)
        assert d.name == name
        for ab in abilities:
            assert ab in d.abilities, (target, ab)
        proto = proto_card(tid)
        for k in ("name", "types", "civs", "cost", "power",
                  "races", "mana", "text", "keywords", "abilities"):
            assert proto[k] == form[k], (target, k)


def test_official_row_consistency():
    for target, form, name, text, tid, aliases, product, \
            abilities, keywords in CASES:
        rows = [json.loads(x) for x in
                (ROOT / f"data/cards/raw/by_product/{product}.jsonl")
                .read_text(encoding="utf-8").splitlines() if x.strip()]
        off = next(r for r in rows if r["id"] == target)
        assert off["name"] == name
        assert off["card_type"] == "クリーチャー"
        assert int(off["cost"]) == form["cost"]
        assert int(off["power"]) == form["power"]
        assert int(off["mana"]) == form["mana"]
        assert off["text"] == text
