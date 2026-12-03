"""語彙パイロット第468弾（cards 側）: deck_out_win
（pure 2件）— 対象:
- dm26rp3-tr004 水上第九院 シャコガイル（水 /
  コスト9 / パワー13000 / 種族 ムートピア、
  mana 1、keywords [triple_breaker]）＝正本
- dm26sd1-p002f 水上第九院 シャコガイル＝ alias 行
  （canon は dm26rp3-tr004）

形（ドリフト。real.yaml 登録済み dmrp03-s03 の
確立形そのまま。追加語彙・エンジン・defs・
スキーマ変更なし）:
- 出た時: trigger {move to bz, self} →
  move {graveyard, owner you, count all} to deck
  ＋ shuffle。
- 相手のターンのはじめ: trigger {turn_start,
  player opp} → draw 5 ＋ discard {hand, 3, up_to}。
- 山札最後の1枚: replace {when {event draw,
  player you}, if {cmp [{count deck you}, ==, 1]},
  instead [win you]}。

ラウンド502で登録済み（新規登録1件＋alias
畳み込み1件、ファミリー完全解消。+1 →
converted 10,462 / rejects 1,843。登録形は
提出形と完全一致〔source 以外の全フィールド〕、
書かれた形で abilities 3件、source.aliases に
7件が入った）。reopen（deck_out_win）の出力は
対象2件ちょうどで、submit は正本1件のみ。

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
from tests.test_vocab_pilot468 import FORM  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)

ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "deck_out_win"
TARGET = "dm26rp3-tr004"
ALIAS_ROW = "dm26sd1-p002f"
ALIASES = ["dm23ex2-cho002", "dm23rp1-tr4", "dm26sd1-p002f",
           "dmex06-018", "dmrp03-s03", "dmrp18-a17", "dmrp18-b17"]


def _reject_rows():
    return [json.loads(x) for x in
            (ROOT / "data/cards/raw/rejects.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]


def _official(cid, product_file):
    rows = [json.loads(x) for x in
            (ROOT / "data/cards/raw/by_product" / product_file)
            .read_text(encoding="utf-8").splitlines() if x.strip()]
    return next(r for r in rows if r["id"] == cid)


def test_targets_registered():
    rows = _reject_rows()
    ids = {r["id"] for r in rows}
    fam = sorted(r["id"] for r in rows
                 if (r.get("gaps") or []) == [GAP])
    assert fam == []  # ファミリー完全解消
    assert TARGET not in ids and ALIAS_ROW not in ids  # 漏れ0
    a = find(CONVERTED, TARGET)
    assert a is not None
    assert {k: v for k, v in a.items() if k != "source"} == \
        {"id": TARGET, **FORM}
    assert a["abilities"] == FORM["abilities"]
    assert a["text"] == FORM["text"]  # text は公式全文
    assert not (a.get("source") or {}).get("unsupported")
    assert len(a["abilities"]) == 3
    assert (a.get("source") or {}).get("aliases") == ALIASES


def test_identity_not_stale():
    assert canon_id(TARGET) == TARGET
    assert canon_id(ALIAS_ROW) == TARGET
    assert aliases_for(FORM["name"], TARGET) == ALIASES


def test_not_registered_anywhere_else():
    for tid in (TARGET, ALIAS_ROW):
        for f in ("data/cards/real.yaml",
                  "data/cards/real_akashic.yaml",
                  "data/cards/real_vocab.yaml",
                  "data/cards/real_zone.yaml"):
            assert find(str(ROOT / f), tid) is None, (f, tid)
        assert find(str(PROTO), tid) is None


def test_submit_form_parse_and_match_proto():
    d = parse_card(copy.deepcopy(FORM), TABLES)
    # triple_breaker は static 1件に展開される（書かれた形は3件）
    assert len(d.abilities) == 4
    assert FORM["abilities"][0] in d.abilities
    assert FORM["abilities"][2] in d.abilities
    assert d.keywords == ["triple_breaker"]
    proto = proto_card("T1290")
    for k in ("name", "types", "civs", "cost", "power",
              "races", "mana", "text", "abilities"):
        assert proto[k] == FORM[k], k
    assert proto.get("keywords") == FORM.get("keywords")


def test_official_row_consistency():
    off = _official(TARGET, "26rp3.jsonl")
    assert off["text"].rstrip("\n") == FORM["text"]
    assert int(off["cost"]) == FORM["cost"]
    assert int(off["power"]) == FORM["power"]
    assert int(off["mana"]) == FORM["mana"]
    assert off["card_type"] == "クリーチャー"
    assert off["civilization"] == "水"
    assert off["race"] == "/".join(FORM["races"])
    off2 = _official(ALIAS_ROW, "26sd1.jsonl")
    assert off2["name"] == FORM["name"]
    assert int(off2["cost"]) == FORM["cost"]
    assert int(off2["power"]) == FORM["power"]
