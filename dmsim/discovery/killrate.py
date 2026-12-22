"""3〜4Tキル率の自動測定（S5、2026-12-05。計画 backplan を使うので discovery 層）: 入口 M とデッキの組を、計画→M到達→手順実行→キル率の1本の流れで測る。

  到達 = 逆算の計画(backplan.plan)から作った経路を葉の評価に足して、通常開幕から M へ届いた割合（measure_deck の entry_reach）
  勝ち切り = M から手順実行器(executor.measure_procedure)で手順どおり max_turn 以内に勝った割合
  キル率 ≒ 到達 × 勝ち切り（scorecard.combine）。目標 TARGET(15%) と比べる。
札の名前は持たない。入口は data/loops/entry の名前、デッキは札IDの並び（登録簿に無くてもよい）。
pairs() は「デッキが入口の部品を持つ組」を機械的に拾う（デッキを足せば自動で測定対象になる）。"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

from ..eval import loop_entry as L
from ..eval import scorecard as SC
from ..eval.entrycheck import needs_more_laps

from ..eval.results import KILL_TARGET as TARGET  # noqa: E402
ROOT = Path(__file__).resolve().parents[2]


def parts_of(name: str) -> dict[str, int]:
    """入口 M の自分の場・墓地の部品 {札ID: 必要枚数}（山札から引く札の下限）。"""
    try:
        ls = L.load(name)
    except FileNotFoundError:
        import warnings
        warnings.warn(f"入口ファイルが無いのでスキップ: {name}")   # 欠けた入口で測定全体を落とさない（2026-12-14）
        return {}
    out: dict[str, int] = {}
    for p in ls.minimal:
        nm = (p.match or {}).get("name")
        zs = [p.zone] if p.zone else list(p.zones or [])
        if nm and getattr(p, "owner", 0) == 0 and set(zs) & {"bz", "graveyard", "hand"}:   # 手札・墓地で名前指定の部品もデッキに要る（サガ）
            out[nm] = max(out.get(nm, 0), getattr(p, "n", 1) or 1)
    return out


def pairs(entries: list[str], decks: dict[str, list[str]]) -> list[tuple[str, str]]:
    """(入口, デッキ名) のうち、デッキが入口の部品を必要枚数そろえて持つ組。"""
    out = []
    for e in entries:
        need = parts_of(e)
        if not need:
            continue
        for dn, d in decks.items():
            if all(d.count(c) >= n for c, n in need.items()):
                out.append((e, dn))
    return out


def apparent(name: str, cert: dict | None) -> bool:
    """見かけのループ（同じ札の枚数ぶんしか回っていない証明書）の入口か。入口ファイルが無ければ判定できないので False。"""
    try:
        return needs_more_laps(L.load(name), cert)
    except FileNotFoundError:
        return False


def auto_entries(path=None, *, with_apparent: bool = False) -> dict[str, dict | None]:
    """登録簿（entries と rejected の両方）から測定対象の入口を自動で拾う（2026-12-05）。{入口名: 証明書 or None}。
    entries は全部、rejected は証明書つき（段1は成立して段2で棄却された行も手順は有効）だけ。*_v1 は除く。同じ入口は entries 側を優先。
    見かけのループ（apparent）の入口は目標にしない（2026-12-22 ユーザー承認、docs/m-win-check-20261222.md の候補A。登録簿の行は残す）。点検で全部見る時だけ with_apparent=True。"""
    from ..base import registry
    reg = registry.load(path) if path else registry.load()
    out: dict[str, dict | None] = {}
    for kind in ("entries", "rejected"):
        for row in reg[kind]:
            n = registry.entry_name(row)
            cert = row.get("certificate") or None
            if not n or registry.is_legacy_entry(n) or n in out or (kind == "rejected" and not (cert and cert.get("moves"))):
                continue
            if path is None and not (ROOT / "data" / "loops" / "entry" / f"{n}.json").exists():   # 入口ファイルが無い行は測れない（欠落は tools/audit_entries.py が報告）
                continue
            out[n] = cert if cert and cert.get("moves") else None
    # 証明書の無い入口は、certgap が作った <id>_cert の行（証明書つき）の入口で測る（id が入口名と違うため id 一致では引けなかった）
    for kind in ("entries", "rejected"):
        for row in reg[kind]:
            n = registry.entry_name(row)
            alt = registry.cert_row(row["id"], reg) if n in out and out[n] is None else None
            an = registry.entry_name(alt) if alt else None
            if n in out and out[n] is None and an:
                del out[n]
                out[an] = alt["certificate"]
    return out if with_apparent else {n: c for n, c in out.items() if not apparent(n, c)}


def replace_pairs(prs: list[tuple[str, str]], table: dict[str, dict[str, str]] | None) -> list[tuple[str, str]]:
    """(入口, デッキ) の組の入口を、デッキごとの入れ替え表 {デッキ: {元の入口: 使う入口}} で置き換える（重複は1つにまとめ、並びは保つ）。"""
    return list(dict.fromkeys(((table or {}).get(d, {}).get(e, e), d) for e, d in prs))


def replace_certs(certs: dict | None, table: dict[str, dict[str, str]] | None) -> dict:
    """入れ替え先の入口に証明書が無ければ、元の入口の証明書を使う（同じループの別の縮約なので、周の起点と手順は同じ）。"""
    out = dict(certs or {})
    for m in (table or {}).values():
        for old, new in m.items():
            if not out.get(new) and out.get(old):
                out[new] = out[old]
    return out


def order_pairs(prs: list[tuple[str, str]], cost: dict[str, float], *, max_search: int | None = None, max_pairs: int | None = None,
                search_cost: float = 10.0) -> tuple[list[tuple[str, str]], list[tuple[str, str, str]]]:
    """予算に収めるための間引きと優先順。戻り: (測る組を安い順, [(入口, デッキ, 理由)])。
    cost[入口] は手順実行の重さ（証明書あり=再生だけ 1、探索が要る=search_cost）。探索が要る入口は max_search 個まで、
    部品の署名（parts_of）が同じ入口は安い方だけ残す（重複）。全体は max_pairs 組まで。"""
    sig_seen: dict[tuple, str] = {}
    keep_entry: dict[str, bool] = {}
    dropped: list[tuple[str, str, str]] = []
    for e in sorted({e for e, _ in prs}, key=lambda x: (cost.get(x, search_cost), x)):
        sig = tuple(sorted(parts_of(e).items()))
        if sig in sig_seen:
            keep_entry[e] = False
            continue
        sig_seen[sig] = e
        keep_entry[e] = True
    n_search = 0
    for e in sorted(keep_entry, key=lambda x: (cost.get(x, search_cost), x)):
        if keep_entry[e] and cost.get(e, search_cost) >= search_cost:
            n_search += 1
            if max_search is not None and n_search > max_search:
                keep_entry[e] = False
    out = []
    for e, d in sorted(prs, key=lambda p: (cost.get(p[0], search_cost), p[0], p[1])):
        if not keep_entry[e]:
            dropped.append((e, d, "duplicate_or_heavy"))
        elif max_pairs is not None and len(out) >= max_pairs:
            dropped.append((e, d, "max_pairs"))
        else:
            out.append((e, d))
    return out, dropped


PROC_SEEDS = range(6, 18)   # 勝ち切りの測定局。手順実行器の台本を記録する基準の局（measure_procedure の ref_seeds=1〜5）と重ねない（2026-12-15 監査: 1〜12 だと台本を作った局で測っていた）


def _proc(rules, entry, cand, seeds, max_turn, budget, cert=None):
    """勝ち切りの測定。相手は到達の測定と同じ段階（SC.OPP_LEVEL = トリガーデッキ）。以前は渡しておらず、無抵抗(0)で測って basis に 1 と書いていた。"""
    from ..eval import executor as X
    kw = {"max_turn": max_turn, "budget": budget, "opp_level": SC.OPP_LEVEL}
    if cert and not cand:
        return X.measure_procedure(rules, entry, seeds, cert=cert, **kw)
    if cand:
        from . import procedure as PR
        r = PR.measure_candidate(rules, cand, seeds, **kw)
        return r.get("procedure") or {"entry": entry, "error": "候補から証明書が得られない", "rate": 0.0}
    return X.measure_procedure(rules, entry, seeds, **kw)


from .routefactory import AUTO_ROUTE_KEEP, prune_auto_routes   # noqa: E402,F401


class _StagedPlan:
    """部品の無い入口（手札・マナ中心）の段の経路を、経路帳の計画として扱う薄い包み。識別子はゾーン順（札名なし）。"""
    reach_prob = 0.0
    turn = None
    chosen = None

    def __init__(self, minimal):
        zs = []
        for q in minimal:
            if q.get("owner", 0) == 0:
                z = q.get("zone") or (q.get("zones") or ["~"])[0]
                if z not in zs:
                    zs.append(z)
        self.signature = "staged:" + ",".join(sorted(zs))


def _route_cards(route: dict) -> set:
    """経路の段の述語が名指しする札名の集合（デッキに無い札を要る経路は使えない）。"""
    out = set()
    for st in route.get("stages", []):
        for p in st.get("all", []) or []:
            n = (p.get("match") or {}).get("name")
            if n:
                out.add(n)
    return out


RB_DEFAULT = "data/loops/routebook.json"   # 経路帳（毎日の測定で全入口に効く）。None で無効


from .routefactory import ensure_route   # noqa: E402,F401  （経路の工場は routefactory に分離。measure_deck へは route_factory= で注入する）


def measure_kill(rules, entry: str, deck: list[str], seeds, *, max_turn: int = 4, budget: int = 200, proc_seeds=None,
                 mult: float = 5.0, proc: dict | None = None, label: str | None = None, cand: dict | None = None, cert: dict | None = None, book_path: str | None = RB_DEFAULT, through: dict | None = None) -> dict:
    """1組の測定。proc（手順実行の結果）を渡せば再測定しない（M からの勝ち切りはデッキに依らない）。
    入口にループの証明書が自動で見つからない組（サガ等）は、cand（候補の記述、run_candidate の自動証明書を使う）を渡すと discovery/procedure.measure_candidate で測る。"""
    from . import backplan as B
    from ..search.api import route_goal as RG
    from ..search.api import turn as T
    from ..eval import executor as X
    seeds = list(seeds)
    ls = L.load(entry)
    goal_min = json.loads((ROOT / "data/loops/entry" / f"{entry}.json").read_text(encoding="utf-8"))["minimal"]
    goal = B.Goal.from_minimal(goal_min, entry)
    no_parts = not goal.parts   # 場・墓地の部品が無い入口(サガ等、手札・マナ中心)は、述語をゾーン順に積んだ段の経路で測る
    from . import routebook as RB
    plans = [] if no_parts else B.plan_all(rules, goal, deck, top=4)
    if not plans:   # 部品の無い入口、または計画が出ない組は段の経路。これも経路帳に載せる（全入口が経路帳を通る）
        plans = [_StagedPlan(goal_min)]
        no_parts = True
    plan = plans[0]
    import hashlib
    bkey = RB.entry_key(entry)   # 鍵は入口だけ（デッキのハッシュを持たない: 別デッキ・近いレシピへ経験が引き継がれる）
    book_path = str(ROOT / book_path) if book_path and not Path(book_path).is_absolute() else book_path
    book = RB.load(book_path) if book_path else {}
    obs_route = used = None
    if plans:
        plans = RB.dedupe(plans)   # 同じ役割の組の計画は1本に
        RB.register(book, bkey, plans)
        sig = RB.choose(book, bkey, explore=True)
        plan = next((q for q in plans if RB.sig_of(q) == sig), plan)   # 実測を書き戻した経路帳から、その日に使う経路を選ぶ
        if sig and sig.startswith("obs:"):   # 対局で実際に届いた段の順（デッキの札で満たせる時だけ）
            cand_route = RB.obs_route(book, bkey, sig, entry, SC.auto_route_name(entry, deck))
            if cand_route and _route_cards(cand_route) <= set(deck):
                obs_route, used = cand_route, sig
    rname = SC.auto_route_name(entry, deck)   # 書き出して残す（通常の対局・探索の測定が既定で読む）
    rp = RG.ROUTE_DIR / f"{rname}.yaml"
    import yaml
    route = obs_route or (B.staged_route(json.loads((ROOT / "data/loops/entry" / f"{entry}.json").read_text(encoding="utf-8"))["minimal"], entry, rname) if no_parts else plan.to_route(entry, rname))
    rp.parent.mkdir(parents=True, exist_ok=True)
    rp.write_text(yaml.safe_dump(route, allow_unicode=True, sort_keys=False), encoding="utf-8")
    prune_auto_routes(RG.ROUTE_DIR, protect=(rp.name,))
    T.ROUTE_WANT = T.KEEP_HAND = None
    try:
        reach = SC.measure_deck(rules, entry, deck, seeds, label=label or entry, max_turn=max_turn, budget=budget,
                                route=rname, route_factory=ensure_route, route_opts=RG.route_opts({"mult": mult}), allow_small=len(seeds) < SC.MIN_GAMES)
    finally:
        pass
    if plans and book_path:   # この経路で M に届いた局数を書き戻す
        used = used or RB.sig_of(plan)
        RB.record(book, bkey, used, round(reach["entry_reach"] * reach["games"]), n=reach["games"])
        RB.ingest(book, bkey, reach.get("reach_rows") or [], route.get("stages") or [])   # 届いた局の段の順を新しい経路として育てる
        RB.prune(book)
        RB.save(book, book_path)
    if proc is None:
        proc = _proc(rules, entry, cand, list(proc_seeds) if proc_seeds is not None else PROC_SEEDS, max_turn, budget, cert)
    k = SC.combine(reach["entry_reach"], proc, max_turn)
    if through is not None:   # 開幕から同じ局の通しキル率（eval.api.measure_kill）が主指標。到達×勝ち切りの積は kill_estimate_product に下げる
        from ..eval.api import kill_summary, measure_kill as through_kill
        tk = through_kill(rules, deck, [entry], through.get("seeds", range(100, 124)), max_own_turn=max_turn, opp_level=SC.OPP_LEVEL,
                          **{x: y for x, y in through.items() if x != "seeds"})
        ks = kill_summary(tk)   # finish を複数並べた時は良いほうの方式の率（summary 直読みだと先頭方式の率になり run_through と食い違う）
        k = {**k, "kill_estimate_product": k["kill_estimate"], "kill_estimate": ks.kill_rate, "kill_ci": list(ks.kill_ci),
             "definition": "through", "through_hash": ks.basis_hash, "through_causes": ks.causes}
    return {"entry": entry, "label": label or entry, "plan_turn": plan and plan.turn, "plan_reach_prob": plan and plan.reach_prob, "unresolved": getattr(plan, "unresolved", []),
            "games": reach["games"], **k, "target": TARGET, "meets_target": k["kill_estimate"] >= TARGET,
            "proc_error": proc.get("error"),
            # 何を測った数字か（入口の定義・経路・デッキ・基準を結果に残す。入口 saga / saga_cert / *_cert や経路の有無で 0/16〜5/16 とばらつくため）
            "basis": {"entry": entry, "entry_digest": hashlib.md5(json.dumps(goal_min, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:8],
                      "route": rname, "route_made_before_measure": True, "route_kind": "staged" if no_parts else "plan", "deck_digest": rname.rsplit("_", 1)[-1],
                      "max_turn": max_turn, "seeds": [seeds[0], seeds[-1], len(seeds)] if seeds else [], "opp_level": SC.OPP_LEVEL}}, proc


def load_state(path) -> dict:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_state(path, state: dict) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
    tmp.replace(p)   # 書きかけで落ちても前の状態が残る


def run_killrate(rules, entries: list[str], decks: dict[str, list[str]], *, cands: dict | None = None, games: int = 24, seed: int = 1, seconds: float = 1200,
                 max_turn: int = 4, budget: int = 200, clock=time.time, log=print, measure=None,
                 certs: dict | None = None, max_search: int | None = None, max_pairs: int | None = None, state_path=None, through: dict | None = None, replace: dict | None = None) -> dict:
    """全(入口, デッキ)の組を予算内で測る。1組の失敗で止めない。入口ごとの手順実行は1回だけ。
    certs（入口名→登録簿の証明書）があれば再生だけで測る。安い組から順に測り、重複・重すぎる組は order_pairs で間引いて rows に skipped で残す。"""
    measure = measure or measure_kill
    certs = replace_certs(certs, replace)
    t0, rows, procs = clock(), [], {}
    prs = replace_pairs(pairs(entries, decks), replace)
    cost = {e: (1.0 if certs.get(e) and not (cands or {}).get(e) else 10.0) for e in {*entries, *(e for e, _ in prs)}}
    todo, dropped = order_pairs(prs, cost, max_search=max_search, max_pairs=max_pairs)
    state = load_state(state_path) if state_path else {}   # 中断しても続きから: 測り終えた組は保存して次回は飛ばす
    sig = lambda e, d: f"{e}@{d}|{games}|{seed}|{max_turn}|{budget}|{decks[d] and hashlib.md5(','.join(sorted(decks[d])).encode()).hexdigest()[:8]}"  # noqa: E731
    rows += [{"entry": e, "deck": d, "skipped": why} for e, d, why in dropped]
    for e, dn in todo:
        if clock() - t0 > seconds:
            rows.append({"entry": e, "deck": dn, "skipped": "budget"})
            continue
        if sig(e, dn) in state:
            r = dict(state[sig(e, dn)])
            r["resumed"] = True
            rows.append(r)
            log(f"killrate {e}@{dn}: resumed {r.get('kill_estimate')}")
            continue
        try:
            r, procs[e] = measure(rules, e, decks[dn], range(seed, seed + games), max_turn=max_turn, budget=budget, proc=procs.get(e), label=f"{e}@{dn}", cand=(cands or {}).get(e), **({"cert": certs[e]} if certs.get(e) else {}), **({"through": through} if through is not None else {}))
            r["deck"] = dn
        except Exception as ex:
            r = {"entry": e, "deck": dn, "error": f"{type(ex).__name__}: {ex}"}
        rows.append(r)
        if state_path and "kill_estimate" in r:
            state[sig(e, dn)] = r
            save_state(state_path, state)
        log(f"killrate {e}@{dn}: {r.get('kill_estimate', r.get('error', r.get('skipped')))}")
    done = [r for r in rows if "kill_estimate" in r]
    best = max(done, key=lambda r: r["kill_estimate"], default=None)
    return {"time": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "target": TARGET, "measured": len(done), "errors": sum("error" in r for r in rows),
            "best": best and {k: best[k] for k in ("entry", "deck", "kill_estimate", "entry_reach", "finish_within")},
            "meets_target": bool(best and best["meets_target"]), "rows": rows, "seconds": round(clock() - t0, 1)}


def run_through(rules, entries: list[str], decks: dict[str, list[str]], *, certs: dict | None = None, games: int = 24, seed: int = 1, seconds: float = 1200,
                max_turn: int = 4, opp_level: int = 1, info: str = "cheat", width: int = 300, workers: int | None = None,
                clock=time.time, log=print, measure=None, save: str | None = "daily_kill", finish=None, replace: dict | None = None) -> dict:
    """日次のキル率測定（2026-12-15 監査: 到達×勝ち切りの積をやめ、開幕から同じ局の通しキル率 eval.api.measure_kill に切り替え）。
    デッキごとに、そのデッキが部品を持つ入口（pairs）をまとめて1回測る（どれかの M に届けば到達）。相手段階 opp_level・自分の max_turn ターン以内。
    台本の基準局（1〜5）と重ならないよう、局は 100+seed から。結果は data/results/<save>-<basis_hash>.jsonl に残り、行は run_killrate と同じ形（kill_estimate・meets_target・entry_reach）。
    replace: デッキごとの入口の入れ替え表（configs/target_decks.yaml の entry_replace。replace_pairs）。"""
    from ..eval.api import measure_kill as through_kill
    measure = measure or through_kill
    if finish is None:   # デッキで手順実行器と探索の優劣が逆になる(サガは探索、user1 の段階1は手順)ので全部測り、デッキごとに良いほうを採る。到達は1回だけ共有
        finish = ("script", "direct" if info == "cheat" else "fair", "hybrid")
    t0, rows = clock(), []
    prs = replace_pairs(pairs(entries, decks), replace)
    certs = replace_certs(certs, replace)
    def kw_of(dn):
        es_ = [e for e, d in prs if d == dn]
        return es_, dict(info="cheat" if not es_ else info, opp_level=opp_level, max_own_turn=max_turn, width=width, certs=certs, workers=workers, save=save, finish=finish,
                         **({"target": "win"} if not es_ else {}))
    names = list(decks)
    if measure is through_kill:   # 未測定の局が多いデッキから測る（毎回同じ後ろのデッキが後回しにならない。同数なら元の順）
        try:
            pend = {dn: through_kill(rules, decks[dn], kw_of(dn)[0], range(100 + seed, 100 + seed + games), count_only=True, **kw_of(dn)[1])["pending"] for dn in names}
            names.sort(key=lambda dn: -pend[dn])
        except Exception:   # noqa: BLE001  順は最適化なので、数えられなくても測定は止めない
            pass
    for di, dn in enumerate(names):
        es = [e for e, d in prs if d == dn]
        direct = not es
        slice_ = (seconds - (clock() - t0)) / (len(names) - di)   # 残り予算を残りのデッキで等分（前のデッキが余らせた分は後ろへ回る。どのデッキも毎回未測定にならない）   # 入口の無いデッキも、M を経由しない直接の勝ち（target="win"）で測る（主指標はループを手段の1つとした通しキル率）
        if clock() - t0 > seconds:
            rows.append({"entry": ",".join(es), "deck": dn, "skipped": "budget"})
            continue
        try:
            r = measure(rules, decks[dn], es, range(100 + seed, 100 + seed + games), info="cheat" if direct else info, opp_level=opp_level, max_own_turn=max_turn, width=width,
                        certs=certs, workers=workers, save=save, finish=finish, seconds=max(slice_, 0), **({"target": "win"} if direct else {}))
            from ..eval.api import kill_summary
            ks = kill_summary(r)   # 良いほうの方式の率を採用（同じ局での選択なので、わずかに楽観側に偏る。by_finish に全方式の率を残す）
            pend = (r.get("partial") or {}).get("pending") or []
            if ks.n == 0:   # 1局も測り終えていない（予算切れ。次回、同じ条件なら続きから測る）
                rows.append({"entry": ",".join(es), "deck": dn, "skipped": "budget", "pending": len(pend)})
                log(f"killrate(through) {dn}: skipped budget (pending {len(pend)})")
                continue
            row = {"entry": ",".join(es), "deck": dn, "pending": len(pend), "games": ks.n, "entry_reach": ks.reach_rate, "kill_estimate": ks.kill_rate, "kill_ci": list(ks.kill_ci),
                   "finish_within": ks.finish_within, "causes": ks.causes, "definition": "through",
                   "basis_hash": ks.basis_hash, "finish_best": ks.best_finish, "by_finish": ks.by_finish, "meets_target": ks.kill_rate >= TARGET}
        except Exception as ex:
            row = {"entry": ",".join(es), "deck": dn, "error": f"{type(ex).__name__}: {ex}"}
        rows.append(row)
        log(f"killrate(through) {dn}: {row.get('kill_estimate', row.get('error', row.get('skipped')))}")
    done = [r for r in rows if "kill_estimate" in r]
    best = max(done, key=lambda r: r["kill_estimate"], default=None)
    return {"time": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "target": TARGET, "measured": len(done), "errors": sum("error" in r for r in rows), "definition": "through",
            "best": best and {k: best[k] for k in ("entry", "deck", "kill_estimate", "entry_reach", "finish_within")},
            "meets_target": bool(best and best["meets_target"]), "rows": rows, "seconds": round(clock() - t0, 1)}
