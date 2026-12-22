"""公平版ターン探索。真の山札・盾を見ず、決定化した局面で TurnSearch を回して多数決で手を選ぶ。

1手ごとに、観測（見えるカード＋公開イベント）が同じ複数の決定化で TurnSearch を回し、各探索が選んだ
「そのターンの最初の自分の選択」（意味キー）を数えて最多を真の局面に適用する。選んだ後に観測が増える
（めくった等）ので、次の手でまた決定化し直す。真の順序は決定化で捨てるので、結果は観測だけに依存する。

mode="dist"（分布方式、docs/hidden-info-design.md の E3）: 決定化ごとの多数決の代わりに1つの探索（DistTurnSearch）を回し、引く・めくる・
盾から来る札をその場ごとに確率で分けて、手を期待値で比べる。勝ちは 1e9 なので、まず勝つ確率、次に局面の評価を最大にする。
既定は chance.FAIR_MODE（環境変数 DMSIM_FAIR_MODE で切り替え）。"""
from __future__ import annotations

import random
from collections import Counter

from ..engine import Engine
from ..engine.loop import abstract
from . import chance
from .leaf_eval import WIN, Weights
from .turn import Detectors, TurnSearch, candidates, charge_only_policy, is_burn_loop, is_engine_loop, verify
from .infoset import determinize
from ..engine.view import active_of, inject_state, state_of
from ..belief.pool import hidden_cids


def _own_decision(eng: Engine, me: int, opp_policy):
    """相手の決定を相手役に答えさせて、自分の決定かターン終了まで進める。"""
    while True:
        d = eng.advance()
        if d is None or active_of(eng) != me:
            return None
        if d["player"] == me:
            return d
        eng.answer(opp_policy(eng, d))


def _loop_sig(lp: dict) -> tuple:
    return (lp.get("kind"), lp.get("length"), lp.get("win_by"), tuple(sorted((lp.get("delta") or {}).items())))


class DistTurnSearch(TurnSearch):
    """TurnSearch の深さ優先探索に偶然の節を足した版。見えない札が新しく見える手は chance.step で確率つきに分け、値を平均する。
    - 予算は、根の手どうしで等分し、偶然の枝には確率に比例して配る（余りは次へ回す）。最初の手が予算を使い切って比べられなくなるのを防ぐ。
    - 既に調べた局面は、その値を使う（平均に入れるため）。まだ調べている途中の局面（同じ所へ戻る手）は選ばない。
    - ループのまとめ回し・登録簿の手順は、引き直した1通りの並びで試す（途中で見える札は分けない）。"""

    def __init__(self, me: int, budget: int, weights=None, opp_policy=charge_only_policy, value_fn=None, branches: int = 3, seed: int = 0, known=()):
        super().__init__(me, budget, weights, opp_policy=opp_policy, value_fn=value_fn)
        self.branches, self.rnd, self.known = branches, random.Random(seed), known
        self.table: dict = {}       # 局面の鍵 -> 結果（None は調べている途中）
        self.depth = 0

    def _tkey(self, eng: Engine) -> tuple:
        h, ctr = abstract(eng, "in_turn")
        ex = eng.tkey_extra() if hasattr(eng, "tkey_extra") else None
        if ex is None:
            s = eng.s
            ex = (tuple(sorted((c.defn, c.tapped) for c in (s.cards[x] for p in (0, 1) for x in s.zones["mana"][p]))),
                  tuple(len(s.zones[z][p]) for p in (0, 1) for z in ("hand", "shield", "graveyard", "bz")))
        return (h, tuple(sorted(ctr.items()))) + tuple(ex)

    def _share(self, k: float) -> int:
        """残り予算のうち 1/k を取り分け、取り分けなかった分を返す（終わったら _back で戻す）。"""
        mine = max(1, int(self.left / k)) if self.left > 0 else 0
        rest, self.left = self.left - mine, mine
        return rest

    def _try(self, eng: Engine, choice, det: Detectors) -> tuple | None:
        """手 choice の期待値と、一番確からしい枝の葉。どの枝も途中の局面へ戻るだけなら None。"""
        outs = chance.step(eng, choice, self.me, self._settle, self.branches, self.rnd, self.known)
        self.left -= len(outs)
        self.stats.nodes += len(outs)
        val = wt = 0.0
        head, ptot = None, sum(p for p, _, _ in outs)
        for p, child, _ in outs:
            if self.left <= 0 and head is not None:
                break                          # 予算切れ: 残りの枝は打ち切りの先読みを重ねず、調べた枝だけで平均する
            rest = self._share(max(1.0, ptot / p))
            ptot -= p
            r = self._search(child, det.fork())
            self.left += rest
            if r is None:
                continue
            val, wt = val + p * r[0], wt + p
            if head is None or p > head[0]:
                head = (p, r)
        return None if head is None else (val / wt, head[1][1], head[1][2])

    def _search(self, eng: Engine, det: Detectors) -> tuple | None:
        d = self._settle(eng)
        if d is None:
            return self._eval(eng), eng, ()
        if self._below_floor(eng):
            return -WIN / 2, eng, ()
        if self.left <= 0:
            leaf = self._rollout(eng)
            return self._eval(leaf), leaf, ()
        key = self._tkey(eng)
        best: tuple | None = None
        cert = det.observe(eng)
        if cert is not None and verify(eng, cert, times=1).verified >= 1:
            for ff, lp in self._stocks(eng, cert):
                self.left -= 1 + int(lp["stocked"])      # まとめ回しも予算に数える（数えないと、回すループが尽きない盤面で探索が終わらない）
                self.stats.nodes += 1
                r = self._search(ff, Detectors.new(ff, self.me, self.draw_discard))
                if r is not None and (best is None or r[0] > best[0]):
                    best = (r[0], r[1], (lp,) + r[2])
                if best is not None and best[0] >= WIN - 1000:
                    break
            if best is not None:
                return best
            if is_engine_loop(cert, self.me) and not is_burn_loop(cert, self.me):
                return None
        if key in self.table:
            return self.table[key]
        self.table[key] = None
        for child, lp in self._macro_children(eng, d):
            self.left -= 1
            self.stats.nodes += 1
            r = self._search(child, det.fork())
            if r is not None and (best is None or r[0] > best[0]):
                best = (r[0], r[1], (lp,) + r[2])
            if best is not None and best[0] >= WIN - 1000:
                self.table[key] = best
                return best
        cands = chance.merge_hidden(eng, d, candidates(eng, d, self.w, self.combo_cap))
        if self._rf and len(cands) > 1:
            cands = self._repeat_order(eng, d, cands)
        if self.order_fn is not None and len(cands) > 1:
            cands = self.order_fn(eng, d, cands)
        root, self.depth = self.depth == 0, self.depth + 1
        for i, ch in enumerate(cands):
            if self.left <= 0 and best is not None:
                break
            rest = self._share(len(cands) - i) if root else 0
            r = self._try(eng, ch, det)
            self.left += rest
            if r is not None and (best is None or r[0] > best[0]):
                best = r
            if best is not None and best[0] >= WIN - 1000:
                break
        self.depth -= 1
        if best is None and not root:      # どの手も途中の局面へ戻るだけ
            del self.table[key]
            return None
        if best is None:
            leaf = self._rollout(eng.clone())
            best = (self._eval(leaf), leaf, ())
        self.table[key] = best
        return best


class FairTurnSearch:
    def __init__(self, me: int, budget: int = 200, n_det: int = 8, seed: int = 0, weights=None,
                 opp_policy=charge_only_policy, known=(), value_fn=None, lookahead: int = 0,
                 mode: str | None = None, branches: int = 3, commit: bool = True, laps=None):
        """mode: "vote"（決定化 n_det 個の多数決）/ "dist"（分布方式。1手の予算は同じ総量 budget×n_det）。None は chance.FAIR_MODE。
        commit（dist だけ）: 見えない札が新しく見えるまで、前の探索で見つけた手順を続ける。"""
        self.mode, self.branches, self.commit = mode or chance.FAIR_MODE, branches, commit
        self.searches = self.kept = 0
        self.me, self.budget, self.n_det, self.seed = me, budget, n_det, seed
        self.weights, self.opp_policy, self.known = weights, opp_policy, set(known)
        self.value_fn = value_fn            # 葉の評価の差し替え f(eng, me)。leaf_parts.make_value_fn など
        if lookahead > 0:                   # 複数ターン探索: 葉を次の自分のターンの小探索で評価する（search/multiturn.py）
            from .multiturn import make_lookahead_value_fn
            self.value_fn = make_lookahead_value_fn(value_fn, lookahead, opp_policy, weights)
        self.laps = laps                    # 周のまとめ手（search.lapmove の LapBook 相当: moves・goals を持つ物）。None（既定）は従来どおり
        self.lap_stats: list = []
        self.nodes = 0
        self.loops: list[dict] = []         # 決定化の探索で試したループの候補（記録のみ。手の選び方には使わない）
        self.chosen: list[dict] = []        # 採った手に投票した決定化の探索が、その手順で使ったループ（証明書）
        self._plans: dict = {}              # 手（keys）→ その手に最初に投票した決定化の st.chosen

    def _vote(self, eng: Engine, d: dict, k: int) -> Counter:
        votes: Counter = Counter()
        base = len(eng.log)
        avail = {o["key"] for o in d["options"]}
        for i in range(self.n_det):
            if i and self._decided(votes, self.n_det - i, avail):
                break                               # 残りの決定化が全部2位に入っても首位は変わらない
            e = eng.clone()
            inject_state(e, determinize(state_of(eng), self.me, self.seed * 1_000_003 + k * 1009 + i, self.known))
            leaf, st = TurnSearch(self.me, self.budget, self.weights, opp_policy=self.opp_policy,
                                value_fn=self.value_fn).run(e)
            self.nodes += st.nodes
            self.loops += [dict(lp, decision=k) for lp in st.loops]
            for ent in leaf.log[base:]:
                if ent["p"] == self.me:
                    keys = tuple(ent["keys"])
                    votes[keys] += 1
                    if st.chosen and keys not in self._plans:
                        self._plans[keys] = st.chosen
                    break
        return votes

    @staticmethod
    def _decided(votes: Counter, remaining: int, avail) -> bool:
        """首位が使える手で、2位との差が残り回数より大きければ、結果（最多の手）は確定している。"""
        mc = votes.most_common(2)
        if not mc or not all(x in avail for x in mc[0][0]):
            return False
        second = mc[1][1] if len(mc) > 1 else 0
        return mc[0][1] - second > remaining

    def _record_plan(self, keys, k: int) -> None:
        """採った手の計画にあった証明書のループを chosen に残す（同じループは最初の1回だけ。手の選び方は変えない）。"""
        seen = {_loop_sig(lp) for lp in self.chosen}
        for lp in self._plans.get(keys, ()):
            if _loop_sig(lp) not in seen:
                seen.add(_loop_sig(lp))
                self.chosen.append(dict(lp, evidence="determinized", decision=k))

    def _lap_agent(self):
        if self.laps is None or not self.laps.moves or not self.laps.goals:
            return None
        from .lapmove import LapAgent
        a = LapAgent(self.me, self.laps.moves, self.laps.goals, self.opp_policy, seed=self.seed, worlds=max(3, self.n_det))
        self.lap_stats.append(a.stats)
        return a

    def run(self, eng: Engine) -> Engine:
        """eng（自分の決定待ち）から自分のターンを最後まで進めた Engine を返す。eng は変更しない。"""
        if self.mode == "dist":
            return self._run_dist(eng)
        eng = eng.clone()
        k = 0
        agent = self._lap_agent()
        while (d := _own_decision(eng, self.me, self.opp_policy)) is not None:
            if agent is not None and agent.may_start(eng, d) and agent.advance_to_win(eng) is not None:
                k += 1
                continue                            # まとめ手で進んだ（勝った・M' に届かず止めた）。続きは進んだ局面から
            self._plans = {}
            votes = self._vote(eng, d, k)
            avail = [o["key"] for o in d["options"]]
            for keys, _ in votes.most_common():
                if all(x in avail for x in keys):
                    self._record_plan(keys, k)
                    eng.answer_by_keys(list(keys))
                    break
            else:                                   # 投票が使えない時は先頭の選択肢（最小数）
                eng.answer(list(range(d["min"])) if d["min"] else [0])
            k += 1
        return eng

    def _run_dist(self, eng: Engine) -> Engine:
        eng, k = eng.clone(), 0
        w = self.weights or Weights()
        plan: list = []
        plan_hid = None
        agent = self._lap_agent()
        while (d := _own_decision(eng, self.me, self.opp_policy)) is not None:
            k += 1
            if agent is not None and agent.may_start(eng, d) and agent.advance_to_win(eng) is not None:
                plan = []
                continue                            # まとめ手で進んだ。続きは進んだ局面から
            hid = tuple(tuple(x) for x in hidden_cids(state_of(eng), self.me, self.known).values())
            avail = {o["key"] for o in d["options"]}
            if self.commit and plan and hid == plan_hid and all(x in avail for x in plan[0]):
                eng.answer_by_keys(list(plan.pop(0)))
                self.kept += 1
                continue
            e = eng.clone()
            inject_state(e, determinize(state_of(eng), self.me, self.seed * 1_000_003 + k * 1009, self.known))
            cs = chance.merge_hidden(e, d, candidates(e, d, w, 6))
            if len(cs) == 1:
                eng.answer(cs[0])
                continue
            base = len(eng.log)
            ts = DistTurnSearch(self.me, self.budget * self.n_det, self.weights, self.opp_policy, self.value_fn, self.branches,
                                self.seed * 7_368_787 + k, self.known)
            leaf, st = ts.run(e)
            self.nodes += st.nodes
            self.searches += 1
            self.loops += [dict(lp, decision=k) for lp in st.loops]
            seq = [list(x["keys"]) for x in leaf.log[base:] if x["p"] == self.me]
            if seq and all(x in avail for x in seq[0]):
                if st.chosen:
                    self._plans = {tuple(seq[0]): st.chosen}
                    self._record_plan(tuple(seq[0]), k)
                eng.answer_by_keys(seq[0])
                plan, plan_hid = seq[1:], hid
            else:
                eng.answer(cs[0])
                plan = []
        return eng
