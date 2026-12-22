"""登録簿の全コンボで、M に着いた局面から周を始められるかの判定（eval.reach_bound.loop_ready）がそのまま動くかを確かめる（2026-12-22）。
各入口の手作りの入口盤面（executor.build_start。証明書が周を回し始める局面）で判定し、始められる（now / in_lap）と出るかを数える。
始められないと出た入口は、判定の誤りか、入口盤面と証明書の起点のずれ（手作り盤面の不備）のどちらか。

  python tools/m_ready_registry.py [--seed 1]
結果は data/results/m_ready_registry.json に入口ごとの判定を残し、要約を表示する。"""
from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args(argv)
    from _conv_cache import full_rules
    from dmsim.base import registry
    from dmsim.eval import executor as X
    from dmsim.eval import loop_entry as L
    from dmsim.eval.reach_bound import loop_ready
    rules = full_rules()
    reg = registry.load()
    rows, seen = [], set()
    for kind in ("entries", "rejected"):
        for row in reg[kind]:
            name = registry.entry_name(row)
            cert = row.get("certificate") or None
            if name in seen or not cert or not cert.get("moves") or not cert.get("origin"):
                continue
            seen.add(name)
            out = {"entry": name, "kind": kind, "origin": cert["origin"]}
            t0 = time.time()
            try:
                ls = L.load(name)
                eng, _d, _o = X.build_start(rules, ls, a.seed, 1)
                rd = loop_ready(eng, cert, set(L.core_ids(ls)))
                out["why"] = rd["why"]
                d = eng.advance()   # ターンの始め（アンタップ）を過ぎてメインの選択まで進めてから寝かせる
                while d is not None and d["kind"] != "main":
                    eng.answer(X._default_answer(d))
                    d = eng.advance()
                for c in eng.zlist("mana", 0):   # 逆の確かめ: マナを全部寝かせると、マナを払う起点（唱える・召喚する）は始められない側に変わるはず
                    eng.s.cards[c].tapped = True
                eng.s.waiting = None   # 盤面を直接書き換えたので保留中の選択肢を作り直させる
                out["why_tapped"] = loop_ready(eng, cert, set(L.core_ids(ls)))["why"]
            except Exception as ex:   # 入口ファイルが無い・盤面が作れない入口は判定の対象外として理由を残す
                out["why"] = f"error:{type(ex).__name__}"
                out["error"] = str(ex)[:200]
            out["secs"] = round(time.time() - t0, 2)
            rows.append(out)
    p = ROOT / "data/results/m_ready_registry.json"
    p.write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n")
    c = Counter(r["why"] for r in rows)
    tap = Counter((r["origin"].split(":")[0] if ":" in r["origin"] else "attack", r.get("why_tapped")) for r in rows if "why_tapped" in r)
    print(json.dumps({"entries": len(rows), "by_why": dict(c), "tapped_by_origin_kind": {f"{k}/{w}": n for (k, w), n in sorted(tap.items())}, "not_ready": [r["entry"] for r in rows if r["why"] not in ("now", "in_lap")][:40],
                      "path": str(p.relative_to(ROOT))}, ensure_ascii=False))


if __name__ == "__main__":
    main()
