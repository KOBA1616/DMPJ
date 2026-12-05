"""入口の札を場に出す経路を、カードプールの効果データから自動で探す（2026-11-28、札名の決め打ちなし）。

入口の「場に要る札」（標的）ごとに、プールの札の効果データを走査して次の経路の部品を拾う:
- put   : 場へ出す効果（move to bz / play_free）で、選ぶ範囲（ゾーン・種類・コスト上限・文明・種族…）が標的を含む（踏み倒し・蘇生・手札から無償）
- reduce: 手札の標的のコストを下げる常在効果（static mod cost）で、対象が標的を含む
- fill  : 標的を墓地へ置く効果（墓地の入口札用。蘇生の前提）
標的が選べるかの判定（admits）は選択の filter の語彙だけを見る。読めない語彙は「含む」側に倒す（取りこぼしより拾いすぎ）。
出力は経路の部品の一覧 [{id, name, cost, civs, kind, via, reach:[標的ID], trigger}]。デッキ構築（build_routes）が、
その部品を基盤の候補にして basebuild と同じ貪欲法で測る。
"""
from __future__ import annotations

from collections import Counter, defaultdict

from . import basebuild as B

ZONES_SRC = ("hand", "deck", "graveyard", "mana", "shield")


def _walk(x):
    if isinstance(x, dict):
        yield x
        for v in x.values():
            yield from _walk(v)
    elif isinstance(x, list):
        for v in x:
            yield from _walk(v)


def _as_list(v):
    return v if isinstance(v, list) else ([] if v is None else [v])


def admits(flt: dict | None, card, outside_bz: bool = False) -> bool:
    """選択の filter が card を含みうるか。読めない語彙は含む側に倒す。
    outside_bz: バトルゾーン以外のゾーンを見る時。クリーチャー/タマシードは場以外ではクリーチャーとタマシードの両方の性質を持つ（koba 裁定）。"""
    if not isinstance(flt, dict):
        return True
    if "any_of" in flt:
        return any(admits(f, card, outside_bz) for f in _as_list(flt["any_of"]))
    types = set(card.types or [])
    if outside_bz and (card.is_creature() or "tamaseed" in types):
        types |= {"creature", "tamaseed"}
    if card.is_creature() or "tamaseed" in types:
        types |= {"creature"} if "tamaseed" in types and flt.get("creature_or_tamaseed") else set()
    if "types" in flt and not (set(_as_list(flt["types"])) & (types | ({"creature"} if card.is_creature() else set()))):   # types は上で場以外の両性質を足し済み
        return False
    if set(_as_list(flt.get("not_types"))) & types:
        return False
    if "evolution" in flt and bool(flt["evolution"]) != bool(card.evolve_from or "evolution" in types):
        return False
    cl = flt.get("cost_le")
    if isinstance(cl, int) and (card.cost or 0) > cl:
        return False
    cg = flt.get("cost_ge")
    if isinstance(cg, int) and (card.cost or 0) < cg:
        return False
    if "civs" in flt and not (set(_as_list(flt["civs"])) & set(card.civs)):
        return False
    if "not_civs" in flt and (set(_as_list(flt["not_civs"])) & set(card.civs)):
        return False
    rs = set(card.races or [])
    if "races" in flt and not (set(_as_list(flt["races"])) & rs):
        return False
    if "race_has" in flt and not any(str(x) in r for x in _as_list(flt["race_has"]) for r in rs):
        return False
    if "name" in flt and flt["name"] not in (card.name, card.id):
        return False
    if "name_has" in flt and str(flt["name_has"]) not in card.name:
        return False
    if "not_name" in flt and flt["not_name"] in (card.name, card.id):
        return False
    return True


def _sel_ok(sel, card, zones) -> str | None:
    """選択が自分の zones のどれかから card を選べれば、そのゾーン名。"""
    if not isinstance(sel, dict) or sel.get("owner") not in ("you", "self", None):
        return None
    zs = [z for z in _as_list(sel.get("zone")) if z in zones]
    if not zs or not admits(sel.get("filter"), card, outside_bz=all(z != "bz" for z in zs)):
        return None
    return "/".join(zs)


def _trigger(a) -> str:
    w = a.get("when") or {}
    return str(w.get("event") or a.get("kind") or "")


def routes_for(raw: dict, card, own_id: str | None = None) -> list[dict]:
    """1枚の標的 card について、raw（札1枚の生データ）がもつ経路の部品。"""
    out = []
    abil = []
    for f in [raw] + [x for x in (raw.get("faces") or []) if isinstance(x, dict)]:   # ツインパクト等は faces の各面に効果がある
        abil += list(f.get("abilities", []) or [])
        if f.get("spell"):   # 呪文の効果は abilities ではなく spell: に入っている（邪侵入・愛・爆・発など）。唱えた時の効果として同じ形で読む
            abil.append({"kind": "spell", "effect": f["spell"]})
    for a in abil:
        if not isinstance(a, dict):
            continue
        if a.get("kind") == "static":
            m = a.get("mod") or {}
            aff = a.get("affects")
            c = m.get("cost")
            neg = (isinstance(c, (int, float)) and c < 0) or (isinstance(c, dict) and (c.get("amount") or 0) < 0)
            if isinstance(aff, dict) and aff.get("zone") == "graveyard" and aff.get("owner") in ("you", None) and admits(aff.get("filter"), card, outside_bz=True):
                gr = m.get("grant") or []
                if "abyss_rush" in gr:   # 墓地のクリーチャーを召喚してよい（アビスラッシュ）。コストは払う
                    out.append({"kind": "gycast", "via": "graveyard", "trigger": "static", "how": "play"})
                if neg:   # 墓地のクリーチャーの召喚コストを下げる（cost_min で下限）
                    amt = c if isinstance(c, (int, float)) else c.get("amount")
                    out.append({"kind": "gycast_reduce", "via": "graveyard", "trigger": "static", "amount": amt, "min": m.get("cost_min", 0)})
            if neg and isinstance(aff, dict) and aff.get("zone") in ("hand", None) and aff.get("owner") in ("you", None) and admits(aff.get("filter"), card, outside_bz=True):
                out.append({"kind": "reduce", "via": "hand", "trigger": "static", "amount": c if isinstance(c, (int, float)) else c.get("amount")})
            continue
        for d in _walk(a):
            op = d.get("op")
            if op == "move" and d.get("to") == "bz":
                z = _sel_ok(d.get("select"), card, ZONES_SRC)
                if z:
                    out.append({"kind": "put", "via": z, "trigger": _trigger(a), "how": "move"})   # 場へ移す（プレイではない）
            elif op == "play_free":
                z = _sel_ok(d.get("select"), card, ("hand", "graveyard", "mana", "deck", "shield"))
                if z:
                    out.append({"kind": "put", "via": z, "trigger": _trigger(a), "how": "play"})   # コストを払わずプレイ（手札以外からのプレイも含む）
            elif op == "move" and d.get("to") == "hand" and d.get("owner", "you") in ("you", "self"):
                z = _sel_ok(d.get("select"), card, ("deck", "graveyard", "mana", "shield"))
                if z:
                    out.append({"kind": "tutor", "via": z, "trigger": _trigger(a)})   # 標的を手札へ加える（サーチ・回収。手から出せる形に近づける）
            elif op == "move" and d.get("to") == "graveyard" and d.get("reason") != "discard_cost":
                z = _sel_ok(d.get("select"), card, ("deck", "hand", "mana"))
                if z:
                    out.append({"kind": "fill", "via": z, "trigger": _trigger(a)})
            elif op == "mill" and d.get("owner", "you") in ("you", "self"):
                out.append({"kind": "fill", "via": "deck", "trigger": _trigger(a)})
    return out


def find_routes(rules, targets: list[str], raw: dict | None = None, *, max_cost: int | None = None, civs: set | None = None) -> list[dict]:
    """プール全体から、標的を場へ出す・コストを下げる・墓地へ置く札を集める。
    civs を渡すとデッキの文明に収まる札だけ（無色は可）。標的自身は除く。戻りは reach の多い順・コストの軽い順。"""
    raw = raw if raw is not None else B._raw_cards(rules)
    tg = {t: rules.cards[t] for t in targets}
    found = []
    for i, r in raw.items():
        c = rules.cards[i]
        if B._test(i) or B.missing_effect(c) or i in tg or c.evolve_from or not c.cost and c.cost != 0:
            continue
        if max_cost is not None and (c.cost or 0) > max_cost:
            continue
        cv = set(c.civs) - {"zero"}
        if civs is not None and cv and not cv <= civs:
            continue
        per = defaultdict(list)
        for t, tc in tg.items():
            for rt in routes_for(r, tc):
                per[(rt["kind"], rt["via"], rt["trigger"])].append(t)
        for (kind, via, trig), ts in per.items():
            found.append({"id": i, "name": c.name, "cost": c.cost, "civs": list(c.civs), "kind": kind, "via": via,
                          "trigger": trig, "reach": sorted(set(ts))})
    found.sort(key=lambda f: (-len(f["reach"]), f["cost"] or 0, f["id"]))
    return found


def summarize(found: list[dict]) -> dict:
    ks = Counter(f["kind"] for f in found)
    return {"parts": len(found), "cards": len({f["id"] for f in found}), "by_kind": dict(ks)}


def pick_candidates(found: list[dict], *, put_max_cost: int = 5, fill_max_cost: int = 4, n_put: int = 6, n_fill: int = 6,
                    min_reach: int = 2) -> dict[str, list[str]]:
    """経路の部品から、デッキに入れて測る候補（札ID）を種類ごとに絞る。put/reduce は標的を min_reach 種以上含む札、
    fill は標的の墓地置きを含む札（山札・手札・マナから墓地へ）。どれもコストの軽い順（同コストは reach の多い順）。"""
    out: dict[str, list[str]] = {"put": [], "reduce": [], "fill": []}
    for kind, lim, n in (("put", put_max_cost, n_put), ("reduce", put_max_cost, 3), ("fill", fill_max_cost, n_fill)):
        rows = [f for f in found if f["kind"] == kind and (f["cost"] or 0) <= lim and len(f["reach"]) >= (min_reach if kind != "fill" else 1)]
        rows.sort(key=lambda f: (f["cost"] or 0, -len(f["reach"]), f["id"]))
        for f in rows:
            if f["id"] not in out[kind]:
                out[kind].append(f["id"])
            if len(out[kind]) >= n:
                break
    return out


def build_routes(rules, core: dict, entry: str, targets: list[str], *, seeds=None, settings: dict | None = None,
                 max_steps: int = 3, log=None, cands: dict | None = None, extra_civ: str | None = None) -> "B.Build":
    """basebuild.build と同じ貪欲法。候補は経路の部品（pick_candidates）。1枚（4枚）では点が動かない（墓地へ置く札と
    出す札の両方が要る）ので、単独で上がらなければ（fill, put）の組（8枚）も測る。"""
    from itertools import product
    from ..eval.api import measure_assembly
    settings = dict(B.FAST, **(settings or {}))
    seeds = list(seeds or range(1, B.FAST_GAMES + 1))
    raw = B._raw_cards(rules)
    fill = B.fillers(rules, core, raw)
    civs = B.core_civs(rules, core)
    if cands is None:
        cands = pick_candidates(find_routes(rules, targets, raw, civs=civs | ({extra_civ} if extra_civ else set())), put_max_cost=4)
    pool_put = [i for k in ("put", "reduce") for i in cands[k] if i not in core]
    pool_fill = [i for i in cands["fill"] if i not in core]
    deck = B.base_deck(core, fill)
    hz = settings["max_turn"]

    def meas(d):
        rows = measure_assembly(rules, entry, d, seeds, route_factory=_factory(), **settings)
        return B.score(rows, hz), B.summary(rows)
    cur, summ = meas(deck)
    b = B.Build(deck, score=cur, measured={"fillers": fill, "candidates": cands, "settings": settings, "seeds": seeds, "summary": summ})
    for _ in range(max_steps):
        best = None
        trials = [(i,) for i in pool_put + pool_fill if i not in deck]
        for tup in trials:
            d2 = B._swap(deck, fill, tup[0])
            if d2 is None:
                continue
            s, sm = meas(d2)
            if log:
                log(f"  単独 {tup[0]} {rules.cards[tup[0]].name}: {s:.2f}（今 {cur:.2f}）{sm['entry']} 揃う{sm['cards']}")
            if s > cur and (best is None or s > best[0]):
                best = (s, tup, d2, sm)
        if best is None:
            for f_, p_ in product([i for i in pool_fill if i not in deck], [i for i in pool_put if i not in deck]):
                d2 = B._swap(deck, fill, f_)
                d2 = B._swap(d2, fill, p_) if d2 else None
                if d2 is None:
                    continue
                s, sm = meas(d2)
                if log:
                    log(f"  組 {f_}+{p_} {rules.cards[f_].name}+{rules.cards[p_].name}: {s:.2f}（今 {cur:.2f}）{sm['entry']} 揃う{sm['cards']}")
                if s > cur and (best is None or s > best[0]):
                    best = (s, (f_, p_), d2, sm)
        if best is None:
            break
        s, tup, d2, sm = best
        for i in tup:
            b.added.append({"id": i, "name": rules.cards[i].name, "roles": sorted(r for r in ("put", "reduce", "fill") if i in cands[r]),
                            "score_before": round(cur, 2), "score_after": round(s, 2)})
        if log:
            log(f"採用 {[rules.cards[i].name for i in tup]} {cur:.2f} → {s:.2f} {sm}")
        deck, cur, summ = d2, s, sm
    b.deck, b.score = deck, cur
    b.measured["summary"] = summ
    return b


# ---- 中核どうしの連鎖（2026-12-02）: 「札Aの効果が札Bを場に出す・墓地へ置く」の有向グラフと、M から逆にたどる鎖 ----

def chain_edges(rules, pool: list[str], raw: dict | None = None) -> list[dict]:
    """pool（デッキの札）どうしの経路の辺 [{src, dst, kind, via, trigger}]。中核自身も発生源に含める（find_routes は外す）。
    自分自身への辺（アビスラッシュなど、墓地の自分を出す）は src==dst で残す。"""
    raw = raw if raw is not None else B._raw_cards(rules)
    ids = sorted(set(pool))
    out, seen = [], set()
    for s in ids:
        r = raw.get(s)
        if r is None:
            continue
        for t in ids:
            for rt in routes_for(r, rules.cards[t]):
                k = (s, t, rt["kind"], rt["via"], rt["trigger"])
                if k not in seen:
                    seen.add(k)
                    out.append({"src": s, "dst": t, "kind": rt["kind"], "via": rt["via"], "trigger": rt["trigger"],
                                **{k: rt[k] for k in ("amount", "min") if k in rt}})
    return out


def chains_to(rules, edges: list[dict], target: str, zone: str = "bz", *, max_cost: int = 4, depth: int = 3) -> list[list[dict]]:
    """target を zone（bz=場へ出す / graveyard=墓地へ置く）に届ける鎖を、手で出せる札（コスト max_cost 以下）から始まる形で列挙。
    鎖は [辺, ...]（先頭が最初に唱える札の効果）。target 自身を手で出せるなら長さ0の鎖 [] も含む。短い順。"""
    want = "put" if zone == "bz" else "fill"
    found: list[list[dict]] = []
    if zone == "bz" and (rules.cards[target].cost or 0) <= max_cost:
        found.append([])

    def rec(dst, kind, path, used):
        for e in edges:
            if e["dst"] != dst or e["kind"] != kind or e["src"] in used:
                continue
            p2 = [e] + path
            if (rules.cards[e["src"]].cost or 0) <= max_cost:
                found.append(p2)
            if len(p2) < depth:
                rec(e["src"], "put", p2, used | {e["src"]})   # 発生源を場に出す（誘発の主は場にいる前提）
    rec(target, want, [], {target})
    found.sort(key=len)
    return found


def describe_chain(rules, chain: list[dict], target: str) -> str:
    if not chain:
        return f"{rules.cards[target].name} を手から出す"
    head = rules.cards[chain[0]["src"]].name
    steps = [f"{head} を出す"] + [f"{rules.cards[e['src']].name} の {e['trigger'] or '効果'}（{e['via']}から）で {rules.cards[e['dst']].name} を{'出す' if e['kind'] == 'put' else '墓地へ'}" for e in chain]
    return " → ".join(steps)


def route_from_chains(rules, minimal: list[dict], pool: list[str], entry: str, *, root_cost: int = 3, raw: dict | None = None) -> dict:
    """入口の最小盤面M（LoopSpec.minimal の述語列）と、デッキの札 pool から、大局観が読む経路の段（data/loops/route 形）を作る。
    場に要る札ごとに、コスト root_cost 以下の札から始まる最短の鎖を選ぶ（手から出せるなら手から）。段は
    1) 鎖が墓地から出す札が墓地にある 2) 加えて鎖の起点の札が場 3) 加えて M の場の札がすべて場 4) 入口。"""
    edges = chain_edges(rules, pool, raw)
    bz_need = [(p["match"]["name"], p.get("n", 1)) for p in minimal if p.get("zone") == "bz" and "name" in (p.get("match") or {})]
    gy_pre, roots, picked = {}, {}, {}
    for t, _ in bz_need:
        best = None
        for ch in chains_to(rules, edges, t, "bz", max_cost=max(root_cost, 0) if True else 0):
            if not ch:
                if (rules.cards[t].cost or 0) <= root_cost:
                    best = ch
                    break
                continue
            if (rules.cards[ch[0]["src"]].cost or 0) <= root_cost:
                best = ch
                break
        if best is None:
            continue
        picked[t] = best
        for e in best:
            if e["via"] == "graveyard":
                gy_pre[e["dst"]] = 1
        if best:
            roots[best[0]["src"]] = 1
    pre = lambda d, z: [{"zone": z, "match": {"name": k}, "n": n} for k, n in d.items()]
    stages = []
    if gy_pre:
        stages.append({"name": "鎖が墓地から出す札が墓地", "weight": 60, "all": pre(gy_pre, "graveyard")})
    if roots:
        stages.append({"name": "加えて鎖の起点が場", "weight": 150, "all": pre(gy_pre, "graveyard") + pre(roots, "bz")})
        ace = ace_needs(rules, picked)
        if ace:   # 起点が ACE タマシードで、攻撃時の効果で鎖が進む: 同じ文明のクリーチャー/タマシードが4つ要る（攻撃できる条件）
            stages.append({"name": "加えて起点が攻撃できる（同じ文明のクリーチャー/タマシードが4つ）", "weight": 200,
                           "all": pre(gy_pre, "graveyard") + pre(roots, "bz") + ace})
    stages.append({"name": "M の場の札がすべて場", "weight": 250, "all": pre(dict(bz_need), "bz")})
    gy_need = [p for p in minimal if p.get("zone") == "graveyard" and (p.get("match") or {}).get("name")]
    fillers = fill_roots(rules, edges, [p["match"]["name"] for p in gy_need], root_cost)
    if fillers:   # M の墓地の部品を墓地へ置く鎖（fill 辺）の起点が場にあり、墓地が部品の数だけ肥えている
        stages.append({"name": "加えて墓地を肥やす札が場、墓地が部品の数以上", "weight": 265,
                       "all": pre(dict(bz_need), "bz") + pre(fillers, "bz") +
                              [{"zone": "graveyard", "match": {"types": ["creature", "tamaseed", "spell"]}, "n": sum(p.get("n", 1) for p in gy_need)}]})
    if gy_need:   # M の墓地の名前つきの札（穴埋め以外の部品）も、入口の前の段にする
        stages.append({"name": "加えて M の墓地の部品", "weight": 280,
                       "all": pre(dict(bz_need), "bz") + [{"zone": "graveyard", "match": {"name": p["match"]["name"]}, "n": p.get("n", 1)} for p in gy_need]})
    stages.append({"name": "入口", "weight": 300, "entry": entry})
    return {"name": f"{entry}_chain", "via": "; ".join(describe_chain(rules, c, t) for t, c in picked.items()),
            "generated": "entryroute.route_from_chains", "stages": stages}


ACE_N = 4   # ACEタマシード（第179弾、engine.core._ace_active）: 同じ文明のクリーチャー/タマシードが4つでクリーチャーとして扱う


def ace_needs(rules, picked: dict) -> list[dict]:
    """鎖の起点が ACE タマシードで、その攻撃時の効果で鎖が進むなら、攻撃できる条件（同じ文明の札が場に4つ）の述語。"""
    out = []
    for ch in picked.values():
        if not ch or ch[0]["trigger"] != "attack":
            continue
        d = rules.cards[ch[0]["src"]]
        if "tamaseed" in (d.types or []) and any("ACE" in r for r in (d.races or [])):
            p = {"zone": "bz", "match": {"types": ["creature", "tamaseed"], "civs": sorted(d.civs)}, "n": ACE_N}
            if p not in out:
                out.append(p)
    return out


def fill_roots(rules, edges: list[dict], targets: list[str], root_cost: int = 3) -> dict:
    """墓地に要る札ごとに、手で出せる（コスト root_cost 以下）札から始まる最短の墓地置きの鎖の起点。{札ID: 1}。"""
    out = {}
    for t in targets:
        for ch in chains_to(rules, edges, t, "graveyard", max_cost=root_cost):
            if ch and (rules.cards[ch[0]["src"]].cost or 0) <= root_cost:
                out[ch[0]["src"]] = 1
                break
    return out


def enablers(rules, pool: list[str], targets: list[str], raw: dict | None = None) -> dict:
    """早期展開の手段の共通の窓口: pool の全札の効果データから、targets ごとに種類別（put=踏み倒し/蘇生、reduce=コスト軽減、fill=墓地肥やし、
    tutor=サーチ・回収、gycast*=墓地から召喚）の発生源を返す {標的ID: {kind: [発生源ID]}}。札名の決め打ちなし。
    探索の手の順位（route_goal.route_want は段経由）・大局観・backplan・rebuild が同じ辺（chain_edges）を共有する。"""
    out: dict = {t: {} for t in targets}
    for e in chain_edges(rules, pool, raw):
        if e["dst"] in out and e["src"] != e["dst"]:
            out[e["dst"]].setdefault(e["kind"], [])
            if e["src"] not in out[e["dst"]][e["kind"]]:
                out[e["dst"]][e["kind"]].append(e["src"])
    return out


def _factory():
    from .routefactory import ensure_route
    return ensure_route
