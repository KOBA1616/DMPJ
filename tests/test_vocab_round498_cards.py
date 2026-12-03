"""再変換ラウンド498（第464弾
opponent_shield_placement_replacement）の記録テスト。

- 新規登録2件（ファミリー完全解消）:
  - dm23rp4x-036 ピッピ・修・ピヨッコ（partial は
    骨格完備・abilities 未構築。**補完は
    abilities のみ**〔replace 1件〕。登録形は
    提出形と完全一致〔source 以外の全フィールド〕、
    書かれた形で abilities は replace 1件
    ちょうど、keywords なし、text は公式全文、
    alias dm23rp4-036 は validate が
    source.aliases に自動付与）
  - dmrp20-007 ディダノス ＜デスフェニ.Star＞
    （partial は離脱時の全捨て trigger 構築済み。
    **補完は abilities のみ**〔replace を trigger
    の前に挿入し2件〕。書かれた形で abilities は
    replace → trigger の2件ちょうど、keywords
    [double_breaker]、star / evolve_from は
    partial のまま、alias は付かない）
- 照合注意: 置換に optional は付けない（文面に
  任意性なし、登録済み dmrp08-046 の確立形どおり）。
- alias 畳み込み0件・stale クリーンアップ0件・
  差し戻し0件（reopen の出力は対象2件ちょうど
  ＝巻き込みなし）。
- converted 10,455→10,457 / rejects 1,853→1,851、
  canonical 重なり0・漏れ0。

実挙動は登録カード自身で固定する（第464弾本体の
配置シナリオで発生源を proto T1284 / T1285 から
登録カードに差し替えたもの）。tests.conftest は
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
from tests.test_vocab_pilot464 import (  # noqa: E402
    DISCARD_TRIGGER, FORM_A, FORM_B, REPLACE_GY, REPLACE_MANA,
    _drive, _place_scenario)

CONVERTED = cardstore.converted_path(DATA)
REJECTS = Path(__file__).parent.parent / "data" / "cards" / "raw" / "rejects.jsonl"
GAP = "opponent_shield_placement_replacement"
A = "dm23rp4x-036"
B = "dmrp20-007"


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


def test_round498_disposition():
    rej = _reject_rows()
    conv = _conv_cache.all_cards(CONVERTED)
    ids = {c["id"] for c in conv}
    assert not (ids & set(rej))          # canonical 重なり0
    # ファミリー完全解消: gaps == [本 gap] の行は残らない
    fam = sorted(rid for rid, r in rej.items()
                 if (r.get("gaps") or []) == [GAP])
    assert fam == []
    assert A not in rej and B not in rej  # 漏れ0
    a = _conv_cache.find(CONVERTED, A)
    assert a is not None
    reg = {k: v for k, v in a.items() if k != "source"}
    assert reg == {"id": A, **FORM_A}    # 登録形 == 提出形
    # 書かれた形で abilities は replace 1件ちょうど
    assert a["abilities"] == [REPLACE_GY]
    assert "optional" not in a["abilities"][0]
    assert "keywords" not in a
    assert a["text"] == FORM_A["text"]   # text は公式全文
    assert not (a.get("source") or {}).get("unsupported")
    # alias は validate が自動付与
    assert (a.get("source") or {}).get("aliases") == ["dm23rp4-036"]
    assert canon_id(A) == A
    assert aliases_for(a["name"], A) == ["dm23rp4-036"]
    b = _conv_cache.find(CONVERTED, B)
    assert b is not None
    reg = {k: v for k, v in b.items() if k != "source"}
    assert reg == {"id": B, **FORM_B}
    # 書かれた形で abilities は replace → trigger の2件ちょうど
    assert b["abilities"] == [REPLACE_MANA, DISCARD_TRIGGER]
    assert "optional" not in b["abilities"][0]
    assert b["keywords"] == ["double_breaker"]
    assert b["star"] is True
    assert b["evolve_from"] == FORM_B["evolve_from"]
    assert b["text"] == FORM_B["text"]
    assert not (b.get("source") or {}).get("unsupported")
    # alias は付かない
    assert not (b.get("source") or {}).get("aliases")
    assert canon_id(B) == B
    assert aliases_for(b["name"], B) == []


# ---------- 実挙動（登録カード） ----------

def test_registered_a_opp_shield_place_goes_to_graveyard(rules):
    """登録カード dm23rp4x-036: 相手のターンに相手が
    手札のカードを自身のシールドに置く時、かわりに
    相手の墓地に置かれる。"""
    e, card, cp = _place_scenario(rules, A, "opp")
    assert e.s.cards[card].zone == "graveyard"
    assert card in e.zlist("graveyard", 1)
    assert card not in e.zlist("shield", 1)


def test_registered_b_opp_shield_place_goes_to_mana(rules):
    """登録カード dmrp20-007: 置き先がマナゾーンに
    変わる同型変種。かわりに相手のマナゾーンに
    置かれる。"""
    e, card, cp = _place_scenario(rules, B, "opp")
    assert e.s.cards[card].zone == "mana"
    assert card in e.zlist("mana", 1)
    assert card not in e.zlist("shield", 1)


def test_registered_a_own_shield_place_not_replaced(rules):
    """判別: subject {owner: opp} — 登録カードの
    持ち主自身が自分のターンに自分のシールドに
    置く時は置換されない。"""
    e, card, cp = _place_scenario(rules, A, "you")
    assert e.s.cards[card].zone == "shield"
    assert card in e.zlist("shield", 0)


def test_registered_a_no_replace_outside_opp_turn(rules):
    """判別: if {is_turn: opp} — 自分のターンに、
    相手のクリーチャーが破壊置換（T806）で相手の
    シールドに置かれる移動は登録カードでは
    置換されない（T806 の置換がそのまま通り、
    シールドに置かれる）。"""
    e = scenario.build(rules, {
        "p0": {"bz": [A], "hand": ["T006"],
               "mana": ["T655", "T655", "T655"],
               "deck": ["T001"] * 15},
        "p1": {"bz": ["T806", "T001"], "deck": ["T001"] * 15},
        "filler": "T001", "seed": 1, "deck_size": 20})
    victim = next(c for c in e.zlist("bz", 1)
                  if e.s.cards[c].defn == "T001")
    st = {"played": False, "rep": False}

    def on_dec(e, d):
        keys = [o["key"] for o in d["options"]]
        if not st["played"] and d["kind"] == "main" \
                and d.get("player") == 0 and "play:T006" in keys:
            st["played"] = True
            e.answer([keys.index("play:T006")])
            return "ok"
        if d["kind"] == "choose_cards" and st["played"]:
            hit = [i for i, o in enumerate(d["options"])
                   if o.get("cid") == victim]
            if hit:
                e.answer([hit[0]])
                return "ok"
        if d["kind"] == "choose_replacement" \
                and d.get("player") == 1:
            st["rep"] = True
            hit = [i for i, k in enumerate(keys) if "replace:" in k]
            assert hit, keys
            e.answer([hit[0]])
            return "ok"
        if st["rep"] and e.s.cards[victim].zone in (
                "shield", "graveyard"):
            return "stop"
        return None

    _drive(e, on_dec)
    assert st["played"] and st["rep"]
    assert e.s.cards[victim].zone == "shield"
    assert victim in e.zlist("shield", 1)
    assert victim not in e.zlist("graveyard", 1)
