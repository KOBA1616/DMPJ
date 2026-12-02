"""再変換ラウンド499（第465弾
entering_replacement_dynamic_cost）の記録テスト。

- 新規登録1件＋alias 畳み込み1件
  （ファミリー完全解消）:
  - dm26ex4-cho027 PP-「P」（**正本**。partial は
    骨格完備・超魂X 付与 trigger 構築済み。
    **補完は abilities のみ**〔replace を trigger
    の前に挿入〕。登録形は提出形と完全一致
    〔source 以外の全フィールド〕、書かれた形で
    abilities は replace → trigger の2件
    ちょうど、trigger の choukon: true 維持、
    keywords なし、text は公式全文、alias 3件
    〔dm25ex3-rp3006, dm25rp3-006,
    promoy25-116〕は validate が source.aliases
    に自動付与）
  - dm25ex3-rp3006 PP-「P」（alias 行。提出せず
    畳み込み。登録後は rejects に残らない）
- 照合注意: 置換に optional は付けない（文面に
  任意性なし、登録済み 26-s003 の確立形どおり）。
  種族順は正本 partial の ハンター, エイリアン,
  テクノ・サムライ のまま（alias 版の順に
  合わせない）。
- stale クリーンアップ0件・差し戻し0件
  （reopen の出力は対象2件ちょうど＝巻き込み
  なし）。
- converted 10,457→10,458 / rejects
  1,851→1,849、canonical 重なり0・漏れ0。

実挙動は登録カード自身で固定する（第465弾本体の
出場シナリオで発生源を proto T1286 から登録
カードに差し替えたもの）。tests.conftest は
import しない（第319弾以降の作法）。
"""
import json
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards import cardstore  # noqa: E402
from dmsim.cards.defs import DATA, load_rules  # noqa: E402
from dmsim.cards.identity import aliases_for, canon_id  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests import _conv_cache  # noqa: E402
from tests.test_vocab_pilot465 import (  # noqa: E402
    FORM, REPLACE, TRIGGER, _drive)

CONVERTED = cardstore.converted_path(DATA)
REJECTS = Path(__file__).parent.parent / "data" / "cards" / "raw" / "rejects.jsonl"
GAP = "entering_replacement_dynamic_cost"
CANON = "dm26ex4-cho027"
ALIAS_ROW = "dm25ex3-rp3006"
ALIASES = ["dm25ex3-rp3006", "dm25rp3-006", "promoy25-116"]


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _reject_rows():
    out = {}
    for line in open(REJECTS, encoding="utf-8"):
        if line.strip():
            r = json.loads(line)
            out[r["id"]] = r
    return out


def test_round499_disposition():
    rej = _reject_rows()
    conv = _conv_cache.all_cards(CONVERTED)
    ids = {c["id"] for c in conv}
    assert not (ids & set(rej))          # canonical 重なり0
    # ファミリー完全解消: gaps == [本 gap] の行は残らない
    fam = sorted(rid for rid, r in rej.items()
                 if (r.get("gaps") or []) == [GAP])
    assert fam == []
    assert CANON not in rej and ALIAS_ROW not in rej  # 漏れ0
    a = _conv_cache.find(CONVERTED, CANON)
    assert a is not None
    reg = {k: v for k, v in a.items() if k != "source"}
    assert reg == {"id": CANON, **FORM}    # 登録形 == 提出形
    # 書かれた形で abilities は replace → trigger の2件ちょうど
    assert a["abilities"] == [REPLACE, TRIGGER]
    assert "optional" not in a["abilities"][0]
    assert a["abilities"][1]["choukon"] is True
    assert "keywords" not in a
    assert a["text"] == FORM["text"]   # text は公式全文
    assert not (a.get("source") or {}).get("unsupported")
    # alias 3件は validate が自動付与（alias 行は畳み込み）
    assert (a.get("source") or {}).get("aliases") == ALIASES
    assert canon_id(CANON) == CANON
    assert aliases_for(a["name"], CANON) == ALIASES
    assert canon_id(ALIAS_ROW) == CANON


# ---------- 実挙動（登録カード） ----------

def _entry_scenario(rules, source, entering, enter_player,
                    opp_mana):
    """第465弾本体の出場シナリオで、発生源を
    proto T1286 から登録カード dm26ex4-cho027 に
    差し替えたもの。構築直後に enter_player の
    手札の entering を bz へ ev_task で注入する
    （第128弾の作法）。opp_mana は p1 のマナ枚数。
    戻り値: (engine, entering の cid)。"""
    p0 = {"deck": ["T001"] * 15}
    p1 = {"deck": ["T001"] * 15, "mana": ["T001"] * opp_mana}
    if source:
        p0["bz"] = [CANON]
    if enter_player == 0:
        p0["hand"] = [entering]
    else:
        p1["hand"] = [entering]
    e = scenario.build(rules, {"p0": p0, "p1": p1,
                               "filler": "T001", "seed": 1,
                               "deck_size": 20})
    card = next(c for c in e.zlist("hand", enter_player)
                if e.s.cards[c].defn == entering)
    e._push(e.ev_task([{"ev": "move",
                        "subject": e.s.ref(card),
                        "to": "bz", "reason": "summon"}]))

    def on_dec(e, d):
        if e.s.cards[card].zone in ("bz", "mana"):
            return "stop"
        if d["kind"] == "choose_replacement":
            keys = [o["key"] for o in d["options"]]
            hit = [i for i, k in enumerate(keys)
                   if k.startswith("replace:")]
            if hit:
                e.answer([hit[0]])
                return "ok"
        return None

    _drive(e, on_dec)
    assert e.s.cards[card].zone in ("bz", "mana")
    return e, card


def test_registered_cost_above_opp_mana_goes_to_mana(rules):
    """本ケース: 登録カードがある時、相手のマナ
    2枚でコスト3の相手クリーチャーが出る時
    （3 > 2）、かわりに相手のマナゾーンに
    置かれる。"""
    e, card = _entry_scenario(rules, True, "T004", 1, 2)
    assert e.s.cards[card].zone == "mana"
    assert card in e.zlist("mana", 1)
    assert card not in e.zlist("bz", 1)
    assert len(e.zlist("mana", 1)) == 3


def test_registered_small_cost_above_opp_mana_goes_to_mana(rules):
    """本ケース（別コスト）: 相手のマナ1枚で
    コスト2が出る時（2 > 1）も置換される。"""
    e, card = _entry_scenario(rules, True, "T001", 1, 1)
    assert e.s.cards[card].zone == "mana"
    assert card in e.zlist("mana", 1)
    assert card not in e.zlist("bz", 1)


def test_registered_cost_equal_opp_mana_enters(rules):
    """判別: コスト == 相手のマナ枚数（3 == 3）は
    「より大きい」ではないので置換されず出る。"""
    e, card = _entry_scenario(rules, True, "T004", 1, 3)
    assert e.s.cards[card].zone == "bz"
    assert card in e.zlist("bz", 1)


def test_registered_cost_below_opp_mana_enters(rules):
    """判別: コスト < 相手のマナ枚数（3 < 5）は
    置換されず出る。"""
    e, card = _entry_scenario(rules, True, "T004", 1, 5)
    assert e.s.cards[card].zone == "bz"
    assert card in e.zlist("bz", 1)


def test_registered_no_source_enters_normally(rules):
    """判別: 発生源（登録カード）が無ければ、
    コスト > マナ枚数でも通常どおり出る。"""
    e, card = _entry_scenario(rules, False, "T004", 1, 2)
    assert e.s.cards[card].zone == "bz"
    assert card in e.zlist("bz", 1)


def test_registered_own_creature_enters_normally(rules):
    """判別: subject {owner: opp} — 登録カードの
    持ち主自身のクリーチャーが出る時は、相手の
    マナ枚数よりコストが大きくても置換されない。"""
    e, card = _entry_scenario(rules, True, "T004", 0, 2)
    assert e.s.cards[card].zone == "bz"
    assert card in e.zlist("bz", 0)
