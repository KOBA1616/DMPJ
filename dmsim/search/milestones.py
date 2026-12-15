"""中間目標の蒸留（汎用）: 山札可視の探索が見つけた勝ち局から、自分の各ターン終了時の資源の水準（マナ・墓地・場・手札の枚数）を集め、
山札を見ない公平探索のビームの順位づけに「前のターンの水準に対する不足」を足す。デッキ・コンボに依らない特徴量だけを使う。
  ms = collect(rules, deck, seeds, ...)            -> {自分のターン t: 特徴量の平均}
  prio = milestone_prio(ms, weight)                -> reach_target / fair_reach の prio に渡す"""
from __future__ import annotations

from ..engine import Engine
from ..engine.view import turn_of
from .bestfirst import priority

FEATS = ("mana", "graveyard", "bz", "hand")


def features(eng: Engine, me: int = 0) -> tuple:
    return tuple(len(eng.zlist(z, me)) for z in FEATS)


def own_turn_index(eng: Engine, first: bool) -> int:
    t = turn_of(eng)
    return (t + 1) // 2 if first else t // 2


def _end_of_turn_features(rules, deck, opp_deck, seed, first_player, log, me: int = 0) -> dict:
    """勝ち局の記録を再生して、自分の各ターンの終了時の特徴量を返す {t: 特徴量}。自分のターン中の最後の決定と、
    次の相手のターンの最初の決定（最後の操作の結果を含む）で測る。"""
    eng = Engine.new_game(rules, [deck, opp_deck], seed, first_player)
    first = first_player == 0
    out: dict = {}
    closed: set = set()
    for entry in log:
        d = eng.advance()
        if d is None:
            break
        t = own_turn_index(eng, first)
        mine = (turn_of(eng) % 2 == 1) == first
        if mine:
            out[t] = features(eng, me)
        elif t not in closed:
            out[t] = features(eng, me)
            closed.add(t)
        eng.answer(entry["choice"])
    return out


def collect(rules, deck, seeds, goal, opp_deck=None, width: int = 1000, max_own_turn: int = 4, me: int = 0, opp_setup=None) -> dict:
    """seeds で山札可視の到達探索(goal=勝ち)を回し、勝てた局の各ターン終了時の特徴量の平均を返す {t: (平均…)}。n も付ける。"""
    from .reachsearch import reach_target
    acc: dict = {}
    n = 0
    for sd in seeds:
        fp = sd % 2
        od = list(opp_deck or ["T001"] * 40)
        e = Engine.new_game(rules, [deck, od], sd, fp)
        r = reach_target(e, {}, me, width=width, max_turn=2 * max_own_turn, goal=goal, settled=True)
        if not r.reached:
            continue
        n += 1
        for t, f in _end_of_turn_features(rules, deck, od, sd, fp, r.engine.log, me).items():
            acc.setdefault(t, []).append(f)
    return {"n": n, "turns": {t: tuple(sum(x[i] for x in v) / len(v) for i in range(len(FEATS))) for t, v in acc.items()}}


def milestone_prio(ms: dict, weight: float = 20.0, first_of=None):
    """prio(eng, me, w): 既定の局面評価 + weight × (前のターンの水準に対する不足の合計)の符号反転。
    ms は collect の戻り値（または {"turns": {...}}）。first_of(eng)->bool で先手かを渡す（既定: 先手=自分が first_player）。"""
    turns = ms["turns"] if "turns" in ms else ms

    def prio(eng, me, w):
        base = priority(eng, me, w)
        first = (eng.s.first_player == me) if first_of is None else first_of(eng)
        t = own_turn_index(eng, first)
        tg = turns.get(t - 1) or turns.get(max((k for k in turns if k < t), default=0))
        if not tg:
            return base
        have = features(eng, me)
        short = sum(max(0.0, tg[i] - have[i]) for i in range(len(FEATS)))
        return base - weight * short

    return prio
