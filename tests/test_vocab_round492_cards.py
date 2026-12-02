"""再変換ラウンド492（第458弾 look_reorder）の記録テスト。

- 新規登録2件:
  - dmc55-071 パルピィ・ゴービー（**補完あり:
    abilities のみ**〔trigger {when: move→bz,
    subject: self} 1件〕。登録形は提出形と完全
    一致〔source 以外の全フィールド〕、書かれた
    形の abilities は trigger 1件ちょうど、
    keywords [blocker, cannot_attack]、text は
    公式全文、alias dm13-039 / dmc34-040 が
    source.aliases に付く）
  - dmrp06-071 エターナル・ブレイン（**補完あり:
    text〔公式全文。partial は第2条項の断片のみ〕
    ＋spell＋resolve_to: hand**。登録形は提出形と
    完全一致、spell は op 2件ちょうど、
    resolve_to: hand 保持、keywords は付かない、
    text は公式全文、alias dmr08-043 が
    source.aliases に付く）
- alias 畳み込み0件・stale クリーンアップ0件・
  差し戻し0件（reopen の出力は対象2件ちょうど＝
  巻き込みなし）。
- converted 10,444→10,446 / rejects 1,865→1,863、
  canonical 重なり0・漏れ0。
  look_reorder は完全解消。

登録形 == 提出形の完全照合は
tests/test_vocab_pilot458_cards.py の登録形テストが
担う。本ファイルは disposition と登録カード自身の
実挙動を固定する。

注意: conftest を import すると DMSIM_SKIP_CONVERTED が
復活するので _conv_cache を直接使い、ドライバは
自前で持ち scenario.build を直接使う（第319弾以降
の作法）。ドライバは第458弾本体の _play_and_order を
複製したもの（本体は DMSIM_SKIP_CONVERTED を立てる
ため import しない）。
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
from tests.test_vocab_pilot458 import FORM_A, FORM_B  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)
REJECTS = (Path(__file__).parent.parent / "data" / "cards"
           / "raw" / "rejects.jsonl")
GAP = "look_reorder"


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


def test_round492_disposition():
    rej = _reject_rows()
    conv = _conv_cache.all_cards(CONVERTED)
    ids = {c["id"] for c in conv}
    assert not (ids & set(rej))          # canonical 重なり0
    # ファミリー完全解消: gaps == [本 gap] の行は残らない
    fam = sorted(rid for rid, r in rej.items()
                 if (r.get("gaps") or []) == [GAP])
    assert fam == []
    # 新規登録2件
    for tid, form in (("dmc55-071", FORM_A),
                      ("dmrp06-071", FORM_B)):
        assert tid not in rej            # 漏れ0
        c = _conv_cache.find(CONVERTED, tid)
        assert c is not None
        # 登録形 == 提出形（source 以外の全フィールド）
        assert {k: v for k, v in c.items()
                if k not in ("id", "source")} == form
        assert not (c.get("source") or {}).get("unsupported")
    ca = _conv_cache.find(CONVERTED, "dmc55-071")
    assert [a["kind"] for a in ca["abilities"]] == ["trigger"]
    assert ca["keywords"] == ["blocker", "cannot_attack"]
    assert (ca.get("source") or {}).get("aliases") == [
        "dm13-039", "dmc34-040"]
    cb = _conv_cache.find(CONVERTED, "dmrp06-071")
    assert len(cb["spell"]) == 2
    assert cb["resolve_to"] == "hand"
    assert not cb.get("keywords")
    assert (cb.get("source") or {}).get("aliases") == ["dmr08-043"]


# ---------- 実挙動（登録カード） ----------

def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1 or {},
                                  "filler": "T002", "seed": 1,
                                  "deck_size": 20})


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _arrange_deck(e, p, top_defns):
    """山札の上から top_defns の順に並べ替える
    （第177弾の作法）。"""
    rest = list(e.s.zones["deck"][p])
    chosen = []
    for dfn in top_defns:
        c = next(c for c in rest if e.s.cards[c].defn == dfn)
        rest.remove(c)
        chosen.append(c)
    e.s.zones["deck"][p] = chosen + rest
    return chosen


def _play_and_order(e, defn, order_answer, max_steps=400):
    """defn をプレイし、order_cards 判断では
    order_answer（オプション defn の並び順を返す
    関数）で答え、ターンが進む（相手の charge
    判断が来る）まで進める。移動の適用は判断への
    回答の次の advance で起き、自分の次のターン
    のドローで山札が動く前に止める必要がある。
    見た判断 kind の列を返す。"""
    seen = []
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None, "game ended"
        seen.append(d["kind"])
        if e.s.turn != 1:
            return seen
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and any(
                k.startswith(f"play:{defn}") for k in keys):
            e.answer([next(i for i, k in enumerate(keys)
                           if k.startswith(f"play:{defn}"))])
        elif d["kind"] == "pay_mana":
            e.answer(list(range(d["min"])))
        elif d["kind"] == "order_cards":
            opt_defns = [e.s.cards[o["cid"]].defn
                         for o in d["options"]]
            want = order_answer(opt_defns)
            idx = [opt_defns.index(dfn_) for dfn_ in want]
            e.answer(idx)
        elif d["kind"] == "declare_strigger":
            e.answer([])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError(f"{defn} did not resolve")


TOP5 = ["T079", "T153", "T154", "T198", "T287"]


def test_registered_pulpy_reorders_top5(rules):
    """登録カード dmc55-071: 出た時に上5枚を見て、
    答えた順序（逆順）で元に戻る。山札の枚数は
    変わらず、6枚目以下も不変。"""
    e = _build(rules,
               {"hand": ["dmc55-071"], "mana": ["T874"] * 3,
                "deck": TOP5 + ["T001"] * 5},
               {"deck": ["T001"] * 10})
    _arrange_deck(e, 0, TOP5)
    deck_n = len(e.zlist("deck", 0))
    sixth = _defns(e, "deck", 0)[5]
    seen = _play_and_order(
        e, "dmc55-071", lambda opts: list(reversed(opts)))
    assert "order_cards" in seen
    assert "dmc55-071" in _defns(e, "bz", 0)
    assert _defns(e, "deck", 0)[:5] == list(reversed(TOP5))
    assert _defns(e, "deck", 0)[5] == sixth
    assert len(e.zlist("deck", 0)) == deck_n


def test_registered_eternal_brain_reorders_and_returns(rules):
    """登録カード dmrp06-071: 上2枚を見て入れ替えて
    戻し、呪文は墓地ではなく手札に戻る
    （resolve_to: hand の判別）。"""
    e = _build(rules,
               {"hand": ["dmrp06-071"], "mana": ["T874"] * 2,
                "deck": ["T079", "T153"] + ["T001"] * 8},
               {"deck": ["T001"] * 10})
    _arrange_deck(e, 0, ["T079", "T153"])
    deck_n = len(e.zlist("deck", 0))
    seen = _play_and_order(
        e, "dmrp06-071", lambda opts: list(reversed(opts)))
    assert "order_cards" in seen
    assert _defns(e, "deck", 0)[:2] == ["T153", "T079"]
    assert len(e.zlist("deck", 0)) == deck_n
    assert "dmrp06-071" in _defns(e, "hand", 0)
    assert "dmrp06-071" not in _defns(e, "graveyard", 0)
