"""登録簿のループから新規デッキを自動で組む（目的③、デッキ・入口を問わない）。
入口M（LoopSpec.minimal）の札を各4枚＋Mへ早く届ける供給札（ramp 加速・cheat 踏み倒し・draw サーチ/ドロー・mill 墓地肥やし）を
効果データから自動分類（rebuild_supply.supply_kind）して選び、供給の配分（mix）違いの案を作る。残りは基盤選び(basebuild)の役割なしクリーチャー。
  design_decks(rules, ls) -> {案の名前: 40枚}      組み立て（測定なし）
  screen / confirm は tools/auto_deck.py が reach_bound（4T打ち切り）と scorecard.measure_deck で測って順位づけする。
特定デッキ・特定札の名前は使わない。既存の指定デッキは書き換えない（出力は data/decks/auto/）。"""
from __future__ import annotations

from collections import Counter

from ..eval import loop_entry as L
from . import basebuild as B
from .rebuild_supply import supply_candidates

COPIES = 4
DECK = 40
KINDS = ("ramp", "cheat", "draw", "mill")
MIXES = {"ramp": ("ramp",), "cheat": ("cheat",), "draw": ("draw",), "mill": ("mill",),
         "ramp_draw": ("ramp", "draw"), "ramp_mill": ("ramp", "mill"), "cheat_draw": ("cheat", "draw"),
         "draw_mill": ("draw", "mill"), "all": KINDS}
MAX_SUPPLY = 20   # 供給札に回す最大枚数（残りは穴埋め）


def core_of(ls) -> dict[str, int]:
    """入口Mが名前で指定する札（各4枚、多すぎれば要る枚数の多い順に 10 種まで）。"""
    need: Counter = Counter()
    for p in ls.minimal:
        nm = p.match.get("name")
        if nm and p.op in (">=", "=="):
            need[nm] = max(need[nm], p.n)
    return {i: COPIES for i, _ in need.most_common(DECK // COPIES)}


def _usable(rules, raw, cid) -> bool:
    c = rules.cards[cid]
    return not (B._test(cid) or B.missing_effect(c) or c.evolve_from or not c.cost) and cid in raw


def _filler_pool(rules, core, raw) -> list[str]:
    """穴埋め札: 役割・能力なしのクリーチャーを核の文明ごとに軽い順で。1種4枚までなので、枠が埋まるだけの種類を並べる。"""
    civs = sorted(B.core_civs(rules, core))
    per = {v: [] for v in civs}
    for i in sorted(raw, key=lambda i: (rules.cards[i].cost or 0, i)):
        c = rules.cards[i]
        if B._test(i) or not c.is_creature() or B.missing_effect(c) or c.abilities or c.keywords or c.evolve_from or not c.cost:
            continue
        if len(c.civs) == 1 and c.civs[0] in per and not B.roles_of(raw[i]) and len(per[c.civs[0]]) < DECK // COPIES:
            per[c.civs[0]].append(i)
    out = []
    for k in range(DECK // COPIES):
        out += [per[v][k] for v in civs if len(per[v]) > k]
    return out


def design_decks(rules, ls, *, max_cost: int = 3, raw: dict | None = None) -> dict[str, list[str]]:
    core = core_of(ls)
    if not core:
        return {}
    raw = raw if raw is not None else B._raw_cards(rules)
    core_ids = list(core)
    names = {rules.cards[i].name for i in core_ids}
    civs = B.core_civs(rules, core)
    fill = _filler_pool(rules, core, raw)
    slots = DECK - sum(core.values())
    out: dict[str, list[str]] = {}
    for mix_name, kinds in MIXES.items():
        pools = []
        for k in kinds:
            ps = [c for _, _, c in supply_candidates(rules, core_ids, ls, k, max_cost)
                  if _usable(rules, raw, c) and rules.cards[c].name not in names and set(rules.cards[c].civs) - {"zero"} <= civs]
            pools.append(ps)
        budget = min(MAX_SUPPLY, slots)
        deck = [i for i, n in core.items() for _ in range(n)]
        used: set[str] = set()
        j = 0
        while budget >= COPIES and any(pools):   # 種類を順繰りに1種4枚ずつ
            ps = pools[j % len(pools)]
            j += 1
            while ps and (ps[0] in used or rules.cards[ps[0]].name in names):
                ps.pop(0)
            if ps:
                c = ps.pop(0)
                used.add(c)
                deck += [c] * COPIES
                budget -= COPIES
            elif not any(pools):
                break
        k = 0
        while len(deck) < DECK and fill:
            deck += [fill[k % len(fill)]] * min(COPIES, DECK - len(deck))
            k += 1
        if len(deck) == DECK:
            out[mix_name] = deck
    # 同じ中身の案は1つにする
    seen, uniq = set(), {}
    for n, d in out.items():
        key = tuple(sorted(d))
        if key not in seen:
            seen.add(key)
            uniq[n] = d
    return uniq


def rank_key(row: dict) -> tuple:
    """順位づけ: キル率（4T内）→ 4T以内の入口到達 → 5T以内到達の平均充足。"""
    return (row.get("kill_3_4", 0), row.get("within4", 0), row.get("mean_best", 0))
