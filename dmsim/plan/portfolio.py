"""大局観の経路の選択（S3）: 登録簿の複数の経路（route_stages）を候補に並べ、局面ごとに「勝つ見込み × 速さ」で選ぶ。
重みは対局の集計（data/registry/route_stats.yaml）から更新する。札の名前は持たない（段の述語は登録簿・route データ側）。

- Route: 経路の段（route_goal.Stage の列）と、登録簿の測定から取る事前値（入口からの勝ち率・勝ちターン）。
- RouteStat: 経路ごとの集計。reach[k] = 「k 段以上に届いた局数」(k=0..段数)、wins、win_turn_sum。
  段 k を越える条件つき確率 = (reach[k] + a·p0) / (reach[k-1] + a)。事前値 p0 は弱い（a = PRIOR_N 局分）ので、局数が増えると集計が勝つ。
- RoutePortfolio.choose: 局面から各経路の現在の段 idx を見て、score = P(idx から最後の段を越えて勝つ) × SPEED^(残りターン)。
  前回の選択は margin 分だけ有利（行き来で揺れない）。
- RouteTracker: 対局中の各ターン終わりの局面を渡すと、経路ごとの最高到達段を覚え、終局で集計に足す。
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..base import registry
from ..search.api import route_goal

PRIOR_N = 4.0          # 事前値の重み（局数相当）
STAGE_PRIOR = 0.5      # 途中の段を越える事前の確率（測っていない時）
FINISH_PRIOR = 0.5     # 最後の段（入口）からの勝ちの事前の確率（登録簿の測定が無い時）
DEFAULT_WIN_TURN = 4.0  # 勝ちターンの事前値
SPEED = 0.85           # 残りターン 1 つにつき掛ける（速い経路ほど有利）
STICKY = 0.1           # 前回の選択を保つ余裕（比率）


@dataclass
class RouteStat:
    n: int = 0
    reach: list = field(default_factory=list)
    wins: int = 0
    win_turn_sum: float = 0.0

    def to_dict(self) -> dict:
        return {"n": self.n, "reach": list(self.reach), "wins": self.wins, "win_turn_sum": self.win_turn_sum}

    @classmethod
    def from_dict(cls, d: dict | None) -> "RouteStat":
        d = d or {}
        return cls(int(d.get("n", 0)), list(d.get("reach") or []), int(d.get("wins", 0)), float(d.get("win_turn_sum", 0.0)))


@dataclass
class Route:
    id: str
    stages: tuple
    finish_prior: float = FINISH_PRIOR     # 最後の段に居る時の勝ち率の事前値（登録簿: 段1×段2 の測定）
    win_turn_prior: float = DEFAULT_WIN_TURN
    stat: RouteStat = field(default_factory=RouteStat)

    def __post_init__(self):
        n = len(self.stages) + 1
        self.stat.reach = (self.stat.reach + [0] * n)[:n]

    def stage_rate(self, k: int) -> float:
        """段 k-1 に居る局が段 k を越える確率（k=1..段数）。"""
        s = self.stat
        return (s.reach[k] + PRIOR_N * STAGE_PRIOR) / (s.reach[k - 1] + PRIOR_N)

    def finish_rate(self) -> float:
        s = self.stat
        return (s.wins + PRIOR_N * self.finish_prior) / (s.reach[-1] + PRIOR_N)

    def win_turn(self) -> float:
        s = self.stat
        return s.win_turn_sum / s.wins if s.wins else self.win_turn_prior

    def p_win_from(self, idx: int) -> float:
        """段 idx（満たしている最後の段、0=どれも未達）から勝つ確率。"""
        p = self.finish_rate()
        for k in range(idx + 1, len(self.stages) + 1):
            p *= self.stage_rate(k)
        return p


@dataclass
class Choice:
    route: str | None
    idx: int = 0
    score: float = 0.0
    ranking: list = field(default_factory=list)   # [(経路id, idx, score)] 高い順


def _prior_from_entry(row: dict) -> tuple[float, float]:
    """登録簿の項目の測定 → (入口からの勝ち率, 勝ちターンの事前値)。測定が読めなければ既定。"""
    m = row.get("measured") or {}
    try:
        a, b = str(m.get("stage1", "")).split("/")
        p1 = int(a) / int(b)
    except (ValueError, ZeroDivisionError):
        p1 = 1.0 if m.get("stage1_cert") else FINISH_PRIOR
    p2 = m.get("stage2_rate")
    fin = p1 * float(p2) if p2 is not None else FINISH_PRIOR
    wt = [t for t in (m.get("win_turns") or []) if isinstance(t, (int, float))]
    return min(max(fin, 0.0), 1.0), (sum(wt) / len(wt) if wt else DEFAULT_WIN_TURN)


class RoutePortfolio:
    def __init__(self, routes: list[Route]):
        self.routes = {r.id: r for r in routes}
        self.last: str | None = None

    @classmethod
    def from_registry(cls, *, path=registry.PATH, stats_path=registry.ROUTE_STATS_PATH, for_tuning: bool = True,
                      extra: list[Route] | None = None) -> "RoutePortfolio":
        """登録簿の項目のうち経路の段（route_stages、または同じ id の data/loops/route/<id>.yaml）を持つものを経路にする。"""
        stats = registry.load_route_stats(stats_path)
        routes = []
        for row in registry.query(for_tuning=for_tuning, path=path):
            ref = row.get("route_stages")
            if ref is None and (registry.ROUTE_DIR / f"{row['id']}.yaml").exists():
                ref = row["id"]
            dicts = registry.route_stages(ref)
            if not dicts:
                continue
            fin, wt = _prior_from_entry(row)
            routes.append(Route(row["id"], route_goal.from_dicts(dicts, False), fin, wt, RouteStat.from_dict(stats.get(row["id"]))))
        routes += extra or []
        return cls(routes)

    def choose(self, eng, me: int = 0, turn: int = 0) -> Choice:
        """局面ごとの選択。turn は自分の何ターン目か（残りターンの見積もりに使う）。"""
        rank = []
        for r in self.routes.values():
            idx = route_goal.reached(eng, r.stages, me)
            remain = max(0.0, r.win_turn() - turn)
            rank.append((r.id, idx, r.p_win_from(idx) * SPEED ** remain))
        rank.sort(key=lambda x: -x[2])
        if not rank:
            return Choice(None)
        best = rank[0]
        prev = next((x for x in rank if x[0] == self.last), None)
        if prev is not None and best[2] <= prev[2] * (1 + STICKY):
            best = prev
        self.last = best[0]
        return Choice(best[0], best[1], best[2], rank)

    def tracker(self, me: int = 0) -> "RouteTracker":
        return RouteTracker(self, me)

    def save(self, path=registry.ROUTE_STATS_PATH) -> None:
        registry.write_route_stats({i: r.stat.to_dict() for i, r in self.routes.items()}, path)


class RouteTracker:
    """1局の観測。on_turn(eng, ot) を play_game に渡し、終局後 finish(res) で集計に足す。"""

    def __init__(self, portfolio: RoutePortfolio, me: int = 0):
        self.pf, self.me = portfolio, me
        self.best = {i: 0 for i in portfolio.routes}

    def on_turn(self, eng, ot: int = 0) -> None:
        for i, r in self.pf.routes.items():
            self.best[i] = max(self.best[i], route_goal.reached(eng, r.stages, self.me))

    def finish(self, won_turn: int | None) -> None:
        """won_turn: 自分が勝った自分のターン（勝っていなければ None）。経路の勝ちは、その経路の最後の段まで届いた局の勝ちだけ数える。"""
        for i, r in self.pf.routes.items():
            s, k = r.stat, self.best[i]
            s.n += 1
            for j in range(k + 1):
                s.reach[j] += 1
            if won_turn is not None and k == len(r.stages):
                s.wins += 1
                s.win_turn_sum += won_turn
