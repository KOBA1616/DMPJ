"""合成手: 起点（攻撃・メインの行動など）から、そのターン内の自分の選択（誘発順・モード・置換・対象）を全列挙し、
次に自分が攻撃などを選べる局面までを「1手」にまとめる。盤面が起点と同じ形に戻る手は回帰（ループ候補）。

骨格は2つに分ける。戻る部分は場の札の名前（タップ・出たターンは見ない。復活した札は未タップで戻るため）。
進む部分は各ゾーンの枚数で、差分Δとして記録する。"""
from __future__ import annotations
import copy
from collections import Counter
from itertools import combinations

from ..engine import fingerprint, net_changed, restores

END_KINDS = ("attack", "main", "charge")


def core(eng, p: int = 0) -> tuple:
    s = eng.s
    return tuple(sorted(s.cards[c].defn for c in eng.bz_tops() if s.cards[c].controller == p))


def kinds(eng, z: str, p: int = 0) -> frozenset:
    """ゾーンにある札の種類の集合（枚数は見ない）。墓地・手札に必要な札が残っているかの判定に使う。"""
    return frozenset(eng.s.cards[c].defn for c in eng.zlist(z, p))


def superset(a: tuple, b: tuple) -> bool:
    """場の札の名前の多重集合 a が b を含む（盤面が増えるのは回帰として許す。増えた札は次の周で邪魔にならない前提）。"""
    ca, cb = Counter(a), Counter(b)
    return all(ca[k] >= v for k, v in cb.items())


def counts(eng, p: int = 0) -> dict[str, int]:
    return {z: len(eng.zlist(z, p)) for z in ("deck", "graveyard", "hand", "mana", "shield")}


def _pick_default(d):
    return [i for i in range(max(d["min"], 0))]


def _legal(d, idx) -> bool:
    return d["min"] <= len(idx) <= d["max"] and len(set(idx)) == len(idx) and all(0 <= i < len(d["options"]) for i in idx)


def _opp_default(d):
    """相手の選択への既定の答え。先頭1つが許されるならそれ（従来どおり）、選べる数が0〜0・選択肢なしなら空（[0] は IllegalAnswer になる）。"""
    if d["options"] and d["min"] <= 1 <= d["max"]:
        return [0]
    return _pick_default(d)[: d["max"]]


def _subsets(options: list, k: int, cap: int) -> list[list[int]]:
    """複数枚を選ぶ点の候補。選ぶ札の名前の多重集合が同じ選び方は1つにまとめる（同名の札や、結果が同じ選び方を区別しない）。
    それでも cap を超える時は等間隔に間引く。札の名前や効果の名前はコードに書かない（key の札名部分だけを見る）。"""
    names = [o["key"].rsplit(":", 1)[0] for o in options]
    seen, out = set(), []
    for c in combinations(range(len(options)), k):
        sig = tuple(sorted(names[i] for i in c))
        if sig not in seen:
            seen.add(sig)
            out.append(list(c))
    if len(out) <= cap:
        return out
    step = len(out) / cap
    return [out[int(i * step)] for i in range(cap)]


def _distinct_idx(options) -> list[int]:
    """選択肢のうち、key が同じものは最初の1つだけの添字（重複の key は replay で区別できず、局面の指紋でも同じ局面になる。
    例: 相手の手札の同名の札5枚から1枚選ぶ → 展開は1つで足りる）。"""
    seen, out = set(), []
    for i, o in enumerate(options):
        if o["key"] not in seen:
            seen.add(o["key"])
            out.append(i)
    return out


def enumerate_moves(eng, origin_key: str, *, player: int = 0, max_nodes: int = 3000, max_depth: int = 60,
                    max_subsets: int = 12, max_dev: int | None = None, strategy: str = "tt"):
    """起点から枝を全列挙する。strategy: "tt"（既定: 深さ優先＋置換表。同じ局面は1度だけ展開し、重複は予算に数えない）/
    "dfs"（置換表なしの旧い深さ優先）/ "bf"（最良優先）/ "lds"（既定の答えからの外れを段階的に増やす）。戻りは (moves, nodes)。"""
    if strategy == "bf":
        return enumerate_moves_bf(eng, origin_key, player=player, max_nodes=max_nodes, max_depth=max_depth, max_subsets=max_subsets)
    if strategy == "lds":
        return enumerate_moves_lds(eng, origin_key, player=player, max_nodes=max_nodes, max_subsets=max_subsets)
    if strategy not in ("tt", "dfs"):
        raise ValueError(f"unknown strategy: {strategy}")
    return _enumerate_dfs(eng, origin_key, player=player, max_nodes=max_nodes, max_depth=max_depth, max_subsets=max_subsets,
                          max_dev=max_dev, dedup=(strategy == "tt"))


def _enumerate_dfs(eng, origin_key: str, *, player: int = 0, max_nodes: int = 3000, max_depth: int = 60,
                   max_subsets: int = 12, max_dev: int | None = None, dedup: bool = False):
    """eng は player の attack 選択で待機中。origin_key の攻撃から始めて枝を全列挙する。
    戻り値: (moves, nodes)。move = {keys, core, counts, eng, end, again}。
    max_dev を渡すと、各選択の最初の候補（既定の答え）から外れる回数が max_dev 以下の枝だけを辿る（外れの少ない順に広げる探索の1段）。
    again は終わりの局面で同じ起点をもう一度選べること（回帰の必要条件。攻撃ならタップ・攻撃可否、呪文なら手札に残っているかを見る）。"""
    moves, nodes, seen = [], [0], set()
    steps = [0]     # 重複を含む総ステップ。重複は予算（nodes）に数えないが、総量は max_nodes の4倍で打ち切る
    start = eng.clone()
    d0 = start.advance()
    keys0 = [o["key"] for o in d0["options"]]
    start.answer([keys0.index(origin_key)])

    def rec(e, keys, depth, dev=0):
        if nodes[0] >= max_nodes or steps[0] >= 4 * max_nodes:
            return
        steps[0] += 1
        d = e.advance()
        if d is None or e.s.result:
            nodes[0] += 1
            moves.append({"keys": keys, "end": "result", "eng": e, "core": core(e, player), "counts": counts(e, player)})
            return
        if d["player"] != player:
            e.answer(_opp_default(d)); rec(e, keys, depth + 1, dev); return
        if dedup:
            k = state_key(e, player)
            if k in seen:
                return
            seen.add(k)
        nodes[0] += 1
        if d["kind"] in END_KINDS or depth >= max_depth:
            again = origin_key in [o["key"] for o in d["options"]]   # 起点は攻撃でもメインの行動（呪文を唱える等）でもよい
            moves.append({"keys": keys, "end": d["kind"], "again": again, "eng": e,
                          "core": core(e, player), "counts": counts(e, player)})
            return
        n = len(d["options"]); k = max(d["min"], 0)
        if d["min"] == d["max"] and d["min"] >= n:
            ans = [list(range(n))]
        elif d["min"] == d["max"] == 1:
            ans = [[i] for i in range(n)]
        elif d["min"] == 0 and d["max"] <= 1:
            ans = [[]] + [[i] for i in range(n)]
        elif d["min"] == d["max"] and 1 < d["min"] < n:
            ans = _subsets(d["options"], d["min"], max_subsets)   # 複数枚を選ぶ点は、名前の多重集合ごとに1つへまとめて展開
        else:
            ans = [list(range(k))]
        for j, a in enumerate(ans):
            dv = dev + (1 if j > 0 else 0)
            if max_dev is not None and dv > max_dev:
                break
            c = e.clone()
            c.answer(a)
            rec(c, keys + [(d["kind"], [d["options"][i]["key"] for i in a])], depth + 1, dv)

    rec(start, [], 0)
    return moves, nodes[0]


def state_key(eng, player: int = 0, reduce: bool = True) -> tuple:
    """同じ局面かの判定キー（置換表用）。実体は dmsim.engine.fingerprint（探索・到達・ループ検出で共通）。"""
    return fingerprint(eng, player, "state", reduce=reduce)


def enumerate_moves_tt(eng, origin_key: str, *, player: int = 0, max_nodes: int = 3000, max_depth: int = 80,
                       max_subsets: int = 12) -> tuple[list, int]:
    """enumerate_moves に置換表（同じ局面は1度だけ展開）を足したもの。結果に効かない選択の違い（同名の札の選び分け、
    順序だけが違う誘発）は同じ局面へ合流するので、枝が大きく減る。戻りの形は enumerate_moves と同じ。"""
    moves, nodes, seen = [], [0], set()
    start = eng.clone()
    d0 = start.advance()
    keys0 = [o["key"] for o in d0["options"]]
    start.answer([keys0.index(origin_key)])

    def rec(e, keys, depth):
        if nodes[0] >= max_nodes:
            return
        nodes[0] += 1
        d = e.advance()
        if d is None or e.s.result:
            moves.append({"keys": keys, "end": "result", "eng": e, "core": core(e, player), "counts": counts(e, player)})
            return
        if d["player"] != player:
            e.answer(_opp_default(d)); rec(e, keys, depth + 1); return
        k = state_key(e, player)
        if k in seen:
            return
        seen.add(k)
        if d["kind"] in END_KINDS or depth >= max_depth:
            again = origin_key in [o["key"] for o in d["options"]]
            moves.append({"keys": keys, "end": d["kind"], "again": again, "eng": e,
                          "core": core(e, player), "counts": counts(e, player)})
            return
        n = len(d["options"]); kk = max(d["min"], 0)
        if d["min"] == d["max"] and d["min"] >= n:
            ans = [list(range(n))]
        elif d["min"] == d["max"] == 1:
            ans = [[i] for i in range(n)]
        elif d["min"] == 0 and d["max"] <= 1:
            ans = [[]] + [[i] for i in range(n)]
        elif d["min"] == d["max"] and 1 < d["min"] < n:
            ans = _subsets(d["options"], d["min"], max_subsets)
        else:
            ans = [list(range(kk))]
        for a in ans:
            c = e.clone()
            c.answer(a)
            rec(c, keys + [(d["kind"], [d["options"][i]["key"] for i in a])], depth + 1)

    rec(start, [], 0)
    return moves, nodes[0]


BF_KEEP_ENGINES = 3000   # 最良優先探索の待ち行列に、子の盤面を持たせたままにする最大数。超えた子は盤面を手放し「親＋選択」だけを持つ


def _rss_mb() -> float:
    """このプロセスの常駐メモリ(MB)。取れなければ 0。"""
    try:
        with open("/proc/self/status", encoding="ascii") as f:
            for ln in f:
                if ln.startswith("VmRSS:"):
                    return int(ln.split()[1]) / 1024
    except OSError:
        pass
    return 0.0


def enumerate_moves_bf(eng, origin_key: str, *, player: int = 0, max_nodes: int = 3000, max_depth: int = 80,
                       max_subsets: int = 12, session: dict | None = None, mem_limit_mb: float | None = None, keep_eng=None) -> tuple[list, int]:
    """置換表つきの最良優先版。展開順は「相手のシールドを割った数が少ない」「山札が多い」「深さが浅い」の順で、
    清潔な周（相手のシールドを割らず資源を保つ周）を深さ優先より早く拾う。札の名前・効果の名前は使わない。戻りは enumerate_moves と同じ形。
    session（空の dict）を渡すと探索の途中状態（待ち行列・置換表・見つけた手）をそこへ残し、同じ session で max_nodes を増やして再び呼ぶと
    続きから広げる（最初から max_nodes まで回した結果と同じ。予算を段階的に広げる時に前の分を捨てない）。
    待ち行列の子の盤面は最大 BF_KEEP_ENGINES 個まで持ち、超えた子は盤面を手放して「親の盤面＋選択」だけを持つ（取り出した時に
    もう一度複製して進める）。並び（優先度）は子を進めた正確な指標のままなので、結果は盤面を全部持つ場合と同じ。メモリだけが抑えられる。
    keep_eng(move)->bool を渡すと、偽になった手の "eng"（終わりの盤面）は None にして手放す（大量の手を持つ時のメモリ節約。core/counts は残る）。
    mem_limit_mb（既定は環境変数 DMSIM_BF_MEM_MB）を常駐メモリが超えたら、そこまでの結果で止まり session["stopped"]="memory" を残す。"""
    import heapq
    import os
    from itertools import count
    if session is not None and "heap" in session:
        moves, seen, tie, heap, nodes, sh0 = (session[k] for k in ("moves", "seen", "tie", "heap", "nodes", "sh0"))
    else:
        moves, seen, tie = [], set(), count()
        start = eng.clone()
        d0 = start.advance()
        keys0 = [o["key"] for o in d0["options"]]
        start.answer([keys0.index(origin_key)])
        sh0 = len(eng.zlist("shield", 1 - player))
        heap, nodes = [((0, 0, 0), next(tie), start, None, [], 0)], 0
    if mem_limit_mb is None:
        mem_limit_mb = float(os.environ.get("DMSIM_BF_MEM_MB") or 0) or None
    if session is not None:
        session.pop("stopped", None)
    kept = sum(1 for h in heap if h[3] is None)   # 待ち行列で盤面を持っている子の数

    def score(e, depth):
        return (max(0, sh0 - len(e.zlist("shield", 1 - player))), -depth, -len(e.zlist("deck", player)))

    while heap and nodes < max_nodes:
        if mem_limit_mb and nodes % 128 == 0 and _rss_mb() > mem_limit_mb:
            if session is not None:
                session["stopped"] = "memory"
            break
        _, _, e, a0, keys, depth = heapq.heappop(heap)
        nodes += 1
        if a0 is not None:   # 盤面を手放していた子: 親の盤面から選択を適用して進め直す
            e = e.clone()
            e.answer(a0)
        else:
            kept -= 1
        d = e.advance()
        while d is not None and not e.s.result and d["player"] != player:
            e.answer(_opp_default(d)); d = e.advance()
        if d is None or e.s.result:
            moves.append({"keys": keys, "end": "result", "eng": e, "core": core(e, player), "counts": counts(e, player)})
            continue
        k = state_key(e, player)
        if k in seen:
            continue
        seen.add(k)
        if d["kind"] in END_KINDS or depth >= max_depth:
            again = origin_key in [o["key"] for o in d["options"]]
            mv_ = {"keys": keys, "end": d["kind"], "again": again, "eng": e,
                   "core": core(e, player), "counts": counts(e, player)}
            if keep_eng is not None and not keep_eng(mv_):
                mv_["eng"] = None
            moves.append(mv_)
            continue
        n = len(d["options"]); kk = max(d["min"], 0)
        if d["min"] == d["max"] and d["min"] >= n:
            ans = [list(range(n))]
        elif d["min"] == d["max"] == 1:
            ans = [[i] for i in _distinct_idx(d["options"])]
        elif d["min"] == 0 and d["max"] <= 1:
            ans = [[]] + [[i] for i in _distinct_idx(d["options"])]
        elif d["min"] == d["max"] and 1 < d["min"] < n:
            ans = _subsets(d["options"], d["min"], max_subsets)
        else:
            ans = [list(range(kk))]
        for a in ans:
            c = e.clone()
            c.answer(a)
            c.advance()
            ks = keys + [(d["kind"], [d["options"][i]["key"] for i in a])]
            if kept < BF_KEEP_ENGINES:
                kept += 1
                heapq.heappush(heap, (score(c, depth + 1), next(tie), c, None, ks, depth + 1))
            else:   # 並びは正確な指標で決め、盤面は手放す（親は子たちで共有する）
                heapq.heappush(heap, (score(c, depth + 1), next(tie), e, a, ks, depth + 1))
    if session is not None:
        session.update(moves=moves, seen=seen, tie=tie, heap=heap, nodes=nodes, sh0=sh0)
    return moves, nodes


def enumerate_moves_lds(eng, origin_key: str, *, player: int = 0, max_nodes: int = 3000, max_dev: int = 6,
                        max_subsets: int = 100) -> tuple[list, int]:
    """既定の答えからの外れの回数を 0, 1, 2, … と増やしながら列挙する（外れの少ない手を先に広く確かめる）。
    各段の予算は max_nodes。札や効果の名前は使わず、選択肢の並びだけで決まる。同じ選択列は1回だけ返す。"""
    seen, out, total = set(), [], 0
    for dv in range(max_dev + 1):
        mv, n = enumerate_moves(eng, origin_key, player=player, max_nodes=max_nodes, max_subsets=max_subsets, max_dev=dv)
        total += n
        for m in mv:
            k = repr(m["keys"])
            if k not in seen:
                seen.add(k)
                out.append(m)
    return out, total


def _role_order(e, d, core, keep_core: bool = False) -> list:
    """役割での再生の近似で札を選ぶ並び（札名に依らず効果の形で決める）。
    手札から墓地へ置く選択: 「墓地に置かれた時に引く」札（周を続ける燃料）を先に、次に中核でない札、最後に中核の札（勝ち手段を手札に残す）。
    それ以外の札選び: 中核でない札を先に（中核の札を使い捨てない）。"""
    from .access import grave_draws
    opts = d["options"]
    s = e.s

    def defn(o):
        return s.cards[o["cid"]].defn if "cid" in o else None
    to_grave = False
    t = s.tasks[-1] if s.tasks else {}
    if t.get("t") == "effect" and 0 <= t.get("pc", -1) < len(t.get("ops") or ()):
        op = t["ops"][t["pc"]]
        to_grave = isinstance(op, dict) and op.get("to") == "graveyard"
    in_hand = all("cid" in o and s.cards[o["cid"]].zone == "hand" for o in opts) if opts else False
    if to_grave and in_hand:
        return sorted(range(len(opts)), key=lambda x: (0 if grave_draws(e.rules, defn(opts[x])) else 1, (1 if defn(opts[x]) in core else 0) if keep_core else (0 if defn(opts[x]) in core else 1)))
    if SELF_FIRST and isinstance(op_ := (t.get("ops") or [None])[t.get("pc", 0)] if t.get("t") == "effect" and 0 <= t.get("pc", -1) < len(t.get("ops") or ()) else None, dict) and op_.get("to") == "bz":
        # 効果で場に出す札を選ぶ: 効果の元の札と同じ札を先に（同名を出し直すと同じ誘発がもう一度起き、連鎖が続く。例: サガがもう1枚のサガを墓地から出す）
        src = (t.get("env") or {}).get("self")
        sd = s.cards[src[0]].defn if src else None
        same = 0 if not _loop_exit(e, d["player"]) else 1   # 勝ち手段の札が揃った・山札が残り少ない時は、同名を後にして連鎖を抜ける
        return sorted(range(len(opts)), key=lambda x: (same if sd is not None and defn(opts[x]) == sd else 1 - same, 1 if defn(opts[x]) in core else 0))
    return sorted(range(len(opts)), key=lambda x: 1 if defn(opts[x]) in core else 0)


EXIT_NEED: set | None = None   # 連鎖を抜ける条件: この札が全部、山札・盾の外にある（勝ち手段に要る札が揃った）
EXIT_MARGIN = int(__import__("os").environ.get("DMSIM_EXIT_MARGIN", "3"))   # または山札がこの枚数以下（引き切って負ける前に抜ける）


def _loop_exit(e, player: int) -> bool:
    if EXIT_NEED is None:
        return False
    if len(e.zlist("deck", player)) <= EXIT_MARGIN:
        return True
    out = {e.s.cards[c].defn for z in ("hand", "graveyard", "bz", "mana") for c in e.zlist(z, player)}
    return bool(EXIT_NEED) and EXIT_NEED <= out


SELF_FIRST = __import__("os").environ.get("DMSIM_ROLE_SELF_FIRST", "0") == "1"   # 役割の近似で、場に出す札は効果の元と同名を先に（実験、既定オフ）

DECK_GUARD = int(__import__("os").environ.get("DMSIM_DECK_GUARD", "8"))   # 役割での再生で、ドロー置換の勝ち手段が場に無いまま山札がこの枚数以下になったら周を止める


def _has_draw_win(e, player: int) -> bool:
    """自分の場に、ドロー置換の勝ち手段（search.access.draw_win の形）があるか。"""
    from .access import draw_win
    return any(draw_win(e.rules, e.s.cards[c].defn) for c in e.zlist("bz", player))


def _dbg(*a):
    import os, sys
    if os.environ.get("DMSIM_DBG_EXEC"):
        print("REPLAYFAIL", *a, file=sys.stderr)


def replay(eng, origin_key: str, keys: list, *, player: int = 0, roles: tuple | None = None, guard: bool = True):
    """記録した選択列を、選択肢の key で同じ順に再生する。途中で key が無ければ None。成功なら（終わりの局面, 終了種別）。
    roles=(keep, idset) を渡すと、同じ key が無い時に役割が同じ選択肢（keep 以外の札は何でもよい）で当てはめる（search/roles.py）。"""
    e = eng.clone()
    d = e.advance()
    ks = [o["key"] for o in d["options"]]
    if origin_key not in ks:
        return None
    e.answer([ks.index(origin_key)])
    i = 0
    approx = 0
    while True:
        d = e.advance()
        if d is None or e.s.result:
            return e, "result"
        if d["player"] != player:
            e.answer(_opp_default(d)); continue
        if roles and guard and len(e.zlist("deck", player)) <= DECK_GUARD and not _has_draw_win(e, player):
            # 役割での再生: 山札が尽きかけているのに、ドロー置換の勝ち手段（最後の1枚を引いたら勝ち）が場に無い。引き切ると負けるので、ここで周を止めて探索に渡す
            _dbg("deck_guard", i, len(keys), d["kind"])
            return e, "partial"
        if d["kind"] in END_KINDS:
            if i != len(keys):
                _dbg("end_early", i, len(keys), d["kind"], "turn", e.s.turn, "deck", len(e.zlist("deck", player)), "want", keys[i] if i < len(keys) else None)
                if roles and i > 0:   # 役割での再生: 効果の連鎖が記録より早く切れた（引き次第）。進んだ分は受け入れる
                    return e, "partial"
            return (e, d["kind"]) if i == len(keys) else None
        if i >= len(keys):
            _dbg("too_long", i, d["kind"])
            return None
        kind, want = keys[i]
        have = [o["key"] for o in d["options"]]
        if roles and kind != d["kind"]:
            # 役割での再生: 支払いの選択は、あるかどうかが局ごとに違う（支払いの組が1通りなら聞かれない）。記録にだけある支払いは飛ばし、今だけある支払いは既定の払い方にする
            if kind == "pay_mana":
                i += 1
                continue
            if d["kind"] == "pay_mana":
                e.answer([0])
                continue
            # 記録と今で選択の種類がずれた（任意効果の確認・並べ替えの有無は引き次第）: 先の数手に同じ種類があればそこまで飛ばし、無ければ今の選択を既定で答える
            ahead = next((q for q in range(i + 1, min(i + 6, len(keys))) if keys[q][0] == d["kind"]), None)
            if ahead is not None:
                i = ahead
                continue
            if approx < 40:
                approx += 1
                ks_ = [o["key"] for o in d["options"]]
                if d["kind"] == "yes_no":
                    e.answer([ks_.index("yes") if "yes" in ks_ else 0])
                else:
                    n_ = max(d["min"], min(d["max"], 1)) if d["kind"] == "choose_cards" else d["min"]
                    order_ = _role_order(e, d, roles[0], len(roles) > 2 and roles[2])
                    e.answer(order_[:n_] if d["kind"] == "choose_cards" else list(range(len(ks_)))[:max(n_, d["min"])])
                continue
        if kind != d["kind"]:
            _dbg("kind", i, kind, d["kind"], want, [o["key"] for o in d["options"]])
            return None
        if kind == "pay_mana" and roles and any(w not in have for w in want):
            e.answer([0]); i += 1   # 支払いの札の組は交換できる資源の選び方（手順実行器と同じく既定の払い方）。役割での当てはめの時だけ
            continue
        if any(w not in have for w in want):
            from . import roles as RL
            idx = RL.pick(want, have, roles[0], roles[1]) if roles else None
            if idx is None and roles and kind == "choose_cards":
                # 近似（役割での再生のときだけ）: 同じ枚数を、中核の札でない選択肢から先に選ぶ（引き次第で手札が違っても周を続ける）
                n = max(d["min"], min(d["max"], len(want)))
                idx = _role_order(e, d, roles[0], len(roles) > 2 and roles[2])[:n]
            if idx is None and roles and kind == "order_cards":
                # 並べ替えの近似: 中核の札を先に（次に引く札を周の部品にする）。並びの数は今の選択肢に合わせる
                n = max(d["min"], min(d["max"], len(have)))
                idx = sorted(range(len(have)), key=lambda x: 0 if any(t in roles[0] for t in have[x].replace(",", ":").split(":")) else 1)[:n]
            if idx is None or not _legal(d, idx):
                _dbg("role", i, kind, idx, want, have, "roles=", bool(roles), roles and len(roles[1]))
                return None
            e.answer(idx); i += 1
            continue
        idx, used = [], set()
        for w in want:   # 同じ key の選択肢が複数ある時は、まだ選んでいない次の位置を使う（同名札の重複）
            j = next((k for k, h in enumerate(have) if h == w and k not in used), None)
            if j is None:
                _dbg("dup", i, kind, want, have)
                if roles:   # 役割での再生: 同じ札の数が足りない時は、足りない分を残りの選択肢で埋める（並べ替え・札選びの近似）
                    j = next((k for k in range(len(have)) if k not in used), None)
                if j is None:
                    return None
            used.add(j); idx.append(j)
        if not _legal(d, idx):
            _dbg("illegal", i, kind, idx, d["min"], d["max"])
        if not _legal(d, idx):   # 記録した選択の枚数が今の選択点で許されない（盤面が変わった）: 再生できない
            return None
        e.answer(idx); i += 1


def laps(eng, origin_key: str, keys: list, *, player: int = 0, limit: int = 40):
    """同じ手を繰り返し再生して、何周できるか数える。各周の枚数も返す。"""
    seq, cur = [], eng
    for _ in range(limit):
        r = replay(cur, origin_key, keys, player=player)
        if r is None or r[1] != "attack":
            break
        cur = r[0]
        seq.append(counts(cur, player))
    return len(seq), seq


def sig_of(m: dict, player: int = 0) -> tuple:
    """周の候補を同じとみなす指紋。枚数だけでなく、場と墓地の札の名前の多重集合も見る（枚数が同じでも中身が違えば次の周が変わる）。"""
    e = m["eng"]
    return (m["counts"]["deck"], m["core"], tuple(sorted(e.s.cards[c].defn for c in e.zlist("graveyard", player))))


def repeat_lap(eng, origin_key: str, keys: list, *, player: int = 0, accept: bool = False):
    """前の周の選択列をもう一度なぞる。枚数が変わって新しく出た任意の置換（decline がある選択）だけは decline で答える。
    戻り: (終わりの局面, 実際に答えた選択列) か None。同じ手の繰り返しがそのまま次の周になるかを安く確かめる（周ごとの全列挙より前に試す）。"""
    e = eng.clone()
    d = e.advance()
    ks = [o["key"] for o in d["options"]]
    if d["kind"] != "attack" or origin_key not in ks:
        return None
    e.answer([ks.index(origin_key)])
    i, used = 0, []
    while True:
        d = e.advance()
        if d is None or e.s.result:
            return None
        if d["player"] != player:
            e.answer(_opp_default(d)); continue
        if d["kind"] in END_KINDS:
            return (e, used) if i == len(keys) else None
        have = [o["key"] for o in d["options"]]
        if i < len(keys) and keys[i][0] == d["kind"] and all(w in have for w in keys[i][1]):
            want = list(keys[i][1]); i += 1
        elif d["kind"] == "choose_replacement" and "decline" in have:
            want = [next(h for h in have if h != "decline")] if accept and len(have) > 1 else ["decline"]
        elif accept and used and any(u[1][0].startswith("replace:") for u in used):
            want = [have[i] for i in _pick_default(d)]   # 置換を受けた後の追加の選択は既定（先頭から）で答える
        else:
            return None
        idx, taken = [], set()
        for w in want:
            j = next((k for k, h in enumerate(have) if h == w and k not in taken), None)
            if j is None:
                return None
            taken.add(j); idx.append(j)
        if not d["min"] <= len(idx) <= d["max"]:   # 記録した選択の枚数が今の選択点で許されない（山札や盤面が変わった）: この繰り返しは成り立たない
            return None
        used.append((d["kind"], want))
        e.answer(idx)


def chain(eng, origin_key: str, *, player: int = 0, laps_max: int = 8, max_nodes: int = 1500, tries: int = 6, accept_first: bool = False):
    """周ごとに合成手を作り直して回帰を続ける（深さ優先。ある周の候補から次の周が作れなければ、同じ周の別の候補に戻る）。
    各周は「場の札の名前が起点と同じ・墓地に起点の札の種類が残る・同じ攻撃をもう一度選べる」手。
    候補は枚数の組（山札, 墓地）ごとに1つ、山札が多く残る順に最大 tries 個試す。戻り: 最も長く続いた周ごとの (山札, 墓地, 手の長さ)。"""
    c0, g0 = core(eng, player), kinds(eng, "graveyard", player)
    best: list = []

    def rec(cur, hist, prev_keys=None):
        nonlocal best
        if len(hist) > len(best):
            best = list(hist)
        if len(hist) >= laps_max:
            return True
        for acc in ((accept_first, False) if prev_keys and accept_first else ((False,) if prev_keys else ())):   # 前の周の繰り返しを最初に試す（既定は新しい任意の置換を断る形。accept_first で受ける形を先に試す）
            rp = repeat_lap(cur, origin_key, prev_keys, player=player, accept=acc)
            if rp is not None:
                e2, used = rp
                dd = e2.advance()
                if (superset(core(e2, player), c0) and kinds(e2, "graveyard", player) >= g0 and dd is not None
                        and origin_key in [o["key"] for o in dd["options"]]):
                    c2 = counts(e2, player)
                    if rec(e2, hist + [(c2["deck"], c2["graveyard"], len(used), used)], used):
                        return True
        mv, _n = enumerate_moves(cur, origin_key, player=player, max_nodes=max_nodes)
        good = [m for m in mv if m.get("again") and superset(m["core"], c0) and kinds(m["eng"], "graveyard", player) >= g0]
        seen, cands = set(), []
        for m in sorted(good, key=lambda m: (-m["counts"]["deck"], len(m["keys"]))):
            sig = sig_of(m)
            if sig not in seen:
                seen.add(sig); cands.append(m)
        for m in cands[:tries]:
            if rec(m["eng"], hist + [(m["counts"]["deck"], m["counts"]["graveyard"], len(m["keys"]), m["keys"])], m["keys"]):
                return True
        return False

    rec(eng, [])
    return best


def _sig(step) -> tuple:
    """選択1つの形（種類と、選んだ札のゾーン）。札名・枚数の違いは見ない（周ごとに捨てる札が違っても同じ形）。"""
    kind, keys = step
    return (kind, tuple(k.split(":", 1)[0] for k in keys))


def repeat_count(keys: list, max_period: int = 6) -> tuple[int, int]:
    """選択列の中で、同じ形のまとまりが続けて何回繰り返されるか。戻り: (最大の繰り返し数, その周期)。"""
    sg = [_sig(k) for k in keys]
    best = (1, 0)
    for p in range(2, max_period + 1):
        for i in range(0, len(sg) - p + 1):
            n = 1
            while i + (n + 1) * p <= len(sg) and sg[i + n * p:i + (n + 1) * p] == sg[i:i + p]:
                n += 1
            if n > best[0]:
                best = (n, p)
    return best


_net_changed = net_changed   # 実体は dmsim.engine.fingerprint（山札が減らない繰り返しをループと数える条件。旧名の互換）


def restores_minimum(c0, g0, e, player: int = 0) -> bool:
    """ループ成立の共通の判定: 終わりの局面 e が、起点の局面の最小部品（場の札 c0、墓地の札の種類 g0）を元と同じだけ揃えている。
    山札などの資源の増減は条件にしない（増減は成立の後に classify_total で勝ち方へ分類する）。周の目録からも同じ判定を呼べる。"""
    return restores((c0, g0), fingerprint(e, player, "min"))   # 判定の実体は dmsim.engine.fingerprint.restores


INNER_PROBE_NODES = 400   # inner_first の先頭の探りの予算（節点）
_INNER_CACHE: dict = {}   # (局面の指紋, 起点, 手番, min_repeat) -> (試した max_nodes, 結果)。同じ局面を同じ以下の予算で調べ直さない


def inner_loop(eng, origin_key: str, *, player: int = 0, max_nodes: int = 3000, min_repeat: int = 3) -> dict | None:
    """同じ局面・起点は、以前に同じ以上の予算で調べた結果を使い回す（指紋 #633）。実体は _inner_loop。"""
    try:
        key = (state_key(eng, player), origin_key, player, min_repeat)
    except Exception:   # noqa: BLE001  指紋が取れない局面はキャッシュしない
        return _inner_loop(eng, origin_key, player=player, max_nodes=max_nodes, min_repeat=min_repeat)
    hit = _INNER_CACHE.get(key)
    if hit is not None and hit[0] >= max_nodes:
        return copy.deepcopy(hit[1])
    r = _inner_loop(eng, origin_key, player=player, max_nodes=max_nodes, min_repeat=min_repeat)
    if len(_INNER_CACHE) > 256:
        _INNER_CACHE.clear()
    _INNER_CACHE[key] = (max_nodes, copy.deepcopy(r))
    return r


def _inner_loop(eng, origin_key: str, *, player: int = 0, max_nodes: int = 3000, min_repeat: int = 3) -> dict | None:
    """1手の中で回る回帰（出た時の効果が、場と墓地の同じ札を行き来して自分を再び起動する型。サガなど）。
    起点を1回選ぶだけで、同じ形の選択のまとまりが min_repeat 回以上続き、その間に山札が減り、
    場が起点を含み墓地に起点の札の種類が残る手を探す。1周が手の周回に分かれないので chain では見えない。"""
    c0, g0 = core(eng, player), kinds(eng, "graveyard", player)
    d0 = counts(eng, player)["deck"]
    mv, _n = enumerate_moves(eng, origin_key, player=player, max_nodes=max_nodes)
    cands = []
    for m in mv:
        if m.get("end") == "result" or not restores_minimum(c0, g0, m["eng"], player):
            continue
        n, p = repeat_count(m["keys"])
        loss = d0 - m["counts"]["deck"]
        if n >= min_repeat and (loss > 0 or _net_changed(eng, m["eng"], player)):   # 山札が減らなくても、同じ形の繰り返しで何かが正味で変われば成立（何も変わらない繰り返しは除く）
            cands.append((n, max(loss, 0), p, m))
    hidden = lambda c: any(k.split(":", 1)[0] == "shield" for _kind, ks in c[3]["keys"] for k in ks)   # 盾の選択は再生がずれる
    cands.sort(key=lambda c: (hidden(c), -c[0], -c[1]))
    best = None
    for c in cands[:40]:   # 証明書として選択列から再生できる手だけ（盾など非公開の選択は key が同じで中身が違い、再生がずれる）
        if check_inner_certificate(eng, origin_key, c[3]["keys"], player=player, min_repeat=min_repeat)["ok"]:
            best = c
            break
    if best is None:
        return None
    n, loss, p, m = best
    return {"kind": "finite" if loss > 0 else "infinite", "laps": n, "deltas": [-(loss // n)] * n, "deck_start": d0, "est_laps": n if loss > 0 else None,
            "decks": [d0, m["counts"]["deck"]], "last": (m["counts"]["deck"], m["counts"]["graveyard"], len(m["keys"])),
            "moves": [m["keys"]], "inner": True, "period": p}


def find_loop(eng, origin_key: str, *, player: int = 0, laps_max: int = 6, max_nodes: int = 2500, tries: int = 6,
              inner_first: bool = False) -> dict:
    """合成手の連鎖でループを探し、判定をまとめて返す。
    kind: none（1周も回帰しない） / finite（山札が毎周減る。見積り周回数つき） / infinite（山札が減らない周が続く）。
    1周でも回帰が見つかれば none にはしない（有限ループも検出する）。"""
    d0 = counts(eng, player)["deck"]
    full = max(2 * max_nodes, 3000)
    if inner_first:   # 1手の中で回る型（サガ）は chain が見つからないまま laps×tries で広がるので、先に安い inner_loop を試す。
        # 先頭は短い予算の探り（サガは300節点・約2秒で見つかる）。見つからなければ周回の探索へ進み、それでも周回が無い時だけ full 予算で調べ直す
        inner = inner_loop(eng, origin_key, player=player, max_nodes=min(INNER_PROBE_NODES, full))
        if inner is not None:
            return inner
    hist = chain(eng, origin_key, player=player, laps_max=laps_max, max_nodes=max_nodes, tries=tries)
    if not hist:
        inner = inner_loop(eng, origin_key, player=player, max_nodes=full)
        if inner is not None:
            return inner
        return {"kind": "none", "laps": 0, "deltas": [], "deck_start": d0}
    decks = [d0] + [h[0] for h in hist]
    deltas = [b - a for a, b in zip(decks, decks[1:])]
    tail = deltas[1:] or deltas      # 1周目は準備の分岐が混ざるので、2周目以降の差分で見積もる
    loss = -min(tail)
    if all(x >= 0 for x in tail) and len(hist) >= 2:
        kind, est = "infinite", None
    elif loss > 0:
        kind, est = "finite", len(hist) + max(0, decks[-1] // loss)
    else:
        kind, est = "finite", len(hist)
    return {"kind": kind, "laps": len(hist), "deltas": deltas, "deck_start": d0, "est_laps": est,
            "decks": decks, "last": hist[-1][:3], "moves": [h[3] for h in hist]}


def check_inner_certificate(eng, origin_key: str, keys: list, *, player: int = 0, min_repeat: int = 3, roles: tuple | None = None) -> dict:
    """inner ループの証明書（1手の選択列）を再生して確かめる。終わりで、場が起点を含む・墓地に起点の札の種類が残る・
    同じ形の選択のまとまりが min_repeat 回以上続き、その回数以上に山札が減る、を見る。戻り: check_certificate と同じ形（laps は繰り返し数）。"""
    c0, g0 = core(eng, player), kinds(eng, "graveyard", player)
    d0 = counts(eng, player)["deck"]
    keys = [(k[0], list(k[1])) for k in keys]
    r = replay(eng, origin_key, keys, player=player, roles=roles)
    if r is None:
        return {"ok": False, "laps": 0, "decks": [d0], "deltas": []}
    e, end = r
    n, _p = repeat_count(keys)
    d1 = counts(e, player)["deck"]
    ok = end != "result" and restores_minimum(c0, g0, e, player) and n >= min_repeat and (d0 - d1 > 0 or _net_changed(eng, e, player))
    return {"ok": ok, "laps": n if ok else 0, "decks": [d0, d1], "deltas": [-(max(d0 - d1, 0) // n)] * n if ok else []}


def check_certificate(eng, origin_key: str, moves: list, *, player: int = 0, inner: bool = False, required_only: bool = False) -> dict:
    """証明書（周ごとの選択列）を起点の局面から再生して確かめる。各周の終わりで、場が起点を含む・墓地に起点の札の種類が残る・
    同じ攻撃をもう一度選べる、を見る。戻り: {ok, laps, deltas, decks}。ok は1周以上が全部この条件を満たした時。"""
    if inner:
        return check_inner_certificate(eng, origin_key, moves[0], player=player) if moves else {"ok": False, "laps": 0, "decks": [], "deltas": []}
    c0, g0 = core(eng, player), kinds(eng, "graveyard", player)
    if required_only:   # 回復の周のように穴埋め（同名が複数ある墓地の札）を使い切る周では、起点に1枚だけある札の種類だけを見る
        gm = _gy_multiset(eng, player)
        g0 = frozenset(k for k, v in gm.items() if v == 1)
    cur, decks, won = eng, [counts(eng, player)["deck"]], None
    for keys in moves:
        r = replay(cur, origin_key, [tuple(k) if isinstance(k, list) else k for k in keys], player=player)
        if r is not None and r[1] == "result" and (r[0].s.result or {}).get("winner") == player and keys is moves[-1]:
            decks.append(counts(r[0], player)["deck"])   # 最後の周で勝った（相手の山札切れなど）。その周も数える
            won = r[0].s.result
            break
        if r is None or r[1] not in ("attack", "main"):   # 攻撃の起点は次の攻撃選択で、メインの起点（踏み倒しの使用など）は次のメインで終わる
            break
        e = r[0]
        d = e.advance()
        if not (superset(core(e, player), c0) and kinds(e, "graveyard", player) >= g0
                and d is not None and origin_key in [o["key"] for o in d["options"]]):
            break
        cur = e
        decks.append(counts(e, player)["deck"])
    n = len(decks) - 1
    return {"ok": n >= 1 and n == len(moves), "laps": n, "decks": decks, "deltas": [b - a for a, b in zip(decks, decks[1:])], "won": won}


def _gy_multiset(eng, player: int = 0) -> Counter:
    return Counter(eng.s.cards[c].defn for c in eng.zlist("graveyard", player))


def find_cycle(eng, origin_key: str, *, player: int = 0, max_expand: int = 40, max_nodes: int = 1200, max_laps: int = 10) -> dict:
    """周（合成手）を複数つないだ列で、資源が起点以上に戻るもの（A^k B のような有限ループの組み合わせ）を幅優先で探す。
    墓地は「必要な札」（起点に1枚だけある札の名前）と「穴埋め」（起点に複数枚ある札と、それ以外の札）に分ける。
    戻る条件: 山札の枚数が起点以上、場が起点を含む、必要な札が墓地に残る、穴埋めの枚数（必要な札以外の墓地の枚数）が起点以上、周数が2以上。
    状態の指紋: (山札の枚数, 場の多重集合, 必要な札の有無, 穴埋めの枚数)。戻り: {"found", "laps", "path"(周ごとの(山札, 墓地)), "expanded"}。"""
    d0, c0, g0 = counts(eng, player)["deck"], core(eng, player), _gy_multiset(eng, player)
    required = {k for k, v in g0.items() if v == 1}
    fodder0 = sum(v for k, v in g0.items() if k not in required)

    def fodder(e) -> int:
        return sum(v for k, v in _gy_multiset(e, player).items() if k not in required)

    sh0 = len(eng.zlist("shield", 1 - player))

    def ok_required(e) -> bool:
        # 相手のシールドを割らない周だけを数える（攻撃が中止されない周は、ブレイクで場と資源が変わり、次の周の前提が崩れる）
        return required <= set(kinds(e, "graveyard", player)) and len(e.zlist("shield", 1 - player)) >= sh0

    def dom(e) -> bool:
        return counts(e, player)["deck"] >= d0 and superset(core(e, player), c0) and ok_required(e) and fodder(e) >= fodder0

    frontier, seen, expanded = [(eng, [])], set(), 0
    while frontier and expanded < max_expand:
        nxt = []
        for cur, path in frontier:
            if len(path) >= max_laps:
                continue
            expanded += 1
            mv, _n = enumerate_moves(cur, origin_key, player=player, max_nodes=max_nodes)
            for m in mv:
                if not (m.get("again") and superset(m["core"], c0) and ok_required(m["eng"])):
                    continue
                key = (m["counts"]["deck"], m["core"], fodder(m["eng"]))
                if key in seen:
                    continue
                seen.add(key)
                p2 = path + [(m["counts"]["deck"], m["counts"]["graveyard"])]
                if len(p2) >= 2 and dom(m["eng"]):
                    return {"found": True, "laps": len(p2), "path": p2, "expanded": expanded}
                nxt.append((m["eng"], p2))
            if expanded >= max_expand:
                break
        nxt.sort(key=lambda x: -x[1][-1][0])
        frontier = nxt[:6]
    return {"found": False, "laps": 0, "path": [], "expanded": expanded}


def closes_in_one_lap(eng, origin_key: str, *, player: int = 0, max_nodes: int = 1500) -> dict:
    """起点の1周で、資源が起点以上に戻る清潔な周（相手のシールドを割らない）があるかを調べる。
    戻る条件: 山札が起点以上、場が起点を含む、起点に1枚だけある墓地の札が残る、穴埋め（それ以外の墓地の札）の枚数が起点以上、同じ起点をもう一度選べる。
    戻り: {"closed": 本数, "best": 最も山札が残る周の (山札, 墓地) か None, "moves": 列挙した手の数}。"""
    d0, c0, g0 = counts(eng, player)["deck"], core(eng, player), _gy_multiset(eng, player)
    required = {k for k, v in g0.items() if v == 1}
    fodder0 = sum(v for k, v in g0.items() if k not in required)
    sh0 = len(eng.zlist("shield", 1 - player))
    mv, _n = enumerate_moves(eng, origin_key, player=player, max_nodes=max_nodes)
    ok = []
    for m in mv:
        e = m["eng"]
        gm = _gy_multiset(e, player)
        if (m.get("again") and m["counts"]["deck"] >= d0 and superset(m["core"], c0) and required <= set(gm)
                and sum(v for k, v in gm.items() if k not in required) >= fodder0
                and len(e.zlist("shield", 1 - player)) >= sh0):
            ok.append(m)
    best = max(ok, key=lambda m: m["counts"]["deck"], default=None)
    return {"closed": len(ok), "best": None if best is None else (best["counts"]["deck"], best["counts"]["graveyard"]), "moves": len(mv)}


def min_fodder(make_engine, origin_key: str, *, ns=range(0, 7), player: int = 0, max_nodes: int = 1500) -> dict:
    """墓地の穴埋めの枚数 n ごとに盤面を作り（make_engine(n) が起点の選択で待つエンジンを返す）、1周で資源が戻る最小の n を求める。
    戻り: {"min": 最小のn か None, "table": {n: closes_in_one_lap の結果}}。"""
    table, found = {}, None
    for n in ns:
        r = closes_in_one_lap(make_engine(n), origin_key, player=player, max_nodes=max_nodes)
        table[n] = r
        if found is None and r["closed"] > 0:
            found = n
    return {"min": found, "table": table}


# ---- 周の種類（塊）と A^k B の計画 ----
def plan_cycle(types: list[dict], deck: int, fodder: int, *, max_laps: int = 40) -> dict | None:
    """資源の算術だけで、清潔な周の列（A を k 回と回復の B を何回か）を組み、山札と穴埋めが起点以上のまま周を重ねられる最短の列を返す。
    山札・穴埋めが負になる周は選べない。列の最後で山札と穴埋めが起点以上に戻り、周数が2以上のもの。"""
    cl = [t for t in types if t["clean"]]
    start = (deck, fodder)
    frontier, seen = [(start, [])], {start}
    for _ in range(max_laps):
        nxt = []
        for (dk, fd), path in frontier:
            for i, t in enumerate(cl):
                s = (dk + t["delta_deck"], fd + t["delta_fodder"])
                if s[0] < 1 or s[1] < 0:
                    continue
                p2 = path + [i]
                if len(p2) >= 2 and s[0] >= deck and s[1] >= fodder and len(set(p2)) > 1:
                    return {"types": [cl[j] for j in p2], "order": p2, "laps": len(p2)}
                if s not in seen:
                    seen.add(s); nxt.append((s, p2))
        frontier = nxt
        if not frontier:
            break
    return None


# ---- 手順の再生（存在確認） ----
def _pick_cards(d, k: int, mode: str) -> list[int]:
    """複数枚を選ぶ答え方。plenty=同名が多い札から（穴埋めのように枚数だけが要る札を先に使う）。それ以外は先頭から。"""
    n = len(d["options"])
    if mode == "plenty":
        names = Counter(o["key"] for o in d["options"])
        return sorted(sorted(range(n), key=lambda i: (-names[d["options"][i]["key"]], i))[:k])
    return list(range(k))


def _by_prefix(d, prefs: list, want: int) -> list[int]:
    ks = [o["key"] for o in d["options"]]
    order = []
    for p in prefs:
        for i, x in enumerate(ks):
            if x.startswith(p) and i not in order:
                order.append(i)
    order += [i for i in range(len(ks)) if i not in order]
    return sorted(order[:want])


def procedure_lap(eng, origin_key: str, proc: dict, *, player: int = 0, max_steps: int = 120) -> dict | None:
    """人が与えた手順（資料の手順）を1周ぶん再生し、選んだ選択列（replay で再生できる形）を記録する。探索ではなく存在確認用。
    proc = {"prefer": {種類: [キーの接頭辞…]}, "cards": [{"min_at_least": n | "option_prefix": p | "cycle": true, "prefer": […]}…],
            "accept_offer": 任意の置換の申し出の何番目（1始まり）を受けるか、"replace_prefix": 受ける置換のキーの接頭辞}。
    戻り: {keys, eng, core, counts, again} か None。"""
    e = eng.clone()
    d = e.advance()
    ks = [o["key"] for o in d["options"]]
    if origin_key not in ks:
        return None
    e.answer([ks.index(origin_key)])
    keys, offer, cyc, step, rcnt = [], 0, 0, 0, {}
    for _ in range(max_steps):
        d = e.advance()
        if d is None or e.s.result:
            return None
        if d["player"] != player:
            e.answer(_opp_default(d)); continue
        if d["kind"] in END_KINDS:
            again = origin_key in [o["key"] for o in d["options"]]
            return {"keys": keys, "eng": e, "core": core(e, player), "counts": counts(e, player), "again": again, "end": d["kind"]}
        have = [o["key"] for o in d["options"]]
        want = max(d["min"], 1 if d["max"] >= 1 else 0)
        steps = proc.get("steps", [])
        if step < len(steps):   # 最初の数手は、手順が1手ずつ指定する（選択点ごとの接頭辞の候補。順番つき）
            pref = steps[step]; step += 1
            idx = [next((j for j, h in enumerate(have) if h.startswith(p)), None) for p in pref]
            idx = [j for j in dict.fromkeys(idx) if j is not None] or _by_prefix(d, pref, want)
            idx = idx[:max(d["min"], 1)] if d["min"] > 0 else idx
        elif d["kind"] == "choose_replacement" and proc.get("accept_prefix") is not None and "decline" in have:
            ok = any(h.startswith(proc["accept_prefix"]) for h in have)
            idx = _by_prefix(d, [proc["accept_prefix"]] if ok else ["decline"], 1)
        elif d["kind"] == "choose_cards" and any(r.get("plenty") and d["min"] >= r.get("min_at_least", 1) and d["min"] == d["max"] for r in proc.get("cards", [])):
            idx = _pick_cards(d, d["min"], "plenty")   # 枚数だけが要る札（同名が多い札）から先に選ぶ
        elif d["kind"] == "choose_replacement" and "decline" in have:
            offer += 1
            pref = [proc.get("replace_prefix", "replace:")] if offer == proc.get("accept_offer") else ["decline"]
            idx = _by_prefix(d, pref, 1)
        elif d["kind"] == "choose_cards":
            pref = []
            for rule in proc.get("cards", []):
                if "min_at_least" in rule and d["min"] >= rule["min_at_least"] and d["min"] == d["max"]:
                    pref = rule["prefer"]; break
                if "option_prefix" in rule and any(h.startswith(rule["option_prefix"]) for h in have):
                    if rule.get("cycle") is True or isinstance(rule.get("cycle"), list):   # 同じ種類の選択が続く時、候補を順に使う
                        cs = rule["prefer"]; n_ = rcnt.get(rule["option_prefix"], 0); rcnt[rule["option_prefix"]] = n_ + 1
                        pref = [cs[n_ % len(cs)]]
                    else:
                        pref = rule["prefer"]
                    break
                if rule.get("cycle") and "option_prefix" not in rule:
                    cs = rule["prefer"]; pref = [cs[cyc % len(cs)]]; cyc += 1; break
            idx = _by_prefix(d, pref, want)
        elif d["kind"] in ("main", "charge"):
            idx = [have.index("pass") if "pass" in have else 0]
        else:
            idx = _by_prefix(d, proc.get("prefer", {}).get(d["kind"], []), want)
        keys.append((d["kind"], [have[i] for i in idx]))
        e.answer(idx)
    return None
