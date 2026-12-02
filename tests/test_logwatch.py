"""対戦ログ監視役（discovery/logwatch）: 候補の起こし方と除外。重い探索は run を差し替えて回さない。"""
from dmsim.discovery import logwatch as LW


def _snap(turn, bz, vec=(0,), names=("me:deck",)):
    return {"turn": turn, "bz": bz, "graveyard": [], "hand": [], "mana": 5, "names": names, "vec": vec}


def _w(snaps):
    w = LW.GameWatcher()
    w.snaps = {0: snaps, 1: []}
    return w


def test_plain_beat_skipped(tmp_path):
    w = _w([_snap(1, ["a"]), _snap(3, ["a"])])
    r = LW.candidates_from_game(w, {"winner": 0, "reason": "direct_attack"}, path=tmp_path / "none.yaml")
    assert not r["candidates"] and r["skipped"][0]["why"] == "plain_beat"


def test_deck_out_becomes_candidate_once(tmp_path):
    w = _w([_snap(1, ["a", "b"]), _snap(3, ["a", "b"], vec=(-5,))])
    seen = set()
    p = tmp_path / "none.yaml"
    r = LW.candidates_from_game(w, {"winner": 0, "reason": "deck_out"}, path=p, seen=seen)
    assert len(r["candidates"]) == 2 or len(r["candidates"]) == 1
    assert r["candidates"][0]["core"] == [{"id": "a"}, {"id": "b"}]
    r2 = LW.candidates_from_game(w, {"winner": 0, "reason": "deck_out"}, path=p, seen=seen)
    assert not r2["candidates"]


def test_watch_game_calls_run(tmp_path):
    w = _w([_snap(2, ["x"])])
    calls = []
    out = LW.watch_game(None, w, {"winner": 0, "reason": "deck_out"}, run=lambda rules, c, **k: calls.append(c) or {"stage": "none"},
                        path=tmp_path / "none.yaml")
    assert len(calls) == 1 and out["stages"]["none"] == 1


def test_no_winner(tmp_path):
    assert LW.candidates_from_game(_w([]), None, path=tmp_path / "n.yaml")["skipped"][0]["why"] == "no_winner"


def test_play_watched_real_game(rules):
    import random
    from dmsim.engine.core import Engine
    ids = [k for k in rules.cards if k.startswith("dm01-")][:10]
    deck = (ids * 4)[:40]
    eng = Engine.new_game(rules, [deck, deck], 3, 0)
    rng = random.Random(0)
    w = LW.GameWatcher()
    res = LW.play_watched(rules, eng, [lambda e, d: [rng.randrange(len(d["options"]))] if d["min"] else []] * 2, w)
    assert res is not None and len(w.snaps[0]) >= 1
    assert w.snaps[0][0]["mana"] == 0
    LW.candidates_from_game(w, res)
