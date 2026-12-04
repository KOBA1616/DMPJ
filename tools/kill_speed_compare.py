"""デッキ2つ以上のキル速度(FAIR・通常開幕・トリガーデッキ相手)を同じ入口・同じシードで並べる。成績表 eval/scorecard.scorecard の窓口。
  python tools/run_quiet.py -- python tools/kill_speed_compare.py --combo jashin_ore_deckout --decks data/decks/jashin_abyss_fill_a.yaml data/decks/jashin_abyss_fill_b.yaml --seeds 24"""
import argparse, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dmsim.cards.decks import load_deck
from dmsim.base.workspace import load_rules
from dmsim.eval.scorecard import scorecard

ap = argparse.ArgumentParser()
ap.add_argument("--combo", required=True); ap.add_argument("--decks", nargs="+", required=True)
ap.add_argument("--seeds", type=int, default=24); ap.add_argument("--max-turn", type=int, default=5)
ap.add_argument("--opp-level", type=int, default=1, help="1=トリガーデッキ(ブロック・S・トリガーあり)")
ap.add_argument("--workers", type=int, default=4); ap.add_argument("--entry", default=None, help="登録簿の入口の代わりに使う入口名(例 auto/jashin_ore_deckout_anyfill)")
a = ap.parse_args()
rules = load_rules(); out = {}
for d in a.decks:
    r = scorecard(rules, a.combo, range(1, a.seeds + 1), deck=load_deck(d), max_turn=a.max_turn, opp_level=a.opp_level, workers=a.workers, entry=a.entry)
    out[d] = r
    print(d, json.dumps(r, ensure_ascii=False), flush=True)
Path("logs").mkdir(exist_ok=True)
Path("logs/kill_speed_compare.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
