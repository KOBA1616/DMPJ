"""M の到達に「同じターンに証明書の起点から最初の手を打てる」を足す（reach_bound.MinimalGoal の start_moves、既定オフ、2026-12-16）。"""
import pytest
from _conv_cache import full_rules
from dmsim.eval import executor as X
from dmsim.eval import goal as G
from dmsim.eval import loop_entry as L
from dmsim.eval import reach_bound as RB

ENTRY = "auto/saga_user_v1_m"
# 登録簿の証明書の形（起点はサガを唱える手、最初の手は3枚のマナの支払い）。登録簿の書き換えでテストが揺れないよう最初の2手だけ写す
CERT = {"origin": "play:dm22ex2-021", "moves": [[["pay_mana", ["mana:dm22ex1-007,dm23ex3-035,dmex10-020"]], ["choose_cards", ["hand:dm22ex1-025:0"]]]]}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _main_phase(rules):
    ls = L.load(ENTRY)
    e, _deck, _opp = X.build_start(rules, ls, 1, 1)
    d = e.advance()
    while d["kind"] != "main":   # チャージは既定の答え（パス）で飛ばし、メインの選択に置く
        e.answer(X._default_answer(d))
        d = e.advance()
    return ls, e


def test_default_off_is_board_only(rules):
    ls, e = _main_phase(rules)
    g = RB.MinimalGoal(ls)
    assert g.cert is None and g.start_moves == 0 and g.met(e)
    assert RB.MinimalGoal(ls, cert=CERT).cert is None   # start_moves=0 なら証明書を渡しても無効


def test_needs_untapped_mana_to_start_the_lap(rules):
    ls, e = _main_phase(rules)
    g = RB.MinimalGoal(ls, start_moves=1, cert=CERT)
    assert g.met(e) and g.fraction(e) == 1.0
    for c in e.s.zones["mana"][0][:2]:   # 4枚中2枚をタップ: サガ(3マナ)を唱えられない
        e.s.cards[c].tapped = True
    assert RB.MinimalGoal(ls).met(e)   # 盤面の条件だけなら到達
    g = RB.MinimalGoal(ls, start_moves=1, cert=CERT)   # 新しい目標で（直前の局面の結果を使い回すため。log を通さずに盤面を書き換えている）
    assert not g.met(e) and g.fraction(e) < 1.0
    soft = RB.MinimalGoal(ls, start_moves=1, cert=CERT, soft=0.3)
    assert soft.met(e) and abs(soft.fraction(e) - 0.7) < 1e-9   # soft: 判定は盤面だけ、導きの点だけ下げる


def test_entry_goals_takes_cert_by_name(rules):
    _lss, goal = G.entry_goals([ENTRY], start_moves=1, certs={ENTRY: CERT})
    assert goal.goals[0].cert is CERT and goal.goals[0].start_moves == 1
    _lss, goal0 = G.entry_goals([ENTRY])
    assert goal0.goals[0].cert is None


def test_basis_unchanged_when_off(rules, monkeypatch):
    from dmsim.eval import api as A
    deck = L.deck_of(L.load(ENTRY))
    off = A.measure_kill(rules, deck, [ENTRY], [101], count_only=True)
    on = A.measure_kill(rules, deck, [ENTRY], [101], count_only=True, start_moves=1)
    assert off["basis_hash"] != on["basis_hash"]
    assert "start_moves" not in A.KillSettings().kwargs() or A.KillSettings().kwargs()["start_moves"] == 0
