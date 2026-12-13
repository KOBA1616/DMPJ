"""組み直し案の自動探索（デッキ・入口を問わない）: 1) 絞り込み: 供給札の種類×置換枚数の案を、狭いビーム・少ない局で測り「5T以内到達率と届かなかった局の平均充足率」で順位づけ。
2) 確認: 上位だけを多い局で測り直し、4T以内到達率を出す。元のデッキは書き換えない（案は data/decks/auto/ に別ファイルで書く）。
  python tools/rebuild_search.py --entry auto/jashin_part_a_w1 --deck data/decks/jashin_abyss_user1.yaml --tag user1"""
import argparse, json, sys
from multiprocessing import Pool
from pathlib import Path
import yaml
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dmsim.base.workspace import load_rules
from dmsim.cards.decks import load_deck
from dmsim.eval import loop_entry as L
from dmsim.eval import reach_bound as RB
from dmsim.eval.reach_bound import DECISION_OWN_TURN
from dmsim.eval.reach_bottleneck import find_bottlenecks
from dmsim.discovery.rebuild_supply import rebuild


def _one(a):
    entry, deck, sd, width, mt = a
    return RB.reach_bound(load_rules(), entry, [sd], width=width, max_own_turn=mt, deck=deck)[0]


def measure(entry, deck, seeds, width, mt, workers):
    with Pool(workers) as p:
        rows = p.map(_one, [(entry, deck, sd, width, mt) for sd in seeds], chunksize=1)
    s = RB.summarize(rows)
    n = len(rows)
    s["mean_best"] = sum(r["best"] for r in rows) / n
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--entry", required=True); ap.add_argument("--deck", required=True); ap.add_argument("--tag", required=True)
    ap.add_argument("--screen-n", type=int, default=60); ap.add_argument("--screen-width", type=int, default=40)
    ap.add_argument("--confirm-n", type=int, default=300); ap.add_argument("--confirm-width", type=int, default=60)
    ap.add_argument("--top", type=int, default=2); ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    rules, ls = load_rules(), L.load(a.entry)
    base = load_deck(a.deck)
    variants = {"base": base}
    # 中核のうち「引けるかどうかが到達の早さに効かない」札（gap が小さい）を1枚ずつ外して枠にする案も足す
    with Pool(a.workers) as p:
        rows0 = p.map(_one, [(a.entry, base, sd, a.screen_width, DECISION_OWN_TURN) for sd in range(1, 41)], chunksize=1)
    bn = [b for b in find_bottlenecks(rules, ls, base, rows0, fast_turn=DECISION_OWN_TURN) if b["gap"] is not None]
    weak = tuple(b["name"] for b in sorted(bn, key=lambda b: abs(b["gap"]))[:2])
    print("trim candidates (gap small):", weak, flush=True)
    for kind in ("mill", "draw", "ramp", "cheat"):
        for ns in (4, 8):
            variants[f"{kind}{ns}"] = rebuild(rules, base, ls, kind, n_swap=ns)
        variants[f"{kind}4_trim"] = rebuild(rules, base, ls, kind, n_swap=4, trim=weak)
    scored = []
    for name, deck in variants.items():
        s = measure(ls, deck, range(1, a.screen_n + 1), a.screen_width, DECISION_OWN_TURN, a.workers)
        scored.append((s["within4"], s["mean_best"], name))
        print("screen", name, {k: round(s[k], 3) for k in ("reached", "within4", "within4", "mean_best")}, flush=True)
    scored.sort(reverse=True)
    out = {"screen": scored, "confirm": {}}
    for _, _, name in scored[:a.top]:
        deck = variants[name]
        if name != "base":
            Path("data/decks/auto").mkdir(parents=True, exist_ok=True)
            Path(f"data/decks/auto/{a.tag}_{name}.yaml").write_text(yaml.safe_dump({"name": f"{a.tag}_{name}", "note": "rebuild_search の案。元は不変", "deck": deck}, allow_unicode=True, sort_keys=False))
        s = measure(ls, deck, range(1, a.confirm_n + 1), a.confirm_width, DECISION_OWN_TURN, a.workers)
        out["confirm"][name] = s
        print("confirm", name, {k: round(s[k], 4) for k in ("reached", "within4")}, flush=True)
    Path("logs").mkdir(exist_ok=True)
    Path(f"logs/rebuild_search_{a.tag}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


main()
