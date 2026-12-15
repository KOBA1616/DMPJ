"""勝ち切り用の縮約した初期盤面 M' を、勝ち手順（台本）から自動で求める（試作、2026-12-14）。

ループ用の M とは別に、台本の k 手目まで進めた局面を盤面 spec にし（手札・場・墓地・マナ）、
「残りの台本 script[k:] を手順実行器で再生して勝てる」を条件に eval/shrink で札を外す。
残った札の集合が M'（k 手目から手順どおりに勝つ最小の盤面）。どの入口・証明書でも同じ手順で求まる。

  m = derive(rules, ls, cert, script, k)   # {"k", "spec", "spec_min", "size", "size_min", "wins"}
"""
from __future__ import annotations
from ..play_api import global_turns

from ..engine import scenario as sc
from ..eval import executor as X
from ..eval import shrink as S

ZONES = ("hand", "bz", "graveyard", "mana")


def snapshot_spec(eng, me: int = 0) -> dict:
    """エンジン局面から自分の盤面 spec を作る（山札・シールドは入れない。残りは filler で埋まる）。"""
    s = eng.s
    return {"p0": {z: [s.cards[c].defn for c in s.zones[z][me]] for z in ZONES if s.zones[z][me]}, "filler": "T001"}


def _size(spec: dict) -> int:
    return sum(len(v) for v in spec["p0"].values())


def wins_from(rules, ls, cert, script, k, spec, *, max_turn: int = 4, seed: int = 1, at_turn: int | None = None, opp_level: int = 1) -> bool:
    """spec の盤面から script[k:] を手順どおりに実行して勝てるか。"""
    try:
        spec = {**spec, "seed": seed}
        if opp_level:   # 相手の盾にトリガーを置く（build_start と同じ。以前は相手段階0で縮約していて、実戦の相手に通らない M' になった）
            import random

            from ..search.api import resistance
            opp, odeck = resistance(opp_level)
            spec["p1"] = dict(spec.get("p1") or {}, shield=random.Random(seed * 104729 + opp_level).sample(odeck, opp.shields))
        e = sc.build(rules, spec)
    except (KeyError, StopIteration):
        return False
    if at_turn is not None:
        # 探索で届いた局面と同じ条件にする: M' に着いた通しターン at_turn（残りのターン数が減る）、場の札はそのターンに出たばかり（召喚酔い）
        e.s.turn = at_turn
        for c in e.s.zones["bz"][0]:
            e.s.mut_card(c).entered_turn = at_turn
    r = X.execute(rules, ls, cert, script[k:], seed, max_turn=max_turn, start=e, check_loop=False, wait=False, opp_level=opp_level)
    return bool(r["procedural"])


def derive(rules, ls, cert, script, k: int, seed: int = 1, *, max_turn: int = 4, at_turn: int | None = None, order: tuple | None = None, opp_level: int = 1) -> dict | None:
    """seed の局で台本を k 手目まで実行した局面から M' を縮約で求める。k 手目まで届かなければ None。"""
    r = X.execute(rules, ls, cert, script, seed, max_turn=max_turn, stop_at=k, opp_level=opp_level)
    eng = r.get("engine")
    if eng is None:
        return None
    spec = snapshot_spec(eng)
    cache: dict = {}

    def test(sp):
        key = repr(sp)
        if key not in cache:
            cache[key] = wins_from(rules, ls, cert, script, k, sp, max_turn=max_turn, at_turn=at_turn, opp_level=opp_level)
        return cache[key]
    test.cache = cache
    ok = test(spec)
    if not ok:
        return {"k": k, "spec": spec, "wins": False, "size": _size(spec)}
    res = S.shrink(spec, test, order=order) if order else S.shrink(spec, test)
    smin = getattr(res, "spec", spec)
    return {"k": k, "spec": spec, "spec_min": smin, "wins": True, "size": _size(spec), "size_min": _size(smin)}


def generalize(rules, ls, cert, script, k: int, spec_min: dict, *, name: str, max_turn: int = 4, opp_level: int = 1):
    """M' の各札を filler に入れ替えても勝てるなら「名前が要らない枠」（元の札の種別の札なら何でもよい）にして、述語の LoopSpec にする。
    名前が必要な札だけ名前で指す。名前固定のままだと別の札で同じ役を果たす局を取りこぼし、到達率が不当に低くなる。"""
    from ..base.loopspec import LoopSpec, Pred
    cur = {"p0": {z: list(v) for z, v in spec_min["p0"].items()}, "filler": spec_min.get("filler", "T001")}
    keep: list[tuple[str, str, bool]] = []   # (zone, 札, 名前が要るか)
    for z in list(cur["p0"]):
        for i, n in enumerate(list(cur["p0"][z])):
            cand = S.replaced(cur, "p0", z, i, cur["filler"])
            free = wins_from(rules, ls, cert, script, k, cand, max_turn=max_turn, opp_level=opp_level)
            if free:
                cur = cand
            keep.append((z, n, not free))
    preds: dict[tuple, int] = {}
    for z, n, named in keep:
        match = ("n", n) if named else ("t", tuple(sorted(rules.cards[n].types)))
        preds[(z, match)] = preds.get((z, match), 0) + 1
    minimal = [Pred(0, {"name": m[1]} if m[0] == "n" else {"types": list(m[1])}, cnt, ">=", zone=z)
               for (z, m), cnt in sorted(preds.items(), key=lambda kv: repr(kv[0]))]
    return LoopSpec(name=name, kind="deterministic", minimal=minimal, delta={}, source={})


def reach_table(rules, ls, cert, script, ks, seeds, *, max_turn: int = 4) -> list[dict]:
    """M（入口）から始めて、台本を k 手目まで進められた割合（M→M' の到達の下限: 台本の筋だけをたどる）と、そこから残りの台本で勝てた割合。
    ループ中に M' を目指す探索（台本以外の筋）はこの下限より高くなりうる。キル率 ＝ 開幕→M の到達 × M→M' × M'→勝ち。"""
    out = []
    for k in ks:
        reach = win = 0
        for sd in seeds:
            r = X.execute(rules, ls, cert, script, sd, max_turn=max_turn, stop_at=k)
            eng = r.get("engine")
            if eng is None:
                continue
            reach += 1
            w = X.execute(rules, ls, cert, script[k:], sd, max_turn=max_turn, start=eng, check_loop=False, wait=False)
            win += bool(w["procedural"])
        n = len(list(seeds)) or 1
        out.append({"k": k, "reach": round(reach / n, 3), "win_given_reach": round(win / reach, 3) if reach else None, "rate": round(win / n, 3)})
    return out


def select_k(table: list[dict]) -> int | None:
    """到達×勝ち切り（rate）が最大の k。同率なら後ろの k（M' が小さい）。"""
    best = max(table, key=lambda t: (t["rate"], t["k"]), default=None)
    return best["k"] if best else None


def target_of(spec_min: dict) -> dict:
    """M' の盤面 spec（名前で書いた札）を reachsearch の目標 {ゾーン: {札ID: 枚数}} にする。"""
    from collections import Counter
    return {z: dict(Counter(v)) for z, v in spec_min["p0"].items()}


def measure_via_target(rules, ls, cert, script, k: int, spec_min: dict, seeds, *, width: int = 100, max_turn: int = 4, opp_level: int = 1) -> dict:
    """入口 M から M'(k) の盤面を目標に探索（台本の筋に縛られない）して届いた局を、残りの台本で実行して勝ち切りを測る。
    キル率の M 以降の部分 ＝ M→M' 到達 × M'→勝ち（rate）。台本どおりの下限 reach_table と比べる用。"""
    from ..search import api as RS
    tgt, reach, win, turns = target_of(spec_min), 0, 0, []
    seeds = list(seeds)
    for sd in seeds:
        e, _deck, _opp = X.build_start(rules, ls, sd, opp_level)
        r = RS.reach_target(e, tgt, 0, width=width, max_depth=60, max_turn=global_turns(max_turn))   # reach_target の max_turn は通しターン、ここの max_turn は自分のターン（execute と同じ）
        if not r.reached:
            continue
        reach += 1
        turns.append(r.turn)
        w = X.execute(rules, ls, cert, script[k:], sd, max_turn=max_turn, start=r.engine, check_loop=False, wait=False, opp_level=opp_level)
        win += bool(w["procedural"])
    n = len(seeds) or 1
    return {"k": k, "reach": round(reach / n, 3), "win_given_reach": round(win / reach, 3) if reach else None, "rate": round(win / n, 3), "reach_turns": turns}


class AnyGoal:
    """複数の M' の盤面のどれかに届けばよい目標（reachsearch.reach_target の goal 口）。met になった時に、どの M' かを hit に残す。"""

    def __init__(self, cands: list[dict]):
        self.cands = cands   # [{"k", "at_turn", "target"}]
        self.hit: dict | None = None

    def met(self, eng) -> bool:
        from ..search import api as RS
        for c in self.cands:
            if RS.board_met(eng, 0, c["target"]):
                self.hit = c
                return True
        return False

    def fraction(self, eng) -> float:
        from ..search import api as RS
        return max((RS.fraction(eng, 0, c["target"]) for c in self.cands), default=0.0)


def enumerate_strict(rules, ls, cert, script, ks, at_turns, *, seeds=(5,), orders=(None,), max_turn: int = 4, opp_level: int = 1) -> list[dict]:
    """厳密な M'（着手ターン・召喚酔い込みで手順どおり勝てる）を k と at_turn の組ごとに求めて並べる。作れない組は除く。"""
    out, seen = [], set()
    for k in ks:
        for at in at_turns:
            for sd in seeds:
                for od in orders:
                    m = derive(rules, ls, cert, script, k, seed=sd, max_turn=max_turn, at_turn=at, order=od, opp_level=opp_level)
                    if not (m and m.get("wins")):
                        continue
                    tg = target_of(m["spec_min"])
                    key = (k, repr(sorted((z, sorted(v.items())) for z, v in tg.items())))
                    if key not in seen:   # 同じ k・同じ盤面は1つにまとめる
                        seen.add(key)
                        out.append({"k": k, "at_turn": at, "target": tg, "size": m["size_min"]})
    return out


def measure_any(rules, ls, cert, script, cands, seeds, *, width: int = 100, max_turn: int = 4, opp_level: int = 1) -> dict:
    """cands のどれかに届けば、その M' の k から残りの台本で実行する（(3) 厳密な M' の複数列挙）。"""
    from ..search import api as RS
    reach = win = 0
    hits: list = []
    seeds = list(seeds)
    for sd in seeds:
        e, _deck, _opp = X.build_start(rules, ls, sd, opp_level)
        g = AnyGoal(cands)
        r = RS.reach_target(e, {}, 0, width=width, max_depth=60, max_turn=global_turns(max_turn), goal=g)   # 通しターンに換算（execute の max_turn は自分のターン）
        if not r.reached or g.hit is None:
            continue
        reach += 1
        hits.append((g.hit["k"], g.hit["at_turn"]))
        w = X.execute(rules, ls, cert, script[g.hit["k"]:], sd, max_turn=max_turn, start=r.engine, check_loop=False, wait=False, opp_level=opp_level)
        win += bool(w["procedural"])
    n = len(seeds) or 1
    return {"reach": round(reach / n, 3), "win_given_reach": round(win / reach, 3) if reach else None, "rate": round(win / n, 3), "hits": hits}


def measure_direct(rules, ls, target: dict, seeds, *, budget: int = 1500, width: int = 100, max_own_turn: int = 4, opp_level: int = 1) -> dict:
    """台本に頼らず、勝ちを直接探す版（山札可視の探索 CHEAT: 上限の測定。公平探索の数字ではない）。
    開幕→目標盤面 target（M' 相当・省略は {} = 開幕のまま）へ届いた局の続きから、自分の max_own_turn ターン目までに勝つ率。
    戻り: {reach, win（勝った局数）, rate（全局に対する率）, own_turns（勝った自分のターン）}。台本の実行（手順どおり）との比較用。"""
    from ..play_api import play_cheat
    from ..search import api as RS
    from ..search.api import own_turn
    from ..eval.lockcheck import lock_probe
    seeds = list(seeds)
    reach = win = 0
    turns: list[int] = []
    for sd in seeds:
        e, deck, opp = X.build_start(rules, ls, sd, opp_level)
        start = e
        if target:
            r = RS.reach_target(e, target, 0, width=width, max_depth=60, max_turn=global_turns(max_own_turn))   # reach_target の max_turn は通しターン
            if not r.reached:
                continue
            start = r.engine
        reach += 1
        _res, eng = play_cheat(rules, deck, [], sd, first_player=0, max_turn=max_own_turn, budget=budget, start=start.clone(), lock_judge=lock_probe, opp=opp)
        rr = eng.s.result or {}
        if rr.get("winner") == 0:
            wt = own_turn(eng, 0, rr.get("turn"))
            if wt <= max_own_turn:
                win += 1
                turns.append(wt)
    n = len(seeds) or 1
    return {"reach": round(reach / n, 3), "win": win, "rate": round(win / n, 3), "own_turns": turns}
