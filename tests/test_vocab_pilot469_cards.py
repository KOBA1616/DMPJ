"""語彙パイロット第469弾（cards 側）: summon_from_mana
（pure 2件のうち1件）— 対象:
- dmex15-a021 最強虫 ナゾまる（自然 / コスト2 /
  パワー1000 / 種族 グランセクト、mana 1、
  keywords [summon_from_mana]）

形（ドリフト。追加語彙・エンジン・defs・
スキーマ変更なし）:
- 第1条項「自分のマナゾーンから召喚してもよい」=
  確立キーワード summon_from_mana（converted に
  77件の使用例、turn.py _play_options の seen_m 塊。
  parse 時は static {zone: mana, affects: self,
  mod: {allow: [summon_from_mana]}} に展開される）。
- 第2条項ミノまじかる = partial で構築済みの
  trigger {turn_start, player you} → may [move
  {ref self} to mana tapped ＋ play_free {mana,
  creature, evolution false, cost_le {count mana
  you}, count 1}]（dm23ex2-055 の先例）。

ラウンド503で登録済み（新規登録1件＋差し戻し
1件。+1 → converted 10,463 / rejects 1,842。
登録形は提出形と完全一致〔source 以外の全
フィールド〕、書かれた形で abilities 1件・
keywords [summon_from_mana]、source.aliases に
[dmex02-001] が入った）。ファミリーのもう1件
dmr19-010 は未解決の実体が CIP の重ね置き条項で
形が異なるため、unsupported を残した partial の
まま提出して差し戻し（登録後の rejects 行は
差し戻し前と完全一致）。ファミリーは解消しない。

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
from tests.test_vocab_pilot469 import FORM  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)

ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "summon_from_mana"
TARGET = "dmex15-a021"
REMAINING = "dmr19-010"
ALIAS = "dmex02-001"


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
    # 対象は解消、形の異なる dmr19-010 のみ残る
    assert fam == [REMAINING]
    assert TARGET not in ids  # 漏れ0
    a = find(CONVERTED, TARGET)
    assert a is not None
    assert {k: v for k, v in a.items() if k != "source"} == \
        {"id": TARGET, **FORM}
    assert a["abilities"] == FORM["abilities"]
    assert a["text"] == FORM["text"]  # text は公式全文
    assert not (a.get("source") or {}).get("unsupported")
    assert len(a["abilities"]) == 1
    assert a["keywords"] == ["summon_from_mana"]
    assert (a.get("source") or {}).get("aliases") == [ALIAS]


def test_identity_not_stale():
    assert canon_id(TARGET) == TARGET
    assert aliases_for(FORM["name"], TARGET) == [ALIAS]
    assert ALIAS not in {r["id"] for r in _reject_rows()}


def test_not_registered_anywhere_else():
    for tid in (TARGET, ALIAS):
        for f in ("data/cards/real.yaml",
                  "data/cards/real_akashic.yaml",
                  "data/cards/real_vocab.yaml",
                  "data/cards/real_zone.yaml"):
            assert find(str(ROOT / f), tid) is None, (f, tid)
        assert find(str(PROTO), tid) is None


def test_submit_form_parse_and_match_proto():
    d = parse_card(copy.deepcopy(FORM), TABLES)
    # キーワードは parse で static 1件に展開される（書かれた形は1件）
    assert [a["kind"] for a in d.abilities] == ["static", "trigger"]
    assert d.abilities[1] == FORM["abilities"][0]
    assert d.keywords == ["summon_from_mana"]
    proto = proto_card("T1291")
    for k in ("name", "types", "civs", "cost", "power",
              "races", "mana", "text", "abilities"):
        assert proto[k] == FORM[k], k
    assert proto.get("keywords") == FORM.get("keywords")


def test_official_row_consistency():
    off = _official(TARGET, "ex15.jsonl")
    assert off["name"] == FORM["name"]
    assert off["text"].rstrip("\n") == FORM["text"]
    assert int(off["cost"]) == FORM["cost"]
    assert int(off["power"]) == FORM["power"]
    assert int(off["mana"]) == FORM["mana"]
    assert off["card_type"] == "クリーチャー"
    assert off["civilization"] == "自然"
    assert off["race"] == "/".join(FORM["races"])


def test_split_consumes_first_clause_as_keyword():
    """見送り理由の覆し: 現行 split は第1条項を
    キーワードとして消費し、rest はミノまじかる
    条項のみになる。"""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "rule_convert", str(ROOT / "tools/rule_convert.py"))
    rc = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rc)
    kw, rest, abilities = rc.split(_official(TARGET, "ex15.jsonl"))
    assert kw == ["summon_from_mana"]
    assert abilities == []

    def norm(s):
        return s.replace(" ", "").replace("\n", "").replace("/", "")

    assert norm(rest) == norm(FORM["text"].split("\n", 1)[1])
