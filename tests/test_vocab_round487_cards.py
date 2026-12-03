"""再変換ラウンド487（第453弾
opponent_creature_entry_limit_once_per_turn）の記録テスト。

- 新規登録1件・alias 畳み込み1件（ファミリー完全解消）:
  - dm25ex2-006 キャンベロ <レッゾ.Star>（canon。
    partial は骨格完備。**補完あり: abilities のみ**
    〔CIP trigger 1件を文面の条項順に declare の直後へ
    挿入〕。登録形は提出形と完全一致〔source 以外の
    全フィールド〕、abilities は declare → CIP
    trigger → 離脱 trigger の3件ちょうど、keywords
    [double_breaker]、star: true と evolve_from を保持、
    text は公式全文、alias 9件は source.aliases に
    入った）
  - dm22bd2-008 キャンベロ ＜レッゾ.Star＞（旧刷。
    canon の alias でありながら rejects に独自行を
    持っていたが、load_rows の canonical_rows で変換
    対象から外れるため提出せず、reopen で外れた後に
    alias 畳み込みとして処理。rejects に行は残らない）
- stale クリーンアップ0件・差し戻し0件（reopen の
  出力は対象2件ちょうど＝巻き込みなし）。
- converted 10,436→10,437 / rejects 1,875→1,873、
  canonical 重なり0・漏れ0。

実挙動は登録カード自身で固定する。ドライバは
第453弾本体の _run（発生源を proto T1256 から登録
カードに差し替えたもの）で、tests.conftest は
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
from tests import _conv_cache  # noqa: E402
from tests.test_vocab_pilot453 import (  # noqa: E402
    CIP, DECLARE, FORM, LEAVE, NAME, TEXT, _run)
from tests.test_vocab_pilot453_cards import ALIASES, OLD  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)
REJECTS = Path(__file__).parent.parent / "data" / "cards" / "raw" / "rejects.jsonl"
GAP = "opponent_creature_entry_limit_once_per_turn"
CANON = "dm25ex2-006"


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


def test_round487_disposition():
    rej = _reject_rows()
    conv = _conv_cache.all_cards(CONVERTED)
    ids = {c["id"] for c in conv}
    assert not (ids & set(rej))          # canonical 重なり0
    # ファミリー完全解消: gaps == [本 gap] の行は残らない
    fam = sorted(rid for rid, r in rej.items()
                 if (r.get("gaps") or []) == [GAP])
    assert fam == []
    # 旧刷の行は alias 畳み込みで解消し、残留しない（漏れ0）
    assert OLD not in rej
    assert CANON not in rej
    c = _conv_cache.find(CONVERTED, CANON)
    assert c is not None
    reg = {k: v for k, v in c.items() if k != "source"}
    assert reg == FORM                   # 登録形 == 提出形
    # abilities は declare → CIP trigger → 離脱 trigger の
    # 3件ちょうど（順序固定）
    assert c["abilities"] == [DECLARE, CIP, LEAVE]
    assert c["keywords"] == ["double_breaker"]
    assert c["star"] is True
    assert c["evolve_from"] == FORM["evolve_from"]
    assert c["text"] == TEXT             # text は公式全文
    assert not (c.get("source") or {}).get("unsupported")
    # alias 9件は source.aliases に入る（独自行は作られない）
    assert ((c.get("source") or {}).get("aliases") or []) == ALIASES
    assert _conv_cache.find(CONVERTED, OLD) is None
    assert canon_id(CANON) == CANON
    assert canon_id(OLD) == CANON
    assert aliases_for(NAME, CANON) == ALIASES


# ---------- 実挙動（登録カード） ----------

def test_registered_limit_next_opponent_turn(rules):
    """登録カード dm25ex2-006: 自分のターンに出た時、
    次の相手のターンは1体しか出せず、ターン5には
    回復する。保留は applies_turn = 3 で固定される。"""
    e, st = _run(rules, CANON, inject_turn=2, inject_player=1,
                 stop_turn=5)
    assert st["pending"] == [{"player": 0, "count": 1, "caster": 1,
                              "created": 2, "applies_turn": 3,
                              "until": "opp_next_turn"}]
    assert st["summons"].get(3, 0) == 1
    assert st["summons"].get(5, 0) >= 2
    assert e.s.enter_limits == []  # 期限で落ちている


def test_registered_created_during_opponent_turn(rules):
    """登録カード: 相手のターン中に出た場合は、その
    ターンの残りには効かず、次の相手のターンに効く。"""
    e, st = _run(rules, CANON, inject_turn=3, inject_player=0,
                 stop_turn=5)
    assert st["pending"] == [{"player": 0, "count": 1, "caster": 1,
                              "created": 3, "applies_turn": 5,
                              "until": "opp_next_turn"}]
    assert st["summons"].get(3, 0) >= 2  # 出たターンには効かない
    assert st["summons"].get(5, 0) == 1  # 次の相手のターンに効く
