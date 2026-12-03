"""再変換ラウンド500（第466弾 play_free_resolve_position）
の記録テスト。

**本ラウンドは登録ラウンドではない**:
- stale クリーンアップ1件:
  - 28-sec002 邪眼皇ロマノフI世（正本 dmpcd03-b03 は
    converted.yaml に登録済みで、28-sec002 はその
    source.aliases の1件。rejects に独自行が残って
    いただけの stale 行のため、reopen で行を取り
    除いただけ。**提出はしていない**＝提出すると
    二重登録になる。第490ラウンドの dmx11-082 と
    同型、ラウンド200の Fiona 教訓）
- 新規登録0件・alias 畳み込み0件・差し戻し0件
  （reopen の出力は対象1件ちょうど＝巻き込みなし。
  reopen 前に gaps が本 gap の部分集合である vocab
  行は対象1行だけであることを実測）。
- converted 10,458（不変）/ rejects 1,849 → 1,848、
  canonical 重なり0。rejects は登録前から対象1行
  のみ除去された集合と順序込みで完全一致、
  converted はバイト不変（ハッシュ一致）である
  ことを実施時に照合済み。play_free_resolve_position
  は完全解消。

**登録済み正本の形の不整合は本ラウンドでは
直していない**: dmpcd03-b03 の攻撃時 play_free は
resolve_to / resolve_position を持たず up_to も無い
（唱えた呪文は山札の下ではなく墓地に戻り、候補
2枚では min=1 の強制唱え）。潜在的なデータ債務
として第466弾で記録済みで、実挙動は
tests/test_vocab_pilot466_cards.py の実測2件が
固定する（修正は修復ステージの領分）。本ファイル
では正本エントリがその債務形のまま不変である
ことまでを固定する。

注意: conftest を import すると DMSIM_SKIP_CONVERTED が
復活するので _conv_cache を直接使う（第319弾以降の作法）。
"""
import json
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards import cardstore  # noqa: E402
from dmsim.cards.defs import DATA  # noqa: E402
from tests import _conv_cache  # noqa: E402
from tests._conv_cache import find  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)
REJECTS = (Path(__file__).parent.parent / "data" / "cards"
           / "raw" / "rejects.jsonl")
GAP = "play_free_resolve_position"
TARGET = "28-sec002"
CANON = "dmpcd03-b03"
ALIASES = ["28-sec002", "dm28-s06", "dmc54-008", "dmc58-007",
           "dmd25-003", "dmex15-a025", "dmpcd02-b06"]


def _reject_rows():
    out = {}
    for line in open(REJECTS, encoding="utf-8"):
        if line.strip():
            r = json.loads(line)
            out[r["id"]] = r
    return out


def test_round500_disposition():
    rej = _reject_rows()
    conv = _conv_cache.all_cards(CONVERTED)
    ids = {c["id"] for c in conv}
    assert not (ids & set(rej))          # canonical 重なり0
    # ファミリー完全解消: gaps == [本 gap] の行は残らない
    fam = sorted(rid for rid, r in rej.items()
                 if (r.get("gaps") or []) == [GAP])
    assert fam == []
    # stale クリーンアップ1件: 対象行は rejects に無く、
    # converted に独立 id としても登録されていない
    # （二重登録になっていない）
    assert TARGET not in rej
    assert find(CONVERTED, TARGET) is None
    # alias のうち rejects に独自行を持つものは無い
    assert [x for x in ALIASES if x in rej] == []


def test_round500_canon_entry_unchanged():
    # 正本は従来どおり登録済みで、aliases は不変
    c = find(CONVERTED, CANON)
    assert c is not None
    assert c["name"] == "邪眼皇ロマノフI世"
    assert c["keywords"] == ["double_breaker"]
    assert (c.get("source") or {}).get("official") == CANON
    assert (c.get("source") or {}).get("aliases") == ALIASES
    # 債務形のまま不変（本ラウンドでは直していない）:
    # 攻撃時 play_free に resolve_to / resolve_position
    # が無く、select に up_to も無い
    trigs = [a for a in c["abilities"] if a["kind"] == "trigger"]
    assert len(trigs) == 2
    pf = trigs[1]["effect"][0]
    assert pf["op"] == "play_free"
    assert "resolve_to" not in pf
    assert "resolve_position" not in pf
    assert "up_to" not in pf["select"]
