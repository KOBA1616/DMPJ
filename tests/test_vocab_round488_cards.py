"""再変換ラウンド488（第454弾 gachinko_cost_bonus）の
記録テスト。

- 新規登録2件（ファミリー完全解消）:
  - dmd07-002 超無双 ヤマタヘッド 8th G（partial は
    骨格完備だが evolve_from が無い。**補完あり:
    evolve_from {race_has: ドラゴン}＋abilities**
    〔static {gachinko_cost: {amount: 8, filter:
    {race_has: ドラゴン}}} 1件を誘発の後へ追加〕。
    登録形は提出形と完全一致〔source 以外の
    全フィールド〕、abilities は trigger → static の
    2件ちょうど、keywords [triple_breaker]、
    text は公式全文）
  - dmr05-s05 アクア・インテリジェンス 3rd G
    （**補完あり: abilities のみ**〔static
    {gachinko_cost: 3} 1件を誘発の後へ追加〕。
    登録形は提出形と完全一致、abilities は
    trigger → static の2件ちょうど、keywords
    [double_breaker]、text は公式全文）
- alias 畳み込み0件・stale クリーンアップ0件・
  差し戻し0件（reopen の出力は対象2件ちょうど＝
  巻き込みなし。alias はどちらも無し）。
- converted 10,437→10,439 / rejects 1,873→1,871、
  canonical 重なり0・漏れ0。

登録形 == 提出形の完全照合は
tests/test_vocab_pilot454_cards.py の登録形テストが
担う。本ファイルは disposition と登録カード自身の
実挙動を固定する。

注意: 第454弾本体は DMSIM_SKIP_CONVERTED を立てる
作法（setdefault）なので import せず、ドライバは
自前で持ち scenario.build を直接使う（第319弾以降
の作法。tests.conftest も import しない）。
"""
import json
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards import cardstore  # noqa: E402
from dmsim.cards.defs import DATA  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests import _conv_cache  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)
REJECTS = (Path(__file__).parent.parent / "data" / "cards"
           / "raw" / "rejects.jsonl")
GAP = "gachinko_cost_bonus"
TARGETS = ("dmd07-002", "dmr05-s05")


@pytest.fixture(scope="module")
def rules():
    # 収集時の import で DMSIM_SKIP_CONVERTED が戻るため、
    # 読む間だけ外す full_rules を使う（_conv_cache の作法）
    return _conv_cache.full_rules()


def _reject_rows():
    out = {}
    for line in open(REJECTS, encoding="utf-8"):
        if line.strip():
            r = json.loads(line)
            out[r["id"]] = r
    return out


def test_round488_disposition():
    rej = _reject_rows()
    conv = _conv_cache.all_cards(CONVERTED)
    ids = {c["id"] for c in conv}
    assert not (ids & set(rej))          # canonical 重なり0
    # ファミリー完全解消: gaps == [本 gap] の行は残らない
    fam = sorted(rid for rid, r in rej.items()
                 if (r.get("gaps") or []) == [GAP])
    assert fam == []
    for target in TARGETS:
        assert target not in rej         # 漏れ0
        c = _conv_cache.find(CONVERTED, target)
        assert c is not None
        # abilities は trigger → static の2件ちょうど（順序固定）
        assert [a["kind"] for a in c["abilities"]] == \
            ["trigger", "static"]
        assert not (c.get("source") or {}).get("unsupported")
        # alias は付かない
        assert not (c.get("source") or {}).get("aliases")
    a = _conv_cache.find(CONVERTED, "dmd07-002")
    assert a["keywords"] == ["triple_breaker"]
    assert a["evolve_from"] == {"race_has": "ドラゴン"}
    b = _conv_cache.find(CONVERTED, "dmr05-s05")
    assert b["keywords"] == ["double_breaker"]


# ---------- 実挙動（登録カード） ----------

def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _bz(e, p):
    return [e.s.cards[c].defn for c in e.zlist("bz", p)
            if e.s.cards[c].controller == p
            and e.s.cards[c].top_of < 0]


def _drive(e, attack, max_steps=500):
    """ターン1に attack（defn）をプレイヤー攻撃させ、残りの
    判断は既定の答え方（ブロックしない・選択は先頭）で流す。
    第454弾本体の _drive と同じ作法。"""
    state = {"attacked": False}
    for _ in range(max_steps):
        if e.s.turn > 1:
            break
        d = e.advance()
        if d is None:
            break
        if e.s.turn > 1:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "attack" and not state["attacked"]:
            hit = [i for i, k in enumerate(keys)
                   if k == f"attack:{attack}:player"]
            if hit:
                state["attacked"] = True
                e.answer([hit[0]])
                continue
        if kind == "pay_mana":
            e.answer(list(range(d["min"])))
        elif kind == "block":
            e.answer([keys.index("no_block")])
        elif kind == "choose_shields":
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert state["attacked"]
    return e


def test_registered_a_win_destroys_with_dragon_bonus(rules):
    """登録カード dmd07-002（dict 形）: 見せるドラゴン
    （コスト5）に +8 が乗り、相手のコスト7に勝って
    破壊する。加算が無ければ 5 < 7 で負け。"""
    e = _build(rules, {"bz": ["dmd07-002"],
                       "deck": ["T002", "T1261"]},
               {"bz": ["T1262"], "deck": ["T002", "T1263"]})
    _drive(e, "dmd07-002")
    assert "T1262" in _defns(e, "graveyard", 1)   # 勝って破壊
    assert "T1262" not in _bz(e, 1)
    # 見せたカードは両方とも山札の一番下へ
    assert _defns(e, "deck", 1)[-1] == "T1263"
    assert "T1261" in _defns(e, "deck", 0)


def test_registered_b_win_bounces_only_cost_le_6(rules):
    """登録カード dmr05-s05（int 形）: 見せるコスト5に
    +3 が乗り、相手のコスト7に勝って、コスト6以下の
    相手クリーチャーだけが手札に戻る。"""
    e = _build(rules, {"bz": ["dmr05-s05"],
                       "deck": ["T002", "T1261"]},
               {"bz": ["T1262", "T1263"],
                "deck": ["T002", "T1263"]})
    _drive(e, "dmr05-s05")
    assert "T1262" in _defns(e, "hand", 1)        # コスト5は戻る
    assert "T1262" not in _bz(e, 1)
    assert "T1263" in _bz(e, 1)                   # コスト7は残る
