"""再変換ラウンド491（第457弾
leave_bz_replacement_vs_opponent_spells）の記録テスト。

- 新規登録2件:
  - dm17-013 ギガデウス（**補完あり: abilities のみ**
    〔static {affects: self, mod: {no_leave:
    {by_opp_spell: true}}} 1件〕。登録形は提出形と
    完全一致〔source 以外の全フィールド〕、書かれた
    形の abilities は static 1件ちょうど、keywords は
    付かない、text は公式全文、alias promoy4-035 が
    source.aliases に付く）
  - dm17-s02 悪魔神ゲドラ（**補完あり: abilities
    のみ**〔同 static 1件〕。登録形は提出形と完全
    一致、書かれた形の abilities は static 1件
    ちょうど〔parse 形では double_breaker が static
    {mod: {breaks: 2}} に展開され2件に見える〕、
    keywords [double_breaker]・evolve_from
    {races: [デーモン・コマンド]} 保持、text は
    公式全文）
- alias 畳み込み0件・stale クリーンアップ0件・
  差し戻し0件（reopen の出力は対象2件ちょうど＝
  巻き込みなし）。
- converted 10,442→10,444 / rejects 1,867→1,865、
  canonical 重なり0・漏れ0。
  leave_bz_replacement_vs_opponent_spells は
  完全解消。

登録形 == 提出形の完全照合は
tests/test_vocab_pilot457_cards.py の登録形テストが
担う。本ファイルは disposition と登録カード自身の
実挙動を固定する。

注意: conftest を import すると DMSIM_SKIP_CONVERTED が
復活するので _conv_cache を直接使い、ドライバは
自前で持ち scenario.build を直接使う（第319弾以降
の作法）。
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
GAP = "leave_bz_replacement_vs_opponent_spells"
STATIC = {"kind": "static", "affects": "self",
          "mod": {"no_leave": {"by_opp_spell": True}}}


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


def test_round491_disposition():
    rej = _reject_rows()
    conv = _conv_cache.all_cards(CONVERTED)
    ids = {c["id"] for c in conv}
    assert not (ids & set(rej))          # canonical 重なり0
    # ファミリー完全解消: gaps == [本 gap] の行は残らない
    fam = sorted(rid for rid, r in rej.items()
                 if (r.get("gaps") or []) == [GAP])
    assert fam == []
    # 新規登録2件
    for tid in ("dm17-013", "dm17-s02"):
        assert tid not in rej            # 漏れ0
        c = _conv_cache.find(CONVERTED, tid)
        assert c is not None
        # 書かれた形の abilities は static 1件ちょうど
        assert c["abilities"] == [STATIC]
        assert not (c.get("source") or {}).get("unsupported")
    c13 = _conv_cache.find(CONVERTED, "dm17-013")
    assert not c13.get("keywords")       # keywords は付かない
    assert (c13.get("source") or {}).get("aliases") == ["promoy4-035"]
    cs02 = _conv_cache.find(CONVERTED, "dm17-s02")
    assert cs02["keywords"] == ["double_breaker"]
    assert cs02["evolve_from"] == {"races": ["デーモン・コマンド"]}


# ---------- 実挙動（登録カード） ----------

def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _cast_by_opponent(e, spell, target_defn, max_steps=600):
    """相手（p1）が spell を唱えて target を選び、解決が
    終わる（呪文が p1 の墓地に落ちる）まで進める。
    p0 の判断は素通し（pass / 攻撃しない）で答える。"""
    for _ in range(max_steps):
        if spell in _defns(e, "graveyard", 1):
            return
        d = e.advance()
        assert d is not None, "game ended"
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if kind == "main" and any(k.startswith(f"play:{spell}")
                                  for k in keys):
            e.answer([next(i for i, k in enumerate(keys)
                           if k.startswith(f"play:{spell}"))])
        elif kind == "pay_mana":
            e.answer(list(range(d["min"])))
        elif kind == "choose_cards":
            pk = next((i for i, k in enumerate(keys)
                       if target_defn in k), None)
            e.answer([pk] if pk is not None
                     else list(range(d["min"])))
        elif kind == "declare_strigger":
            e.answer([])
        elif kind == "block":
            e.answer([keys.index("no_block")])
        elif kind == "yes_no":
            e.answer([keys.index("no")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError(f"{spell} did not resolve")


def test_registered_gigadeus_survives_opponent_destroy(rules):
    """登録カード dm17-013: 相手の破壊呪文（T006）では
    バトルゾーンから離れずにとどまる。"""
    e = _build(rules,
               {"bz": ["dm17-013"]},
               {"hand": ["T006"],
                "mana": ["T551", "T551", "T551"],
                "shield": ["T001"] * 5})
    _cast_by_opponent(e, "T006", "dm17-013")
    assert "dm17-013" in _defns(e, "bz", 0)
    assert "dm17-013" not in _defns(e, "graveyard", 0)


def test_registered_gedora_survives_opponent_bounce(rules):
    """登録カード dm17-s02（進化）: 相手のバウンス呪文
    （T140）でもバトルゾーンから離れずにとどまる。"""
    e = _build(rules,
               {"bz": ["dm17-s02"]},
               {"hand": ["T140"],
                "mana": ["T874", "T001", "T001"],
                "shield": ["T001"] * 5})
    _cast_by_opponent(e, "T140", "dm17-s02")
    assert "dm17-s02" in _defns(e, "bz", 0)
    assert "dm17-s02" not in _defns(e, "hand", 0)
