"""最良の引きでも N ターン以内に M へ届くか（引きを有利に並べた局での探索）。デッキ・入口を問わない。
開幕の手札5枚と山札の上 top 枚を、入口Mの札＋供給札（ミル・ドロー等）から有利に並べ直した局を --orders 個作り、reach_target で探す。
  python tools/reach_oracle.py --entry auto/jashin_part_a_w1 --deck data/decks/jashin_abyss_user1.yaml --orders 60 --width 200 --max-own-turn 4
届く並べ方が1つでもあれば「届く手順が存在する」（探索の不具合の証拠にもなる）。無ければ、この並べ方の集合で届かない（完全な不在証明ではない）。"""
import argparse, json, random, sys
from collections import Counter
from multiprocessing import Pool
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dmsim.base.workspace import load_rules
from dmsim.cards.decks import load_deck
from dmsim.engine import Engine
from dmsim.eval import loop_entry as L
from dmsim.eval.reach_bound import MinimalGoal, own_turn, DECISION_OWN_TURN as RB_DECISION
from dmsim.search.api import reach_target
from dmsim.discovery.rebuild_supply import supply_kind
from dmsim.play_api import global_turns  # noqa: E402


def arranged(rules, deck, useful, sd, top, need=()):
    rng = random.Random(sd)
    fp = sd % 2
    e = Engine.new_game(rules, [list(deck), ["T001"] * 40], sd, fp)
    s = e.s
    cids = list(e.zlist("hand", 0)) + list(e.zlist("deck", 0)) + list(e.zlist("shield", 0))
    left = Counter(deck)
    want = []
    for c in need:   # 入口Mの札（場・手札・墓地に要る枚数）を最初に並べる。残りは供給札などから無作為
        if left[c] > 0:
            want.append(c); left[c] -= 1
    rng.shuffle(want)
    pool = [c for c in useful]
    for _ in range(max(5 + top - len(want), 0)):
        rng.shuffle(pool)
        pick = next((c for c in pool if left[c] > 0), None)
        if pick is None:
            break
        want.append(pick); left[pick] -= 1
    rest = [c for c, n in left.items() for _ in range(n)]
    rng.shuffle(rest)
    order = want + rest   # 手札5 → 山札の上 top → 残り（残りの前半は山札、後半は盾）
    hand, deckz, sh = list(e.zlist("hand", 0)), list(e.zlist("deck", 0)), list(e.zlist("shield", 0))
    for cid, d in zip(hand, order[:len(hand)]): s.cards[cid].defn = d
    for cid, d in zip(deckz, order[len(hand):len(hand) + len(deckz)]): s.cards[cid].defn = d
    for cid, d in zip(sh, order[len(hand) + len(deckz):]): s.cards[cid].defn = d
    return e, fp == 0


def _one(a):
    entry, deckpath, sd, width, mt, top, need_first = a
    rules = load_rules(); ls = L.load(entry); deck = load_deck(deckpath)
    useful = {p.match["name"] for p in ls.minimal if p.match.get("name")}
    for cid in set(deck):
        if any(supply_kind(rules.cards[cid]).get(k) for k in ("mill", "draw", "ramp", "cheat")):
            useful.add(cid)
    useful = sorted(useful)
    need = [p.match["name"] for p in ls.minimal if p.match.get("name") for _ in range(p.n)] if need_first else []
    e, first = arranged(rules, deck, useful, sd, top, need)
    r = reach_target(e, {}, 0, width=width, max_turn=global_turns(mt), goal=MinimalGoal(ls))
    return {"seed": sd, "first": first, "reached": r.reached, "own_turn": own_turn(r.turn, first) if r.reached else None, "best": round(r.best_fraction, 3)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--entry", required=True); ap.add_argument("--deck", required=True)
    ap.add_argument("--orders", type=int, default=60); ap.add_argument("--width", type=int, default=200)
    ap.add_argument("--max-own-turn", type=int, default=RB_DECISION); ap.add_argument("--top", type=int, default=12)
    ap.add_argument("--need-first", action="store_true", help="入口Mの札を手札・山札の先頭に並べる（既定は供給札と入口Mの札から無作為。先頭に並べると場に出す手が減り届きにくい）"); ap.add_argument("--workers", type=int, default=4); ap.add_argument("--tag", default="")
    a = ap.parse_args()
    with Pool(a.workers) as p:
        rows = p.map(_one, [(a.entry, a.deck, sd, a.width, a.max_own_turn, a.top, a.need_first) for sd in range(1, a.orders + 1)], chunksize=1)
    ok = [r for r in rows if r["reached"]]
    Path("logs/reach_oracle").mkdir(parents=True, exist_ok=True)
    name = f"{a.entry.replace('/', '_')}_{Path(a.deck).stem}{a.tag}"
    Path(f"logs/reach_oracle/{name}.json").write_text(json.dumps(rows, ensure_ascii=False))
    print(name, f"orders={len(rows)} reached<= {a.max_own_turn}T: {len(ok)}", "best max", max(r["best"] for r in rows), "turns", sorted(r["own_turn"] for r in ok))
main()
