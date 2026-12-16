"""カードの埋め込み（dmsim/ai/card_embed.py）と組の順位づけ（dmsim/discovery/embed_rank.py）。実カードを読まない小さな例で確かめる。"""
import json

import numpy as np

from dmsim.ai import card_embed as CE
from dmsim.discovery import embed_rank as ER


def _toy():
    ids = ["a1", "a2", "b1", "b2", "c1", "c2"]
    feats = [{"x.grave_to_bz": 1.0, "card.cost.3": 1.0}, {"x.grave_to_bz": 1.0, "card.cost.4": 1.0},
             {"x.draw": 1.0, "card.cost.2": 1.0}, {"x.draw": 1.0, "x.discard": 1.0},
             {"x.mana": 1.0}, {"x.mana": 1.0, "card.cost.3": 1.0}]
    texts = ["墓地からクリーチャーを1体バトルゾーンに出す。", "自分の墓地からクリーチャーを出してもよい。",
             "カードを2枚引く。", "カードを1枚引き、手札を1枚捨てる。",
             "山札の上から1枚目をマナゾーンに置く。", "マナゾーンに置く。"]
    return ids, feats, texts


def test_text_bag_is_stable():
    a = CE.text_bag("カードを引く")
    assert a == CE.text_bag("カード を\n引く")
    assert all(0 <= k < CE.TEXT_DIM for k in a)


def test_sparse_svd_matches_dense():
    rng = np.random.default_rng(0)
    r, c = rng.integers(0, 40, 300), rng.integers(0, 25, 300)
    v = rng.random(300).astype(np.float32)
    X = CE._Sparse(r, c, v, (40, 25))
    D = np.zeros((40, 25), np.float32)
    np.add.at(D, (r, c), v)
    M = rng.random((25, 3)).astype(np.float32)
    assert np.allclose(X.matmul(M), D @ M, atol=1e-4)
    M2 = rng.random((40, 3)).astype(np.float32)
    assert np.allclose(X.rmatmul(M2), D.T @ M2, atol=1e-4)
    _, S, _ = CE.randomized_svd(X, 4)
    assert np.allclose(S, np.linalg.svd(D, compute_uv=False)[:4], rtol=1e-3)


def test_similar_search_and_roundtrip(tmp_path):
    ids, feats, texts = _toy()
    e = CE.CardEmbedding.from_features(ids, feats, texts, k=4)
    assert e.similar("a1", 1)[0][0] == "a2"
    assert e.similar("b1", 1)[0][0] == "b2"
    assert e.search_text("墓地からクリーチャーを出す", 2)[0][0] in ("a1", "a2")
    assert e.search_text("マナゾーンに置く", 1)[0][0] in ("c1", "c2")
    p = e.save(tmp_path / "e.npz")
    e2 = CE.CardEmbedding.load(p)
    assert e2.ids == ids and np.allclose(e2.z, e.z) and e2.meta["fingerprint"] == e.meta["fingerprint"]
    assert e2.search_text("カードを引く", 1)[0][0] in ("b1", "b2")
    f = e.set_features(["a1", "b1", "zz"])     # 未知の札は無視
    assert f.shape == (3 * e.z.shape[1] + 3,)


def test_ranker_learns_pairs_and_labels_last_wins(tmp_path):
    ids, feats, texts = _toy()
    e = CE.CardEmbedding.from_features(ids, feats, texts, k=4)
    rows = []
    for x in ids:
        for y in ids:
            if x < y:
                ok = {x[0], y[0]} == {"a", "b"}      # a 系と b 系の組だけ合格
                rows.append({"cards": [x, y], "ok": ok, "turn": 3})
    rk = ER.train(e, rows, l2=0.1)
    good = rk.score(ER.features(e, {"cards": ["a1", "b2"]}))[0]
    bad = rk.score(ER.features(e, {"cards": ["c1", "c2"]}))[0]
    assert good > bad
    assert [c for c, _ in ER.extend(None, ["a1"], ids, e, rk, top=2)][0][0] == "b"
    assert ER.rank_bases(None, [{"cards": ["c1", "c2"]}, {"cards": ["a2", "b1"]}], e, rk)[0]["cards"] == ["a2", "b1"]
    m = ER.ranking_metrics(np.array([0.9, 0.1, 0.5]), np.array([1.0, 0.0, 0.0]), ks=(1,))
    assert m["hit@1"] == 1 and m["auc"] == 1.0
    p = tmp_path / "labels.jsonl"
    ER.append_labels([ER.label_row({"cards": ["a1", "b1"], "gains": {"you:bz": 1}}, False, "t")], p)
    ER.append_labels([ER.label_row({"cards": ["b1", "a1"]}, True, "t")], p)
    got = ER.load_labels(p)
    assert len(got) == 1 and got[0]["ok"] is True
    rk2 = ER.SetRanker.from_dict(json.loads(json.dumps(rk.to_dict())))
    assert np.allclose(rk2.score(ER.features(e, rows[0])), rk.score(ER.features(e, rows[0])))


def test_hunt_config_defaults_keep_order():
    from dmsim.discovery import hunt_pipeline as H
    c = H.Config()
    assert c.trial_order == "as_is" and c.trial_top == 0
