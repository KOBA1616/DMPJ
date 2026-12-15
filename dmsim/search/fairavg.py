"""公平な多ターン到達探索の「手の平均評価」版（情報集合探索の試作）。
従来の fair_reach は、決定化ごとに自分の最良の手を探して多数決を取る（決定化ごとに山札を知っている前提の最良手が票になる）。
こちらは、今の決定の候補手ごとに、全部の決定化でその手を指した後の到達探索（ビーム）を回し、届く割合（と充足率）の平均が最大の手を採る。
1つの決定化でしか通らない手を、全部の決定化で安定して通る手より高く評価しない。戻り値は fair_reach と同じ。"""
from __future__ import annotations

from ..engine import Engine
from ..engine.view import result_of, turn_of
from .bestfirst import _Settler
from .leaf_eval import Weights
from .turn import candidates, charge_only_policy


def fair_reach_avg(eng: Engine, goal, mode: str = "beam", n_det: int = 3, width: int = 30, horizon: int = 8, me: int = 0, max_turn: int = 8,
                   seed: int = 0, opp_policy=None, known=(), cap: int = 6, prio=None, **_ignored) -> dict:
    from ..engine.view import inject_state, state_of
    from .infoset import determinize
    from .reachsearch import reach_target
    opp_policy = opp_policy or charge_only_policy
    ts = _Settler(me, opp_policy, max_turn)
    eng = eng.clone()
    used, k = 0, 0
    w = Weights()
    while True:
        d = ts._settle(eng)
        if goal.met(eng) and turn_of(eng) <= max_turn:
            return {"reached": True, "turn": turn_of(eng), "nodes": used, "engine": eng}
        if d is None or result_of(eng) is not None:
            return {"reached": False, "turn": None, "nodes": used}
        chs = candidates(eng, d, w, cap)
        keysets = [[d["options"][j]["key"] for j in ch] for ch in chs]
        if len(chs) <= 1:
            pick = chs[0] if chs else (list(range(d["min"])) if d["min"] else [0])
            eng.answer(pick)
            k += 1
            continue
        score = [0.0] * len(chs)
        for i in range(n_det):
            base_w = eng.clone()
            inject_state(base_w, determinize(state_of(eng), me, seed * 1_000_003 + k * 1009 + i, known))
            hz = min(turn_of(base_w) + horizon, max_turn)
            for ci, keys in enumerate(keysets):
                c = base_w.clone()
                try:
                    c.answer_by_keys(list(keys))
                except Exception:
                    continue
                r = reach_target(c, {}, me, width=width, max_turn=hz, goal=goal, settled=True, prio=prio)
                used += r.nodes
                score[ci] += (1.0 + 0.5 * (hz - (r.turn or hz)) / max(1, hz)) if r.reached else 0.3 * r.best_fraction
        eng.answer(chs[max(range(len(chs)), key=lambda x: score[x])])
        k += 1
