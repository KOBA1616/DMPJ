"""語彙パイロット第453弾（cards 側）:
opponent_creature_entry_limit_once_per_turn — 対象は
pure 2件: dm25ex2-006 キャンベロ <レッゾ.Star> /
dm22bd2-008 キャンベロ ＜レッゾ.Star＞。

2件は同名カードの別刷（identity 実測で canon は
dm25ex2-006、dm22bd2-008 はその alias。全角／半角の
名前表記と文面の句読点・助詞だけが違う）。どちらも
partial は骨格完備（text は公式全文、keywords
[double_breaker]、abilities 2件構築済み〔侵略
declare／離脱時アンタップ trigger〕）で、未解決は
unsupported の本 gap 1件だけだった。

新規語彙は効果 op enter_limit {player, count,
until} 1つ（第452弾の常在型キーの保留形。第254弾
action_limit の対）。提出形は partial の骨格に
CIP trigger 1件〔trigger {when: {event: move,
to: bz, subject: self}, effect: [{op: enter_limit,
player: opp, count: 1, until: opp_next_turn}]}〕を
文面の条項順に declare の直後へ挿入し、unsupported
を外したもの。**補完あり: abilities のみ**
（text・keywords の補完なし）。

alias の扱い: canon dm25ex2-006 の alias は
identity で9件（dm22bd2-008 / dm22ex1-010 /
dm22ex1-chog04 / dm22rp2-sp3 / dm22rp2x-sp3 /
dmrp19-a07 / dmrp19-b07 / dmrp19-s05 /
promoy20-074）で、validate が提出時に
source.aliases へ自動付与した。dm22bd2-008 だけは
alias でありながら rejects に独自行を持っていたが、
load_rows の canonical_rows で旧刷は変換対象から
外れるため、ラウンド487では canon のみを提出し、
本行は reopen で外れた後に alias 畳み込みとして
処理した（converted +1 / rejects −2）。

ラウンド487で登録済み（reopen の出力は対象2件
ちょうど＝巻き込みなし、登録形は提出形と完全一致
〔source 以外の全フィールド〕、abilities は
declare → CIP trigger → 離脱 trigger の3件ちょうど、
alias 9件は source.aliases に入り、dm22bd2-008 の
行は rejects に残留していない、ファミリー完全解消）。
本ファイルは登録形に書き換え済み。
登録ブロッカーの確認: rule_convert.split（対象行）
はいずれも（['double_breaker'], 条項文, []）を返し、
ツール側の定型所有はキーワードのみ＝ブロッカーなし
だった。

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
from tests.test_vocab_pilot453 import (  # noqa: E402
    CIP, DECLARE, FORM, FORM_OLD, LEAVE, NAME, NAME_OLD,
    TEXT, TEXT_OLD)

CONVERTED = cardstore.converted_path(DATA)

ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "opponent_creature_entry_limit_once_per_turn"
CANON = "dm25ex2-006"
OLD = "dm22bd2-008"
ALIASES = ["dm22bd2-008", "dm22ex1-010", "dm22ex1-chog04",
           "dm22rp2-sp3", "dm22rp2x-sp3", "dmrp19-a07",
           "dmrp19-b07", "dmrp19-s05", "promoy20-074"]
CASES = (
    (CANON, FORM, NAME, TEXT, "25ex2"),
    (OLD, FORM_OLD, NAME_OLD, TEXT_OLD, "22bd2"),
)


def _reject_rows():
    return [json.loads(x) for x in
            (ROOT / "data/cards/raw/rejects.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]


def test_targets_registered():
    rows = _reject_rows()
    ids = {r["id"] for r in rows}
    # ラウンド487で登録済み: ファミリーは完全解消
    fam = sorted(r["id"] for r in rows
                 if (r.get("gaps") or []) == [GAP])
    assert fam == []
    # canon・旧刷ともに対象行は rejects に残らない
    # （旧刷は alias 畳み込みで解消）
    assert CANON not in ids
    assert OLD not in ids
    c = find(CONVERTED, CANON)
    assert c is not None
    # 登録形 == 提出形（source 以外の全フィールド）
    assert {k: v for k, v in c.items() if k != "source"} == FORM
    # abilities は declare → CIP trigger → 離脱 trigger の
    # 3件ちょうど（順序固定）
    assert c["abilities"] == [DECLARE, CIP, LEAVE]
    assert c["keywords"] == ["double_breaker"]
    assert c["star"] is True
    assert c["evolve_from"] == FORM["evolve_from"]
    assert c["text"] == TEXT  # text は公式全文
    assert not (c.get("source") or {}).get("unsupported")
    # alias 9件は source.aliases に入る（独自行は作られない）
    assert ((c.get("source") or {}).get("aliases") or []) == ALIASES


def test_alias_and_canon():
    rows = _reject_rows()
    ids = {r["id"] for r in rows}
    # canon は dm25ex2-006 で、dm22bd2-008 はその alias
    assert canon_id(CANON) == CANON
    assert canon_id(OLD) == CANON
    assert aliases_for(NAME, CANON) == ALIASES
    for a in ALIASES:
        assert canon_id(a) == CANON
        assert a not in ids  # alias に独自行は無い
    # real 系・proto のいずれにも未登録（登録先は converted のみ）
    for target, form, name, text, product in CASES:
        for f in ("data/cards/real.yaml",
                  "data/cards/real_akashic.yaml",
                  "data/cards/real_vocab.yaml",
                  "data/cards/real_zone.yaml"):
            assert find(str(ROOT / f), target) is None, f
            for a in ALIASES:
                assert find(str(ROOT / f), a) is None, (f, a)
        assert find(str(PROTO), target) is None
        for a in ALIASES:
            assert find(CONVERTED, a) is None, a


def test_submit_forms_parse_and_match_proto():
    for target, form, name, text, product in CASES:
        d = parse_card(copy.deepcopy(form), TABLES)
        assert CIP in d.abilities
        assert DECLARE in d.abilities
        assert LEAVE in d.abilities
    proto = proto_card("T1256")
    for k in ("name", "types", "civs", "cost", "power", "races",
              "mana", "star", "evolve_from", "text", "keywords",
              "abilities"):
        assert proto[k] == FORM[k], k


def test_official_row_consistency():
    for target, form, name, text, product in CASES:
        rows = [json.loads(x) for x in
                (ROOT / f"data/cards/raw/by_product/{product}.jsonl")
                .read_text(encoding="utf-8").splitlines() if x.strip()]
        off = next(r for r in rows if r["id"] == target)
        assert off["name"] == name
        assert int(off["cost"]) == form["cost"]
        assert int(off["power"]) == form["power"]
        # 出た時の出場制限条項は公式全文に含まれる
        assert "このクリーチャーが出た時、次の相手のターン" in off["text"]
        assert "１体" in off["text"]
