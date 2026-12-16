"""Mから逆算した中間目標の共通の入口（dmsim/plan/backward.py）と、評価層の窓口 make_goal。"""
from dmsim.base.loopspec import Pred
from dmsim.plan import backward as BW


def _p(zone, n, name=None, owner=0):
    return Pred(owner, {"name": name} if name else {"types": ["creature"]}, n, ">=", zone=zone)


def test_regress_mana_and_graveyard():
    # ユーザーの例: マナ3・墓地2 が要る M を自分の4Tに満たす → 3T終わりにマナ2、墓地は cap 2 なので3Tには不要、2Tにマナ1
    sch = BW.Schedule({"mana": 3, "graveyard": 4})
    assert sch.need(0) == {"mana": 3, "graveyard": 4}
    assert sch.need(1) == {"mana": 2, "graveyard": 2}
    assert sch.need(2) == {"mana": 1}
    assert sch.need(3) == {}
    ms = sch.milestones(4)
    assert [m["own_turn"] for m in ms] == [1, 2, 3, 4] and ms[-1]["need"] == {"mana": 3, "graveyard": 4}


def test_from_preds_counts_zone_totals_and_cast_mana():
    from dmsim.base.workspace import load_rules
    rules = load_rules()
    preds = [_p("graveyard", 2, "dmrp03-036"), _p("graveyard", 1, "dm22ex2-021"), _p("hand", 1, "dm22ex2-021"), _p("bz", 1, "dm22ex2-021", owner=1)]
    sch = BW.Schedule.from_preds(preds, rules)
    assert sch.needs == {"graveyard": 3, "hand": 1, "mana": rules.cards["dm22ex2-021"].cost}   # 相手の述語は数えない、手札のサガを唱えるマナ


class _E:
    class s:
        turn, active = 3, 0


def test_remaining_own_turns():
    e = _E()
    assert BW.remaining_own_turns(e, 8) == 2          # 先手の自分の2T(通し3) → 5・7
    e.s.active = 1
    assert BW.remaining_own_turns(e, 8) == 3          # 後手で相手の番(通し3) → 4・6・8


def test_make_goal_default_is_minimal_and_same_judgement():
    from dmsim.base.workspace import load_rules
    from dmsim.engine import Engine
    from dmsim.eval import loop_entry as L
    from dmsim.eval.reach_bound import MinimalGoal, make_goal
    rules = load_rules()
    ls = L.load("auto/saga_user_v1_m")
    assert type(make_goal(ls, 8, fill_any=True)) is MinimalGoal          # 既定は従来どおり（既存の呼び出し元の結果は変わらない）
    g = make_goal(ls, 8, fill_any=True, schedule_w=1.0, rules=rules)
    e = Engine.new_game(rules, [["dm22ex2-021"] * 4 + ["T001"] * 36, ["T001"] * 40], 1, 1)
    e.advance()
    assert g.met(e) == MinimalGoal(ls, True).met(e)
    assert 0.0 <= g.fraction(e) <= 1.0
