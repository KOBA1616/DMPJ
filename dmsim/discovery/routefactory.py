"""経路の工場（S5）: 入口×デッキの自動経路(data/loops/route/<名前>.yaml)を作って書き出す。
S4（eval.scorecard.default_route / measure_assembly）へは route_factory= 引数で注入して渡す（グローバル登録・動的 import は使わない）。"""
from __future__ import annotations

import json
from pathlib import Path

from ..eval import scorecard as SC

ROOT = Path(__file__).resolve().parents[2]

AUTO_ROUTE_KEEP = 40   # data/loops/route の auto_*.yaml の上限（デッキごとに増える。更新が新しい順に残す）


def prune_auto_routes(route_dir, keep: int = AUTO_ROUTE_KEEP, protect=()) -> list[str]:
    from ..base import retention
    return retention.prune_files(route_dir, "auto_*.yaml", keep, protect=protect)


def ensure_route(rules, entry: str, deck: list[str]) -> str:
    """入口×デッキの自動経路が無ければ作って書き出し、その名前を返す（ルートは常にある: 「経路なし」の測定を起こさない）。
    入口に場・墓地の部品が無い(サガ等)なら段の経路、あれば逆算の計画の経路。既にあればそのまま。"""
    from . import backplan as B
    from ..search.api import route_goal as RG
    import yaml
    rname = SC.auto_route_name(entry, deck)
    rp = RG.ROUTE_DIR / f"{rname}.yaml"
    if rp.exists():
        return rname
    minimal = json.loads((ROOT / "data/loops/entry" / f"{entry}.json").read_text(encoding="utf-8"))["minimal"]
    goal = B.Goal.from_minimal(minimal, entry)
    route = B.staged_route(minimal, entry, rname) if not goal.parts else (B.plan(rules, goal, deck)).to_route(entry, rname)
    rp.parent.mkdir(parents=True, exist_ok=True)
    rp.write_text(yaml.safe_dump(route, allow_unicode=True, sort_keys=False), encoding="utf-8")
    prune_auto_routes(RG.ROUTE_DIR, protect=(rp.name,))
    return rname
