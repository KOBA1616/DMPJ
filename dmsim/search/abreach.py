"""AB-MCTS 風の到達探索（試作、既定は無効。notes/ab-mcts-review-20261203.md §5 優先2）。

reachsearch.reach_target（層ごとの幅固定ビーム）と同じ目標・同じ重複除外・同じ点数（priority + GOAL_W*充足率）で、
層一括ではなく木で探す。各ノードに「次の未展開の手を開く」架空の子 GEN を置き、根から下りながら
「既存の子のどれか」と GEN をトンプソン抽出で比べる（幅と深さを動的に配分）。候補は有限個で決定的なので、GEN は
progressive widening（候補を点数順に1つずつ開く）と同じ。ノード評価は決定的なので、ノイズ幅は訪問回数で縮む項で与える。
予算は ノード数（max_nodes）と秒（max_sec）の両方で切る。"""
from __future__ import annotations

import math
import random
import time

from ..engine import Engine
from ..engine.loop import abstract
from ..engine.view import mana_pairs, defn_of, result_of, tapped_of, turn_of, zone_of
from .bestfirst import _Settler, priority
from .leaf_eval import Weights
from .reachsearch import GOAL_W, QUIET_KINDS, ReachResult, _quiet, board_met, fraction
from .turn import candidates, charge_only_policy


class _Node:
    __slots__ = ("eng", "d", "score", "pend", "kids", "n", "best", "dead", "parent")

    def __init__(self, eng, d, score, parent=None):
        self.eng, self.d, self.score, self.parent = eng, d, score, parent
        self.pend = None          # 未展開の手（点数順）。最初に GEN が選ばれた時に作る
        self.kids: list[_Node] = []
        self.n = 0                # この部分木を通った回数
        self.best = score         # 部分木の最大点
        self.dead = False         # これ以上開けない（候補なし・終局・重複）


def _key(cur, d):
    h, ctr = abstract(cur, "in_turn")
    deck_order = tuple(defn_of(cur, c) for c in zone_of(cur, "deck", 0))
    key = (h, deck_order, tuple(sorted(ctr.items())),
           tuple(sorted(dn + str(tp) for dn, tp in mana_pairs(cur))))
    if d["kind"] not in QUIET_KINDS:
        key += (d["kind"], tuple(tuple(x.get("keys", ())) for x in cur.log[-3:]))
    return key


def reach_target_ab(eng: Engine, target: dict, me: int = 0, max_nodes: int = 20000, max_sec: float | None = None,
                    max_turn: int = 6, w: Weights | None = None, opp_policy=None, prio=None, settled: bool = False,
                    goal=None, seed: int = 0, sigma: float = 0.25, max_cand: int = 6, best_out: list | None = None) -> ReachResult:
    """reach_target と同じ戻り値。nodes は子を作った回数（reach_target の nodes と同じ数え方）。"""
    w = w or Weights()
    prio = prio or priority
    rng = random.Random(seed)
    ts = _Settler(me, opp_policy or charge_only_policy, max_turn)
    met = (lambda e: goal.met(e)) if goal is not None else (lambda e: board_met(e, me, target))
    frac = (lambda e: goal.fraction(e)) if goal is not None else (lambda e: fraction(e, me, target))
    t0 = time.time()
    root_e = eng.clone()
    d = ts._settle(root_e)
    if met(root_e) and _quiet(d, settled):
        return ReachResult(True, 0, root_e, turn_of(root_e), 1.0)
    if d is None or result_of(root_e) is not None:
        return ReachResult(False, 0, None, None, frac(root_e))
    root = _Node(root_e, d, 0.0)
    seen = {_key(root_e, d)}
    nodes, best_fr = 0, 0.0
    lo, hi = 0.0, 1.0           # 点数の正規化（これまでの最小・最大）

    def norm(x):
        return (x - lo) / (hi - lo) if hi > lo else 0.5

    while nodes < max_nodes and not root.dead and (max_sec is None or time.time() - t0 < max_sec):
        path, cur = [root], root
        while True:
            if cur.pend is None:
                cs = candidates(cur.eng, cur.d, w, max_cand)
                cur.pend = list(cs)
            arms = [(c, norm(c.best) + rng.gauss(0, sigma / math.sqrt(c.n + 1))) for c in cur.kids if not c.dead]
            gen = None
            if cur.pend:
                prior = max([norm(cur.score)] + [norm(c.best) for c in cur.kids])   # 手を増やす価値 ≒ 今ある最良に並ぶ見込み
                gen = prior + rng.gauss(0, sigma / math.sqrt(len(cur.kids) + 1))
            if gen is None and not arms:
                cur.dead = True
                break
            if arms and (gen is None or max(a[1] for a in arms) >= gen):
                cur = max(arms, key=lambda a: a[1])[0]
                path.append(cur)
                continue
            ch = cur.pend.pop(0)
            nodes += 1
            child = cur.eng.clone()
            child.answer(ch)
            cd = ts._settle(child)
            if met(child) and _quiet(cd, settled):
                return ReachResult(True, nodes, child, turn_of(child), 1.0)
            if result_of(child) is not None:
                break
            fr = frac(child)
            best_fr = max(best_fr, fr)
            if best_out is not None and cd is not None:
                sc0 = prio(child, me, w) + GOAL_W * fr
                if not best_out or sc0 > best_out[0][0]:
                    best_out[:] = [(sc0, child)]
            if cd is None:       # 打ち切り（ターン超過など）: 展開はしないが充足率は記録（reach_target と同じ）
                break
            sc = prio(child, me, w) + GOAL_W * fr
            lo, hi = (sc, sc) if nodes == 1 else (min(lo, sc), max(hi, sc))
            k = _key(child, cd)
            if k in seen:
                break
            seen.add(k)
            nd = _Node(child, cd, sc, cur)
            cur.kids.append(nd)
            for p in path + [nd]:
                p.n += 1
                p.best = max(p.best, sc)
            break
        else:
            pass
        if not cur.pend and not any(not c.dead for c in cur.kids):
            cur.dead = True
        # 親へ「開き切った」を伝える
        for p in reversed(path):
            if not p.pend and all(c.dead for c in p.kids):
                p.dead = True
    return ReachResult(False, nodes, None, None, best_fr)


def fair_reach(eng: Engine, goal, strategy: str = "ab", n_det: int = 1, nodes: int = 300, width: int | None = None, horizon: int = 1,
               me: int = 0, max_turn: int = 8, seed: int = 0, opp_policy=None, known=(), vote: str = "count",
               chance_k: int = 3, widths: tuple = (), max_cands: int = 6, commit_eval: int = 0, commit_kinds: tuple = ("charge", "main"),
               commit_width: int | None = None, mode: str | None = None) -> dict:
    """公平版（山札・盾・相手手札を見ない）の M 到達。自分の決定ごとに観測が同じ n_det 個の決定化で到達探索を回し、
    各探索が最良（届いた局面、無ければ点数最大の局面）へ向かう最初の自分の手を多数決で採る。判定は真の局面で goal.met。
    strategy: "ab"（reach_target_ab、予算 nodes）か "beam"（reach_target、幅 width、先読み horizon ターン）。
    以前の既定 n_det=1・width=180（#914 の決定化不具合がある時の測定）: 同じCPU時間で 3×60・2×90・6×30 より3デッキとも到達率が高い(tools/budget_bench.py、2026-12-16、user1 21→25%・user2 12→25%・saga_user_v1 29→58%)。
    既定 chance_k=3・width=60（2026-12-16 koba 判断カード「探索も分布方式に切替」。修正後の3デッキ×20局で 20.0%、決定化1×180 は 21.7%で誤差内、CPU 約1.2倍）。chance_k=0 で従来の決定化 n_det 本。
    既定 width=120・horizon=1（2026-12-22、docs/search-budget-compare-20261216.md の追記）: 3デッキ計 16/72 と調整外の3デッキ 17/72 で 3×60・先読み2 と同等以上、CPU 約半分。
    chance_k>0: 決定化の代わりに、自分の次に引く札（山札の一番上）の種類ごとに分岐する（期待値ノード）。
      自分の見えない札（山札+盾）の多重集合で多い順に chance_k 種を採り、その種類を一番上に置いた並びで探索し、票を確率で重みづける（同種はまとめる）。
    widths（試作・既定オフ）: 段階的な拡幅。決定ごとに幅を小さい順に試し、届いた幅で止める（届かなければ最後の幅の結果で投票）。
    max_cands: 1局面で試す手の上限（reach_target に渡す）。
    mode: "vote"（ここ。決定化または次の1枚だけの分布）/ "dist"（reachdist.fair_reach_dist。引く・めくる・盾から来る札を全部その場で分ける分布方式。
      width（None なら dist の既定）・horizon・max_cands・chance_k（枝の数）を渡し、n_det・vote・widths は使わない）。None は chance.REACH_MODE（strategy="ab"、chance_k=0（決定化）、widths を指定した呼び出しは vote のまま）。
    commit_eval=N（試作・既定オフ、2026-12-22）: 取り消せない選択点（種類が commit_kinds、既定はマナに置く札と出す札）で選択肢が2つ以上なら、
      投票の代わりに、候補の上位 N 手のそれぞれを、分布方式と同じ分岐（次に引く札の種類ごと、確率は見えない札の分布 = _chance_branches、
      belief.pool.Pool.draw_dist と同じ数え方）で打ってから到達探索（幅 commit_width、既定 width）を続け、種類の確率で重みづけた期待値
      （届けば到達の点＋早さ、届かなければ到達探索が最良の局面に付けた点数）が最大の手を採る。全候補で同じ分岐を使う。分布で表せない2枚目以降の並びは、
      分岐ごとに仮の並び1つ（determinize）で代用している（chance_k=0 の時は決定化 n_det 本の等しい重み）。
      1つの世界でだけ良い手を選ぶ誤り（docs/fair-gap-20261222.md の型1）向け。札・デッキに依らない。
    戻り値 {"reached", "turn", "nodes"}。"""
    from . import chance
    if width is None:
        width = 120        # vote の既定（PR #946）。dist の既定は fair_reach_dist が持つ
        dist_kw = {}
    else:
        dist_kw = {"width": width}
    if strategy == "beam" and (mode == "dist" or (mode is None and chance.REACH_MODE == "dist" and chance_k > 0 and not widths and not commit_eval)):
        from .reachdist import fair_reach_dist
        return fair_reach_dist(eng, goal, me, **dist_kw, horizon=horizon, branches=chance_k or 3, max_turn=max_turn, seed=seed,
                               opp_policy=opp_policy, known=known, max_cands=max_cands)
    from collections import Counter
    from ..engine.view import active_of, inject_state, state_of
    from .infoset import determinize
    from .reachsearch import reach_target
    opp_policy = opp_policy or charge_only_policy
    ts = _Settler(me, opp_policy, max_turn)
    from . import rust_beam
    if strategy == "beam" and rust_beam.enabled():   # 真の局面も最初から Rust で進める（判断ごとに包み直さない。結果は同じ）
        from ..engine import rustcore
        eng = rustcore.maybe_rust(eng)
    eng = eng.clone()
    used, k = 0, 0
    while True:
        d = ts._settle(eng)
        if goal.met(eng) and turn_of(eng) <= max_turn:   # 上限ターンを超えた到達は届いたと数えない（reach_target と同じ。公平探索で自分の5T目に届いた局が到達に入っていた）
            return {"reached": True, "turn": turn_of(eng), "nodes": used, "engine": eng}
        if d is None or result_of(eng) is not None:
            return {"reached": False, "turn": None, "nodes": used, "last": eng}   # last: 届かずに止まった真の局面（診断用。engine は届いた時だけ）
        votes: Counter = Counter()
        avail = {o["key"] for o in d["options"]}
        base = len(eng.log)
        branches = _chance_branches(eng, me, chance_k, known) if chance_k else [(None, 1.0)] * n_det
        if commit_eval and d["kind"] in commit_kinds and len(d["options"]) > 1:
            cands = candidates(eng, d, Weights(), max_cands)[:commit_eval]
            if len(cands) > 1:
                best_v, best_c = None, None
                for ch in cands:
                    keys = [d["options"][j]["key"] for j in ch]
                    v = 0.0
                    for i, (top, pw) in enumerate(branches):   # 候補ごとに同じ世界を作り直す（状態は打った手で書き換わるので使い回さない）
                        st = determinize(state_of(eng), me, seed * 1_000_003 + k * 1009 + i, known)
                        if top is not None:
                            _put_on_top(st, me, top, known)
                        e = eng.clone()
                        inject_state(e, st)
                        ed = e.advance()
                        if ed is None or ed["kind"] != d["kind"] or not all(x in {o["key"] for o in ed["options"]} for x in keys):
                            continue
                        e.answer_by_keys(keys)
                        t0 = turn_of(e)
                        hz = min(t0 + horizon, max_turn)
                        out: list = []
                        r = reach_target(e, {}, me, width=commit_width or width, max_turn=hz, goal=goal, best_out=out, max_cands=max_cands)
                        used += r.nodes
                        if r.reached:   # 届いた世界は、届かない世界のどの点数より上（早いほど上）
                            v += pw * GOAL_W * (2.0 + 0.5 * max(0, hz - r.turn) / max(1, hz - t0))
                        else:           # 届かない世界は、到達探索が最良の局面に付けた点数（priority + GOAL_W×充足率。投票の「最良の局面」と同じ物差し）
                            v += pw * (out[0][0] if out else priority(e, me, Weights()) + GOAL_W * goal.fraction(e))
                    if best_v is None or v > best_v + 1e-9:
                        best_v, best_c = v, keys
                eng.answer_by_keys(best_c)
                k += 1
                continue
        for i, (top, pw) in enumerate(branches):
            e = eng.clone()
            st = determinize(state_of(eng), me, seed * 1_000_003 + k * 1009 + i, known)
            if top is not None:
                _put_on_top(st, me, top, known)
            inject_state(e, st)
            hz = min(turn_of(e) + horizon, max_turn)
            for wd in (widths or (width,)):
                out: list = []
                if strategy == "ab":
                    r = reach_target_ab(e, {}, me, max_nodes=nodes, max_turn=hz, goal=goal, seed=seed + i, best_out=out)
                else:
                    r = reach_target(e, {}, me, width=wd, max_turn=hz, goal=goal, best_out=out, max_cands=max_cands)
                used += r.nodes
                if r.reached:
                    break
            fin = r.engine if r.reached else (out[0][1] if out else None)
            if fin is None:
                continue
            # 票の重み（見えない山札への備え）: count=全決定化が1票 / reached=届いた決定化があればそれだけが投票 / speed=届いた決定化を早いターンほど重く（届かなかった票は軽く）
            wgt = 1.0
            if vote == "reached":
                wgt = 1.0 if r.reached else 1e-3
            elif vote == "speed":
                wgt = (1.0 + 2.0 * (1 + max(0, hz - turn_of(fin))) / max(1, hz - turn_of(e) + 1)) if r.reached else 0.3
            for ent in fin.log[base:]:
                if ent["p"] == me:
                    votes[tuple(ent["keys"])] += wgt * pw
                    break
        for keys, _ in votes.most_common():
            if all(x in avail for x in keys):
                eng.answer_by_keys(list(keys))
                break
        else:
            eng.answer(list(range(d["min"])) if d["min"] else [0])
        k += 1


def _chance_branches(eng: Engine, me: int, k: int, known=()) -> list:
    """自分の見えない札（山札+盾）の種類ごとの確率から、多い順に k 種を (定義ID, 確率) で返す（同種まとめ。試作）。"""
    from collections import Counter
    from .infoset import hidden_cids
    s = eng.s
    cids = [c for c in hidden_cids(s, me, known)[me] if c in s.zones["deck"][me] or c in s.zones["shield"][me]]
    if not cids or not s.zones["deck"][me]:
        return [(None, 1.0)]
    cnt = Counter(s.cards[c].defn for c in cids)
    n = len(cids)
    # 同じ枚数の種類は定義IDの順にする。Counter の並び（= 真の山札の上からの順）のままだと、真の次の1枚が先頭の世界に入りやすくなり、
    # 見えない札を手の選択に使ってしまう（2026-12-22 に発見。真の1枚が分岐に入る割合が、本来の34%でなく67%だった）
    return [(t, c / n) for t, c in sorted(cnt.items(), key=lambda x: (-x[1], x[0]))[:k]]


def _put_on_top(st, me: int, defn: str, known=()) -> None:
    """決定化済みの状態 st で、自分の山札の一番上が defn になるよう、見えない札どうしで中身を入れ替える（試作）。"""
    from .infoset import hidden_cids
    deck = st.zones["deck"][me]
    if not deck:
        return
    hid = set(hidden_cids(st, me, known)[me])
    top = deck[0]
    if top not in hid or st.cards[top].defn == defn:
        return
    for c in hid:
        if c != top and st.cards[c].defn == defn:
            a, b = st.mut_card(top), st.mut_card(c)   # copy-on-write: 直接書くと共有している真の局面まで変わる
            a.defn, b.defn = b.defn, a.defn
            return
