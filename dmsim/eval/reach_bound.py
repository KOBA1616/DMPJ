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
from ..engine.view import zone_of
from ..engine.play import make_record, replay_record


class MinimalGoal:
    """LoopSpec.minimal（入口 M）を到達目標にする。型・文明の数え方も入口の定義と同じ（loop_entry.count）。
    fill_any: 墓地の名前指定（穴埋め4枚など n>=4）を外し、墓地の合計が元の合計以上であればよいことにする（穴埋め札が違うデッキ用）。"""

    def __init__(self, ls, fill_any: bool = False, *, start_moves: int = 0, cert: dict | None = None, soft: float = 0.0):
        self.ls = ls
        self.preds = [p for p in ls.minimal if not (fill_any and p.zone == "graveyard" and p.n >= 4 and "name" in p.match)]
        self.gy_total = sum(p.n for p in ls.minimal if p.zone == "graveyard") if fill_any else 0
        # start_moves=N（既定0=無効）: 盤面の条件に加えて「同じターンのうちに証明書の起点（サガを唱える等）まで進み、その周の最初の N 手を
        # 今の局面で打てる」ことを M の到達に求める（次の手を打てる余力。未使用マナ枚数の単純な項ではなく、証明書の手を実際に打てるかで測る、2026-12-16）。
        # N<0 は最初の周の全部。証明書が無ければ無効。soft>0: 到達の判定は盤面だけのまま、打てない局面の fraction を (1 - soft) 倍して導きにだけ使う（形の比較用）。
        self.cert = cert if (start_moves and cert and cert.get("moves")) else None
        self.start_moves = start_moves if self.cert else 0
        self.soft = soft if self.cert else 0.0
        self._keep = set(L.core_ids(ls)) if self.cert else set()

    def _ok(self, k, p):
        return k >= p.n if p.op == ">=" else k <= p.n if p.op == "<=" else k == p.n

    def _board(self, eng) -> bool:
        return all(self._ok(L.count(eng, p), p) for p in self.preds) and len(zone_of(eng, "graveyard", 0)) >= self.gy_total

    def moves_ok(self, eng) -> bool:
        if not self.cert:
            return True
        key = (eng, len(eng.log), eng.s.turn)   # 探索は同じ局面で met と fraction を続けて呼ぶので、直前の局面の結果を使い回す（1回 約2ms）
        last = getattr(self, "_last", None)
        if last is not None and last[0][0] is eng and last[0][1:] == key[1:]:
            return last[1]
        ok = start_moves_ok(eng, self.cert, self.start_moves, self._keep)
        self._last = (key, ok)
        return ok

    def met(self, eng) -> bool:
        return self._board(eng) and (self.soft > 0 or self.moves_ok(eng))

    def fraction(self, eng) -> float:
        need = sum(p.n for p in self.preds if p.op == ">=") + self.gy_total or 1
        have = sum(min(L.count(eng, p), p.n) for p in self.preds if p.op == ">=") + min(len(zone_of(eng, "graveyard", 0)), self.gy_total)
        f = have / need
        if self.cert and f >= 1.0 and self._board(eng) and not self.moves_ok(eng):   # 盤面は揃ったが周を始められない局面は満点にしない（探索が余力のある局面へ進むように）
            f *= (1.0 - self.soft) if self.soft > 0 else 0.95
        return f


def start_moves_ok(eng, cert: dict, n: int, keep: set, me: int = 0) -> bool:
    """局面 eng から、同じ全体ターンのうちに既定の答えで証明書の起点の手まで進み、最初の周の先頭 n 手（n<0 は周の全部）を打てるか。元の局面は変えない。
    手の当てはめは役割で（search.roles.pick: 中核の札 keep は同じ札、他はどの札でもよい）。マナの支払い（pay_mana）は札を問わず同じ枚数の支払いならよい。
    起点へ進む途中でターンが変わる（パスでターンを終える・相手の選択に入る）なら False。"""
    from ..search.api import compose as C
    from ..search.api import origin_key
    from ..search.api import roles as RL
    from ..engine import IllegalAnswer
    from .executor import _default_answer
    k = origin_key(cert["origin"])
    lap = cert["moves"][0]
    want_moves = lap if n < 0 else lap[:n]
    idset = set(eng.rules.cards)
    e = eng.clone()
    t0 = e.s.turn
    try:
        for _ in range(200):   # 既定の答えで同じ選択が続く局面の保険（起点に着かなければ False）
            d = e.advance()
            if d is None or e.s.result or e.s.turn != t0 or d["player"] != me:
                return False
            ks = [o["key"] for o in d["options"]]
            if k in ks:
                e.answer([ks.index(k)])
                break
            e.answer(_default_answer(d))
        else:
            return False
        i, steps = 0, 0
        while i < len(want_moves):
            steps += 1
            if steps > 400:
                return False
            d = e.advance()
            if d is None or e.s.result:
                return (e.s.result or {}).get("winner") == me
            if e.s.turn != t0:
                return False
            if d["player"] != me:
                e.answer(C._opp_default(d))
                continue
            kind, want = want_moves[i]
            if d["kind"] != kind:
                return False
            have = [o["key"] for o in d["options"]]
            idx = RL.pick(list(want), have, set() if kind == "pay_mana" else keep, idset)
            if idx is None or not C._legal(d, idx):
                return False
            e.answer(idx)
            i += 1
    except IllegalAnswer:
        return False
    return True


class AnyGoal:
    """複数の最小盤面 M（同じループが成立する別の縮約）のうち、どれかに届けば到達。fraction は最大。"""

    def __init__(self, goals):
        self.goals = list(goals)

    def met(self, eng) -> bool:
        return any(g.met(eng) for g in self.goals)

    def fraction(self, eng) -> float:
        return max(g.fraction(eng) for g in self.goals)


def make_goal(ls, deadline: int | None = None, *, fill_any: bool = False, schedule_w: float = 0.0, caps: dict | None = None, rules=None, me: int = 0):
    """到達探索の目標の共通の窓口。schedule_w=0（既定）は従来の MinimalGoal。>0 で、Mから逆算したターンごとの中間目標
    （plan.backward.ScheduleGoal、通しターン deadline が締め切り）で導く。判定はどちらも MinimalGoal と同じ。
    山札可視（reach_target / reach_bound）と公平（fair_reach）のどちらにも同じ物を渡す。"""
    base = MinimalGoal(ls, fill_any)
    if schedule_w <= 0:
        return base
    from ..plan import backward as BW
    sch = BW.Schedule.from_preds(base.preds, rules, me, caps)

    def count(eng, z):
        if z == "mana":
            return len(eng.zlist("mana", me))
        return sum(min(L.count(eng, p), p.n) for p in base.preds if p.zone == z and p.op == ">=" and p.owner == me)
    return BW.ScheduleGoal(base, sch, deadline, count, me, schedule_w)


DECISION_OWN_TURN = 4   # 3〜4Tを判定する時の打ち切り。6Tまで探すとビームが後のターンに薄まり、4T到達を取りこぼす(user1: 0.3% → 4.3%、2026-12-13)


def own_turn(global_turn: int, first: bool) -> int:
    return (global_turn + 1) // 2 if first else global_turn // 2


def reach_bound(rules, entry: str, seeds, *, deck=None, width: int = 300, max_own_turn: int = DECISION_OWN_TURN, opp_deck=None, fill_any: bool = False, with_record: bool = False, max_cands: int = 6, settled: bool = True,
                schedule_w: float = 0.0, caps: dict | None = None) -> list[dict]:
    ls = L.load(entry) if isinstance(entry, str) else entry
    deck = list(deck or L.deck_of(ls))
    goal = make_goal(ls, global_turns(max_own_turn), fill_any=fill_any, schedule_w=schedule_w, caps=caps, rules=rules)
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
