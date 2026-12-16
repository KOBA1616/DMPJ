"""到達の上限（2026-12-03）: 既知コンボごとに、通常の開幕から初期盤面 M（入口の最小条件）へ「山札の真の順を見てよい」試験モードで最速何ターンで届くかを測る。
公平な探索の成績ではなく、デッキ・コンボの構造が決める上限の目安（ビーム幅つきの探索なので「この幅で見つかった最速」。幅を上げれば縮むことはあるが伸びはしない）。
4T（自分の4ターン目）より遅いコンボは、探索の改善でなくデッキの組み直し（discovery/basebuild.py）の対象。
  reach_bound(rules, entry_name, seeds, width=..., max_own_turn=6) -> [{seed, first, reached, own_turn, best, nodes}]
  summarize(rows) -> {n, reached, within4, within3, fastest, median, by_first}
自分のターン番号: 先手(first=True)の k ターン目 = 通しターン 2k-1、後手 = 2k。"""
from __future__ import annotations
from ..play_api import global_turns

from statistics import median

from ..search.api import reach_target
from . import loop_entry as L
from ..engine import Engine
from ..engine.play import make_record, replay_record


class MinimalGoal:
    """LoopSpec.minimal（入口 M）を到達目標にする。型・文明の数え方も入口の定義と同じ（loop_entry.count）。
    fill_any: 墓地の名前指定（穴埋め4枚など n>=4）を外し、墓地の合計が元の合計以上であればよいことにする（穴埋め札が違うデッキ用）。"""

    def __init__(self, ls, fill_any: bool = False):
        self.ls = ls
        self.preds = [p for p in ls.minimal if not (fill_any and p.zone == "graveyard" and p.n >= 4 and "name" in p.match)]
        self.gy_total = sum(p.n for p in ls.minimal if p.zone == "graveyard") if fill_any else 0

    def _ok(self, k, p):
        return k >= p.n if p.op == ">=" else k <= p.n if p.op == "<=" else k == p.n

    def met(self, eng) -> bool:
        return all(self._ok(L.count(eng, p), p) for p in self.preds) and len(eng.zlist("graveyard", 0)) >= self.gy_total

    def fraction(self, eng) -> float:
        need = sum(p.n for p in self.preds if p.op == ">=") + self.gy_total or 1
        have = sum(min(L.count(eng, p), p.n) for p in self.preds if p.op == ">=") + min(len(eng.zlist("graveyard", 0)), self.gy_total)
        return have / need


class AnyGoal:
    """複数の最小盤面 M（同じループが成立する別の縮約）のうち、どれかに届けば到達。fraction は最大。"""

    def __init__(self, goals):
        self.goals = list(goals)

    def met(self, eng) -> bool:
        return any(g.met(eng) for g in self.goals)

    def fraction(self, eng) -> float:
        return max(g.fraction(eng) for g in self.goals)


class ScheduleGoal:
    """Mから逆算したターンごとの中間目標（2026-12-16、既定では使わない）。到達の判定は MinimalGoal と同じで、探索の導き(fraction)だけ変える。
    締め切り（通しターン deadline）までに残る自分のターン数 r から、各述語について「今のターンの終わりに最低限そろっているべき枚数」
    ゾーンごとの合計 need_t = n − cap[zone] × r を逆算する（1ターンに増やせる枚数 cap の上限から見た必要条件。例: マナ3が要る M を自分の4T に満たすなら、
    3T の終わりにマナ2、2T の終わりにマナ1）。手札に名前で要る札（起点で唱える札）は、そのコストのマナも中間目標に足す（M 自体の判定には入れない）。
    fraction = (M の充足率 + w × 今のターンの中間目標の充足率) / (1 + w)。遅れている局面（中間目標に届かない）は締め切りに間に合わない見込みが高い。"""

    CAPS = {"mana": 1, "hand": 2, "graveyard": 2, "bz": 2, "shield": 1}

    def __init__(self, ls, deadline: int, me: int = 0, fill_any: bool = False, w: float = 1.0, caps: dict | None = None, rules=None,
                 cast_mana: bool = True):
        self.base = MinimalGoal(ls, fill_any)
        self.deadline, self.me, self.w = deadline, me, w
        self.caps = {**self.CAPS, **(caps or {})}
        self.preds = [p for p in self.base.preds if p.op == ">=" and p.owner == me]
        self.mana_need = 0
        if cast_mana and rules is not None:
            costs = [rules.cards[p.match["name"]].cost or 0 for p in self.preds
                     if p.zone == "hand" and "name" in p.match and p.match["name"] in rules.cards]
            self.mana_need = max(costs, default=0)
        self.mana_need = max(self.mana_need, sum(p.n for p in self.preds if p.zone == "mana" and "civs" not in p.match),
                             max((p.n for p in self.preds if p.zone == "mana"), default=0))

    def met(self, eng) -> bool:
        return self.base.met(eng)

    def remaining(self, eng) -> int:
        """今のターンより後、締め切りまでに来る自分のターンの数。"""
        from ..engine.view import active_of, turn_of
        tn = turn_of(eng)
        mine = tn % 2 if active_of(eng) == self.me else (tn + 1) % 2
        return sum(1 for k in range(tn + 1, self.deadline + 1) if k % 2 == mine)

    def subgoal(self, eng) -> dict:
        """{ゾーン: 今のターンの終わりに最低限要る枚数}（ゾーンごとの合計で逆算。0 以下は除く）。"""
        r = self.remaining(eng)
        need: dict = {}
        for p in self.preds:
            if p.zone and p.zone != "mana":
                need[p.zone] = need.get(p.zone, 0) + p.n
        if self.mana_need:
            need["mana"] = self.mana_need
        out = {z: n - self.caps.get(z, 99) * r for z, n in need.items()}
        return {z: k for z, k in out.items() if k > 0}

    def _have(self, eng, z: str) -> int:
        if z == "mana":
            return len(eng.zlist("mana", self.me))
        return sum(min(L.count(eng, p), p.n) for p in self.preds if p.zone == z)

    def schedule_fraction(self, eng) -> float:
        sub = self.subgoal(eng)
        if not sub:
            return 1.0
        return sum(min(self._have(eng, z), k) for z, k in sub.items()) / sum(sub.values())

    def fraction(self, eng) -> float:
        return (self.base.fraction(eng) + self.w * self.schedule_fraction(eng)) / (1 + self.w)


DECISION_OWN_TURN = 4   # 3〜4Tを判定する時の打ち切り。6Tまで探すとビームが後のターンに薄まり、4T到達を取りこぼす(user1: 0.3% → 4.3%、2026-12-13)


def own_turn(global_turn: int, first: bool) -> int:
    return (global_turn + 1) // 2 if first else global_turn // 2


def reach_bound(rules, entry: str, seeds, *, deck=None, width: int = 300, max_own_turn: int = DECISION_OWN_TURN, opp_deck=None, fill_any: bool = False, with_record: bool = False, max_cands: int = 6, settled: bool = True) -> list[dict]:
    ls = L.load(entry) if isinstance(entry, str) else entry
    deck = list(deck or L.deck_of(ls))
    goal = MinimalGoal(ls, fill_any)
    rows = []
    for sd in seeds:
        fp = sd % 2                       # first_player=0 なら自分が先手
        first = fp == 0
        e = Engine.new_game(rules, [deck, list(opp_deck or ["T001"] * 40)], sd, fp)
        r = reach_target(e, {}, 0, width=width, max_turn=global_turns(max_own_turn), goal=goal, max_cands=max_cands, settled=settled)
        row = {"seed": sd, "first": first, "reached": r.reached, "own_turn": own_turn(r.turn, first) if r.reached else None,
               "best": round(r.best_fraction, 3), "nodes": r.nodes}
        if r.reached and with_record:   # 開幕から M までの手の列（再生で同じ局面に戻せる）。make_record と同じ形
            row["record"] = make_record(r.engine, [deck, list(opp_deck or ["T001"] * 40)], sd, fp, note=f"reach_bound {ls.name} M")
        rows.append(row)
    return rows


def summarize(rows: list[dict]) -> dict:
    def one(rs):
        ts = sorted(r["own_turn"] for r in rs if r["reached"])
        n = len(rs) or 1
        return {"n": len(rs), "reached": len(ts) / n, "within3": sum(t <= 3 for t in ts) / n, "within4": sum(t <= 4 for t in ts) / n,
                "fastest": ts[0] if ts else None, "median": median(ts) if ts else None}
    return {**one(rows), "first": one([r for r in rows if r["first"]]), "second": one([r for r in rows if not r["first"]])}


# ---- 到達した局の保存と再生（手順実行器などが「開幕から M に着いた局」を基準にするため） ----
def save_games(path, rows: list[dict], *, entry: str, deck_name: str = "") -> int:
    """到達した局（row に record があるもの）を JSONL に追記する。1行 = {entry, deck, seed, first(先手か), own_turn, record}。件数を返す。"""
    import json
    from pathlib import Path
    n = 0
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        for r in rows:
            if r.get("record"):
                f.write(json.dumps({"entry": entry, "deck": deck_name, "seed": r["seed"], "first": r["first"], "own_turn": r["own_turn"],
                                    "record": r["record"]}, ensure_ascii=False) + "\n")
                n += 1
    return n


def load_games(path) -> list[dict]:
    from dmsim.base.jsonl import read_jsonl
    return read_jsonl(path)


def replay_game(rules, game: dict, *, strict: bool = True) -> Engine:
    """load_games の1行から、M に着いた時点の Engine を再現する（play.replay_record。strict ならカード定義の変更・状態の食い違いで例外）。"""
    return replay_record(rules, game["record"], strict=strict)
