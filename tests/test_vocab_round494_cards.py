"""再変換ラウンド494（第460弾
entry_leave_protection）の記録テスト。

- 新規登録2件:
  - dmrp19-013 青守銀 ヘイサン（**補完あり:
    abilities のみ**〔static {affects: self,
    if: {exists: {ref: self, filter:
    {entered_this_turn: true}}}, mod:
    {no_leave: true}} 1件〕。登録形は提出形と
    完全一致〔source 以外の全フィールド〕、
    書かれた形の abilities は static 1件
    ちょうど、keywords [s_trigger, blocker]、
    text は公式全文、alias は付かない）
  - dmex19-m8 鬼ヶ覇王 ジャオウガ（**補完あり:
    abilities のみ**〔partial の鬼タイム static
    と全体破壊 trigger の間に同じ static を
    挿入〕。登録形は提出形と完全一致、書かれた
    形の abilities は3件ちょうど〔鬼タイム
    static → 離脱保護 static → 全体破壊
    trigger の順〕、keywords [speed_attacker,
    triple_breaker]、text は公式全文、alias
    dmrp13-km2 / promoy19-005 が
    source.aliases に付く）
- alias 畳み込み0件・stale クリーンアップ0件・
  差し戻し0件（reopen の出力は対象2件ちょうど＝
  巻き込みなし）。
- converted 10,448→10,450 / rejects 1,861→1,859、
  canonical 重なり0・漏れ0。
  entry_leave_protection は完全解消。

登録形 == 提出形の完全照合は
tests/test_vocab_pilot460_cards.py の登録形テストが
担う。本ファイルは disposition と登録カード自身の
実挙動を固定する。

注意: conftest を import すると DMSIM_SKIP_CONVERTED が
復活するので _conv_cache を直接使い、ドライバは
自前で持ち scenario.build を直接使う（第319弾以降
の作法）。ドライバは第460弾本体のものを複製した
もの（本体は DMSIM_SKIP_CONVERTED を立てるため
import しない）。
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
from tests.test_vocab_pilot460 import (  # noqa: E402
    CIP_TRIGGER, FORM_A, FORM_B, ONI_STATIC, STATIC)

CONVERTED = cardstore.converted_path(DATA)
REJECTS = (Path(__file__).parent.parent / "data" / "cards"
           / "raw" / "rejects.jsonl")
GAP = "entry_leave_protection"
ALIASES_B = ["dmrp13-km2", "promoy19-005"]
MANA_B = ["T872"] * 5 + ["T551"] * 5   # 闇5＋火5（コスト10）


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


def test_round494_disposition(rules):
    rej = _reject_rows()
    conv = _conv_cache.all_cards(CONVERTED)
    ids = {c["id"] for c in conv}
    assert not (ids & set(rej))          # canonical 重なり0
    # ファミリー完全解消: gaps == [本 gap] の行は残らない
    fam = sorted(rid for rid, r in rej.items()
                 if (r.get("gaps") or []) == [GAP])
    assert fam == []
    # 新規登録2件
    for tid, form in (("dmrp19-013", FORM_A),
                      ("dmex19-m8", FORM_B)):
        assert tid not in rej            # 漏れ0
        c = _conv_cache.find(CONVERTED, tid)
        assert c is not None
        # 登録形 == 提出形（source 以外の全フィールド）
        assert {k: v for k, v in c.items()
                if k not in ("id", "source")} == form
        assert not (c.get("source") or {}).get("unsupported")
    ca = _conv_cache.find(CONVERTED, "dmrp19-013")
    assert ca["abilities"] == [STATIC]
    assert ca["keywords"] == ["s_trigger", "blocker"]
    assert not (ca.get("source") or {}).get("aliases")
    cb = _conv_cache.find(CONVERTED, "dmex19-m8")
    assert cb["abilities"] == [ONI_STATIC, STATIC,
                               CIP_TRIGGER]
    assert cb["keywords"] == ["speed_attacker",
                              "triple_breaker"]
    assert (cb.get("source") or {}).get("aliases") == \
        ALIASES_B


# ---------- ドライバ（第460弾本体の複製） ----------

def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T002", "seed": 1,
                                  "deck_size": 20})


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _cid(e, p, defn):
    # bz は共有ゾーンなのでコントローラーまで見て引く
    return next(c for c in e.zlist("bz", p)
                if e.s.cards[c].defn == defn
                and e.s.cards[c].controller == p)


def _answer_default(e, d):
    keys = [o["key"] for o in d["options"]]
    if d["kind"] == "block":
        e.answer([keys.index("no_block")])
    elif d["kind"] in ("declare_strigger", "declare_sback"):
        e.answer([])
    elif d["kind"] == "pay_mana":
        e.answer(list(range(d["min"])))
    elif d["kind"] == "yes_no":
        e.answer([keys.index("no")] if "no" in keys else [0])
    elif "pass" in keys:
        e.answer([keys.index("pass")])
    else:
        e.answer(list(range(d.get("min", 0))))


def _drive_until(e, pred, limit=600):
    for _ in range(limit):
        if pred(e):
            return
        d = e.advance()
        assert d is not None, "game ended unexpectedly"
        _answer_default(e, d)
    raise AssertionError("drive limit reached")


def _play(e, player, defn):
    """手札から defn を出し、解決が終わって次の
    ターンが始まるまで進める。"""
    turn0 = e.s.turn
    played = False
    for _ in range(600):
        if played and e.s.turn != turn0:
            return
        d = e.advance()
        assert d is not None, "game ended unexpectedly"
        keys = [o["key"] for o in d["options"]]
        if not played and d["kind"] == "main" \
                and d.get("player") == player \
                and f"play:{defn}" in keys:
            e.answer([keys.index(f"play:{defn}")])
            played = True
            continue
        _answer_default(e, d)
    raise AssertionError("play did not finish")


def _cast(e, caster, spell, target_defn, max_steps=300):
    """spell を唱えて target を選び、解決が終わる
    （呪文が唱えた側の墓地に落ちる）まで進める
    （第457弾の作法）。"""
    for _ in range(max_steps):
        if spell in _defns(e, "graveyard", caster):
            return
        d = e.advance()
        assert d is not None, "game ended"
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and any(
                k.startswith(f"play:{spell}") for k in keys):
            e.answer([next(i for i, k in enumerate(keys)
                           if k.startswith(f"play:{spell}"))])
        elif d["kind"] == "pay_mana":
            e.answer(list(range(d["min"])))
        elif d["kind"] == "choose_cards":
            pk = next((i for i, k in enumerate(keys)
                       if target_defn in k), None)
            e.answer([pk] if pk is not None
                     else list(range(d["min"])))
        elif d["kind"] == "declare_strigger":
            e.answer([])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError(f"{spell} did not resolve")


def _settle(e, steps=12):
    for _ in range(steps):
        d = e.advance()
        if d is None:
            return
        _answer_default(e, d)


# ---------- 実挙動（登録カード） ----------

def test_registered_heisan_own_spell_on_entry_turn(rules):
    """登録カード dmrp19-013: 出たターンなら、例外の
    無い no_leave: true なので自分の破壊呪文
    （T620）でも離れない。"""
    e = _build(rules, {"bz": ["dmrp19-013"], "hand": ["T620"],
                       "mana": ["T551"] * 3}, {})
    cid = _cid(e, 0, "dmrp19-013")
    e.s.cards[cid].entered_turn = e.s.turn   # 出たターンにする
    _cast(e, 0, "T620", "dmrp19-013")
    _settle(e)
    assert "dmrp19-013" in _defns(e, "bz", 0)
    assert "dmrp19-013" not in _defns(e, "graveyard", 0)


def test_registered_heisan_spell_after_entry_turn(rules):
    """登録カード dmrp19-013: 出たターンでなければ
    （entered_turn=0 はターン1より前）同じ破壊
    呪文で離れる。条件 entered_this_turn の
    on/off の判別。"""
    e = _build(rules, {"bz": ["dmrp19-013"], "hand": ["T620"],
                       "mana": ["T551"] * 3}, {})
    _cast(e, 0, "T620", "dmrp19-013")
    _settle(e)
    assert "dmrp19-013" in _defns(e, "graveyard", 0)
    assert "dmrp19-013" not in _defns(e, "bz", 0)


def test_registered_jaouga_cip_spares_self(rules):
    """登録カード dmex19-m8: 出た時の全体破壊は、
    出たターン離脱保護（常在型）により自身だけが
    残り、以前からいた両軍のクリーチャーは
    破壊される。"""
    e = _build(rules,
               {"hand": ["dmex19-m8"], "mana": list(MANA_B),
                "bz": ["T001"]},
               {"bz": ["T001"]})
    _play(e, 0, "dmex19-m8")
    _drive_until(e, lambda e: e.s.turn >= 2)
    assert "dmex19-m8" in _defns(e, "bz", 0)
    assert "T001" not in _defns(e, "bz", 0)
    assert "T001" not in _defns(e, "bz", 1)
    assert "T001" in _defns(e, "graveyard", 0)
    assert "T001" in _defns(e, "graveyard", 1)
    assert "dmex19-m8" not in _defns(e, "graveyard", 0)


def test_registered_jaouga_protection_expires(rules):
    """登録カード dmex19-m8: 保護は出たターン限り。
    次のターン（相手のターン）には相手の無制限
    破壊呪文（T256）で離れる。"""
    e = _build(rules,
               {"hand": ["dmex19-m8"], "mana": list(MANA_B)},
               {"hand": ["T256"],
                "mana": ["T872", "T001", "T001"]})
    _play(e, 0, "dmex19-m8")
    _drive_until(e, lambda e: e.s.turn >= 2)
    assert "dmex19-m8" in _defns(e, "bz", 0)   # 全体破壊を耐えた
    _cast(e, 1, "T256", "dmex19-m8")
    _settle(e)
    assert "dmex19-m8" in _defns(e, "graveyard", 0)
    assert "dmex19-m8" not in _defns(e, "bz", 0)
