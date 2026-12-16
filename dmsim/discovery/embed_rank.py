"""札の組の順位づけ（S5、2026-12-16）: カードの埋め込み（dmsim.ai.card_embed）＋静的な判定の値から、
「試し打ち（実エンジンでループが2周以上回る）を通りそうな組」を上に並べる。

- 学習データ: data/discovery/trial_labels.jsonl（試し打ちの結果1組1行。部品探索 hunt_pipeline の試し打ちが毎回追記する）。
  札の名前は見ない。組の特徴は埋め込みの平均・最大・最小と組の中の余弦（CardEmbedding.set_features）と、
  静的な値（札の枚数・勝ち手段の有無・読めない条件の数・速さの上限・1周の増減・置き場所・コスト）。
- 学習器: 重みつきロジスティック回帰（numpy、ニュートン法）。合格は少ない（1〜2%）ので、正例と負例の重みを釣り合わせる。
- 使い道: rank_bases（試し打ちの順番と打ち切り。hunt_pipeline の trial_order="embed"）、
  partners（1枚に合う相方の候補）、extend（中核に足す1枚の候補。デッキの組み直しの候補絞り）。
- 評価: cold_cv（未見の札を含む組だけで測る交差検証。上位 k 件に入った合格の数と AUC）。
"""
from __future__ import annotations

import json
import time
import zlib
from pathlib import Path

import numpy as np

from ..ai.card_embed import CardEmbedding

REPO = Path(__file__).resolve().parents[2]
LABELS = REPO / "data" / "discovery" / "trial_labels.jsonl"
GAIN_KEYS = tuple(f"{o}:{z}" for o in ("you", "opp") for z in ("bz", "hand", "graveyard", "mana", "shield", "deck"))
ZONES = ("bz", "hand", "graveyard", "mana", "shield")


def label_row(base: dict, ok: bool, source: str = "") -> dict:
    """試し打ちの1組を学習データの1行にする（base は triples.Base の asdict、gains は "owner:zone" の鍵）。"""
    lay = base.get("layout")
    return {"cards": list(base["cards"]), "ok": bool(ok), "gains": dict(base.get("gains") or {}),
            "has_win": bool(base.get("has_win")), "unknown": int(base.get("unknown") or 0),
            "turn": base.get("turn"), "layout": lay if isinstance(lay, dict) else {},
            "grave": len(base.get("grave") or []), "source": source, "time": time.strftime("%Y-%m-%d")}


def append_labels(rows: list[dict], path: Path = LABELS) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return len(rows)


def load_labels(path: Path = LABELS) -> list[dict]:
    """同じ組が何度も試された時は最後の結果を使う（エンジンが直った後の結果を優先）。"""
    if not Path(path).exists():
        return []
    last: dict = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            last[tuple(sorted(r["cards"]))] = r
    return list(last.values())


def static_features(row: dict, cost: dict | None = None) -> np.ndarray:
    n = len(row["cards"])
    g = row.get("gains") or {}
    lay = list((row.get("layout") or {}).values())
    turn = row.get("turn")
    x = [n == 1, n == 2, n >= 3, bool(row.get("has_win")), min(int(row.get("unknown") or 0), 3) / 3,
         min(turn if isinstance(turn, int) else 9, 9) / 9, min(int(row.get("grave") or 0), 3) / 3]
    x += [float(np.clip(g.get(k, 0), -3, 3)) / 3 for k in GAIN_KEYS]
    x += [lay.count(z) / 3 for z in ZONES]
    cs = [max(int((cost or {}).get(c, 0) or 0), 0) for c in row["cards"]] or [0]
    x += [np.mean(cs) / 10, max(cs) / 10, min(cs) / 10]
    return np.array(x, np.float32)


def card_costs(rules) -> dict:
    if rules is None:
        return {}
    return {c: (d.cost if isinstance(d.cost, int) else 0) for c, d in rules.cards.items()}


def features(emb: CardEmbedding, row: dict, cost: dict | None = None) -> np.ndarray:
    return np.concatenate([emb.set_features(row["cards"]), static_features(row, cost)])


class SetRanker:
    """ロジスティック回帰。fit → score。to_dict / from_dict で保存できる（重みと標準化の値）。"""

    def __init__(self, l2: float = 1.0):
        self.l2 = l2
        self.w = None
        self.b = 0.0
        self.mu = None
        self.sd = None
        self.meta: dict = {}

    def fit(self, X: np.ndarray, y: np.ndarray, iters: int = 30) -> "SetRanker":
        X = np.asarray(X, np.float64)
        y = np.asarray(y, np.float64)
        self.mu, self.sd = X.mean(0), X.std(0) + 1e-6
        Z = np.hstack([(X - self.mu) / self.sd, np.ones((len(X), 1))])
        pos = max(y.sum(), 1.0)
        neg = max(len(y) - y.sum(), 1.0)
        sw = np.where(y > 0, len(y) / (2 * pos), len(y) / (2 * neg))      # 正例・負例の重みを釣り合わせる
        w = np.zeros(Z.shape[1])
        reg = np.full(Z.shape[1], self.l2)
        reg[-1] = 0.0
        for _ in range(iters):
            p = 1 / (1 + np.exp(-np.clip(Z @ w, -30, 30)))
            grad = Z.T @ (sw * (p - y)) + reg * w
            H = (Z * (sw * p * (1 - p))[:, None]).T @ Z + np.diag(reg + 1e-6)
            step = np.linalg.solve(H, grad)
            w -= step
            if np.abs(step).max() < 1e-6:
                break
        self.w, self.b = w[:-1], float(w[-1])
        self.meta = {"n": int(len(y)), "pos": int(y.sum()), "l2": self.l2}
        return self

    def score(self, X: np.ndarray) -> np.ndarray:
        X = np.atleast_2d(np.asarray(X, np.float64))
        return ((X - self.mu) / self.sd) @ self.w + self.b

    def to_dict(self) -> dict:
        return {"w": self.w.tolist(), "b": self.b, "mu": self.mu.tolist(), "sd": self.sd.tolist(), "meta": self.meta, "l2": self.l2}

    @classmethod
    def from_dict(cls, d: dict) -> "SetRanker":
        r = cls(d.get("l2", 1.0))
        r.w, r.b, r.mu, r.sd, r.meta = np.array(d["w"]), d["b"], np.array(d["mu"]), np.array(d["sd"]), d.get("meta", {})
        return r


def train(emb: CardEmbedding, rows: list[dict], cost: dict | None = None, l2: float = 1.0) -> SetRanker:
    X = np.stack([features(emb, r, cost) for r in rows])
    y = np.array([1.0 if r["ok"] else 0.0 for r in rows])
    return SetRanker(l2).fit(X, y)


def load_ranker(rules, emb: CardEmbedding | None = None, labels: Path = LABELS, log=None):
    """埋め込み（無ければ作る）と、学習データから学習した順位づけ。学習データに合格が無ければ None。"""
    emb = emb or CardEmbedding.load_or_build(rules, log=log)
    rows = load_labels(labels)
    if not any(r["ok"] for r in rows) or all(r["ok"] for r in rows):
        return emb, None
    return emb, train(emb, rows, card_costs(rules))


def base_row(b) -> dict:
    """triples.Base（または同じ形の dict）を label_row と同じ形にする（ok は使わない）。"""
    if isinstance(b, dict):
        return label_row(b, False)
    from dataclasses import asdict
    d = asdict(b)
    d["gains"] = {":".join(k) if isinstance(k, tuple) else k: v for k, v in b.gains.items()}
    return label_row(d, False)


def rank_bases(rules, bases: list, emb: CardEmbedding | None = None, ranker: SetRanker | None = None, log=None) -> list:
    """組（triples.Base）を合格しそうな順に並べる。順位づけが作れなければ元の順のまま。"""
    if ranker is None:
        emb, ranker = load_ranker(rules, emb, log=log)
    if ranker is None or not bases:
        return list(bases)
    cost = card_costs(rules)
    s = ranker.score(np.stack([features(emb, base_row(b), cost) for b in bases]))
    order = np.argsort(-s, kind="stable")
    return [bases[i] for i in order]


def extend_features(emb: CardEmbedding, core: list[str], pool: list[str], cost: dict | None = None) -> np.ndarray:
    """「中核＋候補1枚」の組の特徴を候補ごとにまとめて作る（features と同じ並び。静的な値は札の枚数とコストだけ）。"""
    ci = [emb.index[c] for c in core if emb.has(c)]
    pi = np.array([emb.index[c] for c in pool])
    C, Cn = emb.z[ci], emb.zn[ci]
    V, Vn = emb.z[pi], emb.zn[pi]
    m = len(ci)
    mean = (C.sum(0)[None] + V) / (m + 1) if m else V
    mx = np.maximum(C.max(0)[None], V) if m else V
    mn = np.minimum(C.min(0)[None], V) if m else V
    cc = Cn @ Cn.T
    inner = cc[np.triu_indices(m, 1)] if m > 1 else np.zeros(0)
    cv = Vn @ Cn.T if m else np.ones((len(pi), 1))                     # [候補, 中核]
    allc = np.hstack([np.repeat(inner[None], len(pi), 0), cv]) if len(inner) else cv
    cs = np.stack([allc.mean(1), allc.max(1), allc.min(1)], 1)
    st = np.stack([static_features({"cards": list(core) + [c]}, cost) for c in pool])
    return np.hstack([mean, mx, mn, cs, st]).astype(np.float32)


def extend(rules, core: list[str], pool, emb: CardEmbedding, ranker: SetRanker | None = None, top: int = 30) -> list[tuple[str, float]]:
    """中核 core に1枚足すならどれか（中核＋1枚の組の点の順）。順位づけが無ければ埋め込みの余弦（中核の平均との）で並べる。"""
    pool = [c for c in dict.fromkeys(pool) if c not in core and emb.has(c)]
    if not pool:
        return []
    if ranker is None:
        q = np.mean([emb.zn[emb.index[c]] for c in core if emb.has(c)], axis=0)
        s = np.array([emb.zn[emb.index[c]] @ q for c in pool])
    else:
        s = ranker.score(extend_features(emb, core, pool, card_costs(rules)))
    o = np.argsort(-s, kind="stable")[:top]
    return [(pool[i], float(s[i])) for i in o]


def partners(rules, card: str, pool, emb: CardEmbedding, ranker: SetRanker | None = None, top: int = 30) -> list[tuple[str, float]]:
    """1枚 card と組む相方の候補（2枚組の点の順）。"""
    return extend(rules, [card], pool, emb, ranker, top)


def cold_cv(emb: CardEmbedding, rows: list[dict], cost: dict | None = None, folds: int = 5, seed: int = 0,
            ks=(100, 500, 1000), use_static: bool = True, use_emb: bool = True) -> dict:
    """未見の札を含む組で測る交差検証。札を folds 組に分け、組 f の札を1枚でも含む組をテスト、含まない組で学習する。
    戻り値: AUC と上位 k 件に入った合格の数（テストに複数回入った組は点を平均）。"""
    X = []
    for r in rows:
        parts = []
        if use_emb:
            parts.append(emb.set_features(r["cards"]))
        if use_static:
            parts.append(static_features(r, cost))
        X.append(np.concatenate(parts))
    X = np.stack(X)
    y = np.array([1.0 if r["ok"] else 0.0 for r in rows])
    fold_of = {}

    def f_of(c):
        if c not in fold_of:
            fold_of[c] = (zlib.crc32(f"{seed}:{c}".encode()) % folds)
        return fold_of[c]
    sets = [{f_of(c) for c in r["cards"]} for r in rows]
    sc, cnt = np.zeros(len(y)), np.zeros(len(y))
    for f in range(folds):
        te = np.array([f in s for s in sets])
        if te.all() or not te.any() or y[~te].sum() == 0:
            continue
        m = SetRanker().fit(X[~te], y[~te])
        sc[te] += m.score(X[te])
        cnt[te] += 1
    sc = sc / np.maximum(cnt, 1)
    return ranking_metrics(sc, y, ks)


def ranking_metrics(sc: np.ndarray, y: np.ndarray, ks=(100, 500, 1000)) -> dict:
    o = np.argsort(-sc, kind="stable")
    yo = y[o]
    pos = y.sum()
    r = np.argsort(np.argsort(sc, kind="stable"), kind="stable") + 1
    auc = float((r[y > 0].sum() - pos * (pos + 1) / 2) / max(pos * (len(y) - pos), 1))
    out = {"n": int(len(y)), "pos": int(pos), "auc": round(auc, 4)}
    for k in ks:
        out[f"hit@{k}"] = int(yo[:k].sum())
        out[f"random@{k}"] = round(float(k * pos / max(len(y), 1)), 1)
    return out
