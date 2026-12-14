"""入口 M の補強（M を「その盤面ならループが始動する」盤面にする）。
縮約(minboard)は「探索が山札から引けば足りる」札も落とすため、検証（ruler_control.vary）で手札の自由枠が山札とシャッフルされると、
その札が手札に無い局で段1が成立しない。ここでは元の盤面の手札のうち M に無い札を、局数 seeds で測った段1・段2が増える順に M へ戻す（貪欲）。
増えなくなったら止める。デッキ・コンボに依らない。戻した札は LoopSpec.minimal の手札の述語になる（vary が動かさない）。"""
from __future__ import annotations

from collections import Counter
from dataclasses import replace

from ..base.loopspec import LoopSpec, Pred
from ..eval import ruler_control as RC


def _score(rules, ls, seeds, max_turn, budget):
    rows = [RC.run_one(rules, ls, s, max_turn=max_turn, budget=budget) for s in seeds]
    return (sum(r["stage2"] for r in rows), sum(r["stage1"] for r in rows)), rows


def harden_entry(rules, ls: LoopSpec, seeds=range(1, 13), max_turn: int = 2, budget: int | None = None, max_add: int = 4):
    """戻す札を貪欲に選ぶ。返り値 (新しい LoopSpec, 報告)。"""
    hand = list(ls.source["board"]["p0"].get("hand", []))
    pinned = Counter(RC._pinned_hand(rules, ls, hand))
    cands = list((Counter(hand) - pinned).elements())
    cur, rows = _score(rules, ls, seeds, max_turn, budget)
    base = cur
    added = []
    while cands and len(added) < max_add:
        best = None
        for c in sorted(set(cands)):
            trial = _with_hand(ls, added + [c])
            sc, _ = _score(rules, trial, seeds, max_turn, budget)
            if best is None or sc > best[0]:
                best = (sc, c)
        if best is None or best[0] <= cur:
            break
        cur = best[0]; added.append(best[1]); cands.remove(best[1])
    out = _with_hand(ls, added)
    return out, {"base": {"stage2": base[0], "stage1": base[1]}, "after": {"stage2": cur[0], "stage1": cur[1]}, "added": added, "seeds": len(list(seeds))}


def _with_hand(ls: LoopSpec, extra: list[str]) -> LoopSpec:
    need = Counter(extra)
    minimal = list(ls.minimal)
    for c, n in need.items():
        old = next((p for p in minimal if p.zone == "hand" and p.match.get("name") == c), None)
        if old:
            minimal[minimal.index(old)] = replace(old, n=old.n + n)
        else:
            minimal.append(Pred(0, {"name": c}, n, ">=", zone="hand"))
    return replace(ls, minimal=minimal)
