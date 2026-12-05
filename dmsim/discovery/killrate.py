"""3〜4Tキル率の自動測定（S5、2026-12-05。計画 backplan を使うので discovery 層）: 入口 M とデッキの組を、計画→M到達→手順実行→キル率の1本の流れで測る。

  到達 = 逆算の計画(backplan.plan)から作った経路を葉の評価に足して、通常開幕から M へ届いた割合（measure_deck の entry_reach）
  勝ち切り = M から手順実行器(executor.measure_procedure)で手順どおり max_turn 以内に勝った割合
  キル率 ≒ 到達 × 勝ち切り（scorecard.combine）。目標 TARGET(15%) と比べる。
札の名前は持たない。入口は data/loops/entry の名前、デッキは札IDの並び（登録簿に無くてもよい）。
pairs() は「デッキが入口の部品を持つ組」を機械的に拾う（デッキを足せば自動で測定対象になる）。"""
from __future__ import annotations

import json
import time
from pathlib import Path

from ..eval import loop_entry as L
from ..eval import scorecard as SC

TARGET = 0.15
ROOT = Path(__file__).resolve().parents[2]


def parts_of(name: str) -> dict[str, int]:
    """入口 M の自分の場・墓地の部品 {札ID: 必要枚数}（山札から引く札の下限）。"""
    ls = L.load(name)
    out: dict[str, int] = {}
    for p in ls.minimal:
        nm = (p.match or {}).get("name")
        zs = [p.zone] if p.zone else list(p.zones or [])
        if nm and getattr(p, "owner", 0) == 0 and set(zs) & {"bz", "graveyard", "hand"}:   # 手札・墓地で名前指定の部品もデッキに要る（サガ）
            out[nm] = max(out.get(nm, 0), getattr(p, "n", 1) or 1)
    return out


def pairs(entries: list[str], decks: dict[str, list[str]]) -> list[tuple[str, str]]:
    """(入口, デッキ名) のうち、デッキが入口の部品を必要枚数そろえて持つ組。"""
    out = []
    for e in entries:
        need = parts_of(e)
        if not need:
            continue
        for dn, d in decks.items():
            if all(d.count(c) >= n for c, n in need.items()):
                out.append((e, dn))
    return out


def _proc(rules, entry, cand, seeds, max_turn, budget):
    from ..eval import executor as X
    if cand:
        from . import procedure as PR
        r = PR.measure_candidate(rules, cand, seeds, max_turn=max_turn, budget=budget)
        return r.get("procedure") or {"entry": entry, "error": "候補から証明書が得られない", "rate": 0.0}
    return X.measure_procedure(rules, entry, seeds, max_turn=max_turn, budget=budget)


def measure_kill(rules, entry: str, deck: list[str], seeds, *, max_turn: int = 4, budget: int = 200, proc_seeds=None,
                 mult: float = 5.0, proc: dict | None = None, label: str | None = None, cand: dict | None = None) -> dict:
    """1組の測定。proc（手順実行の結果）を渡せば再測定しない（M からの勝ち切りはデッキに依らない）。
    入口にループの証明書が自動で見つからない組（サガ等）は、cand（候補の記述、run_candidate の自動証明書を使う）を渡すと discovery/procedure.measure_candidate で測る。"""
    from . import backplan as B
    from ..search.api import route_goal as RG
    from ..search.api import turn as T
    from ..eval import executor as X
    seeds = list(seeds)
    ls = L.load(entry)
    goal = B.Goal.from_minimal(json.loads((ROOT / "data/loops/entry" / f"{entry}.json").read_text(encoding="utf-8"))["minimal"], entry)
    if not goal.parts:   # 場・墓地の部品が無い入口(サガ等、手札・マナ中心)は計画を作れない: 経路なしで到達を測る
        reach = SC.measure_deck(rules, entry, deck, seeds, label=label or entry, max_turn=max_turn, budget=budget, allow_small=len(seeds) < SC.MIN_GAMES)
        proc = proc or _proc(rules, entry, cand, list(proc_seeds) if proc_seeds is not None else range(1, 13), max_turn, budget)
        k = SC.combine(reach["entry_reach"], proc, max_turn)
        return {"entry": entry, "label": label or entry, "plan_turn": None, "unresolved": [], "games": reach["games"], **k, "target": TARGET,
                "meets_target": k["kill_estimate"] >= TARGET, "proc_error": proc.get("error")}, proc
    plan = B.plan(rules, goal, deck)
    rname = f"_kr_{entry.replace('/', '_')}_{abs(hash(tuple(deck))) % 10**8}"
    rp = RG.ROUTE_DIR / f"{rname}.yaml"
    import yaml
    rp.write_text(yaml.safe_dump(plan.to_route(entry, rname), allow_unicode=True, sort_keys=False), encoding="utf-8")
    T.ROUTE_WANT = T.KEEP_HAND = None
    try:
        reach = SC.measure_deck(rules, entry, deck, seeds, label=label or entry, max_turn=max_turn, budget=budget,
                                route=rname, route_opts={"mult": mult, "partial": True}, allow_small=len(seeds) < SC.MIN_GAMES)
    finally:
        rp.unlink(missing_ok=True)
    if proc is None:
        proc = _proc(rules, entry, cand, list(proc_seeds) if proc_seeds is not None else range(1, 13), max_turn, budget)
    k = SC.combine(reach["entry_reach"], proc, max_turn)
    return {"entry": entry, "label": label or entry, "plan_turn": plan.turn, "plan_reach_prob": plan.reach_prob, "unresolved": getattr(plan, "unresolved", []),
            "games": reach["games"], **k, "target": TARGET, "meets_target": k["kill_estimate"] >= TARGET,
            "proc_error": proc.get("error")}, proc


def run_killrate(rules, entries: list[str], decks: dict[str, list[str]], *, cands: dict | None = None, games: int = 24, seed: int = 1, seconds: float = 1200,
                 max_turn: int = 4, budget: int = 200, clock=time.time, log=print, measure=None) -> dict:
    """全(入口, デッキ)の組を予算内で測る。1組の失敗で止めない。入口ごとの手順実行は1回だけ。"""
    measure = measure or measure_kill
    t0, rows, procs = clock(), [], {}
    for e, dn in pairs(entries, decks):
        if clock() - t0 > seconds:
            rows.append({"entry": e, "deck": dn, "skipped": "budget"})
            continue
        try:
            r, procs[e] = measure(rules, e, decks[dn], range(seed, seed + games), max_turn=max_turn, budget=budget, proc=procs.get(e), label=f"{e}@{dn}", cand=(cands or {}).get(e))
            r["deck"] = dn
        except Exception as ex:
            r = {"entry": e, "deck": dn, "error": f"{type(ex).__name__}: {ex}"}
        rows.append(r)
        log(f"killrate {e}@{dn}: {r.get('kill_estimate', r.get('error', r.get('skipped')))}")
    done = [r for r in rows if "kill_estimate" in r]
    best = max(done, key=lambda r: r["kill_estimate"], default=None)
    return {"time": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "target": TARGET, "measured": len(done), "errors": sum("error" in r for r in rows),
            "best": best and {k: best[k] for k in ("entry", "deck", "kill_estimate", "entry_reach", "finish_within")},
            "meets_target": bool(best and best["meets_target"]), "rows": rows, "seconds": round(clock() - t0, 1)}
