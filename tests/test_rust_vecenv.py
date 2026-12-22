"""VecEnv（多数の局を同時に進め、判断待ちの特徴をまとめて返す入口）が、1局ずつ回す run_batch と同じ対局になること。"""
import json
import os

import numpy as np
import pytest

os.environ.pop("DMSIM_SKIP_CONVERTED", None)  # 実デッキの札は変換結果（converted.yaml）にも入っている

from dmsim.engine import rustcore  # noqa: E402
from dmsim.engine.core import Engine  # noqa: E402

pytestmark = pytest.mark.skipif(not rustcore.available(), reason="dmcore が無い")
CAP = 300


@pytest.fixture(scope="module")
def setup():
    from dmsim.ai.encode import Vocab
    from dmsim.base.workspace import load_rules
    from tools.bench_2p import load_deck
    import dmcore
    if not hasattr(dmcore, "VecEnv"):
        pytest.skip("VecEnv の無い古い dmcore")
    rules = load_rules()
    vocab = Vocab(rules)
    a, b = (load_deck(f"data/decks/{n}.yaml") for n in ("saga_user_v1", "jashin_abyss_user1"))
    states = [rustcore.new_game(rules, [a, b] if g % 2 else [a, a], 1 + g, g % 2).to_json() for g in range(12)]
    return dmcore, rules, vocab, rustcore._bundle_json(rules), states


def play(dmcore, bundle, vocab, states, slots, on_obs=None):
    env = dmcore.VecEnv(bundle, json.dumps(list(vocab.ids)), slots, CAP)
    env.push(states)
    trace = {}
    while True:
        ob = env.observe()
        if not ob["n"]:
            break
        meta = np.frombuffer(ob["meta"], "<i4").reshape(-1, 7)
        if on_obs:
            on_obs(ob, meta)
        choices = []
        for _, game, _, _, n_opt, mn, mx in meta.tolist():
            t = trace.setdefault(game, [])
            # 局番号と判断の番号だけで決まる選び方（並べ方に左右されない）
            k = max(min(mn, n_opt), min(1, mx, n_opt))
            s = (game * 7 + len(t) * 13) % n_opt if n_opt else 0
            c = [(s + i) % n_opt for i in range(k)]
            t.append((n_opt, mn, mx, tuple(c)))
            choices.append(c)
        env.step(choices)
    return sorted(json.loads(env.take_results()), key=lambda r: r["game"]), trace


def test_same_games_for_any_slots_and_threads(setup, monkeypatch):
    dmcore, _, vocab, bundle, states = setup
    monkeypatch.setenv("DMSIM_THREADS", "1")
    base = play(dmcore, bundle, vocab, states, 1)
    assert len(base[0]) == len(states) and not any("error" in r for r in base[0])
    assert any(r["winner"] is not None for r in base[0])
    monkeypatch.setenv("DMSIM_THREADS", "4")
    assert play(dmcore, bundle, vocab, states, 5) == base


def test_matches_step_by_step_engine_and_encoding(setup):
    """同じ手を Python 版エンジンへ入れると、毎回の選択肢数と、Python 側で作る特徴が一致する。"""
    from dmsim.ai.encode import encode_options, encode_state
    dmcore, rules, vocab, bundle, states = setup
    seen = []

    def keep(ob, meta):
        n, t, o = ob["n"], ob["t"], ob["o"]
        f = lambda k, d, *s: np.frombuffer(ob[k], d).reshape(n, *s)
        T, O = int(meta[0, 3]), int(meta[0, 4])
        seen.append((int(meta[0, 2]), f("tok_defn", "<i4", t)[0, :T], f("tok_zone", "<i4", t)[0, :T],
                     f("tok_num", "<f4", t, 8)[0, :T], f("glob", "<f4", 12)[0],
                     f("opt_defn", "<i4", o)[0, :O], f("opt_num", "<f4", o, 6)[0, :O]))

    _, trace = play(dmcore, bundle, vocab, states[1:2], 1, keep)
    eng = Engine(rules, rustcore.state_from_json(states[1]))
    for (player, td, tz, tn, gl, od, on), (n_opt, _, _, c) in zip(seen, trace[0]):
        d = eng.advance()
        assert d["player"] == player and len(d["options"]) == n_opt
        s, q = encode_state(eng, player, vocab), encode_options(eng, d, vocab)
        for got, want in ((td, s["tok_defn"]), (tz, s["tok_zone"]), (tn, s["tok_num"]), (gl, s["glob"]),
                          (od, q["opt_defn"]), (on, q["opt_num"])):
            assert np.allclose(got, want, atol=1e-6)
        eng.answer(list(c))


def test_bad_state_does_not_block_queue(setup):
    """開けない局面は error として返り、後ろの局面は最後まで進む。"""
    dmcore, _, vocab, bundle, states = setup
    broken = json.loads(states[0])
    broken["cards"][0]["defn"] = "no-such-card"
    res, _ = play(dmcore, bundle, vocab, [json.dumps(broken), *states[:2]], 1)
    assert [r["game"] for r in res] == [0, 1, 2]
    assert "error" in res[0] and not any("error" in r for r in res[1:])
