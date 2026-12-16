"""評価の窓口 run_eval（S4、ロードマップ P0-2）。

S5 発見・S6 学習改善・tools は eval の内部（harness・fair_runner・infolevel の登録）を直接呼ばずにここを通す。
    run_eval(候補, 評価設定, 局数) -> EvalResult
中身は eval.harness.run_eval の薄い包み。採否に使う値（win_rate・reach 系）は FAIR のセルからだけ出す。
CHEAT を levels に入れても上限値として report に載るだけ。V（評価関数）は順位づけ補助で、ここでは足切りに使わない。
"""
from __future__ import annotations

import os
import sys
import time

from dataclasses import dataclass
from typing import Any, Callable, Sequence

from ..play_api import InfoLevel, global_turns
from . import lockcheck  # noqa: F401  （import 時に play_game の既定のロック判定役 lock_probe を登録する）

from ..base.api_version import API_VERSION  # noqa: E402,F401


@dataclass(frozen=True)
class Candidate:
    """評価する候補。デッキ（必須）と、あればコンボ名・開始局面の spec。"""
    deck: tuple[str, ...]
    name: str = "d"
    combo: str | None = None
    start_spec: dict | None = None         # dmsim.engine.scenario.build の spec（各シードでその局面から始める）
    version: int = API_VERSION


@dataclass(frozen=True)
class EvalSettings:
    """評価設定（不変）。項目は eval.harness.EvalConfig と同じ意味。"""
    opp_deck: tuple[str, ...]
    levels: tuple[InfoLevel, ...] = (InfoLevel.FAIR,)
    max_turn: int = 4
    target_turn: int | None = None         # T内勝率の T（None なら max_turn）
    base_budget: int = 200
    budget_mults: tuple[float, ...] = (1.0,)
    first: str = "both"
    n_det: int = 8                         # FAIR の決定化数
    lookahead: int = 0                     # FAIR の複数ターン探索
    register_fair: bool = False            # True: 既定の FAIR 探索を (n_det, fair_lookahead) で登録し直してから回す（従来の fair_runner.register と同じ）
    fair_lookahead: int | None = None      # 登録する FAIR 探索の複数ターン予算（None なら lookahead）。progress 側の lookahead と別に決める従来の呼び方用
    progress: Any = None                   # eval.progress.ProgressSpec（段階指標＝到達層）
    value_fn: Callable | None = None
    opps: dict | None = None               # 名前 -> OppModel|None
    level_mult: dict | None = None
    match_nodes: bool = False
    explog: Any = None
    known_combos: dict | None = None
    route: str | None = None               # 経路名(data/loops/route/)。value_fn が無ければ経路の段の点を葉の評価にする（progress 指定時のみ効く、harness と同じ）
    route_entry: str | None = None         # route が無い時、この入口×デッキの自動経路を default_route で引く（無ければ route_factory で作る）
    route_factory: Callable | None = None  # S5 が注入する経路の工場(rules, entry, deck)->名前。S4 は S5 を import しない
    route_opts: dict | None = None         # make_value_fn の切り替え（mult / partial / elsewhere / away）
    version: int = API_VERSION


@dataclass
class EvalResult:
    """評価結果。出せない項目は None（reproducibility・cost_perf・exec_layer は現状未接続）。"""
    win_rate: float | None                 # FAIR の T内勝率（自分の target_turn ターン目までに勝った割合）
    win_rate_ci95: list | None
    win_rate_by_turn: dict                 # FAIR: {ターン: 率}
    reproducibility: float | None          # 再現性確率（未接続: None）
    cost_perf: float | None                # コスト対パフォーマンス（未接続: None。eval.cost_perf は探索の順位づけ項）
    reach_layer: dict | None               # 到達層: progress 指定時の {board_turn/cards_turn: 到達率}
    exec_layer: dict | None                # 実行層（未接続: None。tools/reach_table 等が別に測る）
    games: int
    per_game: list                         # FAIR: [[seed, 先後, キルターン|None], ...]
    per_game_progress: list
    report: dict                           # harness.run_eval の生の報告（CHEAT の上限値を含む）
    cell_key: str | None
    version: int = API_VERSION


def _seeds(games) -> list[int]:
    if isinstance(games, int):
        return list(range(1, games + 1))
    return list(games)


def run_eval(rules, cand: Candidate, settings: EvalSettings, games: int | Sequence[int]) -> EvalResult:
    """候補を評価する。games は局数（シード 1..n）またはシードの並び（先後 both なら局数はその2倍）。"""
    from . import fair_runner
    from .harness import EvalConfig, cell_key
    from .harness import run_eval as _harness_run
    if settings.register_fair:
        fair_runner.register(settings.n_det, settings.lookahead if settings.fair_lookahead is None else settings.fair_lookahead)
    value_fn = settings.value_fn
    if value_fn is None and (settings.route or settings.route_entry):   # デッキ全体の評価にも経路をつなぐ（measure_assembly と同じ引き方）
        from .scorecard import default_route
        from ..search.api import route_goal as RG
        rname = settings.route or default_route(rules, settings.route_entry, cand.deck, settings.route_factory)
        if rname:
            value_fn = RG.make_value_fn(RG.load(rname), **RG.value_kwargs(settings.route_opts))
    kw: dict = {}
    for k in ("opps", "level_mult", "known_combos"):
        v = getattr(settings, k)
        if v is not None:
            kw[k] = v
    cfg = EvalConfig(decks={cand.name: list(cand.deck)}, opp_deck=list(settings.opp_deck), seeds=_seeds(games),
                     levels=tuple(settings.levels), budget_mults=tuple(settings.budget_mults), base_budget=settings.base_budget,
                     max_turn=settings.max_turn, first=settings.first, start_spec=cand.start_spec, progress=settings.progress,
                     match_nodes=settings.match_nodes, lookahead=settings.lookahead, n_det=settings.n_det,
                     value_fn=value_fn, explog=settings.explog, **kw)
    report = _harness_run(rules, cfg)
    key = cell_key(cand.name, InfoLevel.FAIR, settings.budget_mults[0]) if InfoLevel.FAIR in tuple(map(InfoLevel, settings.levels)) else None
    cell = report["cells"].get(key) if key else None
    if cell is None:
        return EvalResult(None, None, {}, None, None, None, None, 0, [], [], report, None)
    T = settings.target_turn or settings.max_turn
    kbt = cell.get("kill_rate_by_turn", {})
    kr = kbt.get(T)
    reach = None
    if "progress" in cell:
        reach = {k: cell["progress"][k]["reach_rate"] for k in ("board_turn", "cards_turn")}
    return EvalResult(win_rate=kr["rate"] if kr else None, win_rate_ci95=kr["ci95"] if kr else None,
                      win_rate_by_turn={t: v["rate"] for t, v in kbt.items()},
                      reproducibility=None, cost_perf=None, reach_layer=reach, exec_layer=None,
                      games=cell.get("games", len(cell["per_game"])), per_game=cell["per_game"], per_game_progress=cell.get("per_game_progress", []),
                      report=report, cell_key=key)


@dataclass(frozen=True)
class MeasureSettings:
    """入口からの測定（measure_assembly / measure_deck）の条件を1つにまとめたもの。結果にも同じ辞書（as_dict）を残すので、
    条件のばらつき・後付けの basis 記録をここへ寄せる。個別の引数も従来どおり使える（settings があればそちらが優先）。"""
    max_turn: int = 4
    budget: int = 200
    n_det: int = 8
    opp_level: int = 1
    route_opts: dict | None = None
    workers: int | None = None
    entry_search: dict | None = None   # 入口到達を公平な多ターン探索(fair_reach)で測る設定(例 {} は既定: 幅60・決定化3)。None は従来のターン内探索

    def as_dict(self) -> dict:
        return {"max_turn": self.max_turn, "budget": self.budget, "n_det": self.n_det, "opp_level": self.opp_level,
                "route_opts": dict(self.route_opts) if self.route_opts else None, "entry_search": self.entry_search}

    def kwargs(self) -> dict:
        """measure_assembly へ渡す引数。"""
        kw = {"max_turn": self.max_turn, "budget": self.budget, "n_det": self.n_det, "opp_level": self.opp_level}
        if self.route_opts is not None:
            kw["route_opts"] = dict(self.route_opts)
        if self.workers is not None:
            kw["workers"] = self.workers
        if self.entry_search is not None:
            kw["entry_search"] = dict(self.entry_search)
        return kw


def measure_assembly(rules, entry: str, deck, seeds, *, max_turn: int = 6, budget: int = 200, n_det: int = 8,
                     route: str | None = None, route_log: str | None = None, route_opts: dict | None = None,
                     workers: int | None = None, opp_level: int = 0, route_factory=None, settings: MeasureSettings | None = None, entry_search: dict | None = None) -> list[dict]:
    """「揃う」と入口到達の測定の窓口（eval.assemble.run_one の薄い包み、通常開幕・FAIR）。デッキ構築（S5）がここを通す。
    戻り値は局ごとの {seed, cards_turn（使えるゾーンだけで数える）, cards_turn_any（旧い数え方）, entry_turn, stage_turn,
    stage2, via, kill, beat, win_turn, kind}（未到達は None）。route / route_log / route_opts は assemble.run_one と同じ。"""
    if settings is not None:   # 条件を1つにまとめた指定が優先
        k = settings.kwargs()
        max_turn, budget, n_det, opp_level = k["max_turn"], k["budget"], k["n_det"], k["opp_level"]
        route_opts = k.get("route_opts", route_opts)
        workers = k.get("workers", workers)
        entry_search = k.get("entry_search", entry_search)
    from . import assemble
    from . import loop_entry as L
    ls = L.load(entry) if isinstance(entry, str) else entry    # LoopSpec をそのまま渡してもよい（ファイルに無い入口、2026-11-14）
    from ..base.parallel import map_ordered
    if route is None and route_log is None and isinstance(entry, str):   # 経路の指定が無ければ、書き出し済みの自動経路（経路帳が選んだもの）を既定で使う
        from .scorecard import default_route
        from ..search.api import route_goal as RG
        route = default_route(rules, entry, deck, route_factory)   # 無ければ route_factory（S5 が注入）で作る
        if route and route_opts is None:
            route_opts = RG.route_opts()

    def one(s):
        r = assemble.run_one(rules, ls, s, deck=list(deck), max_turn=max_turn, budget=budget, n_det=n_det,
                             route=route, route_log=route_log, route_opts=route_opts, opp_level=opp_level, entry_search=entry_search)
        v = r["verdict"].stage2
        return ({"seed": s, "cards_turn": r["cards_turn"], "cards_turn_any": r["cards_turn_any"], "entry_turn": r["entry_turn"],
                    "stage_turn": r["stage_turn"], "stage2": v.ok, "via": v.via, "kill": v.kill, "beat": v.beat_win,
                    "win_turn": v.win_turn, "kind": r["res"].kind, "error": r["res"].error,
                    "my_keys": r.get("my_keys"), "end_mana": r.get("end_mana")})
    return map_ordered(one, seeds, workers)   # workers（既定 DMSIM_WORKERS=1）> 1 なら局ごとにプロセス並列（結果は逐次と同じ並び）


# ---- 開幕からの通しキル率（2026-12-15 監査 API-1。ターンはすべて「自分のターン」で数える） ----
def _supply_ids(rules, deck) -> set:
    """デッキの中で、自分の山札から引く・墓地へ落とす効果を持つ札の定義ID（効果データの形だけで判定。札名の決め打ちなし）。
    discovery.rebuild_supply.supply_kind と同じ数え方の draw/mill だけ（層の都合でここに小さく持つ）。"""
    def walk(n):
        if isinstance(n, dict):
            if "op" in n:
                yield n
            for v in n.values():
                yield from walk(v)
        elif isinstance(n, (list, tuple)):
            for v in n:
                yield from walk(v)
    out = set()
    for cid in set(deck):
        card = rules.cards.get(cid)
        abil = (card.get("abilities", []) if isinstance(card, dict) else getattr(card, "abilities", [])) if card is not None else []
        parts = [abil or []] + [[getattr(f, "abilities", None) or [], getattr(f, "spell", None) or []] for f in (getattr(card, "faces", None) or [])]
        for e in walk(parts):
            sel = e.get("select") if isinstance(e.get("select"), dict) else {}
            if (e.get("op") == "draw" and e.get("owner", "you") != "opp") or \
               (e.get("op") == "move" and sel.get("zone") == "deck" and sel.get("owner", "you") == "you" and e.get("to") in ("graveyard", "hand")):
                out.add(cid)
                break
    return out


def _own_plays(eng) -> list:
    """自分(0)がメインフェイズで打った手（play・hyper 等）の列 [自分のターン, key]。log の記録順から、ターンの区切りはチャージの選択で数える。"""
    from ..search.api import own_turn
    out, t = [], 0
    first = eng.s.first_player == 0 if hasattr(eng.s, "first_player") else True
    for x in eng.log:
        if x.get("p") != 0:
            continue
        if x.get("kind") == "charge":
            t += 1
        if x.get("kind") == "main":
            k = (x.get("keys") or [""])[0]
            if k != "pass":
                out.append([t, k])
    return out


def _where_all(eng, defn: str) -> dict:
    """自分(0)の札 defn の枚数を、ゾーンごとに数える（届かない局の診断: 引けていない＝deck/shield、使えない所に置いた＝mana 等）。"""
    out: dict = {}
    for z in ("hand", "mana", "graveyard", "bz", "deck", "shield"):
        n = sum(1 for c in eng.zlist(z, 0) if eng.s.cards[c].defn == defn)
        if n:
            out[z] = n
    return out


def _reach_end(eng, goal, labels) -> dict:
    """届かなかった局の止まった局面の要約: 自分のターン・各領域の枚数と、入口ごとの足りない条件（名前・領域・あと何枚）。"""
    from ..search.api import own_turn
    from . import loop_entry as L
    out = {"own_turn": own_turn(eng, 0), **{z: len(eng.zlist(z, 0)) for z in ("hand", "mana", "graveyard", "bz", "deck")}, "goals": {}}
    for lab, g in zip(labels, getattr(goal, "goals", [])):
        miss = [{"zone": p.zone or "/".join(p.zones), "match": p.match.get("name") or p.match, "need": p.n, "have": L.count(eng, p),
                 "where": _where_all(eng, p.match.get("name")) if isinstance(p.match.get("name"), str) else None}
                for p in getattr(g, "preds", []) if not g._ok(L.count(eng, p), p)]
        out["goals"][lab] = {"fraction": round(g.fraction(eng), 3), "missing": miss}
    return out


def measure_kill(rules, deck, entries, seeds, *, info: str = "cheat", opp_level: int = 1, max_own_turn: int = 4, width: int = 300,
                 target: str = "m", finish: str | None = None, origin: str = "opening", budget: int = 6000, m_alts: int = 8, settled: bool = True, win_deck_progress: bool = False, trace: int = 0, lap_hint: bool = False, loop_more: bool = False, want_core: bool = False, keep_shape: bool = False, shape_goal: bool = False, supply_first: bool = False, dig_goal: float = 0.0, live_cert: bool = False, win_scripts: list | None = None, certs: dict | None = None, ref_seeds=range(1, 6), n_det: int = 1, fair_opts: dict | None = None,
                 workers: int | None = None, save: str | None = None, seconds: float | None = None, resume: bool = True, count_only: bool = False,
                 start_moves: int = 0, start_soft: float = 0.0) -> dict:
    """通常の開幕から、同じ局で自分の max_own_turn ターン以内に勝つ率（通しキル率）を局ごとに測る。到達×勝ち切りの積ではない。
    entries: 入口名（または LoopSpec）の並び。どれかの M に届いた局は、届いた入口の手順（証明書と台本）で M から続けて勝ち切りを測る。
    info: "cheat"（山札の真の順を見る探索。デッキの上限）か "fair"（山札を見ない決定化探索）。target: "m"（M を経由）か "win"（M を経由せず勝ちを直接目標、cheat のみ）。
    相手は resistance(opp_level)（盾にトリガー）。台本は ref_seeds の基準局で記録するので、seeds と重ねない。
    戻り: {"rows": [{seed, first, m_turn, m_variant, win_turn, late_win_turn, cause}], "basis": {...}, "summary": {...}, "path": 保存先}。
    finish: M に着いた後の段（既定 None = info が cheat なら direct、fair なら fair）。"script"=手順実行器（証明書と台本、探索しない）、"direct"=台本なしで勝ちを直接探す（山札可視の探索 play_cheat、budget）、"fair"=同じく公平探索 fair_game（山札を見ない）。
    origin: 起点。"opening"=通常の開幕（通し）、"entry_board"=入口の手作り盤面（旧 combine / winboard.measure_direct と同じ起点。比較・診断用で、3〜4Tキル率ではない）。
    m_alts: 山札可視(info=cheat)の到達で、M を満たす局面を同じ層から早いターン順に最大この数だけ集め、方式ごとに勝てた最初の局面から続ける（既定8。サガ直接探索 13→24(4個)→29(12個)/100、勝てない到達局の大半は M が4T目で残りターン0だったため）。
    seconds: 局を測る時間の予算（証明書・台本の準備を終えてから数える）。尽きたら、まだ始めていない局は測らない（始めた局は最後まで測るので、超過は最大で1局ぶん）。測り終えた局だけが rows に入り、戻りの partial に残りの seed を持つ。
    count_only: True なら測らず、保存済みの局数と未測定の局数 {done, pending, basis_hash} だけ返す（測る順を決めるため）。
    start_moves: 0（既定、無効）以外なら、M の到達に「同じターンのうちに証明書の起点まで進み、最初の start_moves 手（負なら最初の周の全部）を打てる」を足す
    （次の手を打てる余力、2026-12-16。eval.goal.entry_goals）。start_soft>0 なら判定には足さず、打てない局面の導きの点だけを (1-start_soft) 倍する。
    resume: save があり同じ条件(basis_hash)のファイルが既にあれば、その局は測り直さず続きから測る。
    cause: won / no_reach / no_script / 手順実行器の cause（loop_replay・win_step・need_card・opp・over_turn…）。save を渡すと data/results/<save>-<basis_hash>.jsonl に保存する。"""
    from ..base.parallel import map_ordered
    from ..engine import Engine
    from ..search.api import fair_reach, own_turn, reach_target, resistance
    from . import executor as X
    from . import goal as G
    from . import results as R
    if finish is None:   # 既定: 情報水準に合わせて直接探索（cheat=山札可視 / fair=公平）。手順実行器より同じ局で同等以上だった（2026-12-15、サガ12%対0%・user2 2%対0%・他は同値）
        finish = "direct" if info == "cheat" else "fair"
    finishes = [finish] if isinstance(finish, str) else list(finish)   # 複数なら、同じ到達局面から各方式で続けて比べる（到達は1回だけ。先頭の方式が行の主値）
    seeds = list(seeds)
    if set(seeds) & set(ref_seeds) and target == "m" and any(f in ("script", "hybrid") for f in finishes):
        raise ValueError("seeds が台本の基準局 ref_seeds と重なっている（台本を作った局で測ってはいけない）")
    if target == "win" and info != "cheat":
        raise ValueError("target='win' は info='cheat' のみ")
    if not finishes or any(f not in ("script", "direct", "fair", "hybrid") for f in finishes) or origin not in ("opening", "entry_board"):
        raise ValueError("finish は script|direct|fair|hybrid（または、その並び）、origin は opening|entry_board")
    deck = list(deck)
    certs = certs or {}
    lss, goal, procs, labels = [], G.WinGoal(deck_progress=win_deck_progress), [], []
    if target == "m":
        labels = [x if isinstance(x, str) else x.name for x in entries]
    # 条件(basis)と保存済みの局は、重い準備(証明書・台本)より先に決める（count_only で未測定の局数だけ先に知れる）
    basis = {"kind": "measure_kill", "deck": sorted(deck), "entries": labels, "target": target, "finish": finishes if len(finishes) > 1 else finishes[0], "origin": origin, "settled": settled, "budget": budget if any(f in ("direct", "fair", "hybrid") for f in finishes) else None, "info": info, "opp_level": opp_level,
             "max_own_turn": max_own_turn, "width": width if info == "cheat" else None, "n_det": n_det if info == "fair" else None,
             "code": R.code_stamp(), "ref_seeds": list(ref_seeds) if target == "m" else [], "seeds": [seeds[0], seeds[-1], len(seeds)] if seeds else []}
    if target == "m" and start_moves:   # 既定（無効）の時は basis に入れない（従来の保存と同じ basis_hash のまま続きから測れる）
        basis["start_moves"] = start_moves
        if start_soft:
            basis["start_soft"] = start_soft
    if info == "fair" and fair_opts:   # 到達探索の設定を変えた測定は別の基準（既定のままなら従来と同じ指紋。続きからの測定で混ざらないように）
        basis["fair_opts"] = dict(sorted(fair_opts.items()))
    for k_, v_ in (("lap_hint", lap_hint), ("loop_more", loop_more), ("want_core", want_core), ("win_scripts", len(win_scripts or []))):   # 実験の切り替えも、入れた時だけ基準に入れる
        if v_:
            basis[k_] = True
    basis["deck"] = __import__("hashlib").md5(",".join(basis["deck"]).encode()).hexdigest()[:10]   # 山札は並びを問わない指紋で残す
    bh = R.basis_hash(basis)
    done: dict[int, dict] = {}
    if save and resume:   # 同じ条件の保存済みの局は測り直さない（途中で止まっても続きから測れる）
        old = R.RESULTS_DIR / f"{save}-{bh}.jsonl"
        if old.exists():
            done = {r["seed"]: {k: v for k, v in r.items() if k not in ("type", "basis_hash")} for r in R.load_run(old)[1]}
    if count_only:
        return {"done": sum(sd in done for sd in seeds), "pending": sum(sd not in done for sd in seeds), "basis_hash": bh}
    if target == "m":
        lss, goal = G.entry_goals(entries, start_moves=start_moves, certs=certs, soft=start_soft)
        for ls in (lss if (lap_hint or any(f in ("script", "hybrid") for f in finishes)) else []):   # 入口ごとに証明書と台本を1回だけ作る（M からの手順はデッキに依らない）
            cert = certs.get(labels[len(procs)]) or X.find_certificate(rules, ls)   # certs は入口名 → 登録簿の証明書
            scripts = X.build_scripts(rules, ls, cert, ref_seeds, max_turn=max_own_turn, opp_level=opp_level)[0] if cert else []
            procs.append((cert, scripts or None))
    opp, odeck = resistance(opp_level)

    def run_finish(f, eng, i, first, t, sd):
        """M に着いた局面 eng から方式 f で勝ち切る。戻り: {win_turn, late_win_turn, cause, ...}（win_turn は自分の max_own_turn 以内の勝ちだけ）。
        script=手順実行器（探索しない）/ direct=山札可視の直接探索 / fair=公平探索 / hybrid=手順実行器で進め、外れたら（または手順が尽きたら）そこから公平探索。"""
        out_ = {"win_turn": None, "late_win_turn": None, "cause": None}
        if f in ("direct", "fair"):
            from ..play_api import play_cheat
            from ..search.api import fair_game
            from .lockcheck import lock_probe
            fp_ = 0 if first else 1
            if f == "fair":   # 山札・盾を見ない公平探索で勝ち切る（完全に公平な通し: reach も info="fair" で）
                from ..search.api import set_route_want
                _old = None
                starts = None
                if lap_hint:   # 証明書の周を先に回してから公平探索に渡す。周の札が全部デッキにある証明書だけ使う（入口が別デッキ用の証明書を持つことがある）
                    import re as _re
                    ids = set(deck)
                    for q, (c_, _sc) in enumerate(procs):
                        toks = {t for kk in (c_ or {}).get("moves", [[]])[-1:] for st in kk for w in st[1] for t in _re.split(r"[:,]", w) if t in rules.cards}
                        if os.environ.get("DMSIM_DBG_EXEC"):
                            print("LAPCAND", q, bool(c_), sorted(toks - ids)[:5], file=sys.stderr)
                        if c_ and c_.get("moves") and toks <= ids:
                            # 捨てる札の近似を2通り（中核の札を先に捨てて連鎖を伸ばす／中核の札を手札に残す）試し、どちらかで勝てば勝ち
                            starts = [X.cert_laps(eng, {**c_, "origin": X.origin_key(c_["origin"])}, roles=(X._core_ids(lss[q]), set(rules.cards), kc)) for kc in (False, True)]
                            starts = [x for x in starts if x[1] > 0]   # 1周も回らなかった試行は省く（同じ局面からの公平探索のやり直しになり、あり・なしの比較が水増しされる）
                            break
                    else:
                        starts = None
                    if live_cert and not any(n_ for _s, n_ in (starts or [])):   # 入口の証明書で周が回らない: 今の局面から周を作り直す（山札は決定化した複製で探す）
                        lc = X.find_certificate_live(eng, seed=sd)
                        out_["live_cert"] = bool(lc)
                        if lc:
                            starts = (starts or []) + [X.cert_laps(eng, {**lc, "origin": X.origin_key(lc["origin"])}, roles=(X._core_ids(lss[0]), set(rules.cards), kc)) for kc in (False, True)]
                if win_scripts:   # 山札可視で勝てた局の M 以後の手順（台本）を役割で当てはめる。台本選びは決定化した複製の上だけで行い（本当の山札は見ない）、本番は選んだ1本を1回だけ試す
                    from ..search.api import determinized_copy
                    rl = (X._core_ids(lss[i]), set(rules.cards), False)
                    lib = [tr for s_, tr in win_scripts if s_ != sd]   # 同じ局の台本は使わない（その局の山札の並びを知っていることになる）
                    best, bsc = None, -1.0
                    for q, tr in enumerate(lib):
                        sc = 0.0
                        for k_ in range(3):
                            de = determinized_copy(eng, 0, sd * 31 + k_)
                            ce, dn, tot = X.script_replay(de, tr, rl)
                            sc += (dn / max(1, tot)) + (2.0 if (ce.s.result or {}).get("winner") == 0 else 0.0)
                        if sc > bsc:
                            best, bsc = q, sc
                    if best is not None:
                        ce, dn, tot = X.script_replay(eng, lib[best], rl)
                        starts = [(ce, dn)]
                        out_["script"] = [best, dn, tot, round(bsc / 3, 2)]
                if want_core:   # 入口の核の札（source.core）を、メインフェイズの手の並びで先頭にする（並べ替えだけ。候補は消さない）
                    core = {k for c in ((getattr(lss[i], "source", None) or {}).get("core") or []) for a in c.get("any", []) for k in a}
                    _old = set_route_want(lambda e, p_, core=core: core)
                try:
                    for _k, (_st, _n) in enumerate((starts or []) + ([] if (win_scripts and starts) else [(eng, 0)])):   # 最後は周の先回しなし（従来）
                        _r, fe = fair_game(rules, deck, [], sd, fp_, max_own_turn, budget, start=_st.clone(), opp=opp)
                        out_["laps"], out_["lap_variant"] = _n, _k
                        if (fe.s.result or {}).get("winner") == 0:
                            break
                finally:
                    if want_core:
                        set_route_want(_old)
            else:
                _r, fe = play_cheat(rules, deck, [], sd, first_player=fp_, max_turn=max_own_turn, budget=budget, start=eng.clone(), lock_judge=lock_probe, opp=opp)
            rr = fe.s.result or {}
            wt = own_turn(fe, 0, rr.get("turn")) if rr.get("winner") == 0 else None
            if trace:   # 診断: 自分の選択の記録（kind と選んだ札）。山札可視と公平の手順の突き合わせ用
                out_["trace"] = [(e["kind"], list(e["keys"])) for e in fe.log[len(eng.log):] if e["p"] == 0][-trace:]
            if wt is not None and wt <= max_own_turn:
                out_.update(win_turn=wt, cause="won")
            else:
                out_.update(late_win_turn=wt, cause="no_win", final={   # 勝てなかった局の終局の様子（原因の分類用の診断）
                    "own_turn": own_turn(fe, 0), "winner": rr.get("winner"), "opp_shields": len(fe.zlist("shield", 1)), "opp_bz": len(fe.zlist("bz", 1)),
                    "my_bz": len(fe.zlist("bz", 0)), "my_mana": len(fe.zlist("mana", 0)), "my_hand": len(fe.zlist("hand", 0)), "turns_left_at_m": max_own_turn - t})
            return out_
        cert, scripts = procs[i]
        if not cert or not scripts:
            if f == "hybrid":   # 台本が無い入口は最初から公平探索
                return run_finish("fair", eng, i, first, t, sd)
            out_["cause"] = "no_script"
            return out_
        out = X.execute(rules, lss[i], cert, scripts, sd, max_turn=max_own_turn, opp_level=opp_level, start=eng, check_loop=False, fallback=(f == "hybrid"), loop_more=loop_more)
        if out["win"]:
            out_.update(win_turn=out["win_turn"], cause="won" if out["procedural"] else "won_by_fallback")
            if f == "hybrid" and out["win_turn"] is not None and out["win_turn"] > max_own_turn:
                out_.update(win_turn=None, late_win_turn=out["win_turn"], cause="over_turn")
        else:
            out_.update(late_win_turn=out["win_turn"], cause=out["cause"] or "opp", final=out.get("final"), miss=out.get("miss"))
        return out_

    deadline: list = [None]   # 局の測定を始める時に決める（準備の時間を予算に数えない）

    def out_of_time() -> bool:
        return deadline[0] is not None and time.time() > deadline[0]

    def one_guarded(sd):
        if out_of_time():
            return None
        return one(sd)   # 始めた局は最後まで測る（捨てると、1局が割り当てより長い時にいつまでも進まない）

    def one(sd):
        fp = sd % 2
        first = fp == 0
        row = {"seed": sd, "first": first, "m_turn": None, "m_variant": None, "win_turn": None, "late_win_turn": None, "cause": None}
        e = Engine.new_game(rules, [deck, list(odeck)], sd, fp)
        if opp is not None:
            opp.setup(e)
        pol = opp.policy if opp is not None else None
        if origin == "entry_board":   # 手作りの入口盤面（先手、ターン1始まり）。M は成立済み扱い
            row["first"] = True
            eng, _d, _o = X.build_start(rules, lss[0], sd, opp_level)
            reached = True
        elif info == "cheat":
            alts: list = []
            _r0 = reach_target(e, {}, 0, width=width, max_turn=global_turns(max_own_turn), goal=goal, opp_policy=pol, settled=settled, collect=m_alts if m_alts > 1 else 0, alts_out=alts)   # 効果の解決の途中でMが満たされた局面は手順実行器が続けられない(settled=Falseだと山札可視の到達が約5割水増しされ、キルが落ちる、v5b 2026-12-14)
            r = _r0
            reached, eng = r.reached, r.engine
            alt_engs = alts or [eng]
            if eng is not None:
                row["plays"] = _own_plays(eng)
        else:
            alt_engs = None
            _oldav = None
            _oldwant = None
            if supply_first:   # 山札を引く・墓地へ落とす札を、メインフェイズの手の並びで先頭にする（M の部品を早く手札・墓地に集める）
                from ..search.api import set_route_want
                sup = _supply_ids(rules, deck)
                _oldwant = set_route_want(lambda e_, pl_, sup=sup: sup if pl_ == 0 else set())
            if keep_shape:   # 入口の M が手札・墓地に求めて場には求めない札を、場に出す手で後回しにする（M の条件から自動、札名の決め打ちなし）
                from ..search.api import set_avoid_play
                sh = {p_.match.get("name") for g_ in getattr(goal, "goals", []) for p_ in getattr(g_, "preds", [])
                      if isinstance(p_.match.get("name"), str) and (p_.zone in ("hand", "graveyard"))}
                sh -= {p_.match.get("name") for g_ in getattr(goal, "goals", []) for p_ in getattr(g_, "preds", []) if p_.zone == "bz"}
                _oldav = set_avoid_play(lambda e_, pl_, sh=sh: sh if pl_ == 0 else set())
            try:
                r = fair_reach(e, G.DigGoal(G.ShapeGoal(goal) if shape_goal else goal, dig_goal) if dig_goal else (G.ShapeGoal(goal) if shape_goal else goal), "beam", n_det=n_det, me=0, max_turn=global_turns(max_own_turn), seed=sd, opp_policy=pol, **(fair_opts or {}))
            finally:
                if keep_shape:
                    set_avoid_play(_oldav)
                if supply_first:
                    set_route_want(_oldwant)
            reached, eng = r["reached"], r.get("engine")
            _fe = eng if reached else r.get("last")
            if _fe is not None:   # 診断: 到達探索で自分がメインフェイズに打った手（自分のターン, key）。手順（2Tにタイフーン等）との突き合わせ用
                row["plays"] = _own_plays(_fe)
            if not reached and r.get("last") is not None:   # 診断: 届かずに止まった局面で、どの入口のどの条件が足りないか
                row["reach_end"] = _reach_end(r["last"], goal, labels)
        if not reached:
            row["cause"] = "no_reach"
            return row
        t = own_turn(eng, 0)
        if target == "win":
            row.update(win_turn=t if t <= max_own_turn else None, cause="won")
            return row
        row["m_turn"] = t
        i = next((k for k, g in enumerate(goal.goals) if g.met(eng)), 0)
        row["m_variant"] = labels[i]
        res = {}
        engs = alt_engs if (info == "cheat" and origin == "opening" and target == "m") else [eng]   # m_alts>1: 早い順の到達局面を順に試し、勝てた最初の局面を採る（方式ごと）
        for f in finishes:
            for k, ae in enumerate(engs):
                ai = next((q for q, g in enumerate(goal.goals) if g.met(ae)), i)
                res[f] = run_finish(f, ae, ai, row["first"], own_turn(ae, 0), sd)
                res[f]["alt"] = k
                if res[f]["win_turn"] is not None:
                    break
        if len(engs) > 1:
            row["m_alts_tried"] = len(engs)
        row.update(res[finishes[0]])
        if len(finishes) > 1:
            row["by_finish"] = res
        return row

    todo = [sd for sd in seeds if sd not in done]
    if seconds is not None:
        deadline[0] = time.time() + max(seconds, 0)
    new = [r for r in map_ordered(one_guarded, todo, workers) if r is not None]
    got = {r["seed"] for r in new} | set(done)
    rows = [done[sd] if sd in done else next(r for r in new if r["seed"] == sd) for sd in seeds if sd in got]
    res = {"rows": rows, "basis": basis, "basis_hash": bh, "summary": R.summarize_kill(rows, max_own_turn)}
    res["partial"] = {"done": len(rows), "resumed": len(done), "pending": [sd for sd in seeds if sd not in got]}
    if save and new:
        res["path"] = str(R.save_run(save, basis, new))
    elif save:
        res["path"] = str(R.RESULTS_DIR / f"{save}-{bh}.jsonl")
    return res


# ---- 通しキル率の型付き窓口（2026-12-15 窓口つなぎ直し）。measure_kill の条件の渡し方と、結果の読み方を1か所に ----
@dataclass(frozen=True)
class KillSettings:
    """measure_kill の条件（不変）。info・finish・origin・width などの渡し方をここへ寄せ、結果の basis にも同じ値が残る。
    ターンはすべて「自分のターン」（max_own_turn）。出し分け: cheat=山札可視の上限 / fair=山札を見ない。"""
    info: str = "cheat"
    opp_level: int = 1
    max_own_turn: int = 4
    width: int = 300
    target: str = "m"
    finish: tuple[str, ...] | None = None   # None は measure_kill の既定（cheat=direct / fair=fair）
    origin: str = "opening"
    budget: int = 6000
    m_alts: int = 8
    settled: bool = True
    ref_seeds: tuple[int, ...] = (1, 2, 3, 4, 5)
    n_det: int = 1
    fair_opts: dict | None = None
    workers: int | None = None
    save: str | None = None
    start_moves: int = 0
    start_soft: float = 0.0
    version: int = API_VERSION

    def kwargs(self) -> dict:
        kw = {k: getattr(self, k) for k in ("info", "opp_level", "max_own_turn", "width", "target", "origin", "budget", "m_alts", "settled", "n_det", "fair_opts", "workers", "save", "start_moves", "start_soft")}
        kw["finish"] = list(self.finish) if self.finish else None
        kw["ref_seeds"] = tuple(self.ref_seeds)
        return kw

    def fair(self) -> "KillSettings":
        """同じ条件で山札を見ない水準に切り替えたもの（上限と公平の併記用）。"""
        from dataclasses import replace
        return replace(self, info="fair", finish=("script", "fair"))


@dataclass(frozen=True)
class KillSummary:
    """通しキル率の要約。到達×勝ち切りの積ではなく、同じ局で max_own_turn 以内に勝った率が主値（kill_rate）。方式を複数比べた時は良いほうを採る。"""
    n: int
    reach: int
    reach_rate: float
    kill: int
    kill_rate: float
    kill_ci: tuple[float, float]
    best_finish: str | None
    causes: dict
    basis_hash: str
    by_finish: dict | None = None

    def brief(self) -> dict:
        """日次・組み直し・採否が結果に残す共通の要約辞書（各所で同じ形を手書きしない）。"""
        return {"n": self.n, "reach": self.reach, "kill": self.kill, "kill_rate": self.kill_rate, "kill_ci": list(self.kill_ci), "best_finish": self.best_finish}

    @property
    def finish_within(self) -> float:
        """M に着いた局のうち、同じ局で期限内に勝った割合（診断用。主指標ではない）。"""
        return round(self.kill / self.reach, 4) if self.reach else 0.0


def kill_summary(res: dict) -> KillSummary:
    """measure_kill の戻りを KillSummary にする（by_finish があれば良いほうの方式の率）。日次・組み直し・scorecard の読み方の共通化。"""
    s = res["summary"]
    bf = s.get("by_finish") or {}
    b = bf[s["best_finish"]] if bf else s
    return KillSummary(n=s["n"], reach=s["reach"], reach_rate=s["reach_rate"], kill=b["kill"], kill_rate=b["kill_rate"], kill_ci=tuple(b["kill_ci"]),
                       best_finish=s.get("best_finish"), causes=s["causes"], basis_hash=res["basis_hash"], by_finish=bf or None)


def measure_kill_with(rules, deck, entries, seeds, settings: KillSettings | None = None, *, certs: dict | None = None) -> tuple[KillSummary, dict]:
    """KillSettings で measure_kill を回し、(要約, 生の戻り) を返す。"""
    s = settings or KillSettings()
    res = measure_kill(rules, deck, entries, seeds, certs=certs, **s.kwargs())
    return kill_summary(res), res
