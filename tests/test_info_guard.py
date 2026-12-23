"""情報の壁（E7、docs/hidden-info-design.md）の契約テスト。

観測が同じで、見えない札の中身の並びだけが違う2局面で、手を選ぶ側が読むものが一致することを確かめる。
(a) 残り札の分布 Pool が同じ、(b) 同じ seed の決定化が同じ、(c) 公平探索の手が同じ、(d) 学習モデルの入力（特権なし）が同じ。"""
import random
from itertools import combinations

import numpy as np

from dmsim.belief import Pool, determinize, pools
from dmsim.engine import scenario


def _eng(rules):
    e = scenario.build(rules, {"p0": {"hand": ["T001", "T073"], "mana": ["T004"] * 4}, "p1": {"hand": ["T001", "T004"]},
                               "filler": "T001", "seed": 1, "deck_size": 20, "deck_left": None})
    for p in (0, 1):                      # 見えない位置に種類の違う札を混ぜる
        e.s.mut_card(e.s.zones["deck"][p][0]).defn = "T073"
        e.s.mut_card(e.s.zones["shield"][p][0]).defn = "T004"
    return e


def _twin(e):
    """見えない位置（自分の山札・盾、相手の山札・盾・手札）の中身だけを入れ替えた複製。観測は同じ。"""
    f = e.clone()
    s = f.s
    hid = pools(s, 0)
    for owner in (0, 1):
        cids = list(hid[owner].slots)
        defns = [s.cards[c].defn for c in cids][::-1]
        for c, d in zip(cids, defns):
            s.mut_card(c).defn = d   # copy-on-write の clone はカードを共有するので mut_card で書く
    return f


def test_twin_really_differs(rules):
    e = _eng(rules)
    f = _twin(e)
    assert any(e.s.cards[c].defn != f.s.cards[c].defn for c in pools(e.s, 0)[0].slots)


def test_pool_depends_on_observation_only(rules):
    e = _eng(rules)
    assert pools(e.s, 0) == pools(_twin(e).s, 0)


def test_determinize_same_seed_same_world(rules):
    e = _eng(rules)
    a, b = determinize(e.s, 0, 7), determinize(_twin(e).s, 0, 7)
    assert [c.defn for c in a.cards] == [c.defn for c in b.cards]
    assert a.rng == b.rng


def test_determinize_does_not_touch_true_state(rules):
    """決定化は真の局面（と、それを clone で共有する Engine）を書き換えない（copy-on-write の共有カードへの直接書き込みの回帰）。"""
    from dmsim.engine.view import state_of
    e = _eng(rules)
    f = e.clone()
    before = [c.defn for c in e.s.cards]
    for seed in range(5):
        determinize(state_of(f), 0, seed)
    assert [c.defn for c in e.s.cards] == before and [c.defn for c in f.s.cards] == before


def test_fair_search_leaves_true_deck(rules):
    """公平探索で1ターン進めても、入力の局面の山札の中身は変わらない。"""
    from dmsim.search import FairTurnSearch
    e = _eng(rules)
    assert e.advance() is not None
    before = [c.defn for c in e.s.cards]
    FairTurnSearch(0, budget=30, n_det=3, seed=4).run(e)
    assert [c.defn for c in e.s.cards] == before


def test_fair_search_same_move(rules):
    from dmsim.search import FairTurnSearch
    e = _eng(rules)
    f = _twin(e)
    assert e.advance() is not None and f.advance() is not None
    a = FairTurnSearch(0, budget=30, n_det=3, seed=4).run(e)
    b = FairTurnSearch(0, budget=30, n_det=3, seed=4).run(f)
    n = len(e.log)
    assert [x["keys"] for x in a.log[n:] if x["p"] == 0][:1] == [x["keys"] for x in b.log[n:] if x["p"] == 0][:1]


def test_model_input_without_privileged_is_same(rules):
    from dmsim.ai.encode import Vocab, encode_state
    e = _eng(rules)
    f = _twin(e)
    v = Vocab(rules)
    a, b = encode_state(e, 0, v), encode_state(f, 0, v)
    assert set(a) == set(b)
    for k in a:
        assert np.array_equal(a[k], b[k]), k


def test_draw_dist_and_hypergeometric():
    p = Pool(0, tuple(range(6)), (("A", 2), ("B", 1), ("C", 3)))
    dd = dict(p.draw_dist())
    assert abs(sum(dd.values()) - 1) < 1e-12 and abs(dd["C"] - 0.5) < 1e-12
    bag = ["A", "A", "B", "C", "C", "C"]
    for k in range(0, 7):
        for m in (1, 2):
            hits = [sum(bag[i] in ("A", "B") for i in idx) >= m for idx in combinations(range(6), k)]
            want = sum(hits) / len(hits)
            assert abs(p.prob_at_least({"A", "B"}, k, m) - want) < 1e-12


def test_sample_keeps_multiset():
    p = Pool(1, (10, 11, 12, 13), (("A", 1), ("B", 3)))
    out = p.sample(random.Random(3))
    assert [c for c, _ in out] == [10, 11, 12, 13] and sorted(d for _, d in out) == ["A", "B", "B", "B"]


def test_offered_cards_stay_known(rules):
    """いま答える決定の選択肢に名前が見えている山札の札は、仮の局面でも中身が変わらない。名前が "?" の札は見えない札のまま。"""
    from dmsim.belief import hidden_cids
    e = _eng(rules)
    s = e.s
    a, b = s.zones["deck"][0][:2]
    assert {a, b} <= set(hidden_cids(s, 0)[0])
    s.waiting = {"player": 0, "kind": "choose_cards", "options": [
        {"cid": a, "key": "deck:x:0", "name": "見える札"}, {"cid": b, "key": "deck:?:1", "name": "?"}]}
    hid = set(hidden_cids(s, 0)[0])
    assert a not in hid and b in hid
    assert a in set(hidden_cids(s, 1)[0])          # 決定する本人だけに見えている
    for seed in range(8):
        assert determinize(s, 0, seed).cards[a].defn == s.cards[a].defn
