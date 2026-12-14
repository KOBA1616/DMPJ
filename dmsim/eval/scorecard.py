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


MIN_GAMES = 24      # 成績表として比べてよい最小の局数（これ未満は allow_small=True を明示した時だけ）
OPP_LEVEL = 1       # 相手の抵抗の段階 1 = トリガーデッキ（S・トリガー入りの盾。目標値 3〜4T キル率 15% を測る相手、設計書 §32）


def auto_route_name(entry: str, deck) -> str:
    """毎日の killrate が選んで書き出す経路(data/loops/route/<名前>.yaml)の名前。入口×デッキで決まる（乱数化されない）。"""
    import hashlib
    return f"auto_{entry.replace('/', '_')}_{hashlib.md5(','.join(sorted(deck)).encode()).hexdigest()[:8]}"


def default_route(rules, entry: str, deck, route_factory=None) -> str | None:
    """入口×デッキの自動経路の名前。書き出し済みならそれ、無ければ route_factory(rules, entry, deck)（上位 S5 が引数で渡す。
    S4 は S5 を import しない。dynamic import・グローバル登録は使わない）で作る。工場も無ければ None（経路なしで測る）。"""
    route = auto_route_for(entry, deck)
    if route is None and route_factory is not None:
        try:
            route = route_factory(rules, entry, list(deck))
        except Exception:
            route = None
    return route


def auto_route_for(entry: str, deck) -> str | None:
    """その入口×デッキ向けに書き出された経路があればその名前。"""
    from ..search.api import route_goal as RG
    n = auto_route_name(entry, deck)
    return n if (RG.ROUTE_DIR / f"{n}.yaml").exists() else None


def measure_deck(rules, entry: str, deck, seeds, *, label: str | None = None, route: str | None = None, route_factory=None, max_turn: int = 4,
                 budget: int = 200, opp_level: int = OPP_LEVEL, allow_small: bool = False, settings=None, **kw) -> dict:
    """共通の物差し: 入口局面 entry（名前）とデッキ deck を、通常開幕で seeds 局測って率にする。登録簿に無いデッキでもよい
    （大局観・デッキ構築の測定はここを通す）。scorecard はこの上の、登録簿の組向けの包み。"""
    from .api import measure_assembly
    if settings is not None:   # MeasureSettings があれば個別の引数より優先（結果にも同じ条件を残す）
        max_turn, budget, opp_level = settings.max_turn, settings.budget, settings.opp_level
        if settings.route_opts is not None:
            kw.setdefault("route_opts", dict(settings.route_opts))
        if settings.entry_search is not None:
            kw.setdefault("entry_search", dict(settings.entry_search))
    seeds = list(seeds)
    if len(seeds) < MIN_GAMES and not allow_small:
        raise ValueError(f"局数 {len(seeds)} < {MIN_GAMES}（比べるには足りない。確認用なら allow_small=True）")
    if route is None:   # 経路の指定が無ければ、書き出し済みの自動経路(経路帳が選んだもの)を既定で使う
        route = default_route(rules, entry, deck, route_factory)
        if route:
            from ..search.api import route_goal as RG
            kw.setdefault("route_opts", RG.route_opts())
    rows = measure_assembly(rules, entry, list(deck), seeds, max_turn=max_turn, budget=budget, route=route, opp_level=opp_level, **kw)  # route_factory は measure_deck でだけ使う
    return {"label": label or entry, "entry": entry, "route": route, "opp_level": opp_level, "max_turn": max_turn, "budget": budget,
            "settings": {"max_turn": max_turn, "budget": budget, "opp_level": opp_level, "route_opts": kw.get("route_opts")},
            **summarize_rows(rows),
            "reach_rows": [{"entry_turn": r.get("entry_turn"), "stage_turn": r.get("stage_turn")} for r in rows]}   # 経路帳が到達した局の段の順を取り込む用（小さい）


def scorecard(rules, combo_id: str, seeds, *, deck=None, entry: str | None = None, route: str | None = None,
              path=registry.PATH, **kw) -> dict:
    """登録簿の組 combo_id の成績表。entry を渡せば登録簿の入口の代わりにその入口（新入口 saga など）で測る。
    deck 省略時は入口局面のデッキ。route 省略時は登録簿の route_stages（名前のもの）。測り方の引数は measure_deck と同じ。"""
    from . import loop_entry as L
    row = registry.get(combo_id, path)
    if row is None:
        raise KeyError(f"登録簿にない: {combo_id}")
    name = entry or registry.entry_name(row)
    if name is None:
        raise ValueError(f"{combo_id} は入口局面を持たない（手順だけの型）")
    route = route if route is not None else (row.get("route_stages") if isinstance(row.get("route_stages"), str) else None)
    out = measure_deck(rules, name, deck if deck is not None else L.deck_of(L.load(name)), seeds, label=combo_id, route=route, **kw)
    return {"id": combo_id, **out}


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
    rows = [r for r in registry.entries(path) if r.get("core") and any(c.get("id") for c in r["core"])]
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


def combine(entry_reach: float, proc: dict, max_turn: int = 4) -> dict:
    """【診断用・非推奨】3〜4Tキル率ではない（2026-12-15 監査）: 勝ち切りは手作りの入口盤面（ターン1始まり）からの率なので、積は「Mに着いてから max_turn ターン」を測っている。
    開幕からの通しキル率は eval.api.measure_kill（結果は eval.results の data/results/*.jsonl）を使う。discovery.killrate.measure_kill(through=...) が通しの数字を kill_estimate にする。
    最終目標の分解（旧定義）: 通常開幕から max_turn までの3〜4Tキル率 ≒ M到達率 × Mからの勝ち切り率（手順実行器 executor.measure_procedure の結果）。
    勝ち切りは max_turn（Mに着いてからの自分のターン数ではなく、入口局面の局内のターン）以内に手順どおり勝った割合。"""
    rows = proc.get("rows") or []
    n = len(rows) or 1
    within = sum(1 for r in rows if r.get("procedural") and r.get("win_turn") is not None and r["win_turn"] <= max_turn) / n
    return {"entry_reach": entry_reach, "finish_rate": round(proc.get("rate", 0.0), 4), "finish_within": round(within, 4),
            "finish_turns": proc.get("win_turns", {}), "causes": proc.get("causes", {}), "kill_estimate": round(entry_reach * within, 4),
            "definition": "entry_board_product"}   # 通しの kill_estimate（definition=through）と取り違えないための印
