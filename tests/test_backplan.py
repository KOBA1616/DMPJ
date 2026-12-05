import yaml
from dmsim.discovery import backplan as B


def test_goal_sources_without_registry():
    g = B.Goal.from_loop_board({"bz": {"a": 1, "b": 2}, "graveyard": ["c"], "hand": {"z": 1}})
    assert sorted((p.card, p.zone, p.n) for p in g.parts) == [("a", "bz", 1), ("b", "bz", 2), ("c", "graveyard", 1)]


def test_plan_finds_free_put_chain_for_jashin(rules):
    import json
    d = json.load(open("data/loops/entry/jashin_abyss.json", encoding="utf-8"))
    deck = sorted({x["match"]["name"] for x in d["minimal"]})
    if any(c not in rules.cards for c in deck):
        import pytest
        pytest.skip("変換済みカードがテスト環境(DMSIM_SKIP_CONVERTED)に無い")
    p = B.plan(rules, B.Goal.from_minimal(d["minimal"]), deck)
    assert p.turn is not None and p.turn <= 5
    assert any(o["kind"] == "chain" for o in p.chosen.values())   # 踏み倒しの鎖が選ばれる
    assert p.milestones()[-1]["turn"] == p.turn


def test_jashin_plan_reaches_in_4_turns_with_spell_and_graveyard_rush(rules):
    """呪文でアビスベルを3Tに出し、4Tに墓地から軽減コストで3体(アビスラッシュ)、攻撃時の踏み倒しで残りが4Tに揃う(到達上限測定スレッドのエンジン手順と同じ)。"""
    import json
    d = json.load(open("data/loops/entry/jashin_abyss.json", encoding="utf-8"))
    deck = sorted({x["match"]["name"] for x in d["minimal"]} | {"dm26sd1-m004", "dm25ex3-044", "dm25sd1-010"})
    if any(c not in rules.cards for c in deck):
        import pytest
        pytest.skip("変換済みカードがテスト環境(DMSIM_SKIP_CONVERTED)に無い")
    p = B.plan(rules, B.Goal.from_minimal(d["minimal"]), deck)
    assert p.turn == 4


def test_hand_prob_hypergeometric():
    pool = ["a"] * 4 + ["x"] * 36
    assert B.hand_prob(pool, [], 4) == 1.0
    p4, p6 = B.hand_prob(pool, ["a"], 4), B.hand_prob(pool, ["a"], 6)
    assert 0.4 < p4 < p6 < 0.8   # 4枚入りの札が8〜10枚の中に1枚以上: 約0.6〜0.7
    assert B.hand_prob(pool, ["a", "a"], 4) < p4   # 2枚要るなら下がる


def test_reduce_option_lowers_cost_and_needs_owner_first():
    """コスト軽減の辺があると、軽減の持ち主を先に出した上で手札の部品が安く出る選択肢(kind=reduce)が加わる。"""
    from _conv_cache import full_rules
    from dmsim.discovery import backplan as BP
    rules = full_rules()
    ids = [i for i, c in rules.cards.items() if (c.cost or 0) >= 5][:2]
    tgt, own = ids[0], ids[1]
    edges = [{"src": own, "dst": tgt, "kind": "reduce", "via": "hand", "trigger": "static", "amount": -3}]
    part = BP.Part(tgt, "bz")
    opts = BP._options(rules, edges, part, root_cost=9, depth=2)
    red = [o for o in opts if o["kind"] == "reduce"]
    assert red and red[0]["cost"] == max(1, (rules.cards[tgt].cost or 0) - 3) and red[0]["needs"] == own

def test_staged_route_for_hand_mana_entry():
    import json
    d = json.load(open("data/loops/entry/saga.json", encoding="utf-8"))
    r = B.staged_route(d["minimal"], "saga")
    zs = [s["all"][0].get("zone") or "~" for s in r["stages"][:-1]]
    assert zs[0] == "hand" and r["stages"][-1]["entry"] == "saga"
    assert len(r["stages"][-2]["all"]) == len(d["minimal"])   # 最後の部品段は全述語
    from dmsim.search.api import route_goal as RG
    assert RG.from_dicts(r["stages"])


def test_hand_prob_counts_tutor_sources_as_extra_copies():
    from dmsim.discovery import backplan as BP
    pool = ["a"] * 4 + ["t"] * 4 + ["x"] * 32
    base = BP.hand_prob(pool, ["a"], 4, deck_size=40)
    with_t = BP.hand_prob(pool, ["a"], 4, deck_size=40, tutors={"a": {"t"}})
    assert with_t > base
