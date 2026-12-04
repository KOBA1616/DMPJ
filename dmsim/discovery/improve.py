"""改良ループ（S5、2026-12-03）: 登録簿の1行から、基盤選びで作ったデッキを成績表で現行と比べ、良い時だけ採用する。
どの組でも同じ手順: 中核（登録簿の core のうち part: loop、各4枚）を固定 → basebuild.build（経路があれば段の進みも基準）→
scorecard で現行デッキと同じ局数・同じ予算で比べる → better なら採用（デッキ YAML を data/decks/auto/<id>_improved.yaml に書く）。
登録簿への書き込みはしない（デッキは入口局面の source.deck が決めるので、採用後の登録は submit_entry 経由で別に行う）。"""
from __future__ import annotations

from pathlib import Path

import yaml

from ..base import registry
from ..eval import loop_entry as L
from ..eval import scorecard as SC
from . import basebuild as B

REPO = Path(__file__).resolve().parents[2]


def _row(combo_id: str, path) -> dict:
    row = registry.get(combo_id, path)
    if row is None:
        raise KeyError(f"登録簿にない: {combo_id}")
    return row


def core_of(combo_id: str, path=registry.PATH) -> dict:
    """登録簿の core のうちループ部品（part: loop）を各 COPIES 枚。"""
    row = _row(combo_id, path)
    return {c["id"]: B.COPIES for c in row["core"] if c.get("id") and c.get("part", "loop") == "loop"}


def improve(rules, combo_id: str, *, entry: str | None = None, seeds=range(1, 25), max_steps: int = 6, route: str | None = None,
            write: bool = True, path=registry.PATH, log=None) -> dict:
    row = _row(combo_id, path)
    name = entry or registry.entry_name(row)
    route = route if route is not None else (row.get("route_stages") if isinstance(row.get("route_stages"), str) else None)
    b = B.build(rules, core_of(combo_id, path), name, route=route, log=log)
    seeds = list(seeds)
    before = SC.scorecard(rules, combo_id, seeds, entry=name, route=route, path=path)
    after = SC.scorecard(rules, combo_id, seeds, entry=name, route=route, deck=b.deck, path=path)
    cmp = SC.compare(before, after)
    out = {"id": combo_id, "entry": name, "route": route, "added": b.added, "before": before, "after": after, **cmp, "adopted": False, "deck_path": None}
    if cmp["better"] and write:
        dp = REPO / "data" / "decks" / "auto" / f"{combo_id}_improved.yaml"
        dp.parent.mkdir(parents=True, exist_ok=True)
        dp.write_text(yaml.safe_dump({"name": f"{combo_id}_improved", "note": "discovery/improve.improve が採用したデッキ", "deck": b.deck},
                                      allow_unicode=True, sort_keys=False), encoding="utf-8")
        out.update(adopted=True, deck_path=str(dp.relative_to(REPO)))
    return out
