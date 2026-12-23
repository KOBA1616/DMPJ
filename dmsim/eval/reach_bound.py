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

    def beam_spec(self) -> dict | None:
        """盤面の枚数だけで決まる目標なら、その中身（search.rust_beam が Rust のビームへ渡す）。証明書つきは None。"""
        return {"preds": self.preds, "gy_total": self.gy_total} if type(self) is MinimalGoal and self.cert is None else None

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


def _keep_answer(d, keep: set, origin_card: str | None = None) -> list[int]:
    """起点まで進める間の自分の既定の答え（executor._default_answer）。ただし札を選ぶ点（手札を捨てる等）では、中核の札（keep）でない札を先に選ぶ
    （既定の答えは先頭から選ぶので、ターンの終わりの手札の調整で起点の札そのものを捨ててしまう）。起点の札（origin_card）はいちばん後に選ぶ。"""
    from .executor import _default_answer
    ans = _default_answer(d)
    if d["kind"] != "choose_cards" or not keep:
        return ans
    def core(o):
        parts = o["key"].split(":")
        c = parts[1] if len(parts) > 1 else ""
        return (c == origin_card, c in keep)
    order = sorted(range(len(d["options"])), key=lambda i: core(d["options"][i]))
    return sorted(order[:len(ans)])


def _to_next_own_turn(eng, me: int = 0, keep: set = frozenset(), limit: int = 400, origin_card: str | None = None):
    """局面を複製し、自分の次のターンの最初の選択点まで進めた局面を返す（勝負がついた・進めなかったら None。元の局面は変えない）。
    自分は既定の答え（パス優先、札を選ぶ点は中核でない札から）、ただしチャージだけは中核でない札（keep の外）があれば1枚チャージする（ターンを重ねてマナを伸ばす普通の進め方）。相手は相手の既定。"""
    from ..search.api import compose as C
    from ..engine import IllegalAnswer
    e = eng.clone()
    t0 = e.s.turn
    try:
        for _ in range(limit):
            d = e.advance()
            if d is None or e.s.result:
                return None
            if e.s.turn >= t0 + 2 and d["player"] == me:   # 相手のターンを挟んだ自分の次のターン
                return e
            if d["player"] != me:
                e.answer(C._opp_default(d))
                continue
            if d["kind"] == "charge":
                ch = [i for i, o in enumerate(d["options"]) if o["key"] != "pass" and o["key"].split(":")[1] not in keep]
                if ch:
                    e.answer([ch[0]])
                    continue
            e.answer(_keep_answer(d, keep, origin_card))
    except IllegalAnswer:
        return None
    return None


def in_origin(eng, origin: str, me: int = 0) -> bool:
    """今のターンの自分の最後の行動（メイン・攻撃の選択）が周の起点の手か。M に着いたのが起点の効果の解決の途中（周がもう始まっている）の時 True。
    ターンの始まりは自分のチャージの選択で数える（記録を後ろから読む）。"""
    for x in reversed(eng.log):
        if x["p"] != me:
            continue
        if x["kind"] == "charge":
            return False
        if x["kind"] in ("main", "attack"):
            return bool(x["keys"]) and x["keys"][0] == origin
    return False


def can_start(eng, cert: dict, keep: set, *, n: int = 0, me: int = 0, charge_cap: int = 4) -> bool:
    """局面 eng から、同じ全体ターンのうちに周の起点の手（cert["origin"]）を打てるか。元の局面は変えない。
    起点の手が選択肢に出るか（マナが足りるか・召喚酔い・攻撃済み・フェイズなどの使えるタイミング）はエンジンの合法手の列挙がそのまま決めるので、
    コンボごと・カードごとの条件は書かない。進め方は既定の答え（パス優先）。チャージの選択だけは、パスに加えて中核でない札を charge_cap 枚まで
    チャージする分岐も試す（チャージしてマナが足りる局を落とさないため）。
    n>0: 起点に加えて周の最初の n 手（証明書の記録）も役割で当てはめて打てること（start_moves_ok と同じ。記録の手の並びはエンジンの版で変わるので既定は見ない）。
    起点の効果の解決中（in_origin）なら True。"""
    from ..search.api import origin_key
    from ..engine import IllegalAnswer
    k = origin_key(cert["origin"])
    if in_origin(eng, k, me):
        return True
    if n:
        return start_moves_ok(eng, cert, n, keep, me)
    t0 = eng.s.turn

    def walk(e, depth=0) -> bool:
        try:
            for _ in range(200):
                d = e.advance()
                if d is None or e.s.result or e.s.turn != t0 or d["player"] != me:
                    return False
                ks = [o["key"] for o in d["options"]]
                if k in ks:
                    return True
                if d["kind"] == "charge" and depth == 0:
                    cands = [i for i, o in enumerate(d["options"]) if o["key"] != "pass" and o["key"].split(":")[1] not in keep][:charge_cap]
                    for i in cands:
                        e2 = e.clone()
                        e2.answer([i])
                        if walk(e2, depth + 1):
                            return True
                e.answer(_keep_answer(d, keep, k.split(":")[1]))
        except IllegalAnswer:
            return False
        return False
    return walk(eng.clone())


def loop_ready(eng, cert: dict | None, keep: set, *, n: int = 0, deadline_turn: int | None = None, me: int = 0, max_wait: int = 3) -> dict:
    """M に着いた局面から、実際に周を始められるか（2026-12-22）。周の起点の手（証明書の origin。サガを唱える・ジャシン帝で攻撃する等）が
    締め切りまでに打てるかを can_start で確かめる。条件は証明書の起点とエンジンの合法手から自動で決まり、デッキ・コンボ専用の条件は無い。
      now: 同じ全体ターンのうちに始められる（起点の効果の解決中も含む）。
      next: 今のターンは無理だが、自分の後のターン（締め切り deadline_turn まで、最大 max_wait ターン）に始められる。間のターンは何もせず進め、
        チャージだけ中核でない札を1枚する（マナは起き・増え、攻撃済みの札も起きる）。締め切りが無ければ次の1ターンだけ見る。
      turn: 始められる通しターン（None=締め切りまでに始められない）。why: now|in_lap|next|no_origin|no_cert（証明書なし。判定できないので盤面だけで数える）。
    次のターンは相手に既定の答えで1ターン回させるので、相手の動きで盤面が崩れる局は始められない側に入る（相手段階1はトリガーだけ）。"""
    from ..search.api import origin_key
    if not cert or not cert.get("moves") or not cert.get("origin"):
        return {"now": True, "next": False, "turn": eng.s.turn, "why": "no_cert"}
    if in_origin(eng, origin_key(cert["origin"]), me):
        return {"now": True, "next": False, "turn": eng.s.turn, "why": "in_lap"}
    if can_start(eng, cert, keep, n=n, me=me):
        return {"now": True, "next": False, "turn": eng.s.turn, "why": "now"}
    out = {"now": False, "next": False, "turn": None, "why": "no_origin"}
    cur = eng
    for _ in range(max_wait):   # 締め切りまでの自分の後のターン（既定は締め切りまで全部。締め切りが無ければ次の1ターン）
        if deadline_turn is not None and cur.s.turn + 2 > deadline_turn:
            break
        cur = _to_next_own_turn(cur, me, keep, origin_card=origin_key(cert["origin"]).split(":")[1])
        if cur is None or (deadline_turn is not None and cur.s.turn > deadline_turn):
            break
        if can_start(cur, cert, keep, n=n, me=me):
            out.update(next=True, turn=cur.s.turn, why="next")
            break
        if deadline_turn is None:
            break
    return out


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
