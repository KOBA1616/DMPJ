"""再変換ラウンド495（第461弾 cast_limit_once_per_turn +
opponent_creature_entry_limit_once_per_turn）の記録テスト。

- 新規登録1件・alias 畳み込み1件（両 gap の残存行解消）:
  - dm26ex4-cho031 一音の妖精(DM26EX4 超31/超50)
    （canon。partial は骨格完備。**補完あり:
    abilities のみ**〔static 2件: cast_limit →
    条件つき enter_limit〕。登録形は提出形と完全一致
    〔source 以外の全フィールド〕、abilities は
    static 2件ちょうど〔if 保持〕、keywords
    [g_strike]、neo / evolve_from を保持、text は
    公式全文、alias 5件は source.aliases に入った）
  - dm26ex2-pr006 一音の妖精（別刷。canon の alias
    でありながら rejects に独自行を持っていたが、
    load_rows の canonical_rows で変換対象から
    外れるため提出せず、reopen で外れた後に alias
    畳み込みとして処理。rejects に行は残らない）
- stale クリーンアップ0件・差し戻し0件（reopen の
  出力は対象2件ちょうど＝巻き込みなし）。
- converted 10,450→10,451 / rejects 1,859→1,857、
  canonical 重なり0・漏れ0。

実挙動は登録カード自身で固定する（第461弾本体の
ドライバで発生源を proto T1279 から登録カードに
差し替えたもの）。tests.conftest は import しない
（第319弾以降の作法）。
"""
import json
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards import cardstore  # noqa: E402
from dmsim.cards.defs import DATA, load_rules  # noqa: E402
from dmsim.cards.identity import aliases_for, canon_id  # noqa: E402
from tests import _conv_cache  # noqa: E402
from tests.test_vocab_pilot461 import (  # noqa: E402
    CAST_STATIC, ENTER_STATIC, FORM, NAME, TEXT, _build,
    _bz_count, _drive, _stack_on_base, _summoner)
from tests.test_vocab_pilot461_cards import ALIASES, ALIAS_ROW  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)
REJECTS = Path(__file__).parent.parent / "data" / "cards" / "raw" / "rejects.jsonl"
GAPS = ["cast_limit_once_per_turn",
        "opponent_creature_entry_limit_once_per_turn"]
CANON = "dm26ex4-cho031"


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


def test_round495_disposition():
    rej = _reject_rows()
    conv = _conv_cache.all_cards(CONVERTED)
    ids = {c["id"] for c in conv}
    assert not (ids & set(rej))          # canonical 重なり0
    # 両 gap の残存行解消: gaps == 複合2件の行は残らない
    fam = sorted(rid for rid, r in rej.items()
                 if (r.get("gaps") or []) == GAPS)
    assert fam == []
    # 別刷の行は alias 畳み込みで解消し、残留しない（漏れ0）
    assert ALIAS_ROW not in rej
    assert CANON not in rej
    c = _conv_cache.find(CONVERTED, CANON)
    assert c is not None
    reg = {k: v for k, v in c.items() if k != "source"}
    assert reg == {"id": CANON, **FORM}  # 登録形 == 提出形
    # abilities は cast_limit → 条件つき enter_limit の
    # static 2件ちょうど（順序固定、if 保持）
    assert c["abilities"] == [CAST_STATIC, ENTER_STATIC]
    assert c["abilities"][1]["if"] == {"exists": {
        "ref": "self", "filter": {"types": ["evolution"]}}}
    assert c["keywords"] == ["g_strike"]
    assert c["neo"] is True
    assert c["evolve_from"] == FORM["evolve_from"]
    assert c["text"] == TEXT             # text は公式全文
    assert not (c.get("source") or {}).get("unsupported")
    # alias 5件は source.aliases に入る（独自行は作られない）
    assert ((c.get("source") or {}).get("aliases") or []) == ALIASES
    assert _conv_cache.find(CONVERTED, ALIAS_ROW) is None
    assert canon_id(CANON) == CANON
    assert canon_id(ALIAS_ROW) == CANON
    assert aliases_for(NAME, CANON) == ALIASES


# ---------- 実挙動（登録カード） ----------

def test_registered_cast_limit_one_per_turn(rules):
    """登録カード dm26ex4-cho031: 相手の場にいると
    呪文は1ターンに1回まで（2枚目は同じターンに
    二度と提示されない）。"""
    e = _build(rules,
               {"hand": ["T705", "T705"], "mana": ["T010"] * 3,
                "deck": ["T001"] * 10},
               {"bz": [CANON], "deck": ["T001"] * 10})
    cast_turn = {"t": None}
    offered_after = {"v": False}
    for _ in range(200):
        d = e.advance()
        assert d is not None, "game ended"
        keys = [o["key"] for o in d["options"]]
        if cast_turn["t"] is not None and e.s.turn > cast_turn["t"]:
            break
        if d["kind"] == "main" and cast_turn["t"] is not None \
                and any(k.startswith("play:T705") for k in keys):
            offered_after["v"] = True
        if any(k.startswith("play:T705") for k in keys) \
                and cast_turn["t"] is None:
            cast_turn["t"] = e.s.turn
            e.answer([next(i for i, k in enumerate(keys)
                           if k.startswith("play:T705"))])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    gy = sum(1 for c in e.zlist("graveyard", 0)
             if e.s.cards[c].defn == "T705")
    assert cast_turn["t"] is not None and gy == 1 \
        and not offered_after["v"]


def test_registered_not_evolved_no_enter_limit(rules):
    """登録カード: 進化していない（下にカードが無い）
    時は enter_limit の if が効かず、相手は手札の
    3体すべてを同じターンに出せる（第461弾の
    エンジン修正＝_enter_limit の if 評価の判別）。"""
    e = _build(rules,
               {"hand": ["T001"] * 3, "mana": ["T001"] * 8,
                "deck": ["T001"] * 15},
               {"bz": [CANON], "deck": ["T001"] * 15})
    on_main, seen = _summoner("T001")
    _drive(e, on_main, stop_turn=1)
    turn1 = [play for t, play in seen if t == 1]
    assert len(turn1) == 3
    assert _bz_count(e, 0, "T001") == 3


def test_registered_evolved_limits_to_one(rules):
    """登録カード: 進化している時は相手は自分の
    ターンに1体まで。次の自分のターンには回復する。"""
    e = _build(rules,
               {"hand": ["T001", "T001", "T001", "T705"],
                "mana": ["T001"] * 8 + ["T010"] * 3,
                "deck": ["T001"] * 15},
               {"bz": ["T001", CANON], "deck": ["T001"] * 15})
    _stack_on_base(e, 1, CANON, "T001")
    on_main, seen = _summoner("T001")
    _drive(e, on_main, stop_turn=3)
    turn1 = [play for t, play in seen if t == 1]
    assert turn1 and "play:T001" in turn1[0]
    assert any("play:T001" not in play and "play:T705" in play
               for play in turn1[1:])
    turn3 = [play for t, play in seen if t == 3]
    assert turn3 and "play:T001" in turn3[0]  # 次のターンで回復
    assert _bz_count(e, 0, "T001") == 2       # 1体/ターン × 2ターン
