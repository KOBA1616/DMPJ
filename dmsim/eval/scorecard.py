"""成績表（S4、2026-12-03）: 登録簿の1行（コンボ id）から、どの組でも同じ形・同じ物差しで測って比べる汎用の窓口。
測り方は既存のもの（measure_assembly = 通常開幕・FAIR、段2は ruler.judge）をそのまま使い、新しい測り方は足さない。
- scorecard(rules, combo_id, seeds, ...) : {id, entry, games, cards, entry_reach, stage2, kill_3_4, via, ...}（率は局数に対する割合）
- compare(a, b)                         : b が a より良いか（主指標 3〜4T キル率 > 段2 > 入口到達 > 揃う、の順。同じ指標のうち前が同点なら次）
- new_combos()                          : 登録簿から「新規コンボ」の件数を機械判定する（完成目標 C の数え方、特例の文章ではなくここで数える）
"""
from __future__ import annotations

from collections import Counter

from ..base import registry

METRICS = ("kill_3_4", "stage2", "entry_reach", "cards")   # 比較の主→従


def summarize_rows(rows: list[dict]) -> dict:
    n = len(rows) or 1
    frac = lambda k: round(sum(1 for r in rows if k(r)) / n, 4)   # noqa: E731
    return {"games": len(rows),
            "kill_3_4": frac(lambda r: r.get("kill") and r.get("win_turn") is not None and r["win_turn"] <= 4),
            "stage2": frac(lambda r: r.get("stage2")),
            "entry_reach": frac(lambda r: r.get("entry_turn") is not None),
            "cards": frac(lambda r: r.get("cards_turn") is not None),
            "via": dict(Counter(str(r.get("via")) for r in rows))}


def scorecard(rules, combo_id: str, seeds, *, deck=None, entry: str | None = None, route: str | None = None,
              max_turn: int = 4, budget: int = 200, path=registry.PATH, **kw) -> dict:
    """combo_id は登録簿の id。entry を渡せば登録簿の入口の代わりにその入口（新入口 saga など）で測る。
    deck 省略時は入口局面のデッキ。route 省略時は登録簿の route_stages（名前のもの）。"""
    from . import loop_entry as L
    from .api import measure_assembly
    row = next((r for r in registry.load(path)["entries"] if r["id"] == combo_id), None)
    if row is None:
        raise KeyError(f"登録簿にない: {combo_id}")
    name = entry or registry.entry_name(row)
    if name is None:
        raise ValueError(f"{combo_id} は入口局面を持たない（手順だけの型）")
    ls = L.load(name)
    route = route if route is not None else (row.get("route_stages") if isinstance(row.get("route_stages"), str) else None)
    rows = measure_assembly(rules, name, deck if deck is not None else L.deck_of(ls), list(seeds),
                            max_turn=max_turn, budget=budget, route=route, **kw)
    return {"id": combo_id, "entry": name, "route": route, **summarize_rows(rows)}


def compare(a: dict, b: dict) -> dict:
    """b が a より良いか。指標を主→従の順に見て、最初に差が出た指標で決める。{better, by, deltas}。全部同じなら better=False。"""
    deltas = {m: round(b[m] - a[m], 4) for m in METRICS}
    by = next((m for m in METRICS if deltas[m] != 0), None)
    return {"better": by is not None and deltas[by] > 0, "by": by, "deltas": deltas}


def new_combos(path=registry.PATH) -> dict:
    """「新規コンボ」の機械判定。登録簿の split=discovered の行を、既知（手作り入口）と他の発見済みに対して
    中核の札の集合で比べ、同じ・含む・含まれるものを同じ族にまとめる（重なりだけは別物）。
    族のうち既知（split=tuning/holdout）を含まないものが新規。段1は検証を通って登録済みであること（entries にいる）が条件。
    返り値: {"count": 新規の族の数, "families": [[id…]…], "known": [既知と同じ族になった discovered の id]}"""
    rows = [r for r in registry.load(path)["entries"] if r.get("core") and any(c.get("id") for c in r["core"])]
    core = {r["id"]: {c["id"] for c in r["core"] if c.get("id")} for r in rows}
    split = {r["id"]: r["split"] for r in rows}
    parent = {i: i for i in core}

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    ids = sorted(core)
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            if core[a] <= core[b] or core[b] <= core[a]:
                parent[find(a)] = find(b)
    fams: dict[str, list[str]] = {}
    for i in ids:
        fams.setdefault(find(i), []).append(i)
    new, known = [], []
    for f in fams.values():
        if any(split[i] != "discovered" for i in f):
            known += [i for i in f if split[i] == "discovered"]
        elif f:
            new.append(f)
    return {"count": len(new), "families": new, "known": sorted(known)}
