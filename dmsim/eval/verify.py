"""登録簿へ書く前の検証（S4、docs/registry-design.md §3）。登録簿（dmsim.base.registry）へ書くのはここの register だけ。

検証は順に行い、最初に落ちた所で止める（どこで落ちたかを rejected に残す）:
1. cards   … 中核の札に ID があり、カードデータにある。
2. type    … 今の物差しで測れる型か。ループ型・ロック型（受け身）は測れる。リソース型・攻撃型だけの候補は目盛りが未実装（設計書 §6 タスク11・12）。
3. entry   … 入口局面（data/loops/entry/*.json）があって読める。手順の文だけでは再生できない。
   能動ロック（lock_mode="active"）は entry の代わりに setup（ロック成立の局面）と policy（与えた自分の方針）を使い、
   4 を lock に置き換える: lockcheck.run_lock_to_end を prefer_policy(*policy) で回し、相手の山札切れまで勝てた割合が KNOWN_MIN 以上。
   受け身の lock_probe を前提にする make_full_lock_judge は能動ロックを見つけられないので使わない（§8.2）。
4. ruler   … 物差し（ruler.judge）で、入口をシードで配り直した局面を各シード1局（ruler_control.run_one と同じ測り方）。
             段2（ループ・ロックによる勝ち）の到達率が KNOWN_MIN 以上。対局の失敗が混ざれば不合格。
5. replay  … 同じシードをもう一度回して、開始局面の指紋・段1・段2・勝ち方・勝ったターンが一致する（再現性）。

数字を合わせる調整はしない: 閾値は陽性対照と同じ KNOWN_MIN、測り方は入口局面の既定（budget）をそのまま使う。
"""
from __future__ import annotations

import os
import datetime as _dt
import subprocess

from ..base import registry
from ..base.registry import Candidate, Evidence
from ..base.store import REPO
from ..base.loopspec import LoopSpec
from . import loop_entry as le
from .ruler_control import KNOWN_MIN, run_one

MEASURABLE = ("loop", "lock")
REPLAY_SEEDS = 2
MAX_MACROS = 8      # 勝った局の手順を何本まで残すか（search.macro が1本ずつ手にする）


def _commit() -> str | None:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=REPO, capture_output=True, text=True, timeout=10).stdout.strip() or None
    except Exception:
        return None


def _version() -> dict:
    from .validity import fingerprint
    return {"fingerprint": fingerprint(REPO), "commit": _commit(), "measured_at": _dt.date.today().isoformat()}


def _key(row: dict) -> tuple:
    return (row["start"], row["stage1"], row["stage2"], row["via"], row["win_turn"], row["error"])


def verify(rules, cand: Candidate, *, known_min: float = KNOWN_MIN) -> Evidence:
    checks: list[dict] = []
    measured: dict = {}

    def done(passed: bool) -> Evidence:
        return Evidence(cand.digest(), passed, checks, measured, _version(), registry.ISSUER)

    def step(name: str, ok: bool, detail: str) -> bool:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        return ok

    missing = [c.get("name") for c in cand.core if not c.get("id") or c["id"] not in rules.cards]
    if not step("cards", not missing and bool(cand.core), "中核の札がカードデータにある" if not missing else f"ID が無いかカードデータに無い: {missing}"):
        return done(False)
    if not set(cand.types) & set(MEASURABLE):
        if "resource" in cand.types:
            step("type", True, "resource としてコスト対アドバンテージを測る（resource.py）")
            return done(_resource(rules, cand, step, measured))
        if "attack" in cand.types:
            step("type", True, "attack として通しの4Tキル率（Mを経由せず勝ちを直接探す）で測る")
            return done(_attack(rules, cand, step, measured))
        step("type", False, f"型 {cand.types} は今の物差しで測れない")
        return done(False)
    if cand.lock_mode == "active":
        step("type", True, "lock（能動）として相手の山札切れまで回す")
        return done(_active_lock(rules, cand, step, measured, known_min))
    step("type", True, f"{'/'.join(t for t in cand.types if t in MEASURABLE)} として段1・段2で測る")
    if not cand.entry:
        step("entry", False, "入口局面が無い（手順の文だけでは再生できない）")
        return done(False)
    try:
        ls = LoopSpec.from_json((REPO / cand.entry).read_text(encoding="utf-8"))
    except Exception as ex:   # noqa: BLE001
        step("entry", False, f"入口局面を読めない: {ex}")
        return done(False)
    step("entry", True, f"{cand.entry}（{ls.name}）")

    cert = cand.certificate
    if cert:   # 合成手の回帰証明書を再生して、段1（ループ成立）の証拠にする。手の登録は使わない。段2は下の ruler で別に測る
        if not step("stage1_cert", _check_cert(rules, ls, cert, measured), measured.get("stage1_cert", {}).get("detail", "")):
            return done(False)
    cert_win = _stage2_cert(rules, ls, cert, cand, measured) if cert else False
    rows = [run_one(rules, ls, s, max_turn=cand.max_turn, budget=cand.budget) for s in cand.seeds]
    n = len(rows)
    vias: dict[str, int] = {}
    for r in rows:
        vias[str(r["via"])] = vias.get(str(r["via"]), 0) + 1
    s1 = sum(r["stage1"] for r in rows)
    s2 = sum(r["stage2"] for r in rows)
    errs = [r["seed"] for r in rows if r["error"]]
    turns = sorted({r["win_turn"] for r in rows if r["stage2"] and r["win_turn"] is not None})
    measured.update({"seeds": cand.seeds, "max_turn": cand.max_turn, "budget": le.measure_budget(ls, cand.budget),
                     "stage1": f"{s1}/{n}", "stage2": f"{s2}/{n}", "stage2_rate": round(s2 / n, 3) if n else 0.0,
                     "via": vias, "win_turns": turns, "threshold": known_min,
                     "rows": [{k: r[k] for k in ("seed", "start", "stage1", "stage2", "via", "win_turn")} for r in rows]})
    ok = n > 0 and not errs and s2 / n >= known_min
    if cert and measured.get("stage2_cert"):
        step("stage2_cert", cert_win or ok, measured["stage2_cert"]["detail"])   # ruler が通っているなら証明書の周の後から勝てなくても落とさない（passed なのに落ちた検証、で登録が RegistryError になっていた）
        ok = ok or cert_win   # 証明書の周の後から勝てるなら、段2は通る（ruler の探索がループに入れない分を補う）。ruler の値は別に残す
    if not step("ruler", ok, f"段1 {s1}/{n}・段2 {s2}/{n}（基準 {known_min}）勝ち方 {vias}" + (f"、対局の失敗 seed {errs}" if errs else "")):
        return done(False)
    measured["macros"] = [m for m in (_macro_steps(rules, ls, r["seed"], cand) for r in rows if r["stage2"] and r["win_turn"] == 1)
                          if m is not None][:MAX_MACROS]
    again = [run_one(rules, ls, s, max_turn=cand.max_turn, budget=cand.budget) for s in cand.seeds[:REPLAY_SEEDS]]
    diff = [a["seed"] for a, b in zip(again, rows) if _key(a) != _key(b)]
    if not step("replay", not diff, f"seed {cand.seeds[:REPLAY_SEEDS]} を回し直して一致" if not diff else f"回し直すと結果が変わる seed {diff}"):
        return done(False)
    return done(True)


def _check_cert(rules, ls, cert: dict, measured: dict) -> bool:
    """証明書の選択列を入口局面から再生する。結果は measured['stage1_cert']（段2の stage2 とは別の欄）。"""
    from ..search.api import compose as C
    try:
        e = le.build(rules, ls, int(cert.get("seed", 1)))
        from ..search.api import origin_key
        k = origin_key(cert["origin"])   # 札 ID は攻撃の起点、':' を含めば起点キーそのまま（メインの play: など）
        while (d := e.advance()) is not None and not (d["player"] == 0 and k in [o["key"] for o in d["options"]]):
            ks = [o["key"] for o in d["options"]]
            e.answer([ks.index("pass") if "pass" in ks else 0])
        r = C.check_certificate(e, k, cert.get("moves", []), inner=bool(cert.get("inner")), required_only=bool(cert.get("required_only")))
    except Exception as ex:   # noqa: BLE001
        r = {"ok": False, "laps": 0, "deltas": [], "error": str(ex)}
    detail = (f"証明書を再生して {r['laps']}/{len(cert.get('moves', []))} 周が回帰（山札の差分 {r['deltas']}）" if r["ok"]
              else f"証明書を再生できない（{r['laps']} 周で止まる）{r.get('error', '')}")
    measured["stage1_cert"] = {"ok": r["ok"], "laps": r["laps"], "deltas": r["deltas"], "origin": cert.get("origin"), "detail": detail}
    return r["ok"]


THICK_SHIELDS = 30   # 殴りでは届かない枚数
WIN_KINDS = ("effect", "state", "deck_out", "loop_deck_out", "lock")


def _stage2_cert(rules, ls, cert: dict, cand: Candidate, measured: dict) -> bool:
    """段2: 証明書の周を n 周ぶん再生した局面（n = 1..周回数）から、通常の探索で自分の勝ちまで届くかを測る（手の登録は使わない）。
    勝ちに数えるのは、効果・特殊勝利・相手の山札切れ・ロック、と、盾30枚の壁をループで割り切った殴り勝ち（シールド）。自分の山札切れでの負けは数えない。
    ループは任意回数回せるので、どの周回数からでも勝ちに届けば段2とする。結果は measured['stage2_cert']（ruler の段2とは別の欄）。"""
    from ..play_api import play_cheat as play_game
    from ..search.api import compose as C, macro
    from .lockcheck import lock_probe
    origin_key = cert["origin"] if ":" in str(cert["origin"]) else f"attack:{cert['origin']}:player"   # 起点は札ID（攻撃）か、起点の鍵そのもの
    rows, best = [], None
    try:
        from ..engine import scenario
        spec = le.entry_spec(ls, int(cert.get("seed", 1)))
        spec["p1"] = dict(spec["p1"], shield=["T001"] * THICK_SHIELDS)   # 相手の盾を厚くして、周回なしの殴り勝ちを封じる（ループ由来の勝ちだけを測る）
        e = scenario.build(rules, spec, first_player=0)
        while (d := e.advance())["kind"] != "attack":
            ks = [o["key"] for o in d["options"]]
            e.answer([ks.index("pass") if "pass" in ks else 0])
        cur = e
        was = macro._ENABLED
        macro.enable(False)
        try:
            for lap, keys in enumerate([None] + list(cert.get("moves", []))):   # lap 0 = ループなし（入口のまま）。周回の価値を測る基準
                if keys is not None:
                    r = C.replay(cur, origin_key, [tuple(k) for k in keys])
                    if r is None or r[1] != "attack":
                        break
                    cur = r[0]
                res, _ = play_game(rules, le.deck_of(ls), [], int(cert.get("seed", 1)), first_player=0, max_turn=cand.max_turn,
                                   budget=le.measure_budget(ls, cand.budget), start=cur.clone(), lock_judge=lock_probe)
                # 盾30枚の壁は通常のターンでは割れない。ループ（res.loops）が成立したうえでの殴り勝ちは、ループで盾を割り切った勝ち（シールド）として数える
                win = (res.kind in WIN_KINDS or (res.kind == "direct_attack" and bool(res.loops))) and res.lost != "deck_out" and not res.error
                rows.append({"laps": lap, "kind": res.kind, "turn": res.kill_turn, "win": bool(win), "lost": res.lost, "error": res.error,
                             "loops": len(res.loops)})
                if win and (best is None or (rows[-1]["turn"] or 99) < (best["turn"] or 99)):
                    best = rows[-1]   # 最も早く勝てた周回数（0周を含む）
        finally:
            macro._ENABLED = was
    except Exception as ex:   # noqa: BLE001
        rows.append({"error": f"{type(ex).__name__}: {ex}"[:200], "win": False})
    base_win = bool(rows and rows[0].get("laps") == 0 and rows[0].get("win"))   # 0周でも同じ勝ち方で勝てるなら、ループの寄与は無い
    entry_turn = None
    try:   # 入口の盤面が揃うまでの速さ（静的な見積り）。総ターンの目安 = 入口 + 入口後の勝ちのターン − 1
        from . import speed_bound as SB
        entry_turn = SB.static_bound(rules, sorted(cand.core_ids("loop")))["turn"] if cand.core else None
    except Exception:   # noqa: BLE001
        entry_turn = None
    beats = [r["laps"] for r in rows if r.get("kind") == "direct_attack" and r.get("lost") != "deck_out"]
    est = (entry_turn + best["turn"] - 1) if best and entry_turn and best.get("turn") else None
    detail = (f"証明書の {best['laps']} 周の後から {best['kind']} で勝ち（入口後のターン {best['turn']}、入口 {entry_turn}、総ターンの目安 {est}。0周は{'勝てる＝探索が自力でループを回す' if base_win else '勝てない＝証明書の周が要る'}）" if best
              else f"証明書の周の後から勝てない（{[(r.get('laps'), r.get('kind')) for r in rows]}）")
    if not best and beats:
        detail += f"。殴り勝ちは周回数 {beats} で出るが、ループ勝ちに数えない（別欄 beat_laps）" + (
            "。周回なし（0）でも殴り勝ちなので、ループの価値は測れない（入口の盤面が相手に対して強すぎる）" if 0 in beats else "")
    measured["stage2_cert"] = {"ok": best is not None, "rows": rows, "beat_laps": beats, "base_win": base_win,
                              "entry_turn": entry_turn, "est_turn": est, "detail": detail}
    return best is not None


def _macro_steps(rules, ls, seed: int, cand: Candidate) -> dict:
    """勝った局の手順（自分の決定の (種類, 選んだ意味キー)）。最初のマナチャージは除き、その後の決定から勝つまで。入口のターン（自分の1ターン目）に勝った局だけ。
    探索がこの手順を1手として使う（search.macro）。ruler_control.run_one と同じ局面・同じ設定で回し直して取る。"""
    from ..engine import scenario
    from ..play_api import play_cheat as play_game
    from .lockcheck import lock_probe
    from .ruler_control import _deck, _entry_spec, vary
    deck = _deck(ls)
    e = scenario.build(rules, _entry_spec(vary(rules, ls, seed), deck, seed), first_player=0)
    res, eng = play_game(rules, deck, [], seed, first_player=0, max_turn=cand.max_turn, budget=le.measure_budget(ls, cand.budget),
                         start=e, lock_judge=lock_probe)
    if res.kill_turn != 1:
        return None            # 手順は入口のターンの中だけ（ターンをまたぐ手順は1手にしない）
    steps = [[x["kind"], list(x["keys"])] for x in eng.log if x["p"] == 0]
    while steps and steps[0][0] == "charge":
        steps.pop(0)
    win_ids = cand.core_ids("win")
    loop_end = next((j for j, (_, ks) in enumerate(steps) if any(w in k for k in ks for w in win_ids)), None)
    # loop_end: 勝ち手段の札に初めて触れる手の位置。そこまでがループ部分、以降が勝ちへの変換部分（§23）
    return {"seed": seed, "win_kind": res.kind, "n_steps": len(steps), "steps": steps, "loop_end": loop_end}


def _lock_spec(rules, spec: dict, seed: int, opp_level: int):
    """成立局面の spec。deck（実デッキ）があれば手札の残り・盾・山札をシードで配る（resource._deal と同じ流儀）。
    相手は search.opponent.resistance(opp_level) のデッキ。opp_mana 枚を相手のマナに置く。"""
    from ..search.api import resistance
    from . import resource as rs
    model, odeck = resistance(opp_level)
    if spec.get("deck"):
        from ..cards.decks import load_deck
        deck = load_deck(spec["deck"])
        out = rs._deal(spec, deck, seed)
        out["p1"] = {"mana": odeck[-int(spec.get("opp_mana", 6)):]}
        out["deck_size"] = len(odeck) - int(spec.get("opp_mana", 6))
        out["filler"] = odeck[-1]
    else:
        out = {**{k: v for k, v in spec.items() if k not in ("note", "hand_fill", "opp_mana")}, "seed": seed}
    return out, model


def _lock_row(rules, spec: dict, seed: int, cand: Candidate, opp_level: int = 0) -> dict:
    from ..engine import scenario
    from .lockcheck import prefer_policy, run_lock_to_end
    from .ruler_control import start_key
    sp, model = _lock_spec(rules, spec, seed, opp_level)
    e = scenario.build(rules, sp, first_player=0)
    if model is not None:
        model.setup(e)
    run = run_lock_to_end(e, 0, my_policy=prefer_policy(*cand.policy, avoid=tuple(cand.policy_avoid)),
                          opp_policy=model.policy if model is not None else None)
    return {"seed": seed, "opp_level": opp_level, "start": start_key(e), "stage1": False, "stage2": run.won, "via": "lock" if run.won else None,
            "win_turn": run.win_turn, "error": None, "own_deck_left": run.own_deck_left, "broken": run.broken,
            "broken_turn": run.broken_turn, "opp_mana_end": len(e.zlist("mana", 1))}


def _active_lock(rules, cand: Candidate, step, measured: dict, known_min: float) -> bool:
    """能動ロック。相手の段階 cand.opp_levels のそれぞれで、勝てた割合が known_min 以上なら通す（全段階で）。"""
    import json
    if not cand.setup or not cand.policy:
        return step("entry", False, "能動ロックには setup（成立局面）と policy（与える方針）が要る")
    try:
        spec = json.loads((REPO / cand.setup).read_text(encoding="utf-8"))
    except Exception as ex:   # noqa: BLE001
        return step("entry", False, f"成立局面を読めない: {ex}")
    step("entry", True, f"{cand.setup}、与えた方針 {cand.policy}（除く {cand.policy_avoid}）")
    measured.update({"seeds": cand.seeds, "lock_mode": "active", "policy": cand.policy, "policy_avoid": cand.policy_avoid,
                     "stage1": "対象外（ロックは段2の経路）", "threshold": known_min, "by_opp_level": {}})
    ok_all, rows_all = True, []
    for lvl in cand.opp_levels:
        rows = [_lock_row(rules, spec, s, cand, lvl) for s in cand.seeds]
        rows_all += rows
        n, won = len(rows), sum(r["stage2"] for r in rows)
        why: dict[str, int] = {}
        for r in rows:
            if r["broken"]:
                k = r["broken"].split("（")[0].split(":")[0]
                why[k] = why.get(k, 0) + 1
        measured["by_opp_level"][lvl] = {"stage2": f"{won}/{n}", "stage2_rate": round(won / n, 3) if n else 0.0,
                                         "distinct_starts": len({r["start"] for r in rows}), "broken": why,
                                         "own_deck_left": sorted({r["own_deck_left"] for r in rows})}
        ok_all &= n > 0 and won / n >= known_min
    measured["rows"] = rows_all
    lv = measured["by_opp_level"]
    measured["stage2"] = " / ".join(f"段階{k} {v['stage2']}" for k, v in lv.items())
    if not step("lock", ok_all, f"相手の山札切れまで勝ち {measured['stage2']}（基準 {known_min}）。破れた理由 "
                + "、".join(f"段階{k} {v['broken']}" for k, v in lv.items())):
        return False
    again = [_lock_row(rules, spec, s, cand, cand.opp_levels[0]) for s in cand.seeds[:REPLAY_SEEDS]]
    diff = [a["seed"] for a, b in zip(again, rows_all) if _key(a) != _key(b)]
    return step("replay", not diff, f"seed {cand.seeds[:REPLAY_SEEDS]} を回し直して一致" if not diff else f"回し直すと結果が変わる seed {diff}")


def _contrib(rules, cand: Candidate, measured: dict) -> dict:
    """組の寄与（中核のループ部品をつなぎ札に置き換えた対照との同一シード差）を measured["values"]["contribution"] に記録する。
    相手 cand.contrib["opp_level"]、自分の cand.contrib["max_turn"] ターン目の終わりの値（eval.attack.VALUES）。足切りには使わない。"""
    import yaml as _y
    from ..base.store import REPO
    from . import attack as A
    from .contrib import remove_pair
    c = dict(cand.contrib or {})
    from ..cards.decks import load_deck
    deck = load_deck(c["deck"])
    lvl, t = c.get("opp_level", "2b"), int(c.get("max_turn", 4))
    seeds = range(1, int(c.get("seeds", 20)) + 1)
    core = sorted(cand.core_ids("loop"))
    base = remove_pair(deck, core)
    kw = dict(opp_level=lvl, max_turn=max(t, 4), budget=cand.budget or 200)
    w = [A.run_one(rules, deck, s, **kw) for s in seeds]
    wo = [A.run_one(rules, base, s, **kw) for s in seeds]
    out = {"opp_level": lvl, "turn": t, "core_removed": core, "seeds": len(seeds),
           "by_value": {v: A.pair_contribution(w, wo, t, v) for v in c.get("values") or list(A.VALUES)}}
    measured.setdefault("values", {})["contribution"] = out
    return out


def _resource(rules, cand: Candidate, step, measured: dict) -> bool:
    """リソース型: 足切りせず値を記録して通す（ユーザー方針 2026-11-14: リソース型は値で順位づけ）。
    値は measured["values"]: resource（効率 adv・得た量）と、contrib があれば組の寄与。"""
    from . import resource as rs
    if not cand.setup:
        return step("entry", False, "リソース型には setup（入口の局面）が要る")
    spec, deck = rs.load_setup(cand.setup)
    step("entry", True, cand.setup)
    rows = [rs.measure_one(rules, spec, deck, s, budget=cand.budget or 200) for s in cand.seeds]
    measured.update({"seeds": cand.seeds, "resource": rs.summarize(rows), "rows": rows})
    sm = measured["resource"]
    measured.setdefault("values", {})["resource"] = sm
    detail = f"効率 adv 中央値 {sm['adv_median']}（{sm['adv_min']}〜{sm['adv_max']}）・得た量中央値 {sm['gain_median']}"
    if cand.contrib:
        cb = _contrib(rules, cand, measured)["by_value"]
        detail += "。寄与 " + "・".join(f"{v} {x['diff']:+.2f}{tuple(x['ci95']) if x['ci95'] else ''}" for v, x in cb.items())
    ok = sm["n"] > 0 and sm["adv_median"] is not None
    return step("resource", ok, detail + "（足切りなし、値で順位づけ）" if ok else "測れた局がない")


def _attack(rules, cand: Candidate, step, measured: dict) -> bool:
    """攻撃型: ループの段1は免除し、通常の開幕から自分の max_turn 以内に勝つ率（通しの4Tキル率）を測る（2026-12-15 主指標の決定）。
    cand.setup はデッキの yaml。方式は2つで、良いほうを採る: (a) M を経由せず勝ちを直接探す（target=win）、(b) cand.entry（入口M）があれば、
    M に着いてから直接探索で勝ち切る（target=m）。サガは (a) 4% に対し (b) 21%（幅300）で、(a) だけでは過小評価になる（2026-12-16）。
    足切りは「1局以上勝つ」だけで、率は measured["values"]["attack"] に残して順位づける。"""
    from ..cards.decks import load_deck
    from .api import KillSettings, measure_kill_with
    if not cand.setup:
        return step("entry", False, "攻撃型には setup（デッキの yaml）が要る")
    deck = load_deck(cand.setup)
    step("entry", True, cand.setup)
    width = max(min(int(cand.budget or 300), 3000), 50)   # 探索幅は budget 欄で指定（上限3000）。user1 は 100→2/24・300→2/24・1000→6/24・3000→10/24 で3000でも頭打ちにならない（2026-12-15）
    mt = max(int(cand.max_turn), 1) if cand.max_turn > 2 else 4
    workers = min(os.cpu_count() or 1, 4)
    seeds = list(cand.seeds)
    routes = {}
    summ, _ = measure_kill_with(rules, deck, [], seeds, KillSettings(info="cheat", target="win", max_own_turn=mt, width=width, workers=workers))
    routes["win"] = summ
    if cand.entry:
        from pathlib import Path as _P
        name = _P(cand.entry).relative_to("data/loops/entry").with_suffix("").as_posix() if cand.entry.startswith("data/loops/entry/") else cand.entry
        sm, _ = measure_kill_with(rules, deck, [name], seeds, KillSettings(info="cheat", target="m", finish=("direct",), max_own_turn=mt, width=min(width, 1000), workers=workers))
        routes["m"] = sm
    best_k = max(routes, key=lambda k: routes[k].kill_rate)
    b = routes[best_k]
    measured.update({"seeds": seeds, "max_turn": mt, "attack": {"n": b.n, "kill": b.kill, "kill_rate": b.kill_rate, "kill_ci": list(b.kill_ci),
                     "causes": b.causes, "basis_hash": b.basis_hash, "route": best_k,
                     "routes": {k: {"kill": v.kill, "n": v.n, "kill_rate": v.kill_rate} for k, v in routes.items()}}})
    measured.setdefault("values", {})["attack"] = {"kill_rate": b.kill_rate, "kill_ci": list(b.kill_ci), "route": best_k}
    return step("attack", b.n > 0 and b.kill > 0, f"通しの{mt}Tキル率 {b.kill}/{b.n}（{b.kill_rate}、方式 {best_k}、全方式 " + "・".join(f"{k} {v.kill}/{v.n}" for k, v in routes.items()) + "、足切りは1局以上、率で順位づけ）")


def register(rules, cand: Candidate, *, path=registry.PATH, purpose: str = "eval") -> tuple[Evidence, dict]:
    """検証して登録簿に書く（通れば entries、落ちれば rejected）。調整用の経路は purpose="tuning"（holdout は書けない）。"""
    ev = verify(rules, cand)
    return ev, registry.record(cand, ev, path=path, purpose=purpose)


def record_verified(cand: Candidate, ev: Evidence, *, path=registry.PATH, purpose: str = "eval") -> dict:
    """検証済みの証拠（verify の結果）を登録簿へ書く。並列で検証した結果を親で1件ずつ書く用（登録簿へ書くのはこのファイルだけ）。"""
    return registry.record(cand, ev, path=path, purpose=purpose)
