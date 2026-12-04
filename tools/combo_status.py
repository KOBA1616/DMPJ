"""登録簿の組を同じ物差しで測る・改良する・新規を数える窓口（2026-12-03）。
  python tools/combo_status.py new                       新規コンボの件数（eval/scorecard.new_combos）
  python tools/combo_status.py score saga --seeds 20     成績表（通常開幕、段2・3〜4Tキル率・入口到達・揃う）
  python tools/combo_status.py improve saga --entry saga 基盤選び→成績表で比べ、良ければ data/decks/auto/<id>_improved.yaml"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["new", "score", "improve"])
    ap.add_argument("combo", nargs="?")
    ap.add_argument("--entry", default=None, help="入口局面の名前（既定は登録簿の入口。新入口で測る時に指定）")
    ap.add_argument("--seeds", type=int, default=24, help="局数（24未満は --small が要る）")
    ap.add_argument("--small", action="store_true", help="確認用に24局未満を許す")
    ap.add_argument("--opp-level", type=int, default=1, help="相手の抵抗の段階（1=トリガーデッキ）")
    a = ap.parse_args(argv)
    from dmsim.eval import scorecard as SC
    if a.mode == "new":
        print(json.dumps(SC.new_combos(), ensure_ascii=False, indent=1))
        return 0
    from dmsim.base.workspace import load_rules
    rules = load_rules()
    seeds = range(1, a.seeds + 1)
    if a.mode == "score":
        print(json.dumps(SC.scorecard(rules, a.combo, seeds, entry=a.entry, opp_level=a.opp_level, allow_small=a.small), ensure_ascii=False, indent=1))
    else:
        from dmsim.discovery.improve import improve
        print(json.dumps(improve(rules, a.combo, entry=a.entry, seeds=seeds, log=lambda s: print(s, flush=True)), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
