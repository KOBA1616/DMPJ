"""3〜4Tキル率の自動測定（S5、2026-12-05。計画 backplan を使うので discovery 層）: 入口 M とデッキの組を、計画→M到達→手順実行→キル率の1本の流れで測る。

  到達 = 逆算の計画(backplan.plan)から作った経路を葉の評価に足して、通常開幕から M へ届いた割合（measure_deck の entry_reach）
  勝ち切り = M から手順実行器(executor.measure_procedure)で手順どおり max_turn 以内に勝った割合
  キル率 ≒ 到達 × 勝ち切り（scorecard.combine）。目標 TARGET(15%) と比べる。
札の名前は持たない。入口は data/loops/entry の名前、デッキは札IDの並び（登録簿に無くてもよい）。
pairs() は「デッキが入口の部品を持つ組」を機械的に拾う（デッキを足せば自動で測定対象になる）。"""
from __future__ import annotations

import json
import time
from pathlib import Path

from ..eval import loop_entry as L
from ..eval import scorecard as SC

TARGET = 0.15
ROOT = Path(__file__).resolve().parents[2]


def parts_of(name: str) -> dict[str, int]:
    """入口 M の自分の場・墓地の部品 {札ID: 必要枚数}（山札から引く札の下限）。"""
    ls = L.load(name)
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


def auto_entries(path=None) -> dict[str, dict | None]:
    """登録簿（entries と rejected の両方）から測定対象の入口を自動で拾う（2026-12-05）。{入口名: 証明書 or None}。
    entries は全部、rejected は証明書つき（段1は成立して段2で棄却された行も手順は有効）だけ。*_v1 は除く。同じ入口は entries 側を優先。"""
    from ..base import registry
    reg = registry.load(path) if path else registry.load()
    out: dict[str, dict | None] = {}
    for kind in ("entries", "rejected"):
        for row in reg[kind]:
            n = registry.entry_name(row)
            cert = row.get("certificate") or None
            if not n or n.endswith("_v1") or n in out or (kind == "rejected" and not (cert and cert.get("moves"))):
                continue
            out[n] = cert if cert and cert.get("moves") else None
    # 証明書の無い入口は、certgap が作った <id>_cert の行（証明書つき）の入口で測る（id が入口名と違うため id 一致では引けなかった）
    by_id = {r["id"]: r for kind in ("entries", "rejected") for r in reg[kind]}
    for kind in ("entries", "rejected"):
        for row in reg[kind]:
            n = registry.entry_name(row)
            alt = by_id.get(row["id"] + "_cert")
            an = registry.entry_name(alt) if alt else None
            if n in out and out[n] is None and an and (alt.get("certificate") or {}).get("moves"):
                del out[n]
                out[an] = alt["certificate"]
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


def _proc(rules, entry, cand, seeds, max_turn, budget, cert=None):
    from ..eval import executor as X
    if cert and not cand:
        return X.measure_procedure(rules, entry, seeds, cert=cert, max_turn=max_turn, budget=budget)
    if cand:
        from . import procedure as PR
        r = PR.measure_candidate(rules, cand, seeds, max_turn=max_turn, budget=budget)
        return r.get("procedure") or {"entry": entry, "error": "候補から証明書が得られない", "rate": 0.0}
    return X.measure_procedure(rules, entry, seeds, max_turn=max_turn, budget=budget)


AUTO_ROUTE_KEEP = 40   # data/loops/route の auto_*.yaml の上限（デッキごとに増える。更新が新しい順に残す）


def prune_auto_routes(route_dir, keep: int = AUTO_ROUTE_KEEP, protect=()) -> list[str]:
    from ..base import retention
    return retention.prune_files(route_dir, "auto_*.yaml", keep, protect=protect)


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


def ensure_route(rules, entry: str, deck: list[str]) -> str:
    """入口×デッキの自動経路が無ければ作って書き出し、その名前を返す（ルートは常にある: 「経路なし」の測定を起こさない）。
    入口に場・墓地の部品が無い(サガ等)なら段の経路、あれば逆算の計画の経路。既にあればそのまま。"""
    from . import backplan as B
    from ..search.api import route_goal as RG
    import yaml
    rname = SC.auto_route_name(entry, deck)
    rp = RG.ROUTE_DIR / f"{rname}.yaml"
    if rp.exists():
        return rname
    minimal = json.loads((ROOT / "data/loops/entry" / f"{entry}.json").read_text(encoding="utf-8"))["minimal"]
    goal = B.Goal.from_minimal(minimal, entry)
    route = B.staged_route(minimal, entry, rname) if not goal.parts else (B.plan(rules, goal, deck)).to_route(entry, rname)
    rp.write_text(yaml.safe_dump(route, allow_unicode=True, sort_keys=False), encoding="utf-8")
    prune_auto_routes(RG.ROUTE_DIR, protect=(rp.name,))
    return rname


SC.ROUTE_FACTORY = ensure_route   # measure_deck(route=None) が、経路が無い組でも測る前に作れるよう登録（S4 は S5 を import しない）


def measure_kill(rules, entry: str, deck: list[str], seeds, *, max_turn: int = 4, budget: int = 200, proc_seeds=None,
                 mult: float = 5.0, proc: dict | None = None, label: str | None = None, cand: dict | None = None, cert: dict | None = None, book_path: str | None = RB_DEFAULT) -> dict:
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
    plan = None if no_parts else (plans[0] if plans else B.plan(rules, goal, deck))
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
    rp.write_text(yaml.safe_dump(route, allow_unicode=True, sort_keys=False), encoding="utf-8")
    prune_auto_routes(RG.ROUTE_DIR, protect=(rp.name,))
    T.ROUTE_WANT = T.KEEP_HAND = None
    try:
        reach = SC.measure_deck(rules, entry, deck, seeds, label=label or entry, max_turn=max_turn, budget=budget,
                                route=rname, route_opts={"mult": mult, "partial": True, "route_want": True}, allow_small=len(seeds) < SC.MIN_GAMES)
    finally:
        pass
    if plans and book_path:   # この経路で M に届いた局数を書き戻す
        used = used or RB.sig_of(plan)
        RB.record(book, bkey, used, round(reach["entry_reach"] * reach["games"]), n=reach["games"])
        RB.ingest(book, bkey, reach.get("reach_rows") or [], route.get("stages") or [])   # 届いた局の段の順を新しい経路として育てる
        RB.prune(book)
        RB.save(book, book_path)
    if proc is None:
        proc = _proc(rules, entry, cand, list(proc_seeds) if proc_seeds is not None else range(1, 13), max_turn, budget, cert)
    k = SC.combine(reach["entry_reach"], proc, max_turn)
    return {"entry": entry, "label": label or entry, "plan_turn": plan and plan.turn, "plan_reach_prob": plan and plan.reach_prob, "unresolved": getattr(plan, "unresolved", []),
            "games": reach["games"], **k, "target": TARGET, "meets_target": k["kill_estimate"] >= TARGET,
            "proc_error": proc.get("error"),
            # 何を測った数字か（入口の定義・経路・デッキ・基準を結果に残す。入口 saga / saga_cert / *_cert や経路の有無で 0/16〜5/16 とばらつくため）
            "basis": {"entry": entry, "entry_digest": hashlib.md5(json.dumps(goal_min, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:8],
                      "route": rname, "route_made_before_measure": True, "route_kind": "staged" if no_parts else "plan", "deck_digest": rname.rsplit("_", 1)[-1],
                      "max_turn": max_turn, "seeds": [seeds[0], seeds[-1], len(seeds)] if seeds else [], "opp_level": SC.OPP_LEVEL}}, proc


def run_killrate(rules, entries: list[str], decks: dict[str, list[str]], *, cands: dict | None = None, games: int = 24, seed: int = 1, seconds: float = 1200,
                 max_turn: int = 4, budget: int = 200, clock=time.time, log=print, measure=None,
                 certs: dict | None = None, max_search: int | None = None, max_pairs: int | None = None) -> dict:
    """全(入口, デッキ)の組を予算内で測る。1組の失敗で止めない。入口ごとの手順実行は1回だけ。
    certs（入口名→登録簿の証明書）があれば再生だけで測る。安い組から順に測り、重複・重すぎる組は order_pairs で間引いて rows に skipped で残す。"""
    measure = measure or measure_kill
    certs = certs or {}
    t0, rows, procs = clock(), [], {}
    cost = {e: (1.0 if certs.get(e) and not (cands or {}).get(e) else 10.0) for e in entries}
    todo, dropped = order_pairs(pairs(entries, decks), cost, max_search=max_search, max_pairs=max_pairs)
    rows += [{"entry": e, "deck": d, "skipped": why} for e, d, why in dropped]
    for e, dn in todo:
        if clock() - t0 > seconds:
            rows.append({"entry": e, "deck": dn, "skipped": "budget"})
            continue
        try:
            r, procs[e] = measure(rules, e, decks[dn], range(seed, seed + games), max_turn=max_turn, budget=budget, proc=procs.get(e), label=f"{e}@{dn}", cand=(cands or {}).get(e), **({"cert": certs[e]} if certs.get(e) else {}))
            r["deck"] = dn
        except Exception as ex:
            r = {"entry": e, "deck": dn, "error": f"{type(ex).__name__}: {ex}"}
        rows.append(r)
        log(f"killrate {e}@{dn}: {r.get('kill_estimate', r.get('error', r.get('skipped')))}")
    done = [r for r in rows if "kill_estimate" in r]
    best = max(done, key=lambda r: r["kill_estimate"], default=None)
    return {"time": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "target": TARGET, "measured": len(done), "errors": sum("error" in r for r in rows),
            "best": best and {k: best[k] for k in ("entry", "deck", "kill_estimate", "entry_reach", "finish_within")},
            "meets_target": bool(best and best["meets_target"]), "rows": rows, "seconds": round(clock() - t0, 1)}
