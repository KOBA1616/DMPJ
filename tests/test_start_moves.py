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


def test_loop_ready_now_next_and_deadline(rules):
    """M に着いた局面から周を始められるか（reach_bound.loop_ready、2026-12-22）。マナが寝ていれば今は無理で、次の自分のターンならマナが起きて始められる。"""
    ls, e = _main_phase(rules)
    keep = set(L.core_ids(ls))
    rd = RB.loop_ready(e, CERT, keep, n=1)
    assert rd["now"] and rd["why"] == "now" and rd["turn"] == e.s.turn
    for c in e.s.zones["mana"][0][:2]:
        e.s.cards[c].tapped = True
    e.s.waiting = None   # 盤面を直接書き換えたので、保留中の選択肢を作り直させる
    rd = RB.loop_ready(e, CERT, keep, n=1, deadline_turn=e.s.turn + 2)
    assert not rd["now"] and rd["next"] and rd["why"] == "next" and rd["turn"] == e.s.turn + 2
    rd = RB.loop_ready(e, CERT, keep, n=1, deadline_turn=e.s.turn + 1)   # 次の自分のターンが締め切りを過ぎる
    assert not rd["now"] and not rd["next"] and rd["turn"] is None and rd["why"] == "no_origin"
    assert RB.loop_ready(e, None, keep)["why"] == "no_cert"   # 証明書が無い入口は判定できないので盤面だけで数える
    # 既定（n=0）は起点の手が合法手に出るかだけを見る（マナの足り・タイミングはエンジンの合法手の列挙が決める）
    assert not RB.loop_ready(e, CERT, keep)["now"] and RB.loop_ready(e, CERT, keep, deadline_turn=e.s.turn + 2)["why"] == "next"
    assert not RB.in_origin(e, "play:dm22ex2-021")


def test_loop_ready_inside_origin(rules):
    """起点の手を打った直後（効果の解決の途中）に M が満たされた局は、周がもう始まっているので始められる側に数える。"""
    ls, e = _main_phase(rules)
    d = e.advance()
    ks = [o["key"] for o in d["options"]]
    e.answer([ks.index("play:dm22ex2-021")])
    assert RB.in_origin(e, "play:dm22ex2-021")
    assert RB.loop_ready(e, CERT, set(L.core_ids(ls)))["why"] == "in_lap"


def test_m_ready_in_basis(rules):
    """M の数え方（m_ready、既定オン）は基準に入る。オフは従来と同じ基準。"""
    from dmsim.eval import api as A
    deck = L.deck_of(L.load(ENTRY))
    on = A.measure_kill(rules, deck, [ENTRY], [101], count_only=True)
    off = A.measure_kill(rules, deck, [ENTRY], [101], count_only=True, m_ready=False)
    assert on["basis_hash"] != off["basis_hash"]
    assert A.KillSettings().kwargs()["m_ready"] is True


def test_entry_certs_skips_empty(rules):
    """手の記録の無い証明書は無いものとして登録簿で引き直す（saga_user_v1_m は entries 側の行に手の記録が無い）。"""
    c = G.entry_certs([ENTRY], {ENTRY: {"origin": None, "moves": []}})
    assert not c.get(ENTRY) or c[ENTRY].get("moves")
