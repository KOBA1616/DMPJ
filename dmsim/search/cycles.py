"""周のグラフ上の閉路探索: 周（合成手）を辺、周の終わりの局面の指紋を頂点として、起点以上の資源で同じ指紋に戻る列を探す。

周の種類（減らす周・回復の周・その他）と、その並び（A^k B のような列）を、資源の算術ではなく実際の局面の指紋で確かめる。
辺の作り方（edges）は差し替えられる: 置換表つき最良優先の列挙（bf_edges）でも、人が与えた手順（procedure_edges）でもよい。
札の名前・効果の名前は使わない（指紋は場・墓地・手札・マナ・シールドの札の種類の多重集合と山札の枚数）。"""
from __future__ import annotations

from . import compose as C


def lap_state(eng, player: int = 0) -> tuple:
    """周の終わりの局面の指紋。戻る部分（場・墓地・手札・マナの札の名前の多重集合、相手のシールド枚数）と、進む部分（山札の枚数）。"""
    s = eng.s
    names = lambda z, p=player: tuple(sorted(s.cards[c].defn for c in eng.zlist(z, p)))
    board = tuple(sorted(s.cards[c].defn for c in eng.bz_tops()))
    return (board, names("graveyard"), len(eng.zlist("hand", player)), len(eng.zlist("mana", player)),
            len(eng.zlist("shield", 1 - player)), len(eng.zlist("deck", player)))


def _closes(a: tuple, b: tuple) -> bool:
    """b が a 以上に戻っている: 山札以外が同じで、山札が a 以上。"""
    return a[:-1] == b[:-1] and b[-1] >= a[-1]


def find_lap_cycle(eng, edges, *, sig=lap_state, max_depth: int = 8, max_states: int = 200) -> dict:
    """起点の局面 eng から、辺（edges(e) が (ラベル, 次の局面) を返す）をたどり、経路上のどれかの局面に戻る列を深さ優先で探す。
    戻り: {found, labels(周のラベルの列), decks(周ごとの山札), period(閉じるまでの周数), start(閉路の始まりの周の位置), visited}。"""
    seen: set = set()
    visited = [0]

    def rec(cur, path):
        s = sig(cur)
        for i, (_, ps) in enumerate(path):
            if _closes(ps, s) and path:
                return i, path
        if len(path) >= max_depth or visited[0] >= max_states:
            return None
        visited[0] += 1
        for label, nxt in edges(cur):
            key = (len(path), sig(nxt))
            if key in seen:
                continue
            seen.add(key)
            r = rec(nxt, path + [(label, sig(cur))])
            if r:
                return r
        return None

    r = rec(eng, [])
    if r is None:
        return {"found": False, "labels": [], "decks": [], "period": 0, "start": 0, "visited": visited[0]}
    i, path = r
    labels = [lb for lb, _ in path]
    return {"found": True, "labels": labels[i:], "decks": [p[-1] for _, p in path][i:], "period": len(path) - i, "start": i, "visited": visited[0]}


def bf_edges(origin_key: str, *, player: int = 0, max_nodes: int = 3000, limit: int = 4):
    """置換表つき最良優先で拾った清潔な周（同じ起点を選び直せる・場が起点を含む・シールドを割らない）を辺にする。
    指紋が同じ周は1本にまとめ、山札が多く残る順に limit 本まで。"""
    def edges(e):
        c0 = C.core(e, player)
        sh0 = len(e.zlist("shield", 1 - player))
        mv, _ = C.enumerate_moves_bf(e, origin_key, player=player, max_nodes=max_nodes)
        out, seen = [], set()
        for m in mv:
            if not (m.get("again") and C.superset(m["core"], c0) and len(m["eng"].zlist("shield", 1 - player)) >= sh0):
                continue
            s = lap_state(m["eng"], player)
            if s in seen:
                continue
            seen.add(s)
            out.append((("bf", m["counts"]["deck"] - C.counts(e, player)["deck"]), m["eng"]))
        out.sort(key=lambda x: -len(x[1].zlist("deck", player)))
        return out[:limit]
    return edges


def procedure_edges(origin_key: str, procs: dict, *, player: int = 0):
    """人が与えた手順（名前 → compose.procedure_lap の手順）を辺にする。手順が通る局面でだけ辺が出る。"""
    def edges(e):
        out = []
        for name, proc in procs.items():
            r = C.procedure_lap(e, origin_key, proc, player=player)
            if r is not None and r["again"]:
                out.append((("proc", name), r["eng"]))
        return out
    return edges


def chain_edges(*edge_fns):
    """複数の辺の作り方をつなぐ（手順の辺を先に、探索の辺を後に、など）。"""
    def edges(e):
        for fn in edge_fns:
            yield from fn(e)
    return edges
