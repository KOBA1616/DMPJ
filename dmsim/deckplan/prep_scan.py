"""墓地への仕込み手段の自動提案（静的）。cards 段階で部品が足りない時、デッキ案に足す候補として
「手札・山札・マナ等から自分の墓地へ置く効果」を持つ札を列挙する。エンジンとカードデータは読み取りのみ。採否は deckplan.evaluate が決める。
CLI は tools/suggest_prep.py（この関数を呼ぶだけの薄い入口）。"""
from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent.parent
SRC_ZONES = {"hand", "deck", "mana", "shield", "shields"}


def _walk(x):
    if isinstance(x, dict):
        yield x
        for v in x.values():
            yield from _walk(v)
    elif isinstance(x, list):
        for v in x:
            yield from _walk(v)


def prep_sources(card: dict) -> set[str]:
    """card の効果が自分の墓地へ送る元ゾーン（hand/deck/mana…）の集合。"""
    out: set[str] = set()
    for d in _walk(card.get("effects", card)):
        if d.get("op") != "move" or d.get("to") != "graveyard":
            continue
        sel = d.get("select")
        if not isinstance(sel, dict):
            continue
        z = sel.get("zone")
        if isinstance(z, str) and z in SRC_ZONES and sel.get("owner", "you") in ("you", "self"):
            out.add(z)
    return out


def scan(paths: list[Path] | None = None) -> list[dict]:
    paths = paths or sorted((ROOT / "data/cards").glob("*.yaml"))
    found, seen = [], set()
    for p in paths:
        try:
            data = yaml.safe_load(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        cards = data.get("cards", data) if isinstance(data, dict) else data
        items = cards.values() if isinstance(cards, dict) else cards or []
        for c in items:
            if not isinstance(c, dict) or not c.get("name"):
                continue
            src = prep_sources(c)
            if src and c["name"] not in seen:
                seen.add(c["name"])
                found.append({"name": c["name"], "cost": c.get("cost"), "from": sorted(src), "file": p.name})
    return found
