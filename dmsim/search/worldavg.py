"""公平な M 到達の、根の手の比べ方を変えた版（試作、既定では使わない。docs/dcg-ai-survey-20261222.md §4 の A・B・C）。

abreach.fair_reach は決定化ごとに「一番よい手」だけを票にする。ここでは:
- 平均: 根の手をどれも同じ複数の世界（決定化）で試し、手ごとの価値の平均で選ぶ。2番目の手がどの世界でも安定して良い場合を拾う。
- 逐次半減: 全部の手を少ない世界で試し、上位半分だけを次の世界で試す。予算を見込みのある手に寄せる。
- 手順の持ち越し（commit）: 隠れた札が新しく見えるまでは、選んだ手の先にある見つけた手順をそのまま続ける。
札の名前・デッキ・コンボには依らない。判定は真の局面で goal.met。探索が見るのは決定化した世界だけ。"""
from __future__ import annotations

from ..engine import Engine
from ..engine.view import inject_state, result_of, state_of, turn_of
from .bestfirst import _Settler
from .infoset import determinize, hidden_cids
from .leaf_eval import Weights
from .reachsearch import GOAL_W, reach_target
from .turn import candidates, charge_only_policy

MISS_W = 0.3        # 届かなかった世界の価値の上限（届いた世界は 1 以上）。最良の局面の点数（充足率＋評価）を 0〜MISS_W に写す
SPEED_W = 0.05      # 1ターン早く届くごとの上乗せ


def _value(r, out, hz: int) -> float:
    """1つの世界での手の価値。届けば 1＋早さ、届かなければ最良の局面の点数（priority + GOAL_W×充足率）を MISS_W 以下に写す。"""
    if r.reached:
        return 1.0 + SPEED_W * max(0, hz - (r.turn or hz))
    if not out:
        return 0.0
    return MISS_W * min(1.0, max(0.0, 0.25 + out[0][0] / (2 * GOAL_W)))


def _hidden(eng, me: int, known) -> tuple:
    h = hidden_cids(state_of(eng), me, known)
    return tuple(sorted(h[0])), tuple(sorted(h[1]))


def _plan(fin, base: int, me: int) -> list:
    return [tuple(x["keys"]) for x in fin.log[base:] if x["p"] == me]


def fair_reach_avg(eng: Engine, goal, me: int = 0, worlds: int = 2, width: int = 60, horizon: int = 2, max_turn: int = 8, seed: int = 0,
                   opp_policy=None, known=(), max_cands: int = 6, halving: bool = True, commit: bool = True) -> dict:
    """worlds: 1回の絞り込みで各手に使う世界の数（halving=False なら全部の手に worlds 個で終わり）。
    戻り値は fair_reach と同じ {"reached", "turn", "nodes"} に、探索した決定の数 searches と持ち越した決定の数 kept を足した物。"""
    opp_policy = opp_policy or charge_only_policy
    ts = _Settler(me, opp_policy, max_turn)
    eng, w = eng.clone(), Weights()
    used = k = searches = kept = 0
    plan: list = []
    seen_hidden = None
    while True:
        d = ts._settle(eng)
        info = {"nodes": used, "searches": searches, "kept": kept}
        if goal.met(eng) and turn_of(eng) <= max_turn:
            return {"reached": True, "turn": turn_of(eng), "engine": eng, **info}
        if d is None or result_of(eng) is not None:
            return {"reached": False, "turn": None, "last": eng, **info}
        k += 1
        avail = {o["key"] for o in d["options"]}
        hid = _hidden(eng, me, known)
        if commit and plan and hid == seen_hidden and all(x in avail for x in plan[0]):
            eng.answer_by_keys(list(plan.pop(0)))
            kept += 1
            continue
        plan, seen_hidden = [], hid

        def world(i):
            e = eng.clone()
            inject_state(e, determinize(state_of(eng), me, seed * 1_000_003 + k * 1009 + i, known))
            return e
        ws = [world(0)]
        alive = candidates(ws[0], d, w, max_cands)      # 候補は決定化した局面で作る（真の隠れた札を見ない）
        if len(alive) == 1:
            eng.answer(alive[0])
            continue
        searches += 1
        base, hz = len(eng.log), min(turn_of(eng) + horizon, max_turn)
        tot = [0.0] * len(alive)
        best = [None] * len(alive)      # 手ごとの (価値, 終わりの局面)
        idx, n = list(range(len(alive))), 0
        while True:
            for i in range(n, n + worlds):
                while len(ws) <= i:
                    ws.append(world(len(ws)))
                for a in idx:
                    e = ws[i].clone()
                    e.answer(alive[a])
                    out: list = []
                    r = reach_target(e, {}, me, width=width, max_turn=hz, goal=goal, best_out=out, max_cands=max_cands)
                    used += r.nodes + 1
                    v = _value(r, out, hz)
                    tot[a] += v
                    fin = r.engine if r.reached else (out[0][1] if out else e)
                    if best[a] is None or v > best[a][0]:
                        best[a] = (v, fin)
            n += worlds
            idx.sort(key=lambda a: (-tot[a], a))
            if not halving or len(idx) <= 2:
                break
            idx = idx[:(len(idx) + 1) // 2]
        a = idx[0]
        if commit:
            plan = _plan(best[a][1], base, me)[1:]
        eng.answer(alive[a])
