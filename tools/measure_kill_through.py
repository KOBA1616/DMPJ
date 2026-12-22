"""開幕からの通しキル率（eval.api.measure_kill）を測り data/results/ に保存する。
  python tools/run_quiet.py -- python tools/measure_kill_through.py DECK ENTRY[,ENTRY..] --games 100 --width 300 --workers 4 --save kill_v1
DECK は data/decks/<DECK>.yaml。ENTRY は data/loops/entry の名前。証明書は登録簿にあればそれを使う。報告する数字はここが保存した jsonl から引く。"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dmsim.cards.decks import load_deck  # noqa: E402
from dmsim.discovery.autohunt import entry_replace  # noqa: E402
from dmsim.discovery.killrate import auto_entries, replace_certs  # noqa: E402
from dmsim.eval.api import measure_kill  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("deck")
    ap.add_argument("entries")
    ap.add_argument("--games", type=int, default=100)
    ap.add_argument("--first-seed", type=int, default=100)
    ap.add_argument("--width", type=int, default=300)
    ap.add_argument("--info", default="cheat")
    ap.add_argument("--target", default="m")
    ap.add_argument("--finish", default=None)
    ap.add_argument("--origin", default="opening")
    ap.add_argument("--m-alts", type=int, default=8)
    ap.add_argument("--unsettled", action="store_true")
    ap.add_argument("--budget", type=int, default=6000)
    ap.add_argument("--want-core", action="store_true", help="fair の勝ち切りで入口の核の札を先に出す並びにする")
    ap.add_argument("--loop-more", action="store_true", help="台本が尽きたら、資源(山札)が減る限り証明書の周を足す")
    ap.add_argument("--lap-hint", action="store_true", help="fair の勝ち切りの前に証明書の周を回す")
    ap.add_argument("--trace", type=int, default=0, help="勝ち切りの自分の選択を末尾N件、行に残す(診断)")
    ap.add_argument("--n-det", type=int, default=None, help="info=fair の決定化の数（既定は measure_kill の既定）")
    ap.add_argument("--fair-width", type=int, default=None, help="info=fair の到達探索の幅（既定は fair_reach の既定）")
    ap.add_argument("--fair-horizon", type=int, default=None, help="info=fair の到達探索の先読みターン（既定 2）")
    ap.add_argument("--fair-vote", default=None, help="info=fair の多数決の重み count|reached|speed（既定 count）")
    ap.add_argument("--fair-max-cands", type=int, default=None, help="info=fair の到達探索で1局面に試す手の上限（既定は fair_reach の既定）")
    ap.add_argument("--fair-chance-k", type=int, default=None, help="info=fair の到達探索の分布分岐（次に引く札の種類数、0=決定化。既定は fair_reach の既定）")
    ap.add_argument("--opp", type=int, default=1)
    ap.add_argument("--max-own-turn", type=int, default=4)
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--save", default="kill")
    ap.add_argument("--start-moves", type=int, default=0, help="M の到達に、同じターンに証明書の起点から最初のN手を打てることを足す(0=無効、負=最初の周の全部)")
    ap.add_argument("--start-soft", type=float, default=0.0, help=">0 なら判定に足さず、打てない局面の導きの点だけ (1-x) 倍する")
    ap.add_argument("--laps", default="auto", help="周のまとめ手（fair の勝ち切り）。auto=入口とデッキに合う保存済みの本（data/loops/lapbook）を使う（既定）、off=使わない、または本の JSON のパス")
    a = ap.parse_args(argv)
    sys.path.insert(0, str(ROOT / "tests"))
    from _conv_cache import full_rules
    rules = full_rules()
    reg = {k: v for k, v in replace_certs(auto_entries(), entry_replace()).items() if v}
    entries = [e for e in a.entries.split(",") if e] if a.target == "m" else []
    r = measure_kill(rules, load_deck(str(ROOT / "data/decks" / f"{a.deck}.yaml")), entries, range(a.first_seed, a.first_seed + a.games),
                     info=a.info, opp_level=a.opp, max_own_turn=a.max_own_turn, width=a.width, target=a.target, finish=(a.finish.split(',') if a.finish and ',' in a.finish else a.finish), origin=a.origin, budget=a.budget, trace=a.trace, lap_hint=a.lap_hint, loop_more=a.loop_more, want_core=a.want_core, m_alts=a.m_alts, settled=not a.unsettled,
                     **({"n_det": a.n_det} if a.n_det is not None else {}), fair_opts={k: v for k, v in (("width", a.fair_width), ("horizon", a.fair_horizon), ("vote", a.fair_vote), ("max_cands", a.fair_max_cands), ("chance_k", a.fair_chance_k)) if v is not None} or None,
                     certs=reg, workers=a.workers, save=f"{a.save}-{a.deck}", start_moves=a.start_moves, start_soft=a.start_soft, laps=a.laps)
    print(json.dumps({"deck": a.deck, "path": r.get("path"), **r["summary"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
