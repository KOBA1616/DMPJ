"""M に着いても勝ち切れない局の診断（勝ち切りの原因分類用）。1局ずつ、M の局面から周の先回しの各試し方で
周が何回回ったか・周がどこで止まったか（compose.replay の理由）・周の後の局面（山札・場・手札）と、公平探索の勝ち切りの結果を JSON 1行で出す。
  python tools/diag_finish.py saga_user_v1 auto/saga_user_v1_m 108 109 110 ... [--info cheat|fair] [--budget 150] [--out logs/diag.jsonl]
到達は measure_kill と同じ（cheat=山札可視の reach_target 幅300・最初の M、fair=fair_reach 決定化1）。分類は tools/diag_finish.py --summary FILE。"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def _zone(e, z, p=0):
    return sorted(e.s.cards[c].defn for c in e.zlist(z, p) if z != "bz" or (e.s.cards[c].controller == p and e.s.cards[c].top_of < 0))


def _snap(e, rules):
    from dmsim.search.api import compose, own_turn
    nm = lambda k: getattr(rules.cards.get(k), "name", k)
    return {"own_turn": own_turn(e, 0), "deck": len(e.zlist("deck", 0)), "hand": [nm(k) for k in _zone(e, "hand")], "bz": [nm(k) for k in _zone(e, "bz")],
            "grave": len(e.zlist("graveyard", 0)), "grave_cards": Counter(nm(k) for k in _zone(e, "graveyard")), "mana": len(e.zlist("mana", 0)),
            "untapped_mana": sum(1 for c in e.zlist("mana", 0) if not e.s.cards[c].tapped),
            "draw_win_on_bz": compose._has_draw_win(e, 0), "opp_shields": len(e.zlist("shield", 1)), "opp_deck": len(e.zlist("deck", 1)), "result": e.s.result}


def _probe(rules, deck, sd, fp, st, max_own_turn, budget, opp):
    """st から勝てる手順が有るか（山札可視の探索 play_cheat、予算 budget）。公平の失敗が「手順が無い」のか「見つけられない」のかを分ける。"""
    from dmsim.eval.lockcheck import lock_probe
    from dmsim.play_api import play_cheat
    from dmsim.search.api import own_turn
    _r, fe = play_cheat(rules, deck, [], sd, first_player=fp, max_turn=max_own_turn, budget=budget, start=st.clone(), lock_judge=lock_probe, opp=opp)
    rr = fe.s.result or {}
    return own_turn(fe, 0, rr.get("turn")) if rr.get("winner") == 0 else None


def one(rules, deck, entry, sd, info, budget, max_own_turn=4, opp_level=1, probe=0):
    from dmsim.engine import Engine
    from dmsim.eval import executor as X
    from dmsim.eval import goal as G
    from dmsim.discovery.killrate import auto_entries
    from dmsim.play_api import global_turns
    from dmsim.search.api import fair_game, fair_reach, own_turn, reach_target, resistance
    certs = {k: v for k, v in auto_entries().items() if v}
    labels = [x for x in entry.split(",") if x]
    lss, goal = G.entry_goals(labels, certs=certs)
    opp, odeck = resistance(opp_level)
    fp = sd % 2
    e = Engine.new_game(rules, [deck, list(odeck)], sd, fp)
    opp.setup(e)
    row = {"seed": sd, "first": fp == 0}
    if info == "cheat":
        r = reach_target(e, {}, 0, width=300, max_turn=global_turns(max_own_turn), goal=goal, opp_policy=opp.policy, settled=True)
        reached, eng = r.reached, r.engine
    else:
        r = fair_reach(e, goal, "beam", n_det=1, me=0, max_turn=global_turns(max_own_turn), seed=sd, opp_policy=opp.policy)
        reached, eng = r["reached"], r.get("engine")
    if not reached:
        row["cause"] = "no_reach"
        return row
    qi = next((k for k, g in enumerate(goal.goals) if g.met(eng)), 0)
    row["m_variant"] = labels[qi]
    cert = certs.get(labels[qi]) or X.find_certificate(rules, lss[qi])
    row["m_turn"] = own_turn(eng, 0)
    row["at_m"] = _snap(eng, rules)
    d = eng.clone().advance()
    row["at_m"]["decision"] = d and d["kind"]
    roles_core = X._core_ids(lss[qi])
    c_ = {**cert, "origin": X.origin_key(cert["origin"])} if cert and cert.get("moves") else None
    tries = []
    for kc in ((False, True, None) if c_ else (None,)):
        buf = io.StringIO()
        old = os.environ.get("DMSIM_DBG_EXEC")
        os.environ["DMSIM_DBG_EXEC"] = "1"
        try:
            with contextlib.redirect_stderr(buf):
                st, n = (X.cert_laps(eng, c_, roles=(roles_core, set(rules.cards), kc)) if kc is not None else (eng.clone(), 0))
        finally:
            if old is None:
                os.environ.pop("DMSIM_DBG_EXEC", None)
            else:
                os.environ["DMSIM_DBG_EXEC"] = old
        log = buf.getvalue().splitlines()
        fails = [ln for ln in log if ln.startswith("REPLAYFAIL")]
        t = {"keep_core": kc, "laps": n, "replay_stops": [ln[len("REPLAYFAIL "):][:160] for ln in fails][-4:], "after_laps": _snap(st, rules)}
        _r, fe = fair_game(rules, deck, [], sd, 0 if fp == 0 else 1, max_own_turn, budget, start=st.clone(), opp=opp)
        rr = fe.s.result or {}
        wt = own_turn(fe, 0, rr.get("turn")) if rr.get("winner") == 0 else None
        t["win_turn"] = wt
        t["end"] = _snap(fe, rules)
        t["end"]["reason"] = rr.get("reason")
        if probe:
            t["cheat_win_turn"] = _probe(rules, deck, sd, fp, st, max_own_turn, probe, opp)
        t["my_moves_after"] = [(x["kind"], list(x["keys"])) for x in fe.log[len(st.log):] if x["p"] == 0][:40]
        tries.append(t)
        if wt is not None and wt <= max_own_turn:
            break
    row["tries"] = tries
    row["cause"] = "won" if any(t["win_turn"] is not None and t["win_turn"] <= max_own_turn for t in tries) else "no_win"
    return row


def summary(path):
    rows = [json.loads(l) for l in open(path)]
    print("局", len(rows), Counter(r["cause"] for r in rows))
    for r in rows:
        if r["cause"] == "no_reach":
            continue
        tl = [(t["keep_core"], t["laps"], t["after_laps"]["deck"], t["after_laps"]["draw_win_on_bz"], t["win_turn"], t.get("cheat_win_turn"), t["end"]["deck"]) for t in r["tries"]]
        print(r["seed"], r["cause"], r.get("m_variant"), "M", r["m_turn"], r["at_m"]["decision"], "deck", r["at_m"]["deck"], "bz", r["at_m"]["bz"], "hand", r["at_m"]["hand"], "|", tl)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("deck", nargs="?")
    ap.add_argument("entry", nargs="?")
    ap.add_argument("seeds", nargs="*", type=int)
    ap.add_argument("--info", default="cheat")
    ap.add_argument("--budget", type=int, default=150)
    ap.add_argument("--out", default=None)
    ap.add_argument("--summary", default=None)
    ap.add_argument("--probe", type=int, default=0, help=">0 なら各試し方の開始局面から山札可視の探索（この予算）でも勝ちを探す")
    a = ap.parse_args(argv)
    if a.summary:
        summary(a.summary)
        return 0
    sys.path.insert(0, str(ROOT / "tests"))
    from _conv_cache import full_rules
    from dmsim.cards.decks import load_deck
    rules = full_rules()
    deck = list(load_deck(str(ROOT / "data/decks" / f"{a.deck}.yaml")))
    for sd in a.seeds:
        row = one(rules, deck, a.entry, sd, a.info, a.budget, probe=a.probe)
        s = json.dumps(row, ensure_ascii=False, default=str)
        if a.out:
            with open(a.out, "a") as f:
                f.write(s + "\n")
        print(s[:400], flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
