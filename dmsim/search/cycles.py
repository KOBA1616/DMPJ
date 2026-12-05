"""周のグラフ上の閉路探索: 周（合成手）を辺、周の終わりの局面の指紋を頂点として、起点以上の資源で同じ指紋に戻る列を探す。

周の種類（減らす周・回復の周・その他）と、その並び（A^k B のような列）を、資源の算術ではなく実際の局面の指紋で確かめる。
辺の作り方（edges）は差し替えられる: 置換表つき最良優先の列挙（bf_edges）でも、人が与えた手順（procedure_edges）でもよい。
札の名前・効果の名前は使わない（指紋は場・墓地・手札・マナ・シールドの札の種類の多重集合と山札の枚数）。"""
from __future__ import annotations

from collections import Counter

from ..engine import closes, fingerprint
from . import compose as C


def lap_state(eng, player: int = 0) -> tuple:
    """周の終わりの局面の指紋（実体は dmsim.engine.fingerprint の "lap"）。"""
    return fingerprint(eng, player, "lap")


_closes = closes   # 旧名（互換）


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


def resource_vector(eng, required: frozenset, player: int = 0) -> tuple:
    """周の前後で比べる資源の組: (自分の山札, 穴埋め, 相手の山札)。穴埋め = 墓地の札のうち、起点に1枚だけの札（必要部品）の最初の1枚を除いた枚数。"""
    gm = C._gy_multiset(eng, player)
    fodder = sum(max(0, v - (1 if k in required else 0)) for k, v in gm.items())
    return (C.counts(eng, player)["deck"], fodder, len(eng.zlist("deck", 1 - player)))


def run_laps(eng, origin_key: str, *, player: int = 0, laps_max: int = 40, budgets=(30000, 90000), policy=None, log=None, required=None) -> dict:
    """周ごとに探索し直して、周を重ねる。各周で、置換表つき最良優先の清潔な周（同じ起点をもう一度選べる・場が起点を含む・
    必要な墓地札が残る・相手のシールドを割らない）を集め、policy(now, start, cands) が選んだ周へ進む（policy='derive' なら derive_cycle で求めたサイクルの最初の周）（なければ予算を段階的に上げる）。
    周が相手の勝ちで終わったら止まる。policy を省くと既定: 自分の山札が起点以下かつ穴埋めが足りれば山札が増える周（回復）、
    そうでなければ相手の山札が最も減る周を選ぶ。戻り: {laps(周ごとの選択列), vectors, result, stopped}。"""
    c0 = C.core(eng, player)
    g0 = C._gy_multiset(eng, player)
    required = frozenset(k for k, v in g0.items() if v == 1) if required is None else frozenset(required)   # 必要部品は最小盤面Mの墓地の要求を渡す（既定は、いまの墓地に1枚だけの札）
    sh0 = len(eng.zlist("shield", 1 - player))
    start = resource_vector(eng, required, player)

    def default(now, start, cands):
        rec = [c for c in cands if c["delta"][0] > 0 and c["delta"][1] < 0]
        if now[0] <= start[0] and now[1] >= 3 and rec:
            return max(rec, key=lambda c: (c["delta"][0], c["delta"][1], -len(c["keys"])))
        use = [c for c in cands if c["delta"][0] < 0 and c["delta"][2] < 0]
        if use:
            return max(use, key=lambda c: (-c["delta"][2], c["delta"][1], -len(c["keys"])))
        return None

    def derived(now, start, cands):
        """周の候補から、1サイクル（資源の差の合計が0以上の最短の列）を求め、その最初の周を選ぶ。外からサイクルの形を決めない。"""
        uniq = {}
        for c in cands:
            uniq.setdefault(c["delta"], c)
        ts = list(uniq.values())
        r = derive_cycle(ts, now)
        return ts[r["order"][0]] if r else None

    pick, cur = (derived if policy == "derive" else policy) or default, eng
    out = {"laps": [], "vectors": [start], "result": None, "stopped": "laps_max"}
    for _ in range(laps_max):
        now = out["vectors"][-1]
        chosen = None
        for budget in budgets:
            mv, _n = C.enumerate_moves_bf(cur, origin_key, player=player, max_nodes=budget)
            cands = []
            for m in mv:
                if m.get("end") == "result":
                    chosen = {"keys": m["keys"], "eng": m["eng"], "delta": (0, 0, 0)}
                    break
                if (m.get("again") and C.superset(m["core"], c0) and required <= set(C._gy_multiset(m["eng"], player))
                        and len(m["eng"].zlist("shield", 1 - player)) >= sh0):
                    v = resource_vector(m["eng"], required, player)
                    cands.append({"keys": m["keys"], "eng": m["eng"], "delta": tuple(a - b for a, b in zip(v, now))})
            if chosen is None:
                chosen = pick(now, start, cands)
            if chosen is not None:
                break
        if chosen is None:
            out["stopped"] = "no_lap"
            return out
        cur = chosen["eng"]
        out["laps"].append(chosen["keys"])
        out["vectors"].append(resource_vector(cur, required, player))
        if log:
            log(len(out["laps"]), out["vectors"][-1])
        if cur.s.result:
            out["result"], out["stopped"] = cur.s.result, "result"
            return out
    return out


def components(eng, player: int = 0) -> dict:
    """局面を成分に分ける: 場・墓地・手札・マナ（札の名前の多重集合）、山札の中身（多重集合）、山札の並び（上から全部）、相手の山札の枚数。
    閉路が閉じない原因を成分ごとに言うための材料（札の名前は使わず、局面から取る）。"""
    s = eng.s
    ms = lambda z, p=player: tuple(sorted(s.cards[c].defn for c in eng.zlist(z, p)))
    deck = tuple(s.cards[c].defn for c in eng.zlist("deck", player))
    return {"board": tuple(sorted(s.cards[c].defn for c in eng.bz_tops())), "graveyard": ms("graveyard"), "hand": ms("hand"), "mana": ms("mana"),
            "deck_multiset": tuple(sorted(deck)), "deck_order": deck, "opp_deck": len(eng.zlist("deck", 1 - player))}


def diagnose(a: dict, b: dict) -> dict:
    """起点の成分 a と周を重ねた後の成分 b を比べ、戻っていない成分とその差を返す。
    山札の並びだけが違う（中身は同じ）時は「山札の並びが回っていない」、墓地だけが違う時は「穴埋めの構成が違う」と読める。戻り: {differs: {成分: (起点, 後)}, order_only: 山札の並びだけが違うか}。"""
    differs = {k: (a[k], b[k]) for k in a if k != "opp_deck" and a[k] != b[k]}
    return {"differs": differs, "order_only": set(differs) == {"deck_order"}, "opp_deck": (a["opp_deck"], b["opp_deck"])}


def derive_cycle(types: list[dict], start: tuple, *, keep: tuple[int, ...] = (0, 1), progress: tuple[int, ...] = (2,), max_laps: int = 12) -> dict | None:
    """1サイクルを外から決めずに、周の種類から求める: 資源の差の合計が keep の成分で0以上になる、最も短い周の列。
    types の各要素は {"delta": (成分ごとの差), ...}。start は起点の資源（途中で keep の成分が負になる列は選ばない。山札は1枚以上）。
    同じ長さなら progress の成分（相手の山札など、減ってほしい資源）の合計が小さい列を選ぶ。戻り: {order, types, laps, total} か None。"""
    n = len(start)
    frontier = [(tuple(start), [])]
    best = None
    for depth in range(1, max_laps + 1):
        nxt, seen = [], set()
        for cur, path in frontier:
            for i, t in enumerate(types):
                s = tuple(cur[k] + t["delta"][k] for k in range(n))
                if any(s[k] < 0 for k in keep) or (keep and s[keep[0]] < 1):
                    continue
                p2 = path + [i]
                total = tuple(s[k] - start[k] for k in range(n))
                if all(total[k] >= 0 for k in keep) and any(total[k] != 0 for k in range(n)):
                    score = sum(total[k] for k in progress) if progress else -sum(abs(x) for x in total)
                    if best is None or score < best[0]:
                        best = (score, p2, total)
                key = (s, tuple(sorted(p2)))
                if key not in seen:
                    seen.add(key)
                    nxt.append((s, p2))
        if best is not None:
            break
        frontier = nxt
        if not frontier:
            break
    if best is None:
        return None
    _, order, total = best
    return {"order": order, "types": [types[i] for i in order], "laps": len(order), "total": total}


VEC_ZONES = ("deck", "hand", "mana", "graveyard", "bz", "shield")


def full_vector(eng, player: int = 0) -> tuple[tuple[str, ...], tuple[int, ...]]:
    """資源を方向を決めずに持つ: 両プレイヤーの全ゾーンの枚数。戻り: (成分の名前, 値)。成分の名前は 'me:deck' / 'opp:shield' など。"""
    names, vals = [], []
    for who, p in (("me", player), ("opp", 1 - player)):
        for z in VEC_ZONES:
            names.append(f"{who}:{z}")
            vals.append(len([c for c in eng.bz_tops() if eng.s.cards[c].controller == p]) if z == "bz" else len(eng.zlist(z, p)))
    return tuple(names), tuple(vals)


def own_keep(names: tuple[str, ...]) -> tuple[int, ...]:
    """繰り返しても尽きないために減ってはいけない成分: 自分の全ゾーン。相手の成分は自由（何が変わるかは後で分類する）。"""
    return tuple(i for i, n in enumerate(names) if n.startswith("me:"))


WIN_KINDS = (   # サイクルの正味の変化 → 勝ち方の分類。ここに無い変化は「未分類の蓄積」として残す
    ("loop_deck_out", lambda t: t.get("opp:deck", 0) < 0),
    ("loop_break", lambda t: t.get("opp:shield", 0) < 0),
    ("loop_removal", lambda t: t.get("opp:bz", 0) < 0),
    ("loop_discard", lambda t: t.get("opp:hand", 0) < 0),
    ("resource_mana", lambda t: t.get("me:mana", 0) > 0),
    ("resource_hand", lambda t: t.get("me:hand", 0) > 0),
    ("resource_board", lambda t: t.get("me:bz", 0) > 0),
    ("resource_deck", lambda t: t.get("me:deck", 0) > 0),
)


def classify_total(names: tuple[str, ...], total: tuple[int, ...]) -> dict:
    """サイクルの正味の変化を勝ち方に分類する。戻り: {kinds(当てはまる分類), unclassified(どの分類にも使われない変化した成分), change}。"""
    t = {n: v for n, v in zip(names, total) if v}
    kinds = [k for k, f in WIN_KINDS if f(t)]
    used = set()
    for k in kinds:
        used |= {"loop_deck_out": {"opp:deck", "opp:graveyard", "opp:hand"}, "loop_break": {"opp:shield"}, "loop_removal": {"opp:bz"}, "loop_discard": {"opp:hand"},
                 "resource_mana": {"me:mana"}, "resource_hand": {"me:hand"}, "resource_board": {"me:bz"}, "resource_deck": {"me:deck"}}[k]
    return {"kinds": kinds, "unclassified": {n: v for n, v in t.items() if n not in used}, "change": t}


def derive_cycle_any(types: list[dict], start: tuple, names: tuple[str, ...], *, max_laps: int = 12, keep=None) -> dict | None:
    """方向を決めないサイクルの導出: 自分の成分が1つも減らず、どれかの成分が変わる最短の周の列。同じ長さなら変化の大きい列。
    types の各要素は {"delta": 全成分の差}。戻り: derive_cycle と同じ形に classify の結果を足したもの。"""
    keep = own_keep(names) if keep is None else tuple(keep)
    r = derive_cycle(types, start, keep=keep, progress=(), max_laps=max_laps)
    if r is None:
        return None
    return {**r, "classify": classify_total(names, r["total"])}


def lap_catalog(eng, origin_key: str, *, player: int = 0, max_nodes: int = 30000, core0=None, session: dict | None = None) -> list[dict]:
    """周の目録: 起点の1周で行ける清潔な周（同じ起点を選び直せる・場が起点を含む）を、全成分の差ごとに1つ（手数の短いもの）にまとめる。
    相手のシールドを割る周も除かない（殴りの勝ち方は後の分類で見る）。各要素: {delta, keys, eng}。"""
    c0 = C.core(eng, player) if core0 is None else core0
    names, v0 = full_vector(eng, player)
    mv, _ = C.enumerate_moves_bf(eng, origin_key, player=player, max_nodes=max_nodes, session=session,
                                  keep_eng=lambda m: bool(m.get("again")) and C.superset(m["core"], c0))   # 後で使うのは「戻れる周」の盤面だけ
    best: dict = {}
    for m in mv:
        if not (m.get("again") and C.superset(m["core"], c0)):
            continue
        d = tuple(b - a for a, b in zip(v0, full_vector(m["eng"], player)[1]))
        alt = {"delta": d, "keys": m["keys"], "eng": m["eng"]}
        if d not in best:
            best[d] = {**alt, "alts": [alt]}
        else:
            if len(best[d]["alts"]) < 16:
                best[d]["alts"].append(alt)
            if len(m["keys"]) < len(best[d]["keys"]):
                best[d].update(alt)
    return list(best.values())


def picked_from(keys, zone: str = "graveyard") -> Counter:
    """周の選択列で、zone から選んだ札の名前の枚数（例: 墓地から蘇生する札）。その周が次も通るために zone に要る札。"""
    out = Counter()
    for k in keys:
        kind, want = (k[0], k[1]) if isinstance(k, (list, tuple)) else (None, [])
        if kind == "choose_cards":
            for w in want:
                if w.startswith(zone + ":"):
                    out[w.split(":")[1]] += 1
    return out


def _keeps(eng, need: Counter, player: int = 0) -> bool:
    gm = C._gy_multiset(eng, player)
    return all(gm[k] >= v for k, v in need.items())


def m_keep(names: tuple[str, ...]) -> tuple[int, ...]:
    """最小盤面Mで守る枚数の成分: 自分の全ゾーンの枚数（山札が尽きない、手札・墓地の n 枚が減らない、場・マナが減らない）。
    中身（どの札か）は問わず、Mの場とMの墓地の必要部品だけを別に見る（中身の入れ替わりは許す）。"""
    return own_keep(names)


def m_need(plan_types: list[dict], known: dict, names: tuple[str, ...], start_gy: Counter | None = None) -> Counter:
    """Mの墓地の必要部品を周の選択列から求める: サイクルのどれかの周が墓地から選ぶ札で、起点の墓地にあるもの。
    起点の墓地に複数枚ある札は穴埋め（枚数だけが要る。回復で山札へ戻す札など）として除き、枚数 n で見る。"""
    need = Counter()
    for t in plan_types:
        for ks in known.get(t["delta"], [])[:1]:
            need |= picked_from(ks)
    if start_gy is not None:
        need = Counter({k: 1 for k in need if start_gy.get(k, 0) == 1})
    return need


def staged_budgets(budgets, first: int = 2000) -> list[int]:
    """予算の列を倍々の細かい段にする（例 (30000, 90000) → 2000, 4000, 8000, 16000, 30000, 60000, 90000）。
    小さい段で計画が立てば、そこで止まる（必要な節点数が分かり、無駄に大きく回さない）。"""
    out, b = [], first
    for top in sorted(set(budgets)):
        while b < top:
            out.append(b)
            b *= 2
        out.append(top)
        b = top * 2
    return out


def catalog_cycle(eng, origin_key: str, *, player: int = 0, budgets=(30000, 90000), rounds: int = 2, log=None) -> dict:
    """目録からサイクルを決めて、実際の局面で rounds 回まわして確かめる。周ごとに今の局面の目録を引き直し、
    同じ差の周を選ぶ（局面で選択列が変わるため）。戻り: {ok, plan(差の列), laps(選択列), vectors, classify}。"""
    names, start = full_vector(eng, player)
    c0 = C.core(eng, player)
    cat, sess, used = [], {}, None
    for b in staged_budgets(budgets):   # 予算は段階的（倍々）に広げ、各段で計画が立つか見る。同じ session で続きから探すので前の段の分を捨てない
        cat = lap_catalog(eng, origin_key, player=player, max_nodes=b, core0=c0, session=sess)
        plan = derive_cycle_any(cat, start, names, keep=m_keep(names))
        used = sess.get("nodes")
        if plan or sess.get("stopped"):   # メモリ上限で止まった時は、そこまでの目録で打ち切る（予算を広げない）
            break
    out = {"nodes_used": used, "stopped": sess.get("stopped"), "ok": False, "plan": [], "laps": [], "vectors": [start], "classify": None, "result": None, "catalog": [t["delta"] for t in cat]}
    if not plan:
        return out
    out["plan"], out["classify"] = [t["delta"] for t in plan["types"]], plan["classify"]
    cur = eng
    known: dict = {}
    for t in cat:
        known.setdefault(t["delta"], []).append(t["keys"])
    need = m_need(plan["types"], known, names, C._gy_multiset(eng, player))   # Mの墓地の必要部品（周の途中で墓地に来た札は除く。周ごとに局面が満たすかを見る）
    out["M"] = {"bz": list(c0), "graveyard": dict(need), "n": start[names.index("me:graveyard")] - sum(need.values())}
    todo = list(out["plan"]) * rounds
    while todo and len(out["laps"]) < 4 * len(out["plan"]) * rounds:
        want = todo.pop(0)
        hit, cat = None, []
        for keys in known.get(want, []):   # まず、前に同じ差になった周の選択列をそのまま再生してみる（探索より安い。選択肢の鍵は札の名前なので局面が違っても通ることがある）
            r = C.replay(cur, origin_key, [tuple(k) if isinstance(k, list) else k for k in keys], player=player)
            if r is not None and r[1] == "result" and (r[0].s.result or {}).get("winner") == player:   # 周の途中で勝った（相手の山札切れなど）
                hit = {"delta": want, "keys": keys, "eng": r[0]}
                break
            if r is not None and r[1] in ("attack", "main") and C.superset(C.core(r[0], player), c0):
                d = tuple(b - a for a, b in zip(full_vector(cur, player)[1], full_vector(r[0], player)[1]))
                if d == want and _keeps(r[0], need, player):
                    hit = {"delta": d, "keys": keys, "eng": r[0]}
                    break
        for b in (() if hit else budgets):
            cat = lap_catalog(cur, origin_key, player=player, max_nodes=b, core0=c0)
            same = next((t for t in cat if t["delta"] == want and any(_keeps(a["eng"], need, player) for a in t.get("alts", [t]))), None)
            if same:   # 同じ差の周のうち、Mの必要部品を墓地に残す周を選ぶ
                hit = next(a for a in same.get("alts", [same]) if _keeps(a["eng"], need, player))
                break
        if hit is None:   # 同じ差の周がこの局面に無い: 今の局面の目録から、起点に戻るサイクルを引き直す（局面で周の種類が変わるため）
            now = full_vector(cur, player)[1]
            cat = [t for t in cat if any(_keeps(a["eng"], need, player) for a in t.get("alts", [t]))]
            rest = derive_cycle_any(cat, now, names, keep=m_keep(names))
            if rest is None:
                out["stuck"] = {"at": now, "catalog": [t["delta"] for t in cat]}
                return out
            t0 = next(t for t in cat if t["delta"] == rest["types"][0]["delta"])
            hit = next(a for a in t0.get("alts", [t0]) if _keeps(a["eng"], need, player))
            todo = [t["delta"] for t in rest["types"][1:]] + todo
        if hit is not None:
            cur = hit["eng"]
            known.setdefault(hit["delta"], []).append(hit["keys"])
            out["laps"].append(hit["keys"])
            out["vectors"].append(full_vector(cur, player)[1])
            if log:
                log(len(out["laps"]), out["vectors"][-1])
            if cur.s.result:
                out["result"] = cur.s.result
                break
    last = out["vectors"][-1]
    won = (out.get("result") or {}).get("winner") == player
    out["ok"] = won or (all(last[k] >= start[k] for k in m_keep(names)) and _keeps(cur, need, player) and C.superset(C.core(cur, player), c0))
    return out
