"""入口 M の点検の道具（dmsim/eval/entrycheck.py・tools/check_m_win.py）。"""
import sys
from collections import Counter
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import check_m_win as K  # noqa: E402
from _conv_cache import full_rules  # noqa: E402

from dmsim.discovery.killrate import auto_entries  # noqa: E402
from dmsim.eval import entrycheck as EC  # noqa: E402
from dmsim.eval import loop_entry as L  # noqa: E402


@pytest.fixture(scope="module")
def rules():
    return full_rules()


@pytest.fixture(scope="module")
def certs():
    return auto_entries(with_apparent=True)


@pytest.mark.parametrize("name,why", [
    ("auto/lw-5d9223189612", "copies"),     # 手札の同じ札2枚のうち1枚を使っただけ
    ("auto/lw-1d72ae6151e3", "copies"),     # 同じ名前の2体が1回ずつ攻撃しただけ
    ("auto/akashic_hd2_cert", None), ("auto/jashin_part_a_w1", None), ("auto/saga_user_v1_cert", None),
])
def test_lap_evidence(rules, certs, name, why):
    r = EC.lap_evidence(rules, L.load(name), certs[name])
    assert r["why"] == why and r["ok"] is (why is None)
    if why == "copies":
        assert r["laps"] <= r["copies"]


def test_synth_state_has_m_and_normal_counts(rules):
    ls = L.load("auto/akashic_h")
    e, _opp, deck = K.synth_state(rules, ls, 1, 4)
    assert not L.unmet(e, ls)
    s = K.snap(e, rules)
    assert s["own_turn"] == 4 and s["mana"] == 3
    own = [c.defn for c in e.s.cards if c.owner == 0 and c.zone != "gr"]
    assert Counter(own) == Counter(deck)


def test_shuffled_keeps_visible_cards(rules):
    e, _opp, _deck = K.synth_state(rules, L.load("auto/akashic_h"), 1, 3)
    e.advance()
    a, b = K.snap(e, rules), K.snap(K.shuffled(e, 3), rules)
    assert a == b
    z = lambda x, p, n: Counter(x.s.cards[c].defn for c in x.zlist(n, p))
    f = K.shuffled(e, 3)
    assert z(e, 0, "deck") == z(f, 0, "deck") and z(e, 1, "deck") + z(e, 1, "shield") == z(f, 1, "deck") + z(f, 1, "shield")


def test_shrink_mprime_keeps_only_needed_cards(rules):
    """勝ち手段まで M に入っている入口（アカシック）は、M に着いた局面がそのまま M'。縮めても残る札は全部 M の札で、余りの手札は残らない。"""
    ls = L.load("auto/akashic_h")
    e, opp, deck = K.synth_state(rules, ls, 1, 4)
    e.advance()
    r = K.shrink_mprime(rules, deck, e, opp, T=4, n=1)
    want = {(p.zone, p.match["name"]): p.n for p in ls.minimal}
    got = {(z, c): n for z, d in r["named"].items() for c, n in d.items()}
    assert got and all(want.get(k, 0) >= n for k, n in got.items())
    assert ("bz", "dm23ex2-009") in got and not r["count"] and r["untapped"] == 0


def test_extra_goal_counts_untapped_mana(rules):
    from dmsim.eval.goal import entry_goals
    ls = L.load("auto/akashic_h")
    e, _opp, _deck = K.synth_state(rules, ls, 1, 4)
    e.advance()   # ターンの頭: 未タップ3＋チャージ1
    base = entry_goals([ls])[1]
    assert base.met(e) and EC.ExtraGoal(base, untapped=4).met(e) and not EC.ExtraGoal(base, untapped=5).met(e)
    assert EC.ExtraGoal(base, untapped=5).fraction(e) < 1.0
    assert not EC.ExtraGoal(base, parts=[["T001"]]).met(e)


def test_reason_order():
    r = {"win": None, "base": {"turn300": None}, "need": {"untap": 4, "mana": 4, "turn1": 5}}
    assert K.reason(r) == "untap"
    assert K.reason({**r, "need": {"untap": None, "mana": None, "turn1": None, "turn2": 6}}) == "turn2"
    assert K.reason({"win": 4, "base": {"turn300": None, "turn1500": 4}, "need": {}}) == "budget"
    assert K.reason({**r, "need": {}}) == "cards"


def test_can_play_sees_phase_and_mana(rules):
    """「次の手を今打てる」は、チャージの選択からでも先を見て、マナが足りない・手番が違う時は False。"""
    ls = L.load("auto/saga_user_v1_m")
    e, _opp, _deck = K.synth_state(rules, ls, 1, 4)   # ターンの頭: 未タップ3＋チャージ1
    e.advance()
    assert K.can_play(e, "main", "play:dm22ex2-021")
    dry = e.clone()
    for c in dry.zlist("mana", 0):
        dry.s.mut_card(c).tapped = True
    assert not K.can_play(K._redo(dry), "main", "play:dm22ex2-021")
    assert not K.can_play(e, "main", "play:T001")


def test_origin_cost_from_certificate(rules, certs):
    assert EC.origin_cost(rules, certs["auto/saga_user_v1_cert"]) == 3
    assert EC.origin_cost(rules, certs["auto/akashic_hd2_cert"]) == 0   # 無料で使う起点
    assert EC.origin_cost(rules, certs["auto/jashin_part_a_w1"]) == 0   # 攻撃の起点


def test_static_lap_check_agrees_with_replay(rules, certs):
    """軽い判定（M と証明書だけ）が、エンジンで再生する lap_evidence の copies と、証明書つきの全入口で一致する。"""
    for n, c in certs.items():
        if c:
            ls = L.load(n)
            assert EC.needs_more_laps(ls, c) is (EC.lap_evidence(rules, ls, c)["why"] == "copies"), n


def test_apparent_loops_are_not_targets(certs):
    from dmsim.base import registry
    now = auto_entries()
    dropped = set(certs) - set(now)
    assert {"auto/lw-5d9223189612", "auto/lw-710f0bfe789d"} <= dropped
    kept = {registry.entry_name(r) for r in registry.load()["entries"]} & set(certs)
    assert kept and kept <= set(now)                     # 登録の行は1つも落ちない


def test_entry_replace_for_target_decks():
    from dmsim.discovery import autohunt as AH
    from dmsim.discovery import killrate as KR
    t = AH.entry_replace()
    d = "data/decks/saga_user_v1.yaml"
    auto = auto_entries()
    es = [e for e, _ in KR.replace_pairs(KR.pairs(sorted(auto), {d: AH.load_deck(d)}), t)]
    assert es.count("saga") == 1 and not {"auto/saga_user_v1_m", "auto/saga_user_v1_cert"} & set(es)
    certs = KR.replace_certs(auto, t)
    assert certs["saga"] == auto["auto/saga_user_v1_m"]   # 入れ替え先は元の入口の証明書を借りる
    assert KR.replace_pairs([("a", "x"), ("b", "x"), ("a", "y")], {"x": {"a": "c", "b": "c"}}) == [("c", "x"), ("a", "y")]
    assert AH.entry_replace(AH.REPO / "none.yaml") == {}
