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


def drop_finishers(rules, ls: LoopSpec, win_ids: set[str], seeds=range(1, 13), max_turn: int = 2, budget: int | None = None, tol: int = 2):
    """入口 M からフィニッシュ（core の part=win の札）を外す。入口は「ループが始動する盤面」で、勝ち手段は段2（デッキにあればよい）。
    win_ids の札と場（bz）の述語を候補にし（外して段1が落ちる札は残る＝エンジン）、外しても段1が基準（元の入口）から tol 局以内しか落ちないものを外す。
    外した札は山札・手札の自由枠に戻る（source の盤面では手札へ回す）。返り値 (新しい LoopSpec, 報告)。"""
    import json as _json
    base_rows = [RC.run_one(rules, ls, s, max_turn=max_turn, budget=budget) for s in seeds]
    base = sum(r["stage1"] for r in base_rows)
    if base * 2 < len(base_rows):   # ルーラーの段1が元の入口でも成立しない入口（証明書の再生で測る種類など）は、外して落ちたか判定できない
        return ls, {"base_stage1": base, "dropped": [], "seeds": len(base_rows), "skipped": "元の入口の段1が半数未満で判定不能"}
    cur, dropped = ls, []
    for p in list(ls.minimal):
        nm = p.match.get("name")
        if p.owner != 0 or not (nm in win_ids or p.zone == "bz"):   # core の win 札、または場の札（段1が落ちなければ場に要らない＝フィニッシュ）を試す
            continue
        trial = _without(cur, p)
        rows = [RC.run_one(rules, trial, s, max_turn=max_turn, budget=budget) for s in seeds]
        st1 = sum(r["stage1"] for r in rows)
        if st1 >= base - tol:
            cur = trial; dropped.append((nm, p.zone, st1))
    return cur, {"base_stage1": base, "dropped": dropped, "seeds": len(list(seeds))}


def _without(ls: LoopSpec, pred: Pred) -> LoopSpec:
    """pred（述語）を M から外し、source の盤面でその札を場・墓地・マナから手札へ回す（山札の自由枠にするのと同じく vary が動かせる）。"""
    import json as _json
    b = _json.loads(_json.dumps(ls.source["board"]))
    p0 = b["p0"]; nm = pred.match["name"]
    z = {"bz": "bz", "graveyard": "graveyard", "mana": "mana", "hand": "hand"}.get(pred.zone)
    for _ in range(pred.n):
        if z and nm in p0.get(z, []) and z != "hand":
            p0[z].remove(nm); p0.setdefault("hand", []).append(nm)
    return replace(ls, minimal=[x for x in ls.minimal if x is not pred], source=dict(ls.source, board=b))
