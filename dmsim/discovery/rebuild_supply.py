"""律速を補う札を候補から自動で選んで、別のデッキファイルに組み直す（デッキ・入口を問わない）。
reach_bottleneck が「枚数では補えない（4枚積み済み）」と出した札の供給手段を足す:
  mill（山札の上から墓地へ）／draw（引く・山札から手札へ）／ramp（マナ加速）／cheat（踏み倒し）を効果データから自動分類し、
  同じ文明で安い札を点数順に選び、入口M・中核に使わない札（穴埋め）の枠だけを置き換える。元のデッキは書き換えない。
  supply_candidates(rules, deck, ls, kind, max_cost=3) -> [(score, cost, card_id)]
  rebuild(rules, deck, ls, kind, n_swap=8, per_card=4) -> 新しい札ID列"""
from __future__ import annotations

from collections import Counter


def _effects(node):
    if isinstance(node, dict):
        if "op" in node:
            yield node
        for v in node.values():
            yield from _effects(v)
    elif isinstance(node, (list, tuple)):
        for v in node:
            yield from _effects(v)


def supply_kind(card) -> Counter:
    """札の効果データから mill / draw の強さを数える。"""
    c: Counter = Counter()
    for a in card.abilities or []:
        for e in _effects(a):
            sel = e.get("select") or {}
            sel = sel if isinstance(sel, dict) else {}
            if e.get("op") == "draw" and e.get("owner", "you") != "opp":
                c["draw"] += int(e.get("n", 1) or 1) if str(e.get("n", 1)).isdigit() else 1
            elif e.get("op") == "move" and sel.get("zone") == "deck" and sel.get("owner", "you") == "you":
                to = e.get("to")
                if to == "graveyard":
                    c["mill"] += int(sel.get("from_top", 1) or 1) if str(sel.get("from_top", 1)).isdigit() else 1
                elif to == "hand":
                    c["draw"] += 1
                elif to == "mana":
                    c["ramp"] += 1
            elif e.get("op") == "move" and e.get("to") == "mana" and sel.get("zone") in ("deck", "hand"):
                c["ramp"] += 1
            elif e.get("op") == "play_free":
                c["cheat"] += 1
    return c


def supply_candidates(rules, deck, ls, kind: str, max_cost: int = 3) -> list[tuple]:
    civs = {cv for cid in set(deck) for cv in rules.cards[cid].civs}
    have = set(deck)
    out = []
    for cid, d in rules.cards.items():
        if cid in have or cid.startswith("T") or d.cost is None or d.cost > max_cost or not (set(d.civs) & civs):
            continue
        if getattr(d, "source", None) and getattr(d.source, "unsupported", None):
            continue
        s = supply_kind(d)[kind]
        if s:
            out.append((s, d.cost, cid))
    return sorted(out, key=lambda t: (-t[0], t[1], t[2]))


def free_slots(deck, ls) -> list[int]:
    """入口M・中核に使う札の名前（minimal の match.name）以外の枠＝置き換えてよい穴埋めの位置。"""
    keep = {p.match.get("name") for p in ls.minimal if p.match.get("name")}
    return [i for i, cid in enumerate(deck) if cid not in keep]


def rebuild(rules, deck, ls, kind: str, n_swap: int = 8, per_card: int = 4, max_cost: int = 3, trim: tuple = ()) -> list[str]:
    """trim: 中核の札IDを1枚ずつ外して枠にする（入口Mが要る枚数は残す）。n_swap は穴埋め枠の数に足して数える。"""
    cands = supply_candidates(rules, deck, ls, kind, max_cost)
    slots = free_slots(deck, ls)[:n_swap]
    need = {}
    for p in ls.minimal:
        nm = p.match.get("name")
        if nm:
            need[nm] = max(need.get(nm, 0), p.n)
    for cid in trim:
        idx = [i for i, c in enumerate(deck) if c == cid]
        if len(idx) > need.get(cid, 0):
            slots.append(idx[-1])
    new = list(deck)
    it = iter(cands)
    cur, left = None, 0
    for i in slots:
        if left == 0:
            cur = next(it, None)
            if cur is None:
                break
            left = per_card
        new[i] = cur[2]
        left -= 1
    return new
