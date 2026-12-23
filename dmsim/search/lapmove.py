"""周のまとめ手（S3、2026-12-22。公平の勝ち切りの既定。この層は本を渡された時だけ使う）: M に戻るループ1周を「1手」にして、山札を見ずに勝利盤面 M' まで回す。

言葉:
- 周（LapMove）: ある自分の決定（始まり tag）から、同じ形の決定に戻るまでの自分の選択の列。カード名は手で書かず、discover が
  局面から見つける。手札から選ぶ所は WILD（どの札でもよい）にし、実際に選ぶ札は引いた札を見てから LapAgent が決める。
- M に戻ったか: 局面の完全一致ではなく「決定の形（tag）が同じ・始まりの場の札が残っている」で判定する。
  手札・墓地・山札の中身は変わってよい（周に要る墓地の札が尽きれば、次の周が仮の局面で成立しないので分かる）。
- M'（WinBoard）: そこから手順どおりに勝てる最小の盤面。勝てた局面から札を外して縮めて求める（eval/lapbook.py）。手では書かない。

LapAgent の動き（公平: 真の山札・盾の中身は読まない。見えない札は belief.Pool の分布か、そこから並べ直した仮の局面だけ）:
1. 周の始まりまでの短い道（札を出す・払う）を探す。
2. 周ごとに、残り札の分布から「残りの周で M' がそろう確率」が最大の M' を目標にし、足りない札を残す・送る札を選ぶ。
3. 止めるのは、見えている札で M' がそろった時、周を回せない時、これ以上回すと M' に届かない時（確率0）。
4. M' に着いたら、勝つ手順を仮の局面で確かめてから、手順どおりに実行する。途中で外れたら呼び手の探索に戻す。"""
from __future__ import annotations

import random
from collections import Counter, deque
from dataclasses import dataclass, field, replace

from ..belief.pool import determinize, pools
from ..engine import IllegalAnswer
from ..engine.loop import WILD_HAND, abstract
from ..engine.view import active_of, inject_state, result_of, state_of
from .leaf_eval import Weights
from .turn import TurnSearch, candidates, charge_only_policy  # noqa: F401

DECK_FLOOR = 1          # 自分の山札をこの枚数より減らす周は回さない（0 枚から引くと負け）
OPEN_ZONES = ("hand", "graveyard", "bz", "mana")   # 自分の札の中身が見えるゾーン
FIRST_MOVES = 4      # 勝つ手順の最初の手が分かれた時に、比べ直す手の数の上限
DRIVE_STEPS = 200    # 勝つ手順を進める手数の上限（普通は十数手）
MAIN_KINDS = ("charge", "main", "attack")


# ---- 局面の読み取り --------------------------------------------------------------------------------

def names_in(e, zone: str, me: int) -> list[str]:
    s = state_of(e)
    return [s.cards[c].defn for c in s.zones[zone][me]]


def _is_creature(rules, defn: str) -> bool:
    return "creature" in rules.cards[defn].types


def own_decision(e, me: int, opp_policy):
    """相手の決定を相手役に答えさせ、自分の決定かターン終了まで進める（e を進める）。"""
    while True:
        d = e.advance()
        if d is None or result_of(e) is not None or active_of(e) != me:
            return None
        if d["player"] == me:
            return d
        e.answer(opp_policy(e, d))


def tag_of(e, d) -> tuple:
    """決定の形: 種類と、解決中の効果の発生源・何番目の処理か。手番の決定（メイン・攻撃）は種類だけ。"""
    if d["kind"] in MAIN_KINDS:
        return (d["kind"],)
    s = state_of(e)
    t = s.tasks[-1] if s.tasks else {}
    src = None
    ref = (t.get("env") or {}).get("self")
    if ref:
        src = s.cards[ref[0]].defn
    return (d["kind"], t.get("t"), src, t.get("pc"), len(t.get("ops") or ()))


def _board(e, me: int) -> Counter:
    s = state_of(e)
    return Counter(s.cards[c].defn for c in e.bz_tops(me))


def world(e, me: int, seed: int):
    """観測が同じ仮の局面（見えない札を Pool から並べ直したもの）。"""
    w = e.clone()
    inject_state(w, determinize(state_of(e), me, seed))
    return w


# ---- 周 --------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class LapMove:
    tag: tuple
    steps: tuple                 # ((種類, (キー, ...)), ...) 自分の選択だけ
    board: tuple                 # 始まりの場の札 ((defn, 枚数), ...)
    deck_cost: int               # 1周で減る自分の山札
    source: str = "discover"
    lead: tuple = ()             # 記録の M から最初の周の始まりまでの選択（長くて幅優先で見つからない道。周と同じ当てはめでたどる）

    def starts(self, e, d, me: int) -> bool:
        if tag_of(e, d) != self.tag:
            return False
        k, keys = self.steps[0]
        if k in MAIN_KINDS and not set(keys) <= {o["key"] for o in d["options"]}:
            return False
        have = _board(e, me)
        return all(have[c] >= n for c, n in self.board)


def _wild(keys) -> tuple:
    return tuple(WILD_HAND if k.startswith("hand:") else k for k in keys)


def discover(eng, me: int, opp_policy, max_nodes: int = 600, combo_cap: int = 6, w: Weights | None = None) -> list[LapMove]:
    """eng（自分の決定待ち）から幅優先で、手札の中身を見ない骨格が同じ決定に戻る選択列を集める。
    自分の資源は山札だけが減ってよい（場・マナ・手札の枚数が減る列は何度も回せないので除く）。短い順。"""
    w = w or Weights()
    q, seen, found, n = deque([(eng.clone(), {})]), set(), {}, 0
    while q and n < max_nodes:
        c, path = q.popleft()
        try:
            d = own_decision(c, me, opp_policy)
        except IllegalAnswer:
            continue
        if d is None:
            continue
        h, ctr = abstract(c, "in_turn", set())
        if h in path:
            old, at, board, tg = path[h]
            delta = {k: ctr[k] - old[k] for k in ctr if ctr[k] != old[k]}
            mine = {k: v for k, v in delta.items() if k.endswith(f":{me}")}
            if not delta or any(v < 0 for k, v in mine.items() if not k.startswith("deck:")):
                continue
            steps = tuple((x["kind"], _wild(x["keys"])) for x in c.log[at:] if x["p"] == me)
            mv = LapMove(tg, steps, board, -delta.get(f"deck:{me}", 0))
            if steps and (tg, steps) not in found and _repeats(c, mv, me, opp_policy):
                found[(tg, steps)] = _min_board(c, mv, me, opp_policy)
            continue
        key = (h, tuple(sorted(ctr.items())), tuple(sorted(names_in(c, "hand", me))), tuple(sorted(names_in(c, "graveyard", me))))
        if key in seen:
            continue
        seen.add(key)
        p2 = {**path, h: (ctr, len(c.log), tuple(sorted(_board(c, me).items())), tag_of(c, d))}
        for ch in candidates(c, d, w, combo_cap):
            n += 1
            x = c.clone()
            try:
                x.answer(ch)
            except IllegalAnswer:
                continue
            q.append((x, p2))
    return sorted(found.values(), key=lambda m: (len(m.steps), m.deck_cost))


def from_log(eng, log, me: int, opp_policy, per_tag: int = 2) -> list[LapMove]:
    """勝った対局・証明書の記録 log（両者の選択）を eng から再生し、同じ形の決定に戻った所を周として取り出す。
    「戻った」は局面の完全一致ではなく、決定の形（tag）が同じ・前回の場の札が残っている・山札以外の自分の枚数（手札・マナ）が減っていない、で見る。
    周の列は、同じターンの中の前回から今回までの自分の選択（近い方から per_tag 個の前回を試す）。続けて回せる物だけ残す。"""
    c, seen, out, turn = eng.clone(), {}, [], None
    turn0 = state_of(eng).turn
    for x in log:
        d = c.advance()
        if d is None:
            break
        if d["player"] == me and x["p"] == me and active_of(c) == me:
            if state_of(c).turn != turn:
                turn, seen = state_of(c).turn, {}
            tg = tag_of(c, d)
            _h, ctr = abstract(c, "in_turn", set())
            board = _board(c, me)
            for old, at, b0 in reversed(seen.get(tg, [])[-per_tag:]):
                delta = {k: ctr[k] - old[k] for k in ctr if ctr[k] != old[k]}
                if not delta or any(board[n] < k for n, k in b0.items()) or any(delta.get(f"{z}:{me}", 0) < 0 for z in ("hand", "mana", "mana_untapped")):
                    continue
                steps = tuple((y["kind"], _wild(y["keys"])) for y in c.log[at:] if y["p"] == me)
                if any((m.tag, m.steps) == (tg, steps) for m in out):
                    continue
                lead = tuple((y["kind"], _wild(y["keys"])) for y in c.log[len(eng.log):at] if y["p"] == me) if turn == turn0 else ()
                mv = LapMove(tg, steps, tuple(sorted(b0.items())), max(0, -delta.get(f"deck:{me}", 0)), "record", lead)
                if _repeats(c, mv, me, opp_policy, 2):
                    out.append(_min_board(c, mv, me, opp_policy))
            seen.setdefault(tg, []).append((ctr, len(c.log), board))
        try:
            c.answer_by_keys(list(x["keys"]))
        except IllegalAnswer:
            break
    return out


FILLER = "T001"          # 何もしない札（場の札が周に要るかを、これに替えて確かめる）


def _min_board(c, mv: LapMove, me: int, opp_policy) -> LapMove:
    """周の始まりの場の札のうち、何もしない札に替えても周が回る物を条件から外す。"""
    need = Counter(dict(mv.board))
    cur = c.clone()
    for name in list(need):
        x = cur.clone()
        ids = [i for i in x.bz_tops(me) if x.s.cards[i].defn == name]
        if not ids or name == FILLER:
            continue
        for i in ids:
            x.s.mut_card(i).defn = FILLER
        m2 = replace(mv, board=tuple(sorted((n, k) for n, k in need.items() if n != name)))
        try:
            ok = _repeats(x, m2, me, opp_policy, 2)
        except (IllegalAnswer, IndexError, KeyError):   # 今の決定の選択肢に出ている札は替えられない＝周に要る
            ok = False
        if ok:
            cur = x
            del need[name]
    return replace(mv, board=tuple(sorted(need.items())))


def dedupe(moves) -> list[LapMove]:
    """同じ周を違う所から数えた物・2周分をまとめた物を1つにする。始まりは、手札を選ぶ決定 → 手番の決定 → その他の順に選ぶ。"""
    def turns(st):
        return [st[i:] + st[:i] for i in range(len(st))]

    def unit(st):
        for k in range(1, len(st)):
            if len(st) % k == 0 and st[:k] * (len(st) // k) == st:
                return st[:k]
        return st

    def rank(m):
        k, keys = m.steps[0]
        return (len(m.steps), 0 if WILD_HAND in keys else 1 if k in MAIN_KINDS else 2, -len(m.lead))
    out: list = []
    for m in sorted(moves, key=rank):
        if all(unit(m.steps) not in turns(unit(o.steps)) for o in out):
            out.append(m)
    return out


def _repeats(c, mv: LapMove, me: int, opp_policy, times: int = 3) -> bool:
    """見つけた周を、続けて times 周回せるか（同時に待った誘発が並んだだけの、回数の決まった繰り返しを除く）。"""
    a = LapAgent(me, [mv], [], opp_policy, worlds=1)
    x = c.clone()
    for _ in range(times):
        d = own_decision(x, me, opp_policy)
        if d is None or not mv.starts(x, d, me):
            return False
        first = a._first_choice(x, d, mv, None)
        if first is None or a.lap(x, mv, None, first=None if first == -1 else first) != "ok":
            return False
    return True


# ---- M' --------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class WinBoard:
    """勝利盤面 M'。名前の要る札だけ名前で持ち、残りは枚数で持つ。"""
    hand: tuple = ()             # ((defn, 枚数), ...)
    graveyard: tuple = ()
    grave_creatures: int = 0     # 墓地のクリーチャーの合計（名前は問わない）
    deck_max: int = 99           # 自分の山札がこの枚数以下
    deck_min: int = 0            # 自分の山札がこの枚数以上（勝つ手順の途中で使う分。これより回すと M' に届かない）
    untapped: int = 0            # 使えるマナ
    board: tuple = ()
    by_lap: bool = False         # M 自体が M'（周を回し切ること自体が勝つ手順。相手の山札切れなど）
    rate: float = 1.0            # 基準の盤面で、満たした時に実際に勝てた割合（確率に掛ける）

    def missing(self, e, me: int) -> dict[str, Counter]:
        out = {}
        for z, want in (("hand", self.hand), ("graveyard", self.graveyard)):
            have = Counter(names_in(e, z, me))
            out[z] = Counter({c: n - have[c] for c, n in want if have[c] < n})
        have = _board(e, me)
        out["bz"] = Counter({c: n - have[c] for c, n in self.board if have[c] < n})
        return out

    def met(self, e, me: int) -> bool:
        if self.by_lap or any(self.missing(e, me).values()):
            return False
        s = state_of(e)
        return (self.deck_min <= len(s.zones["deck"][me]) <= self.deck_max and self.creatures(e, me) >= self.grave_creatures
                and self.mana(e, me) >= self.untapped)

    @staticmethod
    def creatures(e, me: int) -> int:
        return sum(_is_creature(e.rules, c) for c in names_in(e, "graveyard", me))

    @staticmethod
    def mana(e, me: int) -> int:
        s = state_of(e)
        return sum(not s.cards[c].tapped for c in s.zones["mana"][me])

    def prob(self, e, me: int, draws: int) -> float:
        """あと draws 枚引くまでに、足りない札がそろう確率（残り札の分布 Pool から。札の種類ごとの超幾何の積の近似）。
        手札にある札は墓地へ送れる・余りは残せるので、手札と墓地に分けて足りない分を数える。"""
        if self.mana(e, me) < self.untapped or self.missing(e, me)["bz"]:
            return 0.0
        if self.by_lap:
            return self.rate
        draws = min(draws, len(state_of(e).zones["deck"][me]) - self.deck_min)
        if draws < 0:
            return 0.0
        need = Counter()
        for _, want in (("hand", self.hand), ("graveyard", self.graveyard)):
            need.update(dict(want))
        hand, grave = Counter(names_in(e, "hand", me)), Counter(names_in(e, "graveyard", me))
        wh, wg = dict(self.hand), dict(self.graveyard)
        pool = pools(state_of(e), me)[me]
        p = 1.0
        for c in need:
            short_g = max(0, wg.get(c, 0) - grave[c])          # 墓地に足りない分は手札から送る
            lack = short_g + wh.get(c, 0) - hand[c]            # 墓地の札は手札に戻せないとみなす
            if lack > 0:
                p *= pool.prob_at_least([c], draws, lack)
        if self.creatures(e, me) + draws + len(hand) < self.grave_creatures:
            return 0.0
        return p * self.rate


# ---- 進め役 ----------------------------------------------------------------------------------------

@dataclass
class LapStats:
    tries: int = 0               # 周のまとめ手を試した数
    laps: int = 0                # 成立した数
    broken: int = 0              # 途中で M に戻れなかった数
    stops: list = field(default_factory=list)       # [(回した周, 止めた理由)]
    mprime: int = 0              # M' に着いた数
    win_plan: int = 0            # 勝つ手順が仮の局面で確かめられた数
    nodes: int = 0


class LapAgent:
    """moves（周）と goals（M' の並び）を使って、自分の決定から M' まで回す。advance_to_win が唯一の入口。"""

    def __init__(self, me: int, moves, goals, opp_policy, *, seed: int = 0, worlds: int = 3, min_prob: float = 0.3,
                 win_budget: int = 300, path_nodes: int = 400, path_starts: int = 8, max_laps: int = 60, rnd_discard: random.Random | None = None):
        self.me, self.moves, self.goals, self.opp_policy = me, list(moves), list(goals), opp_policy
        self.seed, self.worlds, self.min_prob, self.win_budget = seed, worlds, min_prob, win_budget
        self.path_nodes, self.path_starts, self.max_laps, self.rnd = path_nodes, path_starts, max_laps, rnd_discard
        self.stats = LapStats()
        self._k = 0

    # -- 札の選び方
    def target(self, e, draws: int) -> tuple[float, WinBoard | None]:
        """残り draws 枚で届く確率が最大の M'。"""
        best = (0.0, None)
        for g in self.goals:
            p = g.prob(e, self.me, draws)
            if p > best[0]:
                best = (p, g)
        return best

    def _discard_order(self, e, d, goal: WinBoard | None) -> list[int]:
        """手札から墓地へ送る札の並び: M' の墓地に足りない札 → M' に関係しない札（墓地で数えるクリーチャーが先）→ M' で手札に要る札。"""
        s = state_of(e)
        opts = d["options"]
        if self.rnd is not None:
            o = list(range(len(opts)))
            self.rnd.shuffle(o)
            return o
        grave = Counter(names_in(e, "graveyard", self.me))
        hand = Counter(names_in(e, "hand", self.me))
        wh = dict(goal.hand) if goal else {}
        wg = dict(goal.graveyard) if goal else {}
        seen: Counter = Counter()

        def rank(i):
            c = s.cards[opts[i]["cid"]].defn if "cid" in opts[i] else ""
            seen[c] += 1
            if hand[c] - seen[c] < wh.get(c, 0):       # 送ると手札の必要枚数を割る
                return (3, 0)
            if grave[c] < wg.get(c, 0):
                return (0, 0)
            return (1 if c and _is_creature(e.rules, c) else 2, -hand[c])
        r = [rank(i) for i in range(len(opts))]
        return sorted(range(len(opts)), key=lambda i: r[i])

    def _extra(self, e, d, goal) -> list[int]:
        """周の列に無い決定（送った札の誘発など）の答え。"""
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "yes_no":
            low = len(state_of(e).zones["deck"][self.me]) <= DECK_FLOOR + 1
            want = "no" if low and "no" in keys else "yes"
            return [keys.index(want) if want in keys else 0]
        if "pass" in keys and d["min"] == 1 and d["max"] == 1:
            return [keys.index("pass")]
        if keys and all(k.startswith("hand:") for k in keys):
            return self._discard_order(e, d, goal)[: d["min"]]
        return self._spare_order(e, d, goal)[: d["min"]] if d["min"] else []

    def _spare_order(self, e, d, goal) -> list[int]:
        """札を選ぶ決定の並び: M' に名前で要る札を後ろに回す。見えている札だけを見る（盾などの裏向きの札は名前を見ずに先頭から）。"""
        want = {c for c, _ in goal.hand + goal.graveyard} if goal else set()
        s = state_of(e)

        def wanted(o) -> bool:
            c = s.cards[o["cid"]] if "cid" in o else None
            return c is not None and c.zone in OPEN_ZONES and c.defn in want
        return sorted(range(len(d["options"])), key=lambda i: wanted(d["options"][i]))

    # -- 1周
    def lap(self, e, mv: LapMove, goal, first: int | None = None, limit: int = 60, steps: tuple | None = None) -> str:
        """e（周の始まりの決定待ち）を1周進める。戻り: ok（始まりの形に戻った）/ result / broken。first: 最初の手札選びの答え。"""
        turn = state_of(e).turn
        steps = mv.steps if steps is None else steps
        i, n = 0, 0
        try:
            while n < limit:
                d = own_decision(e, self.me, self.opp_policy)
                if d is None:
                    return "result" if result_of(e) is not None else "broken"
                if state_of(e).turn != turn:
                    return "broken"
                if i >= len(steps) and mv.starts(e, d, self.me):
                    return "ok"
                n += 1
                keys = [o["key"] for o in d["options"]]
                step = steps[i] if i < len(steps) else None
                if step is not None and step[0] == d["kind"]:
                    if WILD_HAND in step[1]:
                        if all(k.startswith("hand:") for k in keys):
                            if first is not None:
                                ans, first = [first], None
                            else:
                                ans = self._discard_order(e, d, goal)[: max(d["min"], min(d["max"], len(step[1])))]
                            e.answer(sorted(ans))
                            i += 1
                            continue
                    else:
                        ans, used = [], set()
                        for k in step[1]:
                            j = next((j for j, x in enumerate(keys) if x == k and j not in used), None)
                            if j is None:
                                break
                            used.add(j)
                            ans.append(j)
                        if d["kind"] == "choose_cards" and ans and len(ans) < d["min"]:   # 同じ札が足りない分は、M' に要らない札で埋める
                            ans += [j for j in self._spare_order(e, d, goal) if j not in used][: d["min"] - len(ans)]
                        elif len(ans) != len(step[1]):
                            ans = None
                        if ans is not None and d["min"] <= len(ans) <= d["max"]:
                            e.answer(ans)
                            i += 1
                            continue
                if steps is not mv.steps and i == 0 and d["kind"] in ("charge", "main") and "pass" in keys:
                    e.answer([keys.index("pass")])   # 記録の道は攻撃などの決定から始まる: そこまではパスで進む
                    continue
                if d["kind"] in MAIN_KINDS:
                    return "broken"                  # 効果の連鎖が切れて手番に戻った
                e.answer(self._extra(e, d, goal))
        except IllegalAnswer:
            return "broken"
        return "broken"

    def _seed(self) -> int:
        self._k += 1
        return self.seed * 1_000_003 + 7_000_000 + self._k

    def _first_choice(self, e, d, mv: LapMove, goal) -> int | None:
        """最初の手札選びの札。良い順に、仮の局面で周が成立する数が最も多い札を選ぶ（周を続けるのに要る札が送られる）。過半数で成立しなければ None。"""
        wild = mv.steps[0][0] == d["kind"] and WILD_HAND in mv.steps[0][1]
        cands = self._discard_order(e, d, goal) if wild else [None]
        seen, best = set(), (0, None)
        ws = [world(e, self.me, self._seed()) for _ in range(self.worlds)]
        for c in cands:
            k = d["options"][c]["key"] if c is not None else None
            if k in seen:
                continue
            seen.add(k)
            ok = sum(self._lap_ok(w.clone(), mv, goal, c) for w in ws)
            if ok > best[0]:
                best = (ok, c if c is not None else -1)
            if ok == len(ws):
                break
        return best[1] if best[0] * 2 > len(ws) else None

    def _lap_ok(self, w, mv, goal, first) -> bool:
        r = self.lap(w, mv, goal, first=first)
        return r == "ok" or (r == "result" and result_of(w).get("winner") == self.me)

    # -- 周の始まりまでの道
    def path_to_start(self, e) -> tuple[list, LapMove] | None:
        """仮の局面で、周の始まりに着き、そこから1周が成立する道（自分の選択のキーの列）を探す。記録の道（lead）→ 幅優先の順。"""
        for mv in self.moves:
            if not mv.lead:
                continue
            w = world(e, self.me, self._seed())
            at = len(w.log)
            if self.lap(w, mv, None, steps=mv.lead) == "ok":
                d = own_decision(w, self.me, self.opp_policy)
                if d is not None and self._first_choice(w, d, mv, None) is not None:
                    return [tuple(x["keys"]) for x in w.log[at:] if x["p"] == self.me], mv
        w0 = world(e, self.me, self._seed())
        q, n, seen = deque([(w0, ())]), 0, set()
        turn = state_of(e).turn
        best: tuple | None = None           # (M' に届く確率, 道, 周)。同じ確率なら先に見つけた（短い）道
        starts = 0
        while q and n < self.path_nodes and starts < self.path_starts:
            c, path = q.popleft()
            try:
                d = own_decision(c, self.me, self.opp_policy)
            except IllegalAnswer:
                continue
            if d is None or state_of(c).turn != turn:
                continue
            hit = next((mv for mv in self.moves if mv.starts(c, d, self.me)), None)
            if hit is not None:
                p, goal = self.target(c, self.draws_left(c, hit)) if self.goals else (1.0, None)
                if (best is None or p > best[0]) and self._first_choice(c, d, hit, goal) is not None:
                    best = (p, list(path), hit)
                starts += 1
                if best is not None and (p >= 0.95 or not self.goals):
                    break
                continue
            st = state_of(c)
            sig = (tag_of(c, d), tuple(sorted(o["key"] for o in d["options"])), tuple(sorted(_board(c, self.me).items())),
                   tuple(sorted(names_in(c, "hand", self.me))), tuple(sorted((st.cards[m].defn, st.cards[m].tapped) for m in st.zones["mana"][self.me])))
            if sig in seen:
                continue
            seen.add(sig)
            for ch in candidates(c, d, Weights(), 3):
                n += 1
                self.stats.nodes += 1
                x = c.clone()
                try:
                    x.answer(ch)
                except IllegalAnswer:
                    continue
                q.append((x, path + (tuple(d["options"][i]["key"] for i in ch),)))
        if best is None or (self.goals and best[0] < self.min_prob):
            return None
        return best[1], best[2]

    # -- 勝つ手順
    def _win_in(self, w, budget: int, base: int) -> list | None:
        """仮の局面 w から勝てれば、base 手目より後の自分の選択のキーの列。伏せた盾などは中身で選び分けない（blind_picks）。"""
        ts = TurnSearch(self.me, budget, opp_policy=self.opp_policy)
        ts.burn_stock, ts.macros, ts.blind_picks = False, [], True
        leaf, st = ts.run(w)
        self.stats.nodes += st.nodes
        r = result_of(leaf)
        return [tuple(x["keys"]) for x in leaf.log[base:] if x["p"] == self.me] if r is not None and r.get("winner") == self.me else None

    def win_votes(self, e, budget: int | None = None, need: int = 1) -> tuple[int, list]:
        """仮の局面 worlds 個で勝ちを探し、(勝てた数, 勝てた手順の並び) を返す。need 個に届かないと分かったら打ち切る。
        局面によって最初の手が違う時は、その手ごとに全部の仮の局面で勝てるかを数え直し、一番多く勝てる手の数と手順だけを返す
        （たまたまその並びで勝てる手と、並びによらず勝てる手を区別する）。返る手順の最初の手は、どれも同じ。"""
        budget, base = budget or self.win_budget, len(e.log)
        seeds = [self._seed() for _ in range(self.worlds)]
        plans: list = []
        for i, sd in enumerate(seeds):
            if len(plans) + self.worlds - i < need:
                break
            p = self._win_in(world(e, self.me, sd), budget, base)
            if p:
                plans.append(p)
        firsts = Counter(p[0] for p in plans)
        if len(firsts) < 2 or len(plans) < need:
            return len(plans), plans
        best: list = []
        for keys, _n in firsts.most_common(FIRST_MOVES):
            got = []
            for i, sd in enumerate(seeds):
                if len(got) + self.worlds - i <= len(best):
                    break
                w = world(e, self.me, sd)
                if own_decision(w, self.me, self.opp_policy) is None:
                    continue
                try:
                    w.answer_by_keys(list(keys))
                except IllegalAnswer:
                    continue
                p = self._win_in(w, budget, base)
                if p:
                    got.append(p)
            if len(got) > len(best):
                best = got
        return len(best), best

    def win_plan(self, e, budget: int | None = None, need: int | None = None) -> list | None:
        """need 個以上（既定は過半数）の仮の局面で勝てれば、その手順（自分の選択のキーの列）を返す。"""
        need = self.worlds // 2 + 1 if need is None else need
        won, plans = self.win_votes(e, budget, need)
        return plans[0] if won >= need else None

    def _hidden(self, e) -> int:
        return pools(state_of(e), self.me)[self.me].n

    def drive_win(self, e, plans: list) -> str:
        """勝つ手順を1手ずつ進める。仮の局面ごとの手順が同じ間はそのまま進め、手が分かれた時・見えない札がめくれた時・選べない手が来た時は、
        今見えている札で手順を作り直す（win_votes が一番多く勝てる手を選ぶ）。戻り: end / off。"""
        hid, i = self._hidden(e), 0
        for _ in range(DRIVE_STEPS):
            d = own_decision(e, self.me, self.opp_policy)
            if d is None:
                return "end"
            nxt = {p[i] if i < len(p) else None for p in plans}
            keys = next(iter(nxt)) if len(nxt) == 1 else None
            if keys is None or self._hidden(e) != hid or not set(keys) <= {o["key"] for o in d["options"]}:
                _won, plans = self.win_votes(e)
                if not plans:
                    return "off"
                hid, i, keys = self._hidden(e), 0, plans[0][0]
            try:
                e.answer_by_keys(list(keys))
            except IllegalAnswer:
                return "off"
            i += 1
        return "off"

    # -- 入口
    def draws_left(self, e, mv: LapMove) -> int:
        n = len(state_of(e).zones["deck"][self.me]) - DECK_FLOOR
        return max(0, n // mv.deck_cost * mv.deck_cost) if mv.deck_cost > 0 else n

    def may_start(self, e, d) -> bool:
        """まとめ手を試す決定か: 手番の決定（道を探す）か、いま周の始まりにいる。"""
        return d["kind"] in MAIN_KINDS or any(mv.starts(e, d, self.me) for mv in self.moves)

    def advance_to_win(self, e) -> str | None:
        """e（真の局面、自分の決定待ち）を進める。何もしなければ None（e は変わらない）。
        戻り: won / off（M' から勝つ手順の途中で外れた）/ stopped（M' に届かず周を止めた。続きは呼び手の探索）。"""
        if not self.goals:
            return None
        s = state_of(e)
        if max((g.prob(e, self.me, len(s.zones["deck"][self.me]) - DECK_FLOOR) for g in self.goals), default=0) < self.min_prob:
            return None
        got = self.path_to_start(e)
        if got is None:
            return None
        path, mv = got
        x = e
        for keys in path:                       # 始まりまでの道を実際に指す（引いた札で選べなくなれば、そこで探索に戻す）
            d = own_decision(x, self.me, self.opp_policy)
            if d is None or not set(keys) <= {o["key"] for o in d["options"]}:
                return "stopped"
            x.answer_by_keys(list(keys))
        return self.run_laps(x, mv)

    def _finish(self, e, plans, n: int, why: str) -> str:
        self.stats.win_plan += 1
        self.stats.stops.append((n, why))
        return "won" if self.drive_win(e, plans) == "end" else "off"

    def run_laps(self, e, mv: LapMove, on_lap=None) -> str:
        n, why = 0, "max"
        while n < self.max_laps:
            d = own_decision(e, self.me, self.opp_policy)
            if d is None:
                why = "end"
                break
            if on_lap is not None:
                on_lap(e, n)
            if any(g.met(e, self.me) for g in self.goals):
                self.stats.mprime += 1
                # 途中で止めるのは、仮の局面すべてで勝てる時だけ。次の周で山札の下限に着く時は、過半数で勝てれば止める
                need = self.worlds // 2 + 1 if 0 < mv.deck_cost and self.draws_left(e, mv) <= mv.deck_cost else self.worlds
                won, plans = self.win_votes(e, need=need)
                if won >= need:
                    return self._finish(e, plans, n, "mprime")
            if not mv.starts(e, d, self.me):
                why = "not_start"
                break
            left = self.draws_left(e, mv)
            p, goal = self.target(e, left)
            if self.goals and p <= 0:
                why = "unreachable"
                break
            if mv.deck_cost > 0 and left <= 0:
                why = "deck"
                break
            first = self._first_choice(e, d, mv, goal)
            if first is None:
                why = "no_lap"
                break
            self.stats.tries += 1
            r = self.lap(e, mv, goal, first=None if first == -1 else first)
            if r == "result" and result_of(e).get("winner") == self.me:     # 周そのものが勝つ手順だった（相手の山札切れなど）
                self.stats.laps += 1
                self.stats.win_plan += 1
                self.stats.stops.append((n + 1, "won_by_lap"))
                return "won"
            if r != "ok":
                self.stats.broken += 1
                why = r
                break
            n += 1
            self.stats.laps += 1
        if self.goals and n and why != "end" and own_decision(e, self.me, self.opp_policy) is not None:
            _won, plans = self.win_votes(e, budget=2 * self.win_budget)     # もう回せない: 今の盤面で勝てる仮の局面が1つでもあれば、それを目指す
            if plans:
                return self._finish(e, plans, n, "last:" + why)
        self.stats.stops.append((n, why))
        return "stopped"
