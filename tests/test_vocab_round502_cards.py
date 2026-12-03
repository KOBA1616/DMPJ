"""再変換ラウンド502（第468弾 deck_out_win）の記録テスト。

- 新規登録1件: dm26rp3-tr004 水上第九院 シャコガイル
  （partial の骨格に第468弾の確立形 abilities 3件を
  補完。登録形 == 提出形〔source 以外の全フィールド〕、
  書かれた形で abilities は trigger → trigger →
  replace の3件、keywords [triple_breaker]、
  source.aliases に7件が自動付与された）。
- alias 畳み込み1件: dm26sd1-p002f（canon は
  dm26rp3-tr004。reopen が両行を外し、submit は
  正本のみ登録）。
- stale クリーンアップ0件・差し戻し0件。
- converted 10,461→10,462 / rejects 1,845→1,843、
  canonical 重なり0・漏れ0。ファミリー完全解消。

実挙動は登録カード自身で固定する（第468弾本体の
シナリオで発生源を proto T1290 から登録カードに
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
from tests.test_vocab_pilot468 import FORM, _build, _drive  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)
REJECTS = Path(__file__).parent.parent / "data" / "cards" / "raw" / "rejects.jsonl"
GAP = "deck_out_win"
A = "dm26rp3-tr004"
ALIAS_ROW = "dm26sd1-p002f"
ALIASES = ["dm23ex2-cho002", "dm23rp1-tr4", "dm26sd1-p002f",
           "dmex06-018", "dmrp03-s03", "dmrp18-a17", "dmrp18-b17"]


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


def test_round502_disposition():
    rej = _reject_rows()
    conv = _conv_cache.all_cards(CONVERTED)
    ids = {c["id"] for c in conv}
    assert not (ids & set(rej))          # canonical 重なり0
    fam = sorted(rid for rid, r in rej.items()
                 if (r.get("gaps") or []) == [GAP])
    assert fam == []                     # ファミリー完全解消
    assert A not in rej and ALIAS_ROW not in rej  # 漏れ0
    a = _conv_cache.find(CONVERTED, A)
    assert a is not None
    reg = {k: v for k, v in a.items() if k != "source"}
    assert reg == {"id": A, **FORM}      # 登録形 == 提出形
    assert a["text"] == FORM["text"]     # text は公式全文
    assert not (a.get("source") or {}).get("unsupported")
    assert [x["kind"] for x in a["abilities"]] == \
        ["trigger", "trigger", "replace"]
    assert (a.get("source") or {}).get("aliases") == ALIASES
    assert aliases_for(a["name"], A) == ALIASES
    assert canon_id(A) == A
    assert canon_id(ALIAS_ROW) == A


# ---------- 実挙動（登録カード） ----------

def test_registered_win_on_last_card_draw(rules):
    """登録カード: 山札が最後の1枚の時、引きが
    勝利に置換される。"""
    e = _build(rules, {"bz": [A], "deck": ["T002"]},
               {"bz": ["T001"]}, deck_exact=(True, False))
    _drive(e)
    assert e.s.result is not None
    assert e.s.result["winner"] == 0


def test_registered_cip_graveyard_returns_to_deck(rules):
    """登録カード: 出た時、墓地のカードすべてが
    山札に戻る。"""
    e = _build(rules,
               {"hand": [A], "mana": [A] * 9,
                "graveyard": ["T001", "T001", "T001"],
                "deck": ["T001"] * 10},
               {"bz": ["T001"], "deck": ["T001"] * 10})
    for _ in range(600):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d.get("player") == 0:
            hit = [i for i, k in enumerate(keys)
                   if k.startswith(f"play:{A}")]
            if hit:
                e.answer([hit[0]])
                continue
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if any(e.cdef(c).id == A for c in e.bz_tops(0)):
            for _ in range(20):
                d2 = e.advance()
                if d2 is None:
                    break
                k2 = [o["key"] for o in d2["options"]]
                if "pass" in k2:
                    e.answer([k2.index("pass")])
                else:
                    e.answer(list(range(d2.get("min", 0))))
            break
    assert any(e.cdef(c).id == A for c in e.bz_tops(0))
    assert e.zlist("graveyard", 0) == []
