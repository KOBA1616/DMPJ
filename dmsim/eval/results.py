"""結果の保存口（2026-12-15 監査 API-5）: 報告する数字は必ず data/results/*.jsonl から引く。
1ファイル = 1回の測定。1行目は basis（何を測ったか: デッキ・入口・情報水準・相手段階・ターン・探索幅・局・コミット）とそのハッシュ、
以降の行は局ごとの結果で、各行に basis_hash を持つ。basis_hash が違う数字どうしは比べない。"""
from __future__ import annotations

import hashlib
import json
import math
import subprocess
import time
from pathlib import Path

from ..base.jsonl import append_jsonl, read_jsonl

ROOT = Path(__file__).resolve().parents[2]
RESULTS_DIR = ROOT / "data" / "results"


def basis_hash(basis: dict) -> str:
    """commit と時刻は含めない（同じ条件の再測定は同じハッシュ）。"""
    core = {k: v for k, v in basis.items() if k not in ("commit", "created")}
    return hashlib.md5(json.dumps(core, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()[:10]


def _commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True, timeout=10).stdout.strip()
    except Exception:
        return ""


def code_stamp() -> str:
    """測定に効くコード・カードデータの指紋（dmsim と data/cards の git ツリー＋未コミットの差分）。日次の結果コミットでは変わらず、
    エンジンや探索・カードを変えると変わる。basis に入れるので、変わったら保存済みの局は再利用されず測り直しになる。"""
    try:
        def git(*a):
            return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, timeout=20).stdout
        trees = git("rev-parse", "HEAD:dmsim", "HEAD:data/cards").split()
        diff = git("diff", "HEAD", "--", "dmsim", "data/cards")
        return hashlib.md5((",".join(trees) + diff).encode()).hexdigest()[:10]
    except Exception:
        return ""


def save_run(name: str, basis: dict, rows: list[dict], *, directory=None) -> Path:
    """data/results/<name>-<hash>.jsonl に basis（1行目）と局ごとの行を書く。同名ファイルがあれば追記（続きからの測定）。"""
    h = basis_hash(basis)
    d = Path(directory) if directory else RESULTS_DIR
    d.mkdir(parents=True, exist_ok=True)
    path = d / f"{name}-{h}.jsonl"
    new = not path.exists()
    out = []
    if new:
        out.append({"type": "basis", "basis_hash": h, "created": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "commit": _commit(), **basis})
    out += [{"type": "row", "basis_hash": h, **r} for r in rows]
    append_jsonl(path, out)
    return path


def load_run(path) -> tuple[dict, list[dict]]:
    recs = read_jsonl(path)
    basis = next((r for r in recs if r.get("type") == "basis"), {})
    return basis, [r for r in recs if r.get("type") == "row"]


KILL_TARGET = 0.15   # 通し4Tキル率の目標（2026-11-13 koba）。判定・報告はこの値を参照する


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float, float]:
    """率と95%信頼区間（Wilson）。15% 判定には100局以上が要る。"""
    if n <= 0:
        return 0.0, 0.0, 1.0
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return p, max(0.0, c - h), min(1.0, c + h)


def summarize_kill(rows: list[dict], max_own_turn: int = 4) -> dict:
    """measure_kill の行から: M到達率・通しキル率（自分の max_own_turn 以内に勝った率）と区間、原因の内訳。"""
    from collections import Counter
    n = len(rows)
    reach = sum(r.get("m_turn") is not None for r in rows)
    win = sum(r.get("win_turn") is not None and r["win_turn"] <= max_own_turn for r in rows)
    p, lo, hi = wilson(win, n)
    rp, rlo, rhi = wilson(reach, n)
    out = {"n": n, "reach": reach, "reach_rate": round(rp, 4), "reach_ci": [round(rlo, 4), round(rhi, 4)],
           "kill": win, "kill_rate": round(p, 4), "kill_ci": [round(lo, 4), round(hi, 4)],
           "causes": dict(Counter(r.get("cause") for r in rows))}
    if any("m_board_turn" in r for r in rows):   # m_ready（2026-12-22）: 盤面だけで着いた局の数と、始められなかった理由の内訳も残す
        out["reach_board"] = sum(r.get("m_board_turn") is not None or r.get("m_turn") is not None for r in rows)
        out["m_ready"] = dict(Counter(r.get("m_ready") for r in rows if r.get("m_board_turn") is not None))
    names = list(next((r["by_finish"] for r in rows if r.get("by_finish")), {}))   # 到達後の方式を複数比べた時: 方式ごとの率と、良いほう（同点は先に挙げた方式）
    if names:
        by = {}
        for f in names:
            k = sum(((r.get("by_finish") or {}).get(f) or {}).get("win_turn") is not None for r in rows)
            fp, flo, fhi = wilson(k, n)
            by[f] = {"kill": k, "kill_rate": round(fp, 4), "kill_ci": [round(flo, 4), round(fhi, 4)]}
        out["by_finish"] = by
        out["best_finish"] = max(names, key=lambda f: (by[f]["kill"], -names.index(f)))
    return out
