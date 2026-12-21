"""fair_gap.py の「分かれた手」で、山札可視の手と公平の手のどちらが、見えない山札の並びを平均して M に届きやすいかを測る（2026-12-22）。
  python tools/fair_gap_split.py logs/gap/gap-jashin_abyss_user1.json --k 8 --width 180
分かれた手の直前の真の局面を作り（公平の手の列を再生）、見えない札（山札・盾）を K 通り引き直した世界で、それぞれの手を打ってから
山札可視の到達探索（幅 --width、自分の4ターン目まで）で届く世界の数を数える。
・山札可視の手のほうが多く届く → 公平は「1つの世界だけで決める」ことで期待値の高い手を外している（決定化の数・票の問題）
・どちらも同じくらい → 山札可視の手は、その局の山札の並びを知っていたから良かった（公平には取れない差）"""
import argparse, json, sys
from multiprocessing import Pool
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dmsim.base.workspace import load_rules
from dmsim.cards.decks import load_deck
from dmsim.engine import Engine
from dmsim.engine.view import inject_state, state_of
from dmsim.eval import loop_entry as L
from dmsim.eval.reach_bound import make_goal
from dmsim.play_api import global_turns
from dmsim.belief.pool import determinize
from dmsim.search.api import charge_only_policy, reach_target
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fair_gap as FG


def _settle(e):
    """相手の選択を探索と同じ相手役（charge_only_policy）で答え、自分の選択まで進める（bestfirst._Settler と同じ）。"""
    while True:
        d = e.advance()
        if d is None or d["player"] == 0:
            return d
        e.answer(charge_only_policy(e, d))


def _one(a):
    deckn, entry, sd, idx, cw, opts, k, width, mt = a
    rules = load_rules(); ls = L.load(entry)
    deck = load_deck(f"data/decks/{deckn}.yaml")
    goal = make_goal(ls, global_turns(mt), fill_any=True)
    # 分かれる前の自分の手は山札可視と公平で同じ。山札可視の到達探索は決定的なので、同じ幅で回し直して手の列の先頭 idx 手を使う
    e0 = Engine.new_game(rules, [deck, ["T001"] * 40], sd, sd % 2)
    rc = reach_target(e0, {}, 0, width=cw, max_turn=global_turns(mt), goal=goal, settled=True)
    own_keys = [tuple(x[2]) for x in FG.own_moves(rules, deck, sd, rc.engine.log)[:idx]]
    e = Engine.new_game(rules, [deck, ["T001"] * 40], sd, sd % 2)
    for keys in own_keys:          # 分かれる手の直前まで（自分の手だけ指定し、相手・強制の選択は探索と同じ settle に任せる）
        _settle(e)
        e.answer_by_keys(list(keys))
    _settle(e)
    out = {}
    for name, keys in opts.items():
        n = 0
        for i in range(k):
            w = e.clone()
            inject_state(w, determinize(state_of(e), 0, 7919 * sd + i))
            w.answer_by_keys(list(keys))
            r = reach_target(w, {}, 0, width=width, max_turn=global_turns(mt), goal=goal, settled=True)
            n += bool(r.reached)
        out[name] = n
    return {"seed": sd, **out}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("gap"); ap.add_argument("--k", type=int, default=8); ap.add_argument("--width", type=int, default=180)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    g = json.loads(Path(a.gap).read_text())
    deckn, entry, mt = g["args"]["deck"], g["args"]["entry"], g["args"]["max_own_turn"]
    jobs = []
    for r in g["rows"]:
        if not (r.get("cheat") and not r["fair"] and r.get("split") and r["split"]["cheat"] and r["split"]["fair"]):
            continue
        sp = r["split"]
        jobs.append((deckn, entry, r["seed"], sp["index"], g["args"]["cheat_width"], {"cheat": sp["cheat"][2], "fair": sp["fair"][2]}, a.k, a.width, mt))
    with Pool(a.workers) as p:
        rows = p.map(_one, jobs, chunksize=1)
    for r in rows:
        print(f"seed {r['seed']}: 山札可視の手 {r['cheat']}/{a.k}  公平の手 {r['fair']}/{a.k}")


if __name__ == "__main__":
    main()
