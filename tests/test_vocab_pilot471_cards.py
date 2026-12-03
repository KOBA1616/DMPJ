"""語彙パイロット第471弾（cards 側）:
from_hand_trigger（pure 2件のうち1件）— 対象:
- dmrp03-010 ルツパーフェ・パンツァー（自然 /
  コスト3 / パワー12000 / グランセクト、
  keywords [triple_breaker]）

形は tests/test_vocab_pilot471.py の FORM 参照
（ドリフト: move の when from 照合の確立
イディオム。追加語彙・エンジン変更なし）。

ラウンド505で登録済み（新規登録1件＋差し戻し
1件。converted 10,465→10,466 / rejects
1,840→1,839、登録形は提出形と完全一致〔source
以外の全フィールド〕、書かれた形で abilities
2件・keywords [triple_breaker]、alias なし）。
もう1件の dmrp01-044 凶鬼33号 ブスートは後続が
複合（破壊を跨ぐ同名参照＋持ち主動的の復活）の
ため unsupported を残した partial のまま提出
して差し戻し（登録後の rejects 行は差し戻し前
と内容・順序とも完全一致）。ファミリーは
解消しない。

注意: conftest を import すると DMSIM_SKIP_CONVERTED
が復活するので _conv_cache を直接使う
（第319弾以降の作法）。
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
from tests.test_vocab_pilot471 import FORM  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "from_hand_trigger"
TARGET = "dmrp03-010"
REMAINING = "dmrp01-044"


def _reject_rows():
    return [json.loads(x) for x in
            (ROOT / "data/cards/raw/rejects.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]


def _official(cid, product_file):
    rows = [json.loads(x) for x in
            (ROOT / "data/cards/raw/by_product" / product_file)
            .read_text(encoding="utf-8").splitlines() if x.strip()]
    return next(r for r in rows if r["id"] == cid)


def test_target_registered():
    rows = _reject_rows()
    ids = {r["id"] for r in rows}
    fam = sorted(r["id"] for r in rows
                 if (r.get("gaps") or []) == [GAP])
    assert fam == [REMAINING]  # 形の異なる1件のみ残る
    assert TARGET not in ids  # 漏れ0
    a = find(CONVERTED, TARGET)
    assert a is not None
    assert {k: v for k, v in a.items() if k != "source"} == \
        {"id": TARGET, **{k: v for k, v in FORM.items()
                          if k != "id"}}
    assert a["abilities"] == FORM["abilities"]
    assert a["text"] == FORM["text"]  # 公式全文
    assert not (a.get("source") or {}).get("unsupported")
    assert len(a["abilities"]) == 2
    assert a["keywords"] == ["triple_breaker"]


def test_identity_not_stale():
    assert canon_id(TARGET) == TARGET
    assert aliases_for(FORM["name"], TARGET) == []


def test_not_registered_anywhere_else():
    for f in ("data/cards/real.yaml",
              "data/cards/real_akashic.yaml",
              "data/cards/real_vocab.yaml",
              "data/cards/real_zone.yaml"):
        assert find(str(ROOT / f), TARGET) is None, f
    assert find(str(PROTO), TARGET) is None


def test_submit_form_parse_and_match_proto():
    d = parse_card(copy.deepcopy(FORM), TABLES)
    assert [a["kind"] for a in d.abilities] == \
        ["static", "trigger", "trigger"]
    assert d.abilities[1:] == FORM["abilities"]
    proto = proto_card("T1295")
    for k in ("name", "types", "civs", "cost", "power",
              "races", "mana", "text", "keywords",
              "abilities"):
        assert proto[k] == FORM[k], k


def test_official_row_consistency():
    off = _official(TARGET, "rp03.jsonl")
    assert off["name"] == FORM["name"]
    assert off["text"].rstrip("\n") == FORM["text"]
    assert int(off["cost"]) == FORM["cost"]
    assert int(off["power"]) == FORM["power"]
    assert int(off["mana"]) == FORM["mana"]
    assert off["card_type"] == "クリーチャー"
    assert off["civilization"] == "自然"
    assert off["race"] == "/".join(FORM["races"])
