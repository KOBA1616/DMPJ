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


def admits(flt: dict | None, card) -> bool:
    """選択の filter が card を含みうるか。読めない語彙は含む側に倒す。"""
    if not isinstance(flt, dict):
        return True
    if "any_of" in flt:
        return any(admits(f, card) for f in _as_list(flt["any_of"]))
    types = set(card.types or [])
    if card.is_creature() or "tamaseed" in types:
        types |= {"creature"} if "tamaseed" in types and flt.get("creature_or_tamaseed") else set()
    if "types" in flt and not (set(_as_list(flt["types"])) & (types | ({"creature"} if card.is_creature() else set()))):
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
    if not zs or not admits(sel.get("filter"), card):
        return None
    return "/".join(zs)


def _trigger(a) -> str:
    w = a.get("when") or {}
    return str(w.get("event") or a.get("kind") or "")


def routes_for(raw: dict, card, own_id: str | None = None) -> list[dict]:
    """1枚の標的 card について、raw（札1枚の生データ）がもつ経路の部品。"""
    out = []
    for a in raw.get("abilities", []) or []:
        if not isinstance(a, dict):
            continue
        if a.get("kind") == "static":
            m = a.get("mod") or {}
            aff = a.get("affects")
            c = m.get("cost")
            neg = (isinstance(c, (int, float)) and c < 0) or (isinstance(c, dict) and (c.get("amount") or 0) < 0)
            if neg and isinstance(aff, dict) and aff.get("zone") in ("hand", None) and aff.get("owner") in ("you", None) and admits(aff.get("filter"), card):
                out.append({"kind": "reduce", "via": "hand", "trigger": "static", "amount": c if isinstance(c, (int, float)) else c.get("amount")})
            continue
        for d in _walk(a):
            op = d.get("op")
            if op == "move" and d.get("to") == "bz":
                z = _sel_ok(d.get("select"), card, ZONES_SRC)
                if z:
                    out.append({"kind": "put", "via": z, "trigger": _trigger(a)})
            elif op == "play_free":
                z = _sel_ok(d.get("select"), card, ("hand", "graveyard", "mana", "deck", "shield"))
                if z:
                    out.append({"kind": "put", "via": z, "trigger": _trigger(a)})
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
        rows = measure_assembly(rules, entry, d, seeds, **settings)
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
