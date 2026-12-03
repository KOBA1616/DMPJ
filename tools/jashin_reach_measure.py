"""ジャシン帝のループ盤面Mへ、通常の開幕から届くかを部分目標ごとに測る(公平な到達探索の診断)。
  python tools/run_quiet.py -- python tools/jashin_reach_measure.py --seeds 8 --width 300 --max-turn 8
M の部品: 場(bz) ジャシン帝・マグナム・ジャビビルブラッド・ジャブラッド / 墓地 ゴルギーニ・オア:ナテハ・マグナム＋穴埋め4。
部分目標ごとに到達率と探索中の最大充足率を出し、どこで詰まるかを見る。"""
import argparse, json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dmsim.cards.defs import load_rules
from dmsim.engine import Engine
from dmsim.search.reachsearch import reach_target

JT, MG, JB, JBL, GO, OA, BG = "dm25sd1-001", "dm20-013", "dm26ex1-018", "dm25sd1-003", "dm26ex2-pr004", "dm25rp4-066", "dm01-090"
FIELD = {JT: 1, MG: 1, JB: 1, JBL: 1}
GY = {GO: 1, OA: 1, MG: 1}
TARGETS = {
    "field4": {"bz": FIELD},
    "gy3": {"graveyard": GY},
    "gy3+fill4": {"graveyard": {**GY, BG: 4}},
    "M": {"bz": FIELD, "graveyard": {**GY, BG: 4}},
}
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=8); ap.add_argument("--width", type=int, default=300)
    ap.add_argument("--max-turn", type=int, default=8); ap.add_argument("--only", nargs="*"); ap.add_argument("--variant", default="base", choices=["base", "routes"])
    a = ap.parse_args()
    rules = load_rules()
    deck = [c for c in (JT, MG, JB, JBL, GO, OA) for _ in range(4)] + [BG] * 16
    if a.variant == "routes":   # koba 指定(2026-12-02): 穴埋め16枚をマーダン=ロウ・邪侵入・愛・爆・発・アビスベル=ジャシン帝(4コスト、dm26sd1-m004)各4枚に置換
        deck = [c for c in (JT, MG, JB, JBL, GO, OA) for _ in range(4)] + [c for c in ("dm26sd1-m005", "dm25sd1-010", "dm25ex3-044", "dm26sd1-m004") for _ in range(4)]
    out = {}
    for name, tg in TARGETS.items():
        if a.only and name not in a.only: continue
        rows = []
        for sd in range(1, a.seeds + 1):
            t0 = time.time()
            e = Engine.new_game(rules, [deck, ["T001"] * 40], sd, first_player=sd % 2)
            r = reach_target(e, tg, 0, width=a.width, max_turn=a.max_turn)
            rows.append({"seed": sd, "reached": r.reached, "turn": r.turn, "best": round(r.best_fraction, 2), "nodes": r.nodes, "sec": round(time.time() - t0)})
            print(name, rows[-1], flush=True)
        out[name] = rows
        print(f"== {name}: 到達 {sum(x['reached'] for x in rows)}/{len(rows)} 平均最大充足 {sum(x['best'] for x in rows)/len(rows):.2f}", flush=True)
    Path("logs").mkdir(exist_ok=True)
    Path("logs/jashin_reach_measure_" + a.variant + ".json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
main()
