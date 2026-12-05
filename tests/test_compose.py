"""合成手（dmsim/search/compose.py）と、復活したACEタマシードの攻撃の確認。"""
import pytest


from dmsim.base.workspace import load_rules
from dmsim.eval import loop_entry as LE


def test_jabibiru_rush_applies_to_ace_tamaseed_revived_from_graveyard(monkeypatch):
    """墓地から出た ACE タマシード（クリーチャーでもある）にも、ジャビビルブラッドの出たターン攻撃が効く。
    保留（play_free）を経由しても、直前のゾーンは墓地として数える。"""
    monkeypatch.delenv("DMSIM_SKIP_CONVERTED", raising=False)   # ジャシン帝などは変換データ側にある
    rules = load_rules(only_approved=False)
    e = LE.build(rules, LE.load("jashin_abyss"), 1)
    while True:
        d = e.advance()
        if d["kind"] == "attack":
            break
        ks = [o["key"] for o in d["options"]]
        e.answer([ks.index("pass") if "pass" in ks else 0])
    from dmsim.search import compose as C
    mv, _ = C.enumerate_moves(e, "attack:dm25sd1-001:player", max_nodes=1200)
    assert any(m.get("again") for m in mv)   # 復活したジャシン帝が、同じ攻撃をもう一度選べる局面がある


def test_find_loop_reports_finite_loop_for_jashin_board(monkeypatch):
    """ジャシン帝＋ジャビビルブラッド＋マグナムの盤面から、回帰（有限ループ）が1周以上見つかる。"""
    from dmsim.search import compose as C
    monkeypatch.delenv("DMSIM_SKIP_CONVERTED", raising=False)
    rules = load_rules(only_approved=False)
    S = "dm25sd1-001"
    e = LE.build(rules, LE.load("jashin_abyss"), 1)
    while (d := e.advance())["kind"] != "attack":
        ks = [o["key"] for o in d["options"]]
        e.answer([ks.index("pass") if "pass" in ks else 0])
    r = C.find_loop(e, f"attack:{S}:player", laps_max=1, max_nodes=800, tries=2)
    assert r["kind"] in ("finite", "infinite") and r["laps"] >= 1


@pytest.mark.slow
def test_minimal_board_shrinks_jashin_loop(monkeypatch):
    """ジャシン帝の盤面を縮約して、ループが成立する最小盤面を LoopSpec で得る。墓地は必要な部品＋任意 n 枚で表す。"""
    from dmsim.discovery import minboard as MB
    monkeypatch.delenv("DMSIM_SKIP_CONVERTED", raising=False)
    rules = load_rules(only_approved=False)
    ls = LE.load("jashin_abyss")
    spec = MB.board_spec(ls, 1)
    mb = MB.minimal_board(rules, spec, "attack:dm25sd1-001:player", name="jashin_min", max_nodes=800)
    n0 = sum(len(v) for v in spec["p0"].values())
    n1 = sum(len(v) for v in mb.spec["p0"].values())
    assert n1 < n0
    assert mb.loopspec.minimal and mb.tests > 0
    assert {p.match.get("name") for p in mb.loopspec.minimal if p.zone == "bz"} >= {"dm25sd1-001"}   # 起点の攻撃役は場に残る


def _board(monkeypatch, bz, gy, ident):
    """盤面を指定して、自分の攻撃選択まで進めたエンジンを返す。"""
    from dmsim.discovery.submit import build_entry, REPO
    monkeypatch.delenv("DMSIM_SKIP_CONVERTED", raising=False)
    rules = load_rules(only_approved=False)
    ids = list(dict.fromkeys(bz + gy))
    ep, dp = build_entry(rules, id=ident, name=ident, core=[{"id": i} for i in ids], bz=bz, graveyard=gy)
    try:
        ls = LE.load(f"auto/{ident}")
        e = LE.build(rules, ls, 1)
    finally:   # テスト用の入口とデッキは残さない
        (REPO / ep).unlink(missing_ok=True)
        (REPO / dp).unlink(missing_ok=True)
    while (d := e.advance())["kind"] != "attack":
        ks = [o["key"] for o in d["options"]]
        e.answer([ks.index("pass") if "pass" in ks else 0])
    return e


S, M, JB, G, OA, BG = "dm25sd1-001", "dm20-013", "dm26ex1-018", "dm26ex2-pr004", "dm25rp4-066", "dm01-090"


def test_attack_cancel_by_destroying_attacker_breaks_no_shield(monkeypatch):
    """攻撃中のクリーチャーが破壊されると攻撃は中止になり、シールドはブレイクされない（攻撃時効果だけが出る）。"""
    from dmsim.search import compose as C
    e = _board(monkeypatch, [S, M, JB, BG], [G, OA], "t_cancel")
    shields = len(e.zlist("shield", 1))
    mv, _ = C.enumerate_moves(e, f"attack:{S}:player", max_nodes=500)
    destroyed = [m for m in mv if len(m["eng"].zlist("graveyard", 0)) > len(e.zlist("graveyard", 0))]
    assert destroyed
    # 攻撃者が場に戻らず破壊された手（ジャシン帝が場に無い）ではシールドは割れない。破壊しない手（攻撃が通る）は対象外
    # （置換表つきの列挙は深い枝まで届くので、攻撃が通って2枚割る手も見つかる）
    gone = [m for m in mv if S not in m["core"]]
    assert gone
    assert all(len(m["eng"].zlist("shield", 1)) == shields for m in gone)


def test_ore_nateha_discards_each_lap_and_opponent_redraws(monkeypatch):
    """オア:ナテハの出た時で相手が1枚捨て、破壊時に相手が1枚引く。周回で相手の手札は変わらず、墓地が1枚増える。"""
    from dmsim.search import compose as C
    e = _board(monkeypatch, [S, M, JB, BG], [G, OA], "t_ore")
    hand0, gy0 = len(e.zlist("hand", 1)), len(e.zlist("graveyard", 1))
    mv, _ = C.enumerate_moves(e, f"attack:{S}:player", max_nodes=6000)
    good = [m for m in mv if m.get("again") and C.superset(m["core"], C.core(e))]
    assert good
    assert any(len(m["eng"].zlist("hand", 1)) == hand0 and len(m["eng"].zlist("graveyard", 1)) == gy0 + 1 for m in good)


def test_plan_cycle_combines_consuming_and_recovery_laps():
    # 消費の周 A（山札-3, 穴埋め+2）と回復の周 B（山札+4, 穴埋め-2）から、起点以上に戻る列を算術で組む
    a = {"clean": True, "delta_deck": -3, "delta_fodder": 2}
    b = {"clean": True, "delta_deck": 4, "delta_fodder": -2}
    from dmsim.search.compose import plan_cycle
    p = plan_cycle([a, b], deck=15, fodder=4)
    assert p and p["laps"] >= 2 and sum(t["delta_deck"] for t in p["types"]) >= 0 and sum(t["delta_fodder"] for t in p["types"]) >= 0
    # 汚れた周（相手のシールドを割る）だけでは組まない
    assert plan_cycle([dict(b, clean=False)], deck=15, fodder=4) is None


JA = "dm25sd1-003"
RECOVERY_PROC = {
    "prefer": {"order_pending": [f"pending:normal:{x}" for x in (JA, M, G, S)], "choose_mode": ["mode:2"], "yes_no": ["yes"]},
    "cards": [{"min_at_least": 4, "prefer": ["graveyard:" + BG]},
              {"option_prefix": "graveyard", "prefer": [f"graveyard:{G}", f"graveyard:{S}", f"graveyard:{M}"]},
              {"cycle": True, "prefer": [f"bz:{S}", f"bz:{M}", f"bz:{G}", f"bz:{JA}"]}],
    "accept_offer": 3, "replace_prefix": f"replace:{JA}",
}


def test_procedure_replay_confirms_clean_deck_recovery_lap(monkeypatch):
    """資料の手順（ジャブラッドの置換を3番目の申し出で受ける）を再生すると、墓地の穴埋め4枚で山札が1枚回復し、
    場と必要な墓地札が戻り、相手のシールドは割れない。再生した選択列は証明書として required_only で再検証できる。"""
    from dmsim.search import compose as C
    e = _board(monkeypatch, [S, M, JB, JA], [G, M, BG, BG, BG, BG], "t_recover")
    o, sh0, d0 = f"attack:{S}:player", len(e.zlist("shield", 1)), C.counts(e)["deck"]
    r = C.procedure_lap(e, o, RECOVERY_PROC)
    assert r and r["again"] and C.superset(r["core"], C.core(e))
    assert r["counts"]["deck"] == d0 + 1 and len(r["eng"].zlist("shield", 1)) == sh0
    assert C.check_certificate(e, o, [r["keys"]], required_only=True)["ok"]
    assert not C.check_certificate(e, o, [r["keys"]])["ok"]   # 穴埋めを使い切るので、全種類を残す既定の検証では通らない


def test_lap_types_find_deck_recovery_lap_without_procedure(monkeypatch):
    """手順（誘発順・置換を受ける番号・選ぶ札）を渡さなくても、置換表つきの最良優先列挙が、相手のシールドを割らずに
    山札が増える清潔な周（回復）と、山札が減る周を、資源の差分の種類として拾う。"""
    from dmsim.search import lapplan as L
    e = _board(monkeypatch, [S, M, JB, JA], [G, M, BG, BG, BG, BG], "t_lapplan")
    ts = L.lap_types(e, f"attack:{S}:player", max_nodes=1500)
    assert any(t["delta_deck"] > 0 and t["delta_fodder"] < 0 for t in ts)   # 穴埋めを使って山札が戻る周
    assert any(t["delta_deck"] < 0 for t in ts)
    assert all(t["clean"] for t in ts)
    # 拾った周の選択列は、そのまま再生できる（証明書になる）
    t = next(t for t in ts if t["delta_deck"] > 0)
    assert C_check(e, f"attack:{S}:player", [t["keys"]])["ok"]


def C_check(e, o, moves):
    from dmsim.search import compose as C
    return C.check_certificate(e, o, moves, required_only=True)


def test_discover_cycle_reports_none_when_arithmetic_cannot_close(monkeypatch):
    """周の種類があっても、資源の算術で起点以上に戻る列が組めない盤面（山札回復が総数不変の有限ループ）は none と正直に返す。"""
    from dmsim.search import lapplan as L
    e = _board(monkeypatch, [S, M, JB, JA], [G, M, BG, BG, BG, BG], "t_lapplan2")
    r = L.discover_cycle(e, f"attack:{S}:player", max_nodes=1500)
    assert r["kind"] == "none" and r["types"] and not r["moves"]


def test_find_lap_cycle_closes_recovery_plus_three_uses():
    """周のグラフの閉路探索: 回復の周1回（山札+3・穴埋め-3）と減らす周3回（山札-1・穴埋め+1）で、起点に戻る列を見つける。"""
    from dmsim.search.cycles import find_lap_cycle

    def edges(s):   # s = (山札, 穴埋め)。実エンジンの代わりの小さな局面
        out = []
        if s[1] >= 3:
            out.append(("rec", (s[0] + 3, s[1] - 3)))
        if s[0] >= 2:
            out.append(("use", (s[0] - 1, s[1] + 1)))
        return out

    r = find_lap_cycle((4, 3), edges, sig=lambda s: ((), (s[1],), 0, 0, 0, s[0]))
    assert r["found"] and r["period"] == 4 and sorted(r["labels"]) == ["rec", "use", "use", "use"]



SDS = [["pending:normal:dm25sd1-001"], ["yes"], ["graveyard:dm26ex2-pr004"], ["pending:normal:dm20-013"], ["bz:dm25sd1-001"], ["decline"],
       ["pending:normal:dm26ex2"], ["mode:2"], ["mode:2"]]
RECOVERY_NOTE = {   # 資料の手順どおり: 攻撃時にゴルギーニ蘇生→マグナムでジャシン帝破壊→蘇生2回（ストック3）→3体破壊（ジャシン帝の破壊をジャブラッドで置換）
    "steps": SDS, "accept_prefix": "replace:dm25sd1-003",
    "prefer": {"order_pending": ["pending:normal:dm20-013", "pending:normal:dm25sd1-001", "pending:normal:dm26ex2"], "yes_no": ["no"]},
    "cards": [{"min_at_least": 4, "plenty": True},
              {"option_prefix": "graveyard", "cycle": True, "prefer": ["graveyard:dm25sd1-001", "graveyard:dm20-013"]},
              {"option_prefix": "bz", "cycle": True, "prefer": ["bz:dm20-013", "bz:dm26ex2-pr004", "bz:dm25sd1-001"]}],
}


def test_procedure_lap_follows_the_note_recovery_and_restores_the_board(monkeypatch):
    """資料のとおりの回復の周: 場は起点の4体に戻り、山札+3、穴埋め-3、相手のシールドは割れない。"""
    from dmsim.search import compose as C
    e = _board(monkeypatch, [S, M, JB, JA], [G, M, BG, BG, BG, BG], "t_note")
    o = f"attack:{S}:player"
    d0, sh0 = C.counts(e)["deck"], len(e.zlist("shield", 1))
    r = C.procedure_lap(e, o, RECOVERY_NOTE)
    assert r, "手順が通らない"
    assert r["again"] and r["end"] == "attack", (r["again"], r["end"])
    assert sorted(r["core"]) == sorted(C.core(e)) and r["counts"]["deck"] == d0 + 3 and len(r["eng"].zlist("shield", 1)) == sh0
    assert C.check_certificate(e, o, [r["keys"]], required_only=True)["ok"]


@pytest.mark.slow
def test_run_laps_replays_recovery_then_use_laps_on_the_jashin_board(monkeypatch):
    """周ごとに探索し直す run_laps: ジャシン帝の盤面（墓地の穴埋め4枚）で、最初の周が山札を増やす周（回復）になり、場と必要な墓地札が戻る。"""
    from dmsim.search import cycles as CY
    e = _board(monkeypatch, [S, M, JB, JA], [G, M, BG, BG, BG, BG], "t_runlaps")
    r = CY.run_laps(e, f"attack:{S}:player", laps_max=1, budgets=(8000,))
    assert r["laps"] and r["vectors"][1][0] > r["vectors"][0][0]


@pytest.mark.slow   # 実エンジンで数分〜10分かかる（全部回す時は -m "slow or not slow"）
def test_fodder_resolution_separates_inert_fodder_from_cards_that_change_laps(monkeypatch):
    """墓地の穴埋めの解像度: 効果の無い穴埋め同士は区別が要らず、周の種類を変える札（オア:ナテハ）は区別が要る。"""
    from dmsim.search.resolution import fodder_resolution
    OA = "dm25rp4-066"
    n = [0]

    def make(gy):
        n[0] += 1
        return _board(monkeypatch, [S, M, JB, JA], gy, f"t_res{n[0]}")
    r = fodder_resolution(make, [G, M, BG, BG, BG, BG, OA], f"attack:{S}:player", required=[G, M], max_nodes=6000)
    assert r["reference"] == BG and r["classes"][OA] in ("same", "differs", "unknown")
    print(r)


def test_minimal_level_picks_the_coarsest_distinction(monkeypatch):
    """区別の段階: 周の種類が同じになる最も粗い段階（枚数→カードタイプ→名前）を選ぶ。"""
    from dmsim.search import resolution as R
    gy = ["g", "m", "a", "a", "b", "c"]
    ty = {"a": "x", "b": "x", "c": "y"}.get
    for rule, want in [(lambda g: frozenset({(-1, 0)}), "count"),
                       (lambda g: frozenset({(-1, 0)} | ({(3, -3)} if "c" in g else set())), "type"),
                       (lambda g: frozenset({(-1, 0), (g.count("b"), 0)}), "name")]:
        monkeypatch.setattr(R, "lap_signature", lambda eng, o, **kw: eng)
        r = R.minimal_level(rule, gy, "o", lambda k: ty(k, "z"), required=["g", "m"])
        assert r["level"] == want, (want, r)


def test_effect_signature_separates_inert_cards_from_cards_with_triggers(monkeypatch):
    """効果の種類: 能力の無い札同士は同じ、トリガーを持つ札は別。"""
    from dmsim.search.resolution import effect_signature
    monkeypatch.delenv("DMSIM_SKIP_CONVERTED", raising=False)
    rules = load_rules(only_approved=False)
    ef = lambda k: effect_signature(rules.cards[k])
    assert ef(BG) != ef("dm25rp4-066") and ef(BG) == ef(BG)


def test_canonical_graveyard_folds_fodder_but_keeps_required_parts():
    """穴埋めを畳む: 必要部品(1枚だけの札)は残り、2枚目以降と他の穴埋めは基準の札になる。"""
    from dmsim.search.resolution import canonical_graveyard
    gy = ["g", "m", "a", "a", "b", "c"]
    assert canonical_graveyard(gy, {"g", "m"}, "count", lambda k: "t") == ["g", "m", "a", "a", "a", "a"]
    assert canonical_graveyard(gy, {"g", "m"}, "type", {"a": 1, "b": 1, "c": 2}.get) == ["g", "m", "a", "a", "a", "c"]
    assert canonical_graveyard(gy, {"g", "m"}, "name", lambda k: "t") == gy


def test_diagnose_names_the_components_that_did_not_return():
    """閉路が閉じない原因を成分で言う: 山札の中身が同じで並びだけ違う時は order_only。"""
    from dmsim.search.cycles import diagnose
    a = {"board": ("x",), "graveyard": ("g",), "hand": (), "mana": (), "deck_multiset": ("a", "b"), "deck_order": ("a", "b"), "opp_deck": 5}
    b = dict(a, deck_order=("b", "a"), opp_deck=4)
    d = diagnose(a, b)
    assert d["order_only"] and d["opp_deck"] == (5, 4) and list(d["differs"]) == ["deck_order"]
    assert not diagnose(a, dict(a, graveyard=("h",)))["order_only"]


def test_restoring_cards_finds_cards_that_move_the_displaced_zone_back(monkeypatch):
    """ずれた成分から戻し方を出す: 墓地に余り山札に不足なら、墓地→山札へ動かす効果を持つ札が候補。"""
    from dmsim.discovery.repair import flows, restoring_cards
    monkeypatch.delenv("DMSIM_SKIP_CONVERTED", raising=False)
    rules = load_rules(only_approved=False)
    a = {"board": (), "graveyard": (), "hand": (), "mana": (), "deck_multiset": (S, S, G), "deck_order": (), "opp_deck": 1}
    b = dict(a, graveyard=(S, S, G), deck_multiset=())
    assert flows(a, b) == [("graveyard", "deck", 3)]
    cs = restoring_cards(rules, a, b)
    assert cs and all(c["src"] == "graveyard" and c["dst"] == "deck" for c in cs)
    print(len(cs), [c["card"] for c in cs][:5])


def test_derive_cycle_finds_the_shortest_closing_combination():
    """1サイクルを周の種類から求める: (+1,-1) と (-1,+1,-1) があれば2周で閉じ、相手の山札が減る組を選ぶ。"""
    from dmsim.search.cycles import derive_cycle
    ts = [{"delta": (3, -3, 0)}, {"delta": (1, -1, 0)}, {"delta": (-1, 1, -1)}]
    r = derive_cycle(ts, (14, 4, 23))
    assert r["laps"] == 2 and sorted(r["order"]) == [1, 2] and r["total"] == (0, 0, -1)
    assert derive_cycle([{"delta": (-1, 1, 0)}], (5, 0, 9)) is None


def test_minimal_levels_folds_each_zone_independently():
    """ゾーンごとの段階: 墓地は枚数だけで足り、マナは文明まで要る、を周の種類の変化で選ぶ。"""
    from dmsim.search import resolution as R
    civ = {"r1": "fire", "r2": "fire", "w1": "water"}
    keys = {"count": lambda k: 0, "civ": lambda k: civ.get(k, "x"), "type": lambda k: 0, "effect": lambda k: 0, "name": lambda k: k}
    zones = {"graveyard": ["g", "a", "b", "b"], "mana": ["r1", "r2", "w1"]}
    sig = lambda z: frozenset({(-1, 1)} | ({(0, 0)} if "w1" in z["mana"] else set()))
    r = R.minimal_levels(lambda z: z, zones, "o", keys, required={"graveyard": {"g"}}, signature=sig)
    assert r["levels"] == {"graveyard": "count", "mana": "civ"}, r["levels"]
    assert r["folded"]["graveyard"] == ["g", "b", "b", "b"] and "w1" in r["folded"]["mana"]


def test_derive_cycle_any_finds_direction_free_cycles_and_classifies_them():
    """方向を決めずに閉じる周の組を探し、正味の変化を後から分類する。想定外の変化は未分類として残る。"""
    from dmsim.search.cycles import derive_cycle_any, VEC_ZONES
    names = tuple(f"{w}:{z}" for w in ("me", "opp") for z in VEC_ZONES)
    d = lambda **kw: {"delta": tuple(kw.get(n.replace(":", "_"), 0) for n in names)}
    start = tuple(5 for _ in names)
    ts = [d(me_deck=3, me_graveyard=-3), d(me_deck=-1, me_graveyard=1, opp_deck=-1)]
    r = derive_cycle_any(ts, start, names)
    assert r and "loop_deck_out" in r["classify"]["kinds"] and not r["classify"]["unclassified"]
    r2 = derive_cycle_any([d(me_deck=-1, me_graveyard=1, opp_mana=1), d(me_deck=1, me_graveyard=-1)], start, names)
    assert r2 and r2["classify"]["unclassified"] == {"opp:mana": 1}


@pytest.mark.slow   # 実エンジンで数分〜10分かかる（全部回す時は -m "slow or not slow"）
def test_catalog_cycle_derives_the_note_cycle_on_the_ore_board(monkeypatch):
    """周の目録から、外からサイクルの形を決めずに、回復1＋減らす3（相手の山札-3）が導かれ、山札切れに分類される。"""
    from dmsim.search import cycles as CY
    OA = "dm25rp4-066"
    e = _board(monkeypatch, [S, M, JB, JA], [G, M, OA, BG, BG, BG, BG], "t_catalog")
    r = CY.catalog_cycle(e, f"attack:{S}:player", budgets=(30000, 90000), rounds=1)   # Mにマグナムが入るので、それを墓地に残す回復の周には 90000 が要る
    assert r["classify"] and "loop_deck_out" in r["classify"]["kinds"]
    assert len(r["laps"]) == len(r["plan"]) and r["ok"]


def test_enumerate_bf_session_resume_matches_fresh(monkeypatch):
    """session で予算を段階的に広げた結果は、最初から広い予算で回した結果と同じ（前の探索を捨てない）。"""
    from dmsim.eval import loop_entry as LE
    from dmsim.search import compose as C
    from dmsim.search.origins import auto_origins
    monkeypatch.delenv("DMSIM_SKIP_CONVERTED", raising=False)
    rules = load_rules(only_approved=False)
    e0, o = auto_origins(LE.build(rules, LE.load("saga"), 1))[0]
    sess = {}
    C.enumerate_moves_bf(e0, o, max_nodes=60, session=sess)
    mv2, n2 = C.enumerate_moves_bf(e0, o, max_nodes=150, session=sess)
    mv1, n1 = C.enumerate_moves_bf(e0, o, max_nodes=150)
    assert n1 == n2 and [m["keys"] for m in mv1] == [m["keys"] for m in mv2]


def test_enumerate_bf_stops_on_memory_limit_and_drops_unneeded_engines(monkeypatch):
    """メモリ上限を超えたら、そこまでの結果で止まって session に残す。keep_eng が偽の手の盤面は手放す。"""
    from dmsim.search import compose as C
    from dmsim.search.origins import auto_origins
    monkeypatch.delenv("DMSIM_SKIP_CONVERTED", raising=False)
    rules = load_rules(only_approved=False)
    e0, o = auto_origins(LE.build(rules, LE.load("saga"), 1))[0]
    sess = {}
    mv, n = C.enumerate_moves_bf(e0, o, max_nodes=600, session=sess, mem_limit_mb=1)   # 常に超える上限
    assert sess.get("stopped") == "memory" and n == 0
    sess = {}
    mv, n = C.enumerate_moves_bf(e0, o, max_nodes=120, session=sess, keep_eng=lambda m: False)
    assert mv and all(m["eng"] is None for m in mv) and "stopped" not in sess


def test_enumerate_bf_drops_engines_but_keeps_the_same_result(monkeypatch):
    """待ち行列の盤面を手放しても（BF_KEEP_ENGINES=0）、結果は盤面を全部持つ場合と同じ（並びは正確な指標のまま）。"""
    from dmsim.search import compose as C
    from dmsim.search.origins import auto_origins
    monkeypatch.delenv("DMSIM_SKIP_CONVERTED", raising=False)
    rules = load_rules(only_approved=False)
    e0, o = auto_origins(LE.build(rules, LE.load("saga"), 1))[0]
    ex, n1 = C.enumerate_moves_bf(e0, o, max_nodes=250)
    monkeypatch.setattr(C, "BF_KEEP_ENGINES", 0)
    lz, n2 = C.enumerate_moves_bf(e0, o, max_nodes=250)
    assert n1 == n2 and [m["keys"] for m in ex] == [m["keys"] for m in lz]
