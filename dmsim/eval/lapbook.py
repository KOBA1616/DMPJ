"""周のまとめ手の下ごしらえ（S4、2026-12-22 試作）: 入口 M の盤面から、周（LapMove）と勝利盤面 M'（WinBoard）を自動で求める。

手順: 入口の盤面（測定に使わない基準シード）で周を見つける → 送る札をランダムに選びながら回す → 周の切れ目ごとに
「見えない札を並べ直した仮の局面すべてで勝てるか」を小さい探索で確かめる → 勝てた局面の札を穴埋め札に替え、枚数を減らして縮める。
カード名は手で書かない。M' を作れない入口は理由（reason）を残す。結果は JSON で保存・読み込みできる。"""
from __future__ import annotations

import hashlib
import json
import random
import re
from collections import Counter
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path

from ..engine.view import state_of
from ..search.api import lapmove as LM

FILLER = "T001"
BOOK_DIR = Path(__file__).resolve().parents[2] / "data" / "loops" / "lapbook"


@dataclass
class LapBook:
    entry: str
    moves: list = field(default_factory=list)
    goals: list = field(default_factory=list)
    reason: str | None = None            # M' を作れなかった理由
    info: dict = field(default_factory=dict)
    raw: tuple = ((), ())                # (まとめる前の M', 切れ目の盤面の要約)。シードを分けて求めた時に合わせ直す材料で、保存しない

    def dump(self) -> dict:
        return {"entry": self.entry, "moves": [asdict(m) for m in self.moves], "goals": [asdict(g) for g in self.goals],
                "reason": self.reason, "info": self.info}


def _tup(x):
    return tuple(_tup(y) for y in x) if isinstance(x, list) else x


def load(d: dict) -> LapBook:
    mk = lambda cls, r: cls(**{k: _tup(v) for k, v in r.items()})   # noqa: E731
    return LapBook(d["entry"], [mk(LM.LapMove, m) for m in d["moves"]], [mk(LM.WinBoard, g) for g in d["goals"]], d.get("reason"), d.get("info") or {})


def load_file(path) -> list[LapBook]:
    with open(path, encoding="utf-8") as f:
        return [load(d) for d in json.load(f)]


def _ids(x, known) -> set[str]:
    return {t for t in re.split(r'[":,|{}\[\]\s]+', json.dumps(x, ensure_ascii=False)) if t in known}


def loop_cards(book: LapBook, known) -> set[str]:
    """周そのものに出てくる札の id。周に入る前の手（lead）は、別の道で周に入れるので数えない。"""
    return _ids([[m.tag, m.steps, m.board] for m in book.moves], known)


def goal_cards(book: LapBook, known) -> set[str]:
    return _ids([[g.hand, g.graveyard, g.board] for g in book.goals], known)


def fits(book: LapBook, entry: str, spec: dict, known, deck) -> bool:
    """この本を入口 entry（spec は入口の定義）から使ってよいか。周と M' の札がすべてデッキにあり、同じ入口か、同じ周の札を使う入口であること。
    M' に札の名前が無い本（「山札が何枚以下」だけ等）は、その入口の M が揃っていることを前提にした条件なので、同じ入口だけで使う。"""
    loop, goal = loop_cards(book, known), goal_cards(book, known)
    if not (book.moves and book.goals and loop | goal <= set(deck)):
        return False
    if book.entry == entry:
        return True
    src = spec.get("source") or {}
    return bool(loop and goal) and loop <= _ids([spec.get("minimal"), src.get("core"), src.get("board")], known)


def for_entries(known, deck, entries: dict[str, dict], book_dir=None) -> dict[str, LapBook]:
    """入口ごとに使う本 {入口名: 本}。entries は {入口名: 入口の定義}。合う本が無い入口は入れない（従来の方式で戦う）。同じ入口の本を優先する。"""
    books = [b for f in sorted(Path(book_dir or BOOK_DIR).glob("*.json")) for b in load_file(f)]
    out = {}
    for name, spec in entries.items():
        hit = [b for b in books if fits(b, name, spec, known, deck)]
        if hit:
            out[name] = next((b for b in hit if b.entry == name), hit[0])
    return out


def resolve(laps, known, deck, entries: dict[str, dict]) -> dict[str, LapBook]:
    """測定の laps の読み方: "auto"=入口に合う保存済みの本を使う、"off"・None=使わない、それ以外は JSON のパス（全入口でその本を使う）。"""
    if laps in (None, "off"):
        return {}
    return for_entries(known, deck, entries) if laps == "auto" else {n: load_file(laps)[0] for n in entries}


def digest(books: dict[str, LapBook]) -> str:
    """使う本の中身の指紋（測定条件に入れて、本を変えた結果と混ざらないようにする）。"""
    return hashlib.md5(json.dumps({n: {k: v for k, v in b.dump().items() if k != "info"} for n, b in sorted(books.items())},
                                  ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:10]


def shrink(e, agent, me: int = 0, tap_first: bool = False) -> LM.WinBoard | None:
    """勝てる局面 e を縮めて M' にする。判定は agent.win_plan（仮の局面すべてで勝てる）。"""
    test = lambda x: agent.win_plan(x, need=agent.worlds) is not None   # noqa: E731
    if not test(e):
        return None
    cur = e.clone()
    if tap_first:                               # マナを使わずに勝てる形を先に探す（使えるマナが無いターンの M'）
        for c in cur.s.zones["mana"][me]:
            cur.s.mut_card(c).tapped = True
        if not test(cur):
            return None
    named: dict[str, Counter] = {}
    for z in ("hand", "graveyard"):
        named[z] = Counter()
        for name in sorted(set(LM.names_in(cur, z, me))):
            ids = [c for c in state_of(cur).zones[z][me] if state_of(cur).cards[c].defn == name]
            need = len(ids)
            for k in (0, 1, 2):                 # 名前の要る枚数を少ない方から
                if k >= len(ids):
                    break
                x = cur.clone()
                hidden = [c for h in ("deck", "shield") for c in state_of(x).zones[h][me] if state_of(x).cards[c].defn == name]
                for c in ids[k:] + hidden:      # 山札・盾にある同じ札も替える（運よく引けて勝つのを、要らない札と取り違えない）
                    x.s.mut_card(c).defn = FILLER
                if test(x):
                    cur, need = x, k
                    break
            if need:
                named[z][name] = need
    for name in sorted({state_of(cur).cards[c].defn for h in ("deck", "shield") for c in state_of(cur).zones[h][me]} - {FILLER}):
        x = cur.clone()                         # 見えない所に残っていることを当てにした札は、手札に要る札とみなす
        for h in ("deck", "shield"):
            for c in state_of(x).zones[h][me]:
                if state_of(x).cards[c].defn == name:
                    x.s.mut_card(c).defn = FILLER
        if test(x):
            cur = x
        elif not named["hand"][name]:
            named["hand"][name] = 1
    n = LM.WinBoard.creatures(cur, me)
    for step in (8, 4, 2, 1):                   # 名前の要らない墓地のクリーチャーを減らす（盾へどける）
        while True:
            fill = [c for c in state_of(cur).zones["graveyard"][me] if state_of(cur).cards[c].defn == FILLER]
            if len(fill) < step:
                break
            x = cur.clone()
            for c in fill[:step]:
                x._raw_move(c, "shield")
            if not test(x):
                break
            cur, n = x, LM.WinBoard.creatures(x, me)
    unt = LM.WinBoard.mana(cur, me)
    for c in list(state_of(cur).zones["mana"][me]):     # 使えるマナを1枚ずつタップして、要る枚数まで減らす
        if not state_of(cur).cards[c].tapped:
            x = cur.clone()
            x.s.mut_card(c).tapped = True
            if test(x):
                cur, unt = x, unt - 1
    top = low = len(state_of(cur).zones["deck"][me])
    while low > 1:                              # 山札を1枚ずつ減らして、勝てなくなる手前を下限にする
        cur = cur.clone()
        cur._raw_move(state_of(cur).zones["deck"][me][-1], "shield")
        if not test(cur):
            break
        low -= 1
    return LM.WinBoard(tuple(sorted(named["hand"].items())), tuple(sorted(named["graveyard"].items())), n, top, low, unt)


def _weaker(a: LM.WinBoard, b: LM.WinBoard) -> bool:
    """a の条件が b より緩い（b を満たせば a も満たす）か。"""
    sub = lambda x, y: all(dict(y).get(c, 0) >= n for c, n in x)   # noqa: E731
    if a.by_lap or b.by_lap:
        return a.by_lap and b.by_lap
    return (sub(a.hand, b.hand) and sub(a.graveyard, b.graveyard) and a.grave_creatures <= b.grave_creatures
            and a.deck_max >= b.deck_max and a.deck_min <= b.deck_min and a.untapped <= b.untapped)


def _point(e, won: bool, me: int = 0) -> dict:
    """周の切れ目の盤面の要約と、そこで仮の局面すべてで勝てたか（M' の当たり具合を数えるのに使う）。"""
    return {"hand": LM.names_in(e, "hand", me), "graveyard": LM.names_in(e, "graveyard", me), "creatures": LM.WinBoard.creatures(e, me),
            "deck": len(state_of(e).zones["deck"][me]), "untapped": LM.WinBoard.mana(e, me), "won": won}


def reliability(g: LM.WinBoard, points) -> tuple[int, int]:
    """(M' を満たした切れ目のうち勝てた数, 満たした数)。"""
    if g.by_lap:
        return 1, 1
    met = [p for p in points if g.deck_min <= p["deck"] <= g.deck_max and p["creatures"] >= g.grave_creatures and p["untapped"] >= g.untapped
           and all(p["hand"].count(c) >= n for c, n in g.hand) and all(p["graveyard"].count(c) >= n for c, n in g.graveyard)]
    return sum(p["won"] for p in met), len(met)


def merge(goals, points=(), min_rate: float = 0.5) -> list:
    """条件の緩い M' にまとめる。points があれば、満たしても勝てないことの多い M'（たまたま勝てた盤面から作った物）を先に落とす。"""
    if points:
        ok = [g for g in goals if (r := reliability(g, points))[0] >= min_rate * r[1]]
        goals = [replace(g, rate=round((r[0] + 1) / (r[1] + 1), 2)) for g in (ok or goals) for r in [reliability(g, points)]]
    out = []
    for g in goals:
        if any(_weaker(h, g) for h in out):
            continue
        out = [h for h in out if not _weaker(g, h)] + [g]
    return out


def combine(entry: str, parts) -> LapBook:
    """基準シードごとの結果 (dump, まとめる前の M' の辞書, 切れ目の要約) を1冊に合わせる。"""
    books = [load(p[0]) for p in parts]
    goals = [load({"entry": entry, "moves": [], "goals": [g]}).goals[0] for p in parts for g in p[1]]
    points = [x for p in parts for x in p[2]]
    out = LapBook(entry, LM.dedupe([m for b in books for m in b.moves]), merge(goals, points),
                  info={"points": len(points), "won_points": sum(p["won"] for p in points), "starts": sum(b.info.get("starts", 0) for b in books),
                        "laps": sum(b.info.get("laps", 0) for b in books)})
    if not out.goals:
        out.reason = " / ".join(sorted({b.reason for b in books if b.reason})) or "M' が残らない"
    return out


def derive(rules, entry: str, ref_seeds=range(1, 6), *, opp_level: int = 1, runs: int = 2, nodes: int = 1500, worlds: int = 3,
           per_run: int = 1, win_budget: int = 300, near: int = 8,
           certs: dict | None = None) -> LapBook:
    from . import executor as X
    from . import loop_entry as L
    from ..play_api import play_cheat
    from ..search.api import origin_key
    from .lockcheck import lock_probe
    ls = L.load(entry)
    book = LapBook(entry, info={"starts": 0, "laps": 0, "won_points": 0, "checked": 0})
    boards = []
    for sd in ref_seeds:
        e, _deck, opp = X.build_start(rules, ls, sd, opp_level)
        pol = opp.policy if opp is not None else LM.charge_only_policy
        if LM.own_decision(e, 0, pol) is None:
            continue
        boards.append((sd, e, pol))
        found = LM.discover(e, 0, pol, nodes)
        try:   # 基準の1局（山札を見てよい探索で勝った記録）の中で繰り返した所も周の候補にする
            _r, w = play_cheat(rules, _deck, [], sd, first_player=0, max_turn=4, budget=L.measure_budget(ls, None), start=e.clone(), lock_judge=lock_probe, opp=opp)
            if (w.s.result or {}).get("winner") == 0:
                book.info["won_records"] = book.info.get("won_records", 0) + 1
                found += LM.from_log(e, w.log[len(e.log):], 0, pol)
        except Exception as ex:  # noqa: BLE001  基準の1局が作れなくても、幅優先の周だけで続ける
            book.info["record_error"] = f"{type(ex).__name__}: {ex}"
        for m in found:
            if all((m.tag, m.steps) != (x.tag, x.steps) for x in book.moves):
                book.moves.append(m)
    cert = (certs or {}).get(entry)
    if cert and cert.get("moves"):              # 登録簿の証明書の周も、証明した盤面で再生して取り出す
        k, e = origin_key(cert["origin"]), L.build(rules, ls, cert.get("seed") or 1)
        e0 = X._to_origin(e, k)
        if e0 is not None:
            cur, book.info["cert_laps"], _miss = X._run_loops(e0, {**cert, "origin": k}, None)
            for m in LM.from_log(e0, cur.log[len(e0.log):], 0, LM.charge_only_policy):
                if all((m.tag, m.steps) != (x.tag, x.steps) for x in book.moves):
                    book.moves.append(m)
    book.moves = LM.dedupe(book.moves)
    if not book.moves:
        book.reason = "周が見つからない（入口の盤面から幅優先の探索で、同じ決定に戻る列が無い）"
        return book
    points: list = []
    for sd, e, pol in boards:
        for r in range(runs):
            a = LM.LapAgent(0, book.moves, [], pol, seed=sd * 100 + r, worlds=worlds, win_budget=win_budget, rnd_discard=random.Random(sd * 100 + r))
            x = e.clone()
            got = a.path_to_start(x)
            if got is None:
                continue
            book.info["starts"] += 1
            for keys in got[0]:
                if LM.own_decision(x, 0, pol) is None:
                    break
                try:
                    x.answer_by_keys(list(keys))
                except LM.IllegalAnswer:
                    break
            won: list = []

            def on(c, n):
                if (n == 0 or len(state_of(c).zones["deck"][0]) <= near or (got[1].deck_cost <= 0 and n % 5 == 0)):
                    book.info["checked"] += 1
                    w_ = a.win_plan(c, need=worlds) is not None
                    points.append(_point(c, w_))
                    if w_:
                        won[per_run:] = [c.clone()]     # 早い方から per_run 個と、最後に勝てた1個
            a.run_laps(x, got[1], on)
            book.info["laps"] += a.stats.laps
            if a.stats.stops and a.stats.stops[-1][1] == "won_by_lap":
                book.info["won_by_lap"] = book.info.get("won_by_lap", 0) + 1
                book.goals.append(LM.WinBoard(by_lap=True))
            for c in won:
                book.info["won_points"] += 1
                book.goals += [g for g in (shrink(c, a), shrink(c, a, tap_first=True)) if g is not None]
    book.raw = (list(book.goals), points)
    book.goals = merge(book.goals, points)
    if not book.goals:
        book.reason = "周の始まりに着けない" if not book.info["starts"] else "周は回るが、回した先に勝てる局面が見つからない"
    return book
