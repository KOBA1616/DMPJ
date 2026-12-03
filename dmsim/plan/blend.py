"""大局観のプラン混合（S3）: 汎用評価 evaluate に、プランごとの「勝ちへの進み 0..1」を局面で連続に決めた重みで足す。

プラン: loop=登録簿・自動生成の経路の段（このデッキの札で組める経路だけ）/ control=相手の脅威の抑え / deckout=相手の山札切れまでの距離。
beat（シールド・打点）は汎用評価 evaluate が持つので足さない。経路が無いデッキは loop=0 で、control・deckout の小さな項だけが残る。
重みは局面から連続で決まる: loop は経路の進み（部品が揃うほど上がる）、control は相手の脅威/自分の盾、deckout は相手山札の減り。
順位づけの補助で、局面を捨てる判断には使わない。経路の選択（登録簿）は plan.portfolio、段の判定は search.route_goal。"""
from __future__ import annotations

from ..search import route_goal
from ..search.leaf_eval import Weights, evaluate
from ..engine.view import result_of

import os
SCALE = float(os.environ.get("DMSIM_BLEND_SCALE", "300"))      # プラン項の最大の点（evaluate の shield=100 / threat=40 に対し、1段ぶんの経路が盾3枚ほど）
CTRL_SCALE = 0.5   # control の相対の大きさ
DECK_SCALE = 0.3


def usable_routes(portfolio, deck) -> list:
    """経路のうち、必要な札がすべてこのデッキにある（名前または ID）もの。"""
    have = set(deck)
    out = []
    for r in portfolio.routes.values():
        need = route_goal.needed_cards(r.stages)
        if all(nm in have or any(nm in h for h in have) for nm in need):
            out.append(r)
    return out


def plan_progress(eng, me: int, routes) -> dict:
    """プランごとの進み 0..1 と脅威 T。"""
    opp = 1 - me
    L = 0.0
    for r in routes:
        k = route_goal.reached(eng, r.stages, me)
        L = max(L, k / max(1, len(r.stages)))
    opp_tops = eng.bz_tops(opp)
    mine = eng.bz_tops(me)
    my_sh = len(eng.zlist("shield", me))
    threat = min(1.0, len(opp_tops) / max(1, my_sh + 1))
    ctrl = 1.0 - min(1.0, len(opp_tops) / max(1.0, len(mine) + 1.0))
    odeck = len(eng.zlist("deck", opp))
    return {"loop": L, "control": ctrl, "deckout": 1.0 - odeck / 40.0, "threat": threat}


def trigger_density(rules, opp_deck) -> float:
    """相手デッキリスト(既知)のうち、シールドから出て逆転しうる札(S・トリガー等)の割合。札の形は効果データから読み、名前は見ない。"""
    if not opp_deck:
        return 0.0
    n = 0
    for cid in opp_deck:
        try:
            d = rules.cards[cid]
        except KeyError:
            continue
        if {"s_trigger", "s_trigger_plus", "super_s_trigger"} & set(getattr(d, "keywords", ()) or ()):
            n += 1
    return n / len(opp_deck)


def confidence(eng, me: int, p: dict, routes, opp_trig: float = 0.15) -> dict:
    """プランごとの確証度 c(0..1) = そこから相手に逆転されずに勝ち切れる確率の見積もり。
    loop: 経路の最後の段(入口)まで届いていれば、その経路の実測の勝ち率(登録簿の事前/集計。証明書つきなら 0.999)。
    control/deckout: 相手の逆転余地の少なさ = シールドに S・トリガーが無い確率 (1-d)^盾 × 手札・場の脅威の残り。"""
    opp = 1 - me
    sh = len(eng.zlist("shield", opp))
    hand = len(eng.zlist("hand", opp))
    resist = (1.0 - opp_trig) ** sh * (0.9 ** min(hand, 6))
    c_loop = 0.0
    for r in routes:
        if route_goal.reached(eng, r.stages, me) >= len(r.stages):
            c_loop = max(c_loop, r.finish_rate())
    return {"loop": c_loop, "control": resist, "deckout": resist}


def plan_weights(p: dict) -> dict:
    """局面から連続に決める重み。部品が揃うほど loop、脅威が高いほど control。両方高ければ両方立つ（守りながらループ）。"""
    wl = p["loop"]
    wc = p["threat"] * CTRL_SCALE
    wd = DECK_SCALE * (1.0 - p["threat"]) * (1.0 - wl)   # 脅威が低く経路が遠いときは山札切れ側へ寄る
    return {"loop": wl, "control": wc, "deckout": wd}


def milestone_progress(eng, me: int, milestones: list, my_turn: int) -> float:
    """中間目標(逆算の計画 discovery.backplan の Plan.milestones())との差: 今の自分のターンまでに揃っているべき部品のうち、
    実際に揃っている割合(0..1)。先のターンの目標が先に揃っていれば加点(上限1)。目標が無ければ 0。
    milestones: [{"turn": n, "all": [述語…]}]（述語は route_goal.count の形）。層の向きのため計画そのものは import しない。"""
    if not milestones:
        return 0.0
    due = [m for m in milestones if m["turn"] <= my_turn] or milestones[:1]
    cur = due[-1]
    preds = cur["all"]
    if not preds:
        return 1.0
    got = sum(1 for p in preds if route_goal.holds(eng, p, me))
    nxt = next((m for m in milestones if m["turn"] > cur["turn"]), None)
    bonus = 0.0
    if nxt and nxt["all"]:
        bonus = 0.25 * sum(1 for p in nxt["all"] if route_goal.holds(eng, p, me)) / len(nxt["all"])
    return min(1.0, got / len(preds) + bonus)


def make_value_fn(deck, *, portfolio=None, weights: Weights | None = None, scale: float = SCALE, routes=None,
                  opp_deck=None, rules=None, certain: bool = True, milestones=None, milestone_w: float = 1.0):
    """葉の評価 f(eng, me)。routes を渡すか、portfolio（既定は登録簿）からデッキで組める経路を選ぶ。"""
    w = weights or Weights()
    if routes is None:
        if portfolio is None:
            from ..plan.portfolio import RoutePortfolio
            portfolio = RoutePortfolio.from_registry()
        routes = usable_routes(portfolio, deck)

    opp_trig = trigger_density(rules, opp_deck) if (rules is not None and opp_deck) else 0.15

    def value(eng, me: int) -> float:
        v = evaluate(eng, me, w)
        if result_of(eng) is not None:
            return v
        p = plan_progress(eng, me, routes)
        wt = plan_weights(p)
        c = confidence(eng, me, p, routes, opp_trig) if certain else {"loop": 1.0, "control": 1.0, "deckout": 1.0}
        add = wt["loop"] * p["loop"] * c["loop"] + wt["control"] * p["control"] * c["control"] + wt["deckout"] * p["deckout"] * c["deckout"]
        if milestones:
            from ..engine.view import turn_of
            add += milestone_w * milestone_progress(eng, me, milestones, (turn_of(eng) + 1) // 2)
        return v + scale * add
    value.routes = routes
    return value


def route_want(routes):
    """メインフェイズで先に使う札の定義IDの集合を返す関数: いちばん進んだ経路の、最初の未達の段が要る札のうち、まだ足りないもの。
    経路が無ければ空（従来の並び）。search.turn.ROUTE_WANT に差す。"""
    def want(eng, me: int) -> set:
        if not routes:
            return set()
        best = max(routes, key=lambda r: route_goal.reached(eng, r.stages, me))
        k = route_goal.reached(eng, best.stages, me)
        if k >= len(best.stages):
            return set()
        out = set()
        for st in best.stages[k:k + 2]:   # 次の2段のうち、場に出す札(zone=bz)で、まだ場に無いもの
            for p in st.preds:
                nm = p.get("match", {}).get("name")
                if nm is None or p.get("owner", 0) != 0 or p.get("zone") != "bz" or route_goal.holds(eng, p, me):
                    continue
                out.add(nm)
        rules = eng.rules
        return {d for d in rules.cards if d in out or rules.cards[d].id in out}
    return want
