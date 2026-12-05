"""経路帳（S5、2026-12-05）: 入口 M ごとに、計画(backplan.plan_all)が出す複数の経路と、対局ログから書き戻した経路ごとの到達率を持ち、
次に使う経路を選び直す。札名の決め打ちなし（経路の識別は backplan.route_signature）。
選択 = 事前（計画の到達確率の見積もり reach_prob）と実測（到達/試行）をベータ事前で混ぜた値が最大の経路。試行が増えるほど実測が効く。
保存は JSON（既定 data/loops/routebook.json）。日次の killrate/auto_hunt から record → choose で回す。"""
from __future__ import annotations

import json
import os

DEFAULT_PATH = "data/loops/routebook.json"
PRIOR_N = 8.0   # 事前の重み（試行数換算）


def load(path: str = DEFAULT_PATH) -> dict:
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return {}


def save(book: dict, path: str = DEFAULT_PATH) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(book, f, ensure_ascii=False, indent=1, sort_keys=True)


def register(book: dict, key: str, plans: list) -> None:
    """計画の一覧を key（入口+デッキ等）の下に登録。既存の実測は保つ。"""
    row = book.setdefault(key, {})
    for p in plans:
        r = row.setdefault(p.signature, {"tries": 0, "reached": 0})
        r.update(prior=p.reach_prob or 0.0, turn=p.turn)


def record(book: dict, key: str, signature: str, reached: int, n: int = 1) -> None:
    """対局の結果（その経路を使って M へ届いたか）を書き戻す。reached = n 局のうち届いた局数（1局なら True/False）。"""
    r = book.setdefault(key, {}).setdefault(signature, {"tries": 0, "reached": 0, "prior": 0.0})
    r["tries"] += n
    r["reached"] += int(reached)


def score(r: dict) -> float:
    pr = r.get("prior", 0.0)
    return (r["reached"] + PRIOR_N * pr) / (r["tries"] + PRIOR_N)


def choose(book: dict, key: str, explore: bool = False) -> str | None:
    """explore=True: まだ一度も試していない経路があれば、その中で事前が最大のものを先に試す（日次の測定で全経路に実測が付く）。"""
    row = book.get(key) or {}
    if explore:
        fresh = {s: r for s, r in row.items() if not r["tries"]}
        if fresh:
            return max(fresh, key=lambda s: (fresh[s].get("prior", 0.0), -(fresh[s].get("turn") or 99)))
    return max(row, key=lambda s: (score(row[s]), -(row[s].get("turn") or 99)), default=None)
