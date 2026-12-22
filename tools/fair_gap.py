"""山札可視で M に届き、公平（山札を見ない）で届かない局を並べて、どこで手が分かれたかを出す（2026-12-22）。
  python tools/run_quiet.py -- python tools/fair_gap.py --deck jashin_abyss_user1 --entry auto/jashin_part_a_w1 --seeds 24 --cheat-width 1000
1局ごとに: 山札可視 reach_target(幅 --cheat-width) と公平 fair_reach(既定) を同じ開幕から回し、自分の手の列を比べて最初に分かれた手
（自分の何ターン目・選択の種類・それぞれが選んだ手）と、公平が止まった局面で M の部品がどのゾーンにあるかを出す。
結果は logs/gap/<tag>.json（全行）。--fair-kw で fair_reach の引数を JSON で渡せる（案の比較用）。"""
import argparse, json, sys, time
from multiprocessing import Pool
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dmsim.base.workspace import load_rules
from dmsim.cards.decks import load_deck
from dmsim.engine import Engine
from dmsim.eval import loop_entry as L
from dmsim.eval.reach_bound import make_goal, own_turn
from dmsim.play_api import global_turns
from dmsim.search.api import fair_reach, reach_target

ZONES = ("hand", "mana", "graveyard", "bz", "deck", "shield")


def own_moves(rules, deck, sd, log):
    """開幕から log を再生し、自分の手ごとに (自分のターン, 種類, 選んだ手, 選べた手) を返す。"""
    e = Engine.new_game(rules, [deck, ["T001"] * 40], sd, sd % 2)
    first = sd % 2 == 0
    out = []
    for ent in log:
        d = e.advance()
        if d is None:
            break
        if ent["p"] == 0:
            out.append((own_turn(e.s.turn, first), ent["kind"], list(ent["keys"]), [o["key"] for o in d["options"]]))
        e.answer(list(ent["choice"]))
    return out


def where(eng, ids):
    res = {}
    for i in sorted(ids):
        res[i] = {z: sum(1 for c in eng.zlist(z, 0) if eng.s.cards[c].defn == i) for z in ZONES}
        res[i] = {z: n for z, n in res[i].items() if n}
    return res


def _one(a):
    deckn, entry, sd, cw, mt, fkw = a
    rules = load_rules(); ls = L.load(entry)
    deck = load_deck(f"data/decks/{deckn}.yaml"); first = sd % 2 == 0
    goal = make_goal(ls, global_turns(mt), fill_any=True)
    ids = {p.match["name"] for p in goal.preds if isinstance(p.match, dict) and "name" in p.match}
    row = {"seed": sd, "first": first}
    t = time.time()
    if cw:
        e = Engine.new_game(rules, [deck, ["T001"] * 40], sd, sd % 2)
        r = reach_target(e, {}, 0, width=cw, max_turn=global_turns(mt), goal=goal, settled=True)
        row["cheat"] = bool(r.reached)
        row["cheat_turn"] = own_turn(r.turn, first) if r.reached else None
        cm = own_moves(rules, deck, sd, r.engine.log) if r.reached else []
    else:
        cm = []
    row["cheat_sec"] = round(time.time() - t, 1)
    t = time.time()
    e = Engine.new_game(rules, [deck, ["T001"] * 40], sd, sd % 2)
    f = fair_reach(e, goal, "beam", max_turn=global_turns(mt), seed=sd, **fkw)
    row["fair"] = bool(f["reached"])
    row["fair_turn"] = own_turn(f["turn"], first) if f["reached"] else None
    row["fair_sec"] = round(time.time() - t, 1)
    fe = f.get("engine") or f.get("last")
    fm = own_moves(rules, deck, sd, fe.log) if fe is not None else []
    if fe is not None:
        row["fair_end"] = {"own_turn": own_turn(fe.s.turn, first), "fraction": round(goal.fraction(fe), 2), "where": where(fe, ids),
                           "counts": {z: len(fe.zlist(z, 0)) for z in ZONES}}
    if cm:
        i = next((k for k, (x, y) in enumerate(zip(cm, fm)) if x[2] != y[2]), min(len(cm), len(fm)))
        row["split"] = {"index": i, "cheat": cm[i] if i < len(cm) else None, "fair": fm[i] if i < len(fm) else None,
                        "before": [m[2] for m in cm[:i]], "cheat_rest": [m[:3] for m in cm[i:i + 12]], "fair_rest": [m[:3] for m in fm[i:i + 12]]}
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--deck", required=True); ap.add_argument("--entry", required=True)
    ap.add_argument("--seeds", type=int, default=24); ap.add_argument("--first-seed", type=int, default=100)
    ap.add_argument("--cheat-width", type=int, default=1000, help="0 なら山札可視は回さない")
    ap.add_argument("--max-own-turn", type=int, default=4); ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--fair-kw", default="{}", help='fair_reach の追加引数(JSON) 例 {"n_det": 3, "width": 60}')
    ap.add_argument("--tag", default="")
    a = ap.parse_args()
    fkw = json.loads(a.fair_kw)
    args = [(a.deck, a.entry, sd, a.cheat_width, a.max_own_turn, fkw) for sd in range(a.first_seed, a.first_seed + a.seeds)]
    t = time.time()
    with Pool(a.workers) as p:
        rows = p.map(_one, args, chunksize=1)
    tag = a.tag or f"{a.deck}-c{a.cheat_width}"
    Path("logs/gap").mkdir(parents=True, exist_ok=True)
    Path(f"logs/gap/{tag}.json").write_text(json.dumps({"args": vars(a), "rows": rows}, ensure_ascii=False))
    nc = sum(r.get("cheat", False) for r in rows); nf = sum(r["fair"] for r in rows)
    gap = [r["seed"] for r in rows if r.get("cheat") and not r["fair"]]
    print(f"{tag}: 山札可視 {nc}/{len(rows)} 公平 {nf}/{len(rows)} 可視だけ届く {gap} 公平CPU秒/局 {sum(r['fair_sec'] for r in rows)/len(rows):.1f} 壁時計 {time.time()-t:.0f}s")


if __name__ == "__main__":
    main()
