"""届かない組の判定とデッキの組み直し（S5 発見、2026-12-05。目的③ 新規デッキ創出の土台）。

判定 ceiling(): 逆算の計画(backplan.plan)の「最速ターンまでに M へ届く確率の上限」reach_prob。計画の最速が by_turn(4)より遅ければ 0。
  上限がキル率の目標 TARGET(15%) を下回る組は、手の選び方をどう直しても届かない = 組み直し対象（needs_rebuild）。
組み直し rebuild(): 中核（入口の部品・計画に要る札）は残し、残りの枠を変換済みの札（basebuild.candidates）から、上限が上がる順に4枚単位で入れ替える（貪欲）。
  評価は計画の見積もり（解析、対局なし）なので速い。最終の実測（measure_kill）は呼び出し側（run_rebuild_for）が上限を超えた新デッキにだけ行う。
元のデッキは書き換えない。新デッキは data/decks/auto/rebuilt_<入口>_<元>.yaml（名前に fill を含めない）。"""
from __future__ import annotations

from collections import Counter
from pathlib import Path

import yaml

from . import backplan as B
from . import basebuild as BB
from . import killrate as KR
from ..eval import loop_entry as L
import random

TARGET = KR.TARGET
BY_TURN = 4
DEFAULT_FINISH = 0.5   # Mからの勝ち切り率の既定(手順実行器の実測が無い時の保守的な値。サガ最大約50%、ジャシン帝25〜50%)
ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "data" / "decks" / "auto"


def _goal(entry: str):
    import json
    return B.Goal.from_minimal(json.loads((ROOT / "data/loops/entry" / f"{entry}.json").read_text(encoding="utf-8"))["minimal"], entry)


def ceiling(rules, goal, deck: list[str], by_turn: int = BY_TURN, plan_fn=None) -> dict:
    """{'plan_turn', 'reach_prob'(by_turn までに届く上限), 'keep'(計画に要る札)}。計画が立たない/遅いなら reach_prob=0。"""
    pl = (plan_fn or B.plan)(rules, goal, deck, by_turn=by_turn)
    if pl.turn is None:   # by_turn 内で組めない時は制限なしの最速を見て、遅さを記録する
        pl = (plan_fn or B.plan)(rules, goal, deck)
    keep = set(pl.need_in_hand) | {p.card for p in goal.parts} | {c.split(":")[0] for s in pl.steps for c in s["cast"]}
    ok = pl.turn is not None and pl.turn <= by_turn
    return {"plan_turn": pl.turn, "reach_prob": float(pl.reach_prob or 0.0) if ok else 0.0, "keep": sorted(keep), "unresolved": list(pl.unresolved)}


def roles_dig(card: dict) -> bool:
    return bool(BB.roles_of(card) & {"draw", "search", "recover"})


def hand_sim_ceiling(rules, entry: str, deck: list[str], by_turn: int = BY_TURN, trials: int = 20000, seed: int = 1, raw: dict | None = None) -> dict:
    """手札・マナ中心の入口の同時到達上限(モンテカルロ、山札を見ない引きだけ。理想の手の選択を仮定): 先攻は 5+(by_turn-1) 枚・後攻は+1枚（試行を半々で平均）を引いた中に、
    入口の部品がすべて同時に揃うか。部品ごとの要件: 名前指定=その札の枚数>=n(手札・墓地とも引いた分から)、墓地の「種類指定」(クリーチャー等)=
    墓地へ送る札(prep の役割)を引いた枚数>=n(送る手段の枚数、1枚で1体の近似)、マナの文明指定=その文明の札を引いた枚数(他の要件の札と別の札)の合計>=n。
    サーチ・ドロー・回収は数えない(下限寄り)。"""
    import random
    ls = L.load(entry)
    raw = raw if raw is not None else BB._raw_cards(rules)
    sender = {i for i in set(deck) if i in raw and "prep" in BB.roles_of(raw[i])}
    from . import entryroute as ER
    edges = ER.chain_edges(rules, sorted(set(deck)), raw)
    # 墓地へ送る札は役割(prep)だけでなく、効果データの fill 辺（捨てる・ミル・墓地へ置く）を持つ札も数える（サガの上限が実測31%を下回った 2026-12-05 の直し）
    sender |= {e["src"] for e in edges if e["kind"] == "fill" and e["src"] in set(deck)}
    named, gy_types, mana_civs = {}, [], []
    for p in ls.minimal:
        if getattr(p, "owner", 0) != 0:
            continue
        m, n = p.match or {}, getattr(p, "n", 1) or 1
        zs = [p.zone] if p.zone else list(p.zones or [])
        if m.get("name") and set(zs) & {"hand", "graveyard", "bz"}:
            named[m["name"]] = max(named.get(m["name"], 0), n)
        elif "graveyard" in zs:
            gy_types.append(n)
        elif "mana" in zs and m.get("civs"):
            mana_civs.append((set(m["civs"]), n))
    if not (named or gy_types or mana_civs):
        return {"plan_turn": None, "reach_prob": 0.0, "keep": [], "unresolved": [], "hand_only": True, "sim": True}
    rng = random.Random(seed)
    ok = 0
    k0 = 5 + max(0, by_turn - 1)   # 先攻: 初手5枚＋(by_turn-1)回引く。後攻は1ターン目から引くので +1 枚（通常開幕は先後ランダム、試行を半々で平均する）
    digger = {i for i in set(deck) if i in raw and roles_dig(raw[i]) and 0 < (rules.cards[i].cost or 0) <= by_turn}   # サーチ・ドロー・回収（マナが足りる軽さ）
    if named:   # 名前指定の部品を手札へ加える札（entryroute の tutor 辺。役割に出ない札も効果データから）も掘る札に数える
        for e in edges:
            if e["kind"] == "tutor" and e["dst"] in named and e["src"] != e["dst"] and 0 < (rules.cards[e["src"]].cost or 0) <= by_turn:
                digger.add(e["src"])
    for tr in range(trials):
        k = k0 + (tr % 2)
        order = rng.sample(deck, len(deck))
        seen, extra, nxt = order[:k], 0, k
        # 引いた掘る札を1枚ずつ使う: マナは by_turn ターン合計 by_turn*(by_turn+1)/2 を超えない範囲、1枚につき1枚多く見る（効果データの枚数ではなく1の近似）
        mana = by_turn * (by_turn + 1) // 2
        used_dig = set()   # 理想の手の選択: 見えた掘る札のうち安いものから順に使う（使った札の位置は印で管理）
        while nxt < len(order):
            cands = [j for j, c in enumerate(seen) if c in digger and j not in used_dig and rules.cards[c].cost <= mana]
            if not cands:
                break
            j = min(cands, key=lambda j: rules.cards[seen[j]].cost)
            used_dig.add(j)
            mana -= rules.cards[seen[j]].cost
            seen.append(order[nxt])
            nxt += 1
        cnt = Counter(seen)
        if any(cnt[c] < n for c, n in named.items()):
            continue
        rest = list(seen)
        for c, n in named.items():   # 要件の札は別の用途に使わない
            for _i in range(n):
                rest.remove(c)
        if gy_types and sum(1 for c in rest if c in sender) < max(gy_types):
            continue
        used = max(gy_types) if gy_types else 0
        for c in [c for c in rest if c in sender][:used]:
            rest.remove(c)
        if all(sum(1 for c in rest if set(rules.cards[c].civs) & civs) >= n for civs, n in mana_civs) and len(rest) >= sum(n for _, n in mana_civs[-1:]):
            ok += 1
    return {"plan_turn": None, "reach_prob": ok / trials, "keep": sorted(named), "unresolved": [], "hand_only": True, "sim": True}


def hand_ceiling(entry: str, deck: list[str], by_turn: int = BY_TURN) -> dict:
    """場・墓地に部品が無い入口(サガ等、手札・マナ中心)の上限: 入口の部品の札が by_turn までの引きで手札にそろう確率(山札を見ない解析、サーチ・ドローは数えない=下限寄り)。"""
    need = KR.parts_of(entry)
    hp = B.hand_prob(deck, sorted(need), by_turn, deck_size=len(deck) or 40)
    return {"plan_turn": None, "reach_prob": float(hp), "keep": sorted(need), "unresolved": [], "hand_only": True}


def needs_rebuild(c: dict, target: float = TARGET) -> bool:
    """上限が目標を下回る = 引きの確率だけで目標に届かない。"""
    return c["reach_prob"] < target


def _groups(deck: list[str], keep) -> list[str]:
    return [i for i in dict.fromkeys(deck) if i not in keep]


def rebuild(rules, goal, deck: list[str], *, by_turn: int = BY_TURN, max_steps: int = 6, plan_fn=None, ceil_fn=None, cands: dict | None = None, log=None, seconds: float = 240, clock=None, per_role: int = 12, stop_at: float | None = None) -> dict:
    """上限を上げる貪欲な入れ替え。戻り: {deck, before, after, swaps, keep}。"""
    ceiling_ = ceil_fn or (lambda d: ceiling(rules, goal, d, by_turn, plan_fn))
    base = ceiling_(deck)
    keep = set(base["keep"])
    raw = BB._raw_cards(rules) if cands is None else {}
    if cands is None:
        core = {i: n for i, n in Counter(deck).items() if i in keep}
        cands = BB.candidates(rules, core, raw, per_role=per_role)
    pool = [i for v in cands.values() for i in v]
    if raw:   # 早期展開の手段(踏み倒し・軽減・墓地肥やし・サーチ)の発生源を、効果データから候補に足す(entryroute.enablers)
        try:
            from . import entryroute as ER
            civs = BB.core_civs(rules, {i: 1 for i in keep if i in rules.cards})
            allc = [i for i in raw if i in rules.cards and not BB._test(i) and not BB.missing_effect(rules.cards[i]) and (rules.cards[i].cost or 0) <= BB.MAX_COST
                    and set(rules.cards[i].civs) - {"zero"} and set(rules.cards[i].civs) <= civs and not rules.cards[i].evolve_from]
            en = ER.enablers(rules, allc, sorted(keep & set(rules.cards)), raw)
            for kinds in en.values():
                for srcs in kinds.values():
                    pool += [x for x in srcs[:6] if x not in pool and x not in keep]
        except Exception as ex:   # 抽出に失敗しても役割の候補だけで続ける
            if log:
                log(f"enablers 失敗: {ex}")
    import time
    clock = clock or time.time
    t0 = clock()
    cur, cur_deck, swaps = base, list(deck), []
    for _ in range(max_steps):
        best = None
        if clock() - t0 > seconds or (stop_at is not None and cur["reach_prob"] >= stop_at):
            break
        for g in _groups(cur_deck, keep):
            for new in pool:
                if new in cur_deck or new == g:
                    continue
                if clock() - t0 > seconds:   # 予算切れ: ここまでの最良で止める
                    break
                d2 = [new if x == g else x for x in cur_deck]
                c2 = ceiling_(d2)
                if c2["reach_prob"] > cur["reach_prob"] and (best is None or c2["reach_prob"] > best[0]["reach_prob"]):
                    best = (c2, g, new, d2)
        if best is None:
            break
        c2, g, new, d2 = best
        swaps.append({"out": g, "in": new, "n": cur_deck.count(g), "reach_before": round(cur["reach_prob"], 4), "reach_after": round(c2["reach_prob"], 4)})
        if log:
            log(f"  入れ替え {g}→{new}: {cur['reach_prob']:.4f} → {c2['reach_prob']:.4f}")
        cur, cur_deck = c2, d2
        keep |= set(c2["keep"])
    return {"deck": cur_deck, "before": base, "after": cur, "swaps": swaps, "keep": sorted(keep)}


def save_deck(entry: str, src_name: str, r: dict, out_dir: Path = OUT_DIR) -> Path:
    name = f"rebuilt_{entry}_{src_name}"
    out_dir.mkdir(parents=True, exist_ok=True)
    p = out_dir / f"{name}.yaml"
    note = f"組み直し: {src_name} から {len(r['swaps'])} 回入れ替え、{BY_TURN}T 到達の上限 {r['before']['reach_prob']:.4f} → {r['after']['reach_prob']:.4f}"
    p.write_text(yaml.safe_dump({"name": name, "note": note, "combos": [entry], "deck": r["deck"]}, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return p


def run_rebuild(rules, entries: list[str], decks: dict[str, list[str]], *, target: float = TARGET, by_turn: int = BY_TURN, save: bool = True,
                out_dir: Path = OUT_DIR, plan_fn=None, cands=None, log=print, min_gain: float = 0.0, measure_games: int = 0, measure=None, finish: dict | None = None, left=None) -> dict:
    finish = finish or {}
    """全(入口, デッキ)の組の到達上限を判定し、届かない組は組み直す。部品の無い入口（サガ等）は skipped。"""
    rows = []
    stopped = False   # left() は全体の残り秒。尽きたら残りの組は飛ばす（日次の時間枠を超えないため）
    for e in entries:
        if left is not None and left() <= 0:
            stopped = True
            break
        try:
            goal = _goal(e)
        except Exception as ex:
            rows.append({"entry": e, "error": f"{type(ex).__name__}: {ex}"})
            continue
        eff = target / max(finish.get(e) or DEFAULT_FINISH, 0.05)   # キル率 ≒ 到達上限 × 勝ち切り率 ≥ target ⇔ 到達上限 ≥ target / 勝ち切り率
        hand_only = not goal.parts
        if hand_only and not KR.parts_of(e):
            rows.append({"entry": e, "skipped": "no_parts"})
            continue
        for dn, d in decks.items():
            if dn.startswith("rebuilt_") or "fill" in dn:
                continue   # 組み直し済み・無能力の穴埋め入りは対象外
            if not any(c in d for c in ([p.card for p in goal.parts] or list(KR.parts_of(e)))):
                continue   # 入口の部品を1枚も持たない組は対象外
            if left is not None and left() <= 0:
                stopped = True
                break
            try:
                c = hand_sim_ceiling(rules, e, d, by_turn) if hand_only else ceiling(rules, goal, d, by_turn, plan_fn)
                row = {"entry": e, "deck": dn, "plan_turn": c["plan_turn"], "reach_ceiling": round(c["reach_prob"], 4), "needs_rebuild": needs_rebuild(c, eff), "reach_needed": round(eff, 3)}
                if row["needs_rebuild"]:
                    fn = (lambda dk: hand_sim_ceiling(rules, e, dk, by_turn, trials=4000)) if hand_only else None
                    r = rebuild(rules, goal, d, by_turn=by_turn, plan_fn=plan_fn, cands=cands, ceil_fn=fn, stop_at=eff)
                    row.update(after=round(r["after"]["reach_prob"], 4), swaps=r["swaps"], plan_turn_after=r["after"]["plan_turn"],
                               rebuilt_meets=r["after"]["reach_prob"] >= eff)
                    if measure_games and r["swaps"]:   # 組み直し後のデッキを小さく実測（8局など）。元との比較用に両方測る
                        m = measure or KR.measure_kill
                        for key, dk in (("kill_before", d), ("kill_after", r["deck"])):
                            row[key] = m(rules, e, dk, range(1, 1 + measure_games), max_turn=by_turn)[0].get("kill_estimate")
                    if save and r["after"]["reach_prob"] - c["reach_prob"] > min_gain and r["swaps"]:
                        row["saved"] = str(save_deck(e, dn, r, out_dir).relative_to(ROOT) if out_dir == OUT_DIR else save_deck(e, dn, r, out_dir))
            except Exception as ex:
                row = {"entry": e, "deck": dn, "error": f"{type(ex).__name__}: {ex}"}
            rows.append(row)
            log(f"rebuild {e}@{dn}: {row.get('reach_ceiling', row.get('error'))} → {row.get('after', '-')}")
    judged = [r for r in rows if "reach_ceiling" in r]
    return {"target": target, "by_turn": by_turn, "judged": len(judged), "need_rebuild": sum(r["needs_rebuild"] for r in judged),
            "rebuilt_meets": sum(bool(r.get("rebuilt_meets")) for r in judged), "errors": sum("error" in r for r in rows), "stopped_by_time": stopped, "rows": rows}
