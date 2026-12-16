"""案B(--lap-hint)の周の先回し: M が効果の解決の途中でも、途中の質問に既定で答えて周の起点まで進める（_settle_until）。"""
from types import SimpleNamespace

from dmsim.eval.executor import _settle_until


class FakeEng:
    def __init__(self, decisions, turn=7):
        self.s = SimpleNamespace(turn=turn, result=None)
        self.ds = list(decisions)
        self.answers = []

    def answer(self, a):
        self.answers.append(a)

    def advance(self):
        self.ds.pop(0)
        nxt = self.ds[0] if self.ds else None
        if isinstance(nxt, dict) and nxt.get("_turn"):
            self.s.turn = nxt["_turn"]
        return nxt


def dec(kind, keys, player=0, mn=1, mx=1, **kw):
    return {"kind": kind, "player": player, "options": [{"key": k} for k in keys], "min": mn, "max": mx, **kw}


ORIGIN = "attack:x:player"


def test_settles_order_target_opp_then_origin():
    ds = [dec("order_pending", ["p:a", "p:b"]), dec("choose_cards", ["c1", "c2"]), dec("declare_strigger", ["s"], player=1, mn=0),
          dec("yes_no", ["no", "yes"]), dec("attack", [ORIGIN, "end"])]
    e = FakeEng(ds)
    d = _settle_until(e, ds[0], ORIGIN)
    assert d["kind"] == "attack" and e.answers == [[0], [0], [0], [1]]


def test_stops_at_main_decision_without_origin():
    ds = [dec("order_pending", ["p:a"]), dec("main", ["play:y", "end"])]
    e = FakeEng(ds)
    d = _settle_until(e, ds[0], ORIGIN)
    assert d["kind"] == "main" and e.answers == [[0]]


def test_stops_when_turn_changes():
    ds = [dec("order_pending", ["p:a"]), dec("charge", ["charge:z", "pass"], _turn=8)]
    e = FakeEng(ds)
    d = _settle_until(e, ds[0], ORIGIN)
    assert d["kind"] == "charge" and e.s.turn == 8 and len(e.answers) == 1


def test_shields_take_required_count():
    ds = [dec("choose_shields", ["shield", "shield", "shield"], mn=2, mx=2), dec("attack", [ORIGIN])]
    e = FakeEng(ds)
    assert _settle_until(e, ds[0], ORIGIN)["kind"] == "attack" and e.answers == [[0, 1]]
