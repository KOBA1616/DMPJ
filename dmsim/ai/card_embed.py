"""カードの埋め込み表現（S2、2026-12-16）。

効果データ（能力ブロック特徴 ability_features）とカードテキストから、カード1枚を k 次元のベクトルにする。
使い道は3つ（呼ぶ側は S5 の dmsim.discovery.embed_rank と tools/card_embed.py）:
1. 似たカード・欲しい能力に合うカードを探す（similar / search_text。テキストの問い合わせは同じ空間へ写す）
2. 札の組（ループ部品の候補）の特徴量にする（set_features。試し打ちの合否で学習した順位づけに使う）
3. デッキの組み直し候補を絞る（同上の順位づけを「中核＋1枚」に使う）

作り方（kind="pca"、既定）: 札ごとの疎な特徴（効果データの特徴名＋テキストの文字 2・3-gram のハッシュ）に
TF-IDF をかけて行を正規化し、乱択 SVD で k 次元に縮める。numpy だけで動き、全札（約1.4万枚）で1分程度。
比較実験（2026-12-16、スレッド「カードの表現を学習してコンボ発見に使う」）では、自己教師ありの小さな
トランスフォーマー（tools/card_embed_transformer.py、torch が要る）より、この縮約の方が試し打ちの合否予測で強かったので既定にした。
テキストの重み text_w を 0 にすると効果データだけになる（テキストありの方が合否予測・相方検索とも強かった）。

保存形式（npz）: 版・札 ID・ベクトル・特徴名の語彙・IDF・射影行列（テキストの問い合わせ用）・作り方の設定・札データの指紋。
既定の置き場は .cache/card_embed/（git に入れない）。load_or_build は指紋が同じなら読み、違えば作り直す。
"""
from __future__ import annotations

import hashlib
import json
import zlib
from pathlib import Path

import numpy as np

SCHEMA = 1
TEXT_DIM = 1 << 15
CACHE = Path(__file__).resolve().parents[2] / ".cache" / "card_embed"


def norm_text(t: str) -> str:
    return (t or "").replace(" ", "").replace("　", "").replace("\n", "")


def text_bag(t: str) -> dict[int, float]:
    """テキストの文字 2・3-gram をハッシュした袋（添字→回数）。ハッシュは crc32（実行ごとに変わらない）。"""
    t = norm_text(t)
    out: dict[int, float] = {}
    for n in (2, 3):
        for i in range(len(t) - n + 1):
            h = zlib.crc32(t[i:i + n].encode()) % TEXT_DIM
            out[h] = out.get(h, 0.0) + 1.0
    return out


def card_feature_dicts(rules, ids=None) -> tuple[list[str], list[dict[str, float]], list[str]]:
    """札ごとの効果データの特徴（ability_features のカードベクトルの名前→値）とテキスト。"""
    from . import ability_features as AF
    schema = AF.default_schema(rules)
    voc = AF._voc_of(schema)
    ids = list(ids) if ids is not None else sorted(rules.cards)
    feats = [AF._card_as_dict(rules.cards[i], voc) for i in ids]
    texts = [getattr(rules.cards[i], "text", "") or "" for i in ids]
    return ids, feats, texts


def data_fingerprint(ids, feats, texts) -> str:
    h = hashlib.sha1()
    for i, f, t in zip(ids, feats, texts):
        h.update(i.encode())
        h.update(json.dumps(f, sort_keys=True).encode())
        h.update(norm_text(t).encode())
    return h.hexdigest()[:16]


class _Sparse:
    """疎行列（座標形式）。scipy なしで X @ M と X.T @ M を計算する（行順・列順に並べて reduceat）。"""

    def __init__(self, rows: np.ndarray, cols: np.ndarray, vals: np.ndarray, shape: tuple[int, int]):
        self.shape = shape
        self._r = self._order(rows, cols, vals.astype(np.float32))
        self._c = self._order(cols, rows, vals.astype(np.float32))

    @staticmethod
    def _order(key, other, vals):
        o = np.argsort(key, kind="stable")
        k = key[o]
        starts = np.flatnonzero(np.r_[True, k[1:] != k[:-1]]) if len(k) else np.zeros(0, np.int64)
        return k[starts], starts, other[o], vals[o]

    @staticmethod
    def _apply(part, m, n_out, chunk=300_000):
        keys, starts, other, vals = part
        out = np.zeros((n_out, m.shape[1]), np.float32)
        bounds = list(starts) + [len(vals)]
        g0 = 0
        while g0 < len(keys):          # 行のまとまりを切らずに nnz を chunk ずつ
            g1 = g0 + 1
            while g1 < len(keys) and bounds[g1 + 1] - bounds[g0] <= chunk:
                g1 += 1
            s, e = bounds[g0], bounds[g1]
            prod = vals[s:e, None] * m[other[s:e]]
            out[keys[g0:g1]] = np.add.reduceat(prod, np.asarray(bounds[g0:g1]) - s, axis=0)
            g0 = g1
        return out

    def matmul(self, m: np.ndarray) -> np.ndarray:
        return self._apply(self._r, m, self.shape[0])

    def rmatmul(self, m: np.ndarray) -> np.ndarray:
        return self._apply(self._c, m, self.shape[1])


def randomized_svd(X: _Sparse, k: int, n_iter: int = 4, seed: int = 0) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """乱択 SVD（Halko 他）。戻り値 U[n,k], S[k], Vt[k,dim]。"""
    rng = np.random.default_rng(seed)
    q = k + 16
    Y = X.matmul(rng.standard_normal((X.shape[1], q)).astype(np.float32))
    Q, _ = np.linalg.qr(Y)
    for _ in range(n_iter):
        Z, _ = np.linalg.qr(X.rmatmul(Q))
        Q, _ = np.linalg.qr(X.matmul(Z))
    B = X.rmatmul(Q).T                       # [q, dim]
    Ub, S, Vt = np.linalg.svd(B, full_matrices=False)
    U = Q @ Ub
    return U[:, :k], S[:k], Vt[:k]


class CardEmbedding:
    """札 ID → k 次元ベクトル。similar / search_text / set_features を持つ。"""

    def __init__(self, ids: list[str], z: np.ndarray, meta: dict | None = None, vocab: list[str] | None = None,
                 idf: np.ndarray | None = None, comp: np.ndarray | None = None):
        self.ids = list(ids)
        self.index = {c: i for i, c in enumerate(self.ids)}
        self.z = np.asarray(z, np.float32)
        self.meta = dict(meta or {})
        self.vocab = list(vocab or [])
        self.idf = idf
        self.comp = comp                                   # [dim, k]（テキストの問い合わせを同じ空間へ写す）
        nz = np.linalg.norm(self.z, axis=1, keepdims=True)
        self.zn = self.z / np.maximum(nz, 1e-9)

    # ---- 作る・保存・読む ----
    @classmethod
    def build(cls, rules, *, k: int = 128, text_w: float = 0.5, seed: int = 0, ids=None) -> "CardEmbedding":
        ids, feats, texts = card_feature_dicts(rules, ids)
        return cls.from_features(ids, feats, texts, k=k, text_w=text_w, seed=seed)

    @classmethod
    def from_features(cls, ids, feats, texts, *, k: int = 128, text_w: float = 0.5, seed: int = 0) -> "CardEmbedding":
        names = sorted({n for f in feats for n in f})
        col = {n: j for j, n in enumerate(names)}
        nf = len(names)
        rr, cc, vv = [], [], []
        for i, (f, t) in enumerate(zip(feats, texts)):
            for n, v in f.items():
                if v:
                    rr.append(i); cc.append(col[n]); vv.append(float(v))
            if text_w:
                for h, v in text_bag(t).items():
                    rr.append(i); cc.append(nf + h); vv.append(v * text_w)
        n, dim = len(ids), nf + TEXT_DIM
        rows, cols, vals = np.array(rr, np.int64), np.array(cc, np.int64), np.array(vv, np.float32)
        df = np.bincount(cols, minlength=dim)
        idf = (np.log((n + 1) / (df + 1)) + 1).astype(np.float32)
        vals = vals * idf[cols]
        nr = np.sqrt(np.bincount(rows, weights=vals.astype(np.float64) ** 2, minlength=n)) + 1e-9
        vals = (vals / nr[rows]).astype(np.float32)
        kk = max(1, min(k, n - 1))
        U, S, Vt = randomized_svd(_Sparse(rows, cols, vals, (n, dim)), kk, seed=seed)
        z = U * S
        meta = {"schema": SCHEMA, "kind": "pca", "k": kk, "text_w": text_w, "seed": seed, "n_features": nf,
                "fingerprint": data_fingerprint(ids, feats, texts)}
        return cls(ids, z, meta, names, idf, Vt.T.astype(np.float32))

    def save(self, path) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        extra = {}
        if self.comp is not None:
            extra = {"vocab": np.array(json.dumps(self.vocab, ensure_ascii=False)), "idf": self.idf,
                     "comp": self.comp.astype(np.float16)}
        np.savez_compressed(path, ids=np.array(self.ids), z=self.z, meta=np.array(json.dumps(self.meta)), **extra)
        return path

    @classmethod
    def load(cls, path) -> "CardEmbedding":
        d = np.load(path, allow_pickle=False)
        meta = json.loads(str(d["meta"]))
        if meta.get("schema") != SCHEMA:
            raise ValueError(f"埋め込みの版が違う: {meta.get('schema')} != {SCHEMA}")
        vocab = json.loads(str(d["vocab"])) if "vocab" in d else None
        return cls([str(x) for x in d["ids"]], d["z"], meta, vocab, d["idf"] if "idf" in d else None,
                   d["comp"].astype(np.float32) if "comp" in d else None)

    @classmethod
    def load_or_build(cls, rules, *, path=None, k: int = 128, text_w: float = 0.5, seed: int = 0, log=None) -> "CardEmbedding":
        """札データの指紋が同じ保存物があれば読み、なければ作って保存する。"""
        path = Path(path) if path else CACHE / f"pca_k{k}_t{text_w}_s{seed}.npz"
        ids, feats, texts = card_feature_dicts(rules)
        fp = data_fingerprint(ids, feats, texts)
        if path.exists():
            try:
                e = cls.load(path)
                if e.meta.get("fingerprint") == fp:
                    return e
            except (ValueError, KeyError, OSError):
                pass
        if log:
            log(f"カードの埋め込みを作り直す（{len(ids)} 枚）→ {path}")
        e = cls.from_features(ids, feats, texts, k=k, text_w=text_w, seed=seed)
        e.save(path)
        return e

    # ---- 引く ----
    def has(self, card: str) -> bool:
        return card in self.index

    def vec(self, card: str) -> np.ndarray:
        return self.z[self.index[card]]

    def _top(self, scores: np.ndarray, k: int, pool=None, exclude=()) -> list[tuple[str, float]]:
        s = scores.astype(np.float64).copy()
        if pool is not None:
            mask = np.full(len(s), -np.inf)
            for c in pool:
                if c in self.index:
                    mask[self.index[c]] = 0.0
            s = s + mask
        for c in exclude:
            if c in self.index:
                s[self.index[c]] = -np.inf
        o = np.argsort(-s)[:k]
        return [(self.ids[i], float(s[i])) for i in o if np.isfinite(s[i])]

    def similar(self, card: str, k: int = 20, pool=None) -> list[tuple[str, float]]:
        """余弦が近い札（自分は除く）。"""
        return self._top(self.zn @ self.zn[self.index[card]], k, pool, exclude=(card,))

    def text_vector(self, query: str) -> np.ndarray:
        """問い合わせの文（欲しい能力の説明）を同じ空間へ写す。テキストを使って作った埋め込みだけ。"""
        if self.comp is None or not self.meta.get("text_w"):
            raise ValueError("この埋め込みはテキストを使っていない（text_w=0 か保存物に射影が無い）")
        nf = self.meta["n_features"]
        bag = text_bag(query)
        if not bag:
            return np.zeros(self.z.shape[1], np.float32)
        cols = np.array([nf + h for h in bag], np.int64)
        vals = np.array([bag[h] for h in bag], np.float32) * self.meta["text_w"] * self.idf[cols]
        vals /= np.linalg.norm(vals) + 1e-9
        return vals @ self.comp[cols]

    def search_text(self, query: str, k: int = 20, pool=None) -> list[tuple[str, float]]:
        q = self.text_vector(query)
        q = q / (np.linalg.norm(q) + 1e-9)
        return self._top(self.zn @ q, k, pool)

    def set_features(self, cards) -> np.ndarray:
        """札の組の特徴: ベクトルの平均・最大・最小と、組の中の余弦の平均・最大・最小。未知の札は無視する。"""
        idx = [self.index[c] for c in cards if c in self.index]
        k = self.z.shape[1]
        if not idx:
            return np.zeros(3 * k + 3, np.float32)
        z = self.z[idx]
        zn = self.zn[idx]
        cs = zn @ zn.T
        iu = np.triu_indices(len(idx), 1)
        c = cs[iu] if len(iu[0]) else np.ones(1, np.float32)
        return np.concatenate([z.mean(0), z.max(0), z.min(0), [c.mean(), c.max(), c.min()]]).astype(np.float32)
