"""候補→最小盤面→証明書→submit→登録 の共通の入口。部品Aを例に、札の決め打ち無しで流れることを見る。"""
import pytest
from dmsim.base.workspace import load_rules
from dmsim.discovery import pipeline as P

CORE = [{"id": i} for i in ("dm25sd1-001", "dm20-013", "dm26ex1-018", "dm25sd1-003", "dm26ex2-pr004", "dm25rp4-066")]
CAND = dict(id="t_pipe", name="部品A", core=CORE, bz=["dm25sd1-001", "dm20-013", "dm26ex1-018", "dm25sd1-003"],
            graveyard=["dm26ex2-pr004", "dm25rp4-066"])


@pytest.mark.slow
def test_pipeline_auto_origin(tmp_path, monkeypatch):
    monkeypatch.delenv("DMSIM_SKIP_CONVERTED", raising=False)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("dmsim.cards.decks.REPO", tmp_path)   # 相対パスのデッキは tmp_path 側から読む
    rules = load_rules(only_approved=False)
    rep = P.run_candidate(rules, CAND, root=tmp_path, path=tmp_path / "reg", seeds=range(1, 3),
                          find=dict(laps_max=2, max_nodes=800, tries=2))
    print({k: v for k, v in rep.items() if k not in ("evidence", "row")})
    assert rep["stage"] == "registered" and rep["origin"]
    assert rep["minimal"] is not None


@pytest.mark.slow
def test_pipeline_saga_inner_loop(tmp_path, monkeypatch):
    """サガ（1手の中で墓地⇔場を回る inner ループ）の最小入口が、周の目録や縮約を回さず証明書まで届く。"""
    monkeypatch.delenv("DMSIM_SKIP_CONVERTED", raising=False)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("dmsim.cards.decks.REPO", tmp_path)
    rules = load_rules(only_approved=False)
    saga, iz, tk = "dm22ex2-021", "dm22ex1-025", "dmrp03-036"
    cand = dict(id="t_saga", name="サガ", core=[{"id": saga}, {"id": iz}, {"id": tk}], graveyard=[saga, iz, tk], hand=[saga], mana=4)
    rep = P.run_candidate(rules, cand, submit=False, root=tmp_path, path=tmp_path / "reg")
    assert rep["stage"] == "certified" and rep["origin"] == "play:dm22ex2-021"
    assert rep["certificate"]["inner"] and rep["certificate"]["laps"] >= 3
    assert "cycle" not in rep   # 周の目録は回していない
    assert rep["minimal"]   # 縮約は証明書の再生で試み、通らなければ渡した盤面を M とする（探索のやり直しはしない）


def test_pipeline_rejects_hand_spending_laps(tmp_path, monkeypatch):
    """手札の札を1枚ずつ出すだけの周（山札は減らないが手札が毎周減る）は回帰として登録しない（drill_lock で出た偽陽性）。"""
    monkeypatch.delenv("DMSIM_SKIP_CONVERTED", raising=False)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("dmsim.cards.decks.REPO", tmp_path)
    rules = load_rules(only_approved=False)
    cand = dict(id="t_spend", name="手札を出すだけ", core=[{"id": "dm10-076", "copies": 1}], hand=["dm10-076"] * 3, cycle=False)
    rep = P.run_candidate(rules, cand, root=tmp_path, path=tmp_path / "reg", shrink=False,
                          find=dict(laps_max=3, max_nodes=800, tries=2))
    assert rep["stage"] == "none", rep


@pytest.mark.slow
def test_submit_board_uses_given_deck(tmp_path, monkeypatch):
    """中核以外の札が盤面にある時、渡したデッキから配れる（既定デッキは中核4枚ずつなので足りず「枚数を超える」になる）。検証・登録は差し替え、入口の組み立て（build_entry）は実際に通す。"""
    monkeypatch.delenv("DMSIM_SKIP_CONVERTED", raising=False)
    from dmsim.discovery import submit as S
    rules = load_rules(only_approved=False)
    core, extra = "dm25sd1-001", "dm20-013"
    deck = [core] * 4 + [extra] * 4 + [core] * 32
    monkeypatch.setattr(S, "submit_entry", lambda *a, **k: (None, None))
    monkeypatch.setattr(S, "auto_route", lambda *a, **k: None)
    with pytest.raises(ValueError, match="枚数を超える"):
        S.submit_board(rules, id="t_nodeck", name="x", core=[{"id": core}], bz=[core, extra] * 5, root=tmp_path)
    S.submit_board(rules, id="t_deck", name="x", core=[{"id": core}], bz=[core, extra, extra], deck=deck, root=tmp_path)
    assert (tmp_path / "data/loops/entry/auto/t_deck.json").exists()
