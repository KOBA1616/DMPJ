"""再変換ラウンド503（第469弾 summon_from_mana）の記録テスト。

- 新規登録1件: dmex15-a021 最強虫 ナゾまる
  （partial の骨格そのまま＝補完なし。登録形 ==
  提出形〔source 以外の全フィールド〕、書かれた
  形で abilities はミノまじかる trigger 1件、
  keywords [summon_from_mana]、source.aliases
  に [dmex02-001] が自動付与された）。
- 差し戻し1件: dmr19-010 獣軍隊 キンコング
  （reopen〔summon_from_mana〕の出力は対象2件
  ちょうど。dmr19-010 は未解決の実体が CIP の
  重ね置き条項で形が異なるため、unsupported を
  残した partial のまま提出して差し戻し、登録後の
  rejects 行が差し戻し前と完全一致することを
  本ファイルの disposition で固定する）。
- alias 畳み込み0件・stale クリーンアップ0件。
- converted 10,462→10,463 / rejects 1,843→1,842、
  canonical 重なり0・漏れ0。ファミリーは解消
  しない（残り1件 dmr19-010）。

実挙動は登録カード自身で固定する（第469弾本体の
シナリオで発生源を proto T1291 から登録カードに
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
from tests.test_vocab_pilot469 import FORM, _build  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)
REJECTS = Path(__file__).parent.parent / "data" / "cards" / "raw" / "rejects.jsonl"
GAP = "summon_from_mana"
A = "dmex15-a021"
REMAINING = "dmr19-010"
ALIAS = "dmex02-001"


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


def test_round503_disposition():
    rej = _reject_rows()
    conv = _conv_cache.all_cards(CONVERTED)
    ids = {c["id"] for c in conv}
    assert not (ids & set(rej))          # canonical 重なり0
    fam = sorted(rid for rid, r in rej.items()
                 if (r.get("gaps") or []) == [GAP])
    assert fam == [REMAINING]            # ファミリーは解消しない
    assert A not in rej                  # 漏れ0
    # 差し戻し行は partial に unsupported を残したまま
    row = rej[REMAINING]
    assert row.get("reason") == "vocab"
    un = (row.get("partial") or {}).get("source", {}).get("unsupported")
    assert un and un[0].get("need") == GAP
    a = _conv_cache.find(CONVERTED, A)
    assert a is not None
    reg = {k: v for k, v in a.items() if k != "source"}
    assert reg == {"id": A, **FORM}      # 登録形 == 提出形
    assert a["text"] == FORM["text"]     # text は公式全文
    assert not (a.get("source") or {}).get("unsupported")
    assert len(a["abilities"]) == 1
    assert a["keywords"] == ["summon_from_mana"]
    assert (a.get("source") or {}).get("aliases") == [ALIAS]
    assert aliases_for(a["name"], A) == [ALIAS]
    assert canon_id(A) == A


# ---------- 実挙動（登録カード） ----------

def test_registered_mana_summon_offered_and_works(rules):
    """登録カードがマナゾーンにあれば main で
    :msum の選択肢が出て、支払えば出る。"""
    e = _build(rules,
               {"mana": [A, "T001", "T001"], "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    played = []
    for _ in range(600):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d.get("player") == 0:
            hit = [i for i, k in enumerate(keys)
                   if k == f"play:{A}:msum"]
            if hit:
                played.append(keys)
                e.answer([hit[0]])
                continue
        if "pass" in keys:
            e.answer([keys.index("pass")])
        elif "no" in keys:
            e.answer([keys.index("no")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if any(e.cdef(c).id == A for c in e.bz_tops(0)):
            break
    assert played
    assert any(e.cdef(c).id == A for c in e.bz_tops(0))


def test_registered_mino_magical_decline(rules):
    """登録カードのミノまじかる: 自分のターンの
    はじめに may の判断が出て、断ればそのまま
    バトルゾーンに残る。"""
    e = _build(rules,
               {"bz": [A], "mana": ["T001"], "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    prompted = []
    for _ in range(600):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        if "yes" in keys and "no" in keys:
            prompted.append(e.s.turn)
            e.answer([keys.index("no")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if prompted and e.s.turn > prompted[0]:
            break
    assert prompted
    assert any(e.cdef(c).id == A for c in e.bz_tops(0))
    assert not any(e.cdef(c).id == A for c in e.zlist("mana", 0))
