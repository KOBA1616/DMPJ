"""語彙パイロット第456弾（cards 側）:
race_declaration — 対象は pure 2件全件:
dmx08-009 トラップ・コミューン /
dmx11-082 ハイドロ・コミューン。

「種族をひとつ選ぶ」は第136弾の確立形
op choose_race {as: kind} で表せ、選んだ種族は
filter の races: {race: kind} で参照する。
「好きな数」は select の count: any、「その数
以下」は束縛変数の長さ {var: mine} を count 式に
した select ＋ up_to: true。部品はすべて登録済みの
確立形＝ドリフト（追加語彙なし）。rejects 側の
partial の notes（「種族の宣言を表す語彙が無い」）
は第136弾以前の古い記録。

提出形はいずれも partial の骨格（text 公式全文、
keywords [s_trigger] 完備）に spell の op 列を
足し、unsupported を外したもの:
- dmx08-009: [choose_race {as: kind},
  choose {bz/you, filter {types: [creature],
  races: {race: kind}}, count: any, as: mine},
  destroy {ref: mine, count: all},
  choose {bz/opp, filter {types: [creature]},
  count: {var: mine}, up_to: true, as: theirs},
  destroy {ref: theirs, count: all}]
- dmx11-082: 破壊の代わりに move {to: hand,
  reason: return} で持ち主の手札に戻す同型。

**補完あり: 両件とも spell のみ**
（text・keywords の補完なし。partial に spell
キー自体が無い）。

alias: dmx08-009 は dm19-028、dmx11-082 は
dm19-052（identity 実測で canon はいずれも対象
自身、aliases_for はこの1件ずつで partial の
source.aliases と一致、rejects に独自行なし）。
登録ブロッカーの確認: rule_convert.split（対象行）
はいずれも（['s_trigger'], 本 gap の条項文, []）を
返し、定型所有はキーワードのみ＝ツール側
ブロッカーなし。

ラウンド490で dmx08-009 は新規登録済み
（ファミリー完全解消）。**dmx11-082 は real.yaml
に手変換済み**のため、converted へ二重登録せず
（ラウンド200の Fiona 教訓）、ラウンド330の先例
（dmx19-s06）どおり reject 行の除去のみの
**stale 解消**として扱った。本ファイルは登録形＋
stale 解消の disposition の固定に書き換えた。
FORM_B は表現可能性の検証用で、提出はしていない。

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
from tests.test_vocab_pilot456 import (  # noqa: E402
    FORM_A, FORM_B, NAME_A, NAME_B, SPELL_A, SPELL_B,
    TEXT_A, TEXT_B, _parsed)

CONVERTED = cardstore.converted_path(DATA)

ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "race_declaration"
CASES = (
    ("dmx08-009", FORM_A, NAME_A, TEXT_A, "T1269", "x08",
     SPELL_A, "dm19-028"),
    ("dmx11-082", FORM_B, NAME_B, TEXT_B, "T1270", "x11",
     SPELL_B, "dm19-052"),
)


def _reject_rows():
    return [json.loads(x) for x in
            (ROOT / "data/cards/raw/rejects.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]


def test_targets_registered_and_stale_resolved():
    rows = _reject_rows()
    ids = {r["id"] for r in rows}
    # ラウンド490で処理済み: ファミリーは完全解消
    fam = sorted(r["id"] for r in rows
                 if (r.get("gaps") or []) == [GAP])
    assert fam == []
    # dmx08-009: 新規登録。登録形 == 提出形（source 以外）
    assert "dmx08-009" not in ids
    c = find(CONVERTED, "dmx08-009")
    assert c is not None
    assert {k: v for k, v in c.items() if k != "source"} == FORM_A
    # spell は書かれた形で op 5件ちょうど（destroy 2件含む）
    assert [o["op"] for o in c["spell"]] == [
        "choose_race", "choose", "destroy", "choose", "destroy"]
    assert c["keywords"] == ["s_trigger"]
    assert c["text"] == TEXT_A  # text は公式全文
    assert not (c.get("source") or {}).get("unsupported")
    assert (c.get("source") or {}).get("aliases") == ["dm19-028"]
    # dmx11-082: stale 解消。rejects にも converted にも無い
    assert "dmx11-082" not in ids
    assert find(CONVERTED, "dmx11-082") is None
    assert find(CONVERTED, "dm19-052") is None


def test_alias_and_canon():
    for target, form, name, text, tid, product, spell, alias in CASES:
        assert canon_id(target) == target
        assert aliases_for(name, target) == [alias]
        assert find(str(PROTO), target) is None
        for f in ("data/cards/real_akashic.yaml",
                  "data/cards/real_vocab.yaml",
                  "data/cards/real_zone.yaml"):
            assert find(str(ROOT / f), target) is None, f
            assert find(str(ROOT / f), alias) is None, f
    # dmx08-009 は real.yaml に無い（登録先は converted のみ）
    assert find(str(ROOT / "data/cards/real.yaml"),
                "dmx08-009") is None
    assert find(str(ROOT / "data/cards/real.yaml"),
                "dm19-028") is None
    assert find(CONVERTED, "dmx08-009") is not None
    # dmx11-082 は real.yaml に手変換済み（stale 解消の対象）。
    # real 側の形も choose_race ＋ {var: mine} の同型
    real = find(str(ROOT / "data/cards/real.yaml"), "dmx11-082")
    assert real is not None
    assert real["spell"][0] == {"op": "choose_race", "as": "kind"}
    assert real["spell"][2]["select"]["count"] == {"var": "mine"}


def test_submit_forms_parse_and_match_proto():
    for target, form, name, text, tid, product, spell, alias in CASES:
        submit = {"id": target, **form}
        d = parse_card(copy.deepcopy(submit), TABLES)
        assert d.spell == _parsed(spell), target
        proto = proto_card(tid)
        for k in ("name", "types", "civs", "cost", "mana", "text",
                  "keywords", "spell"):
            assert proto[k] == form[k], (tid, k)


def test_official_row_consistency():
    for target, form, name, text, tid, product, spell, alias in CASES:
        rows = [json.loads(x) for x in
                (ROOT / f"data/cards/raw/by_product/{product}.jsonl")
                .read_text(encoding="utf-8").splitlines() if x.strip()]
        off = next(r for r in rows if r["id"] == target)
        assert off["name"] == name
        assert off["text"] == text
        assert int(off["cost"]) == form["cost"]
        assert off["card_type"] == "呪文"
        assert "種族をひとつ選ぶ" in off["text"]
