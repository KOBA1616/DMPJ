"""候補 → 最小盤面 → 証明書 → submit → 検証 → 登録 を一本で流す共通の入口（2026-11-28）。

札の ID・起点・墓地条件は書かない。すべて候補（データ）か引数で渡す。起点を省くと盤面から自動で取る
（search/origins.py）。縮約（minboard）で最小盤面 M を求め、M で証明書（certify）を作り、回帰があれば
submit_board 経由で verify.register へ渡す。登録簿へ書くのは verify.register だけ。

  cand = {"id": "x", "name": "…", "core": [{"id": "dm…"}], "bz": [...], "graveyard": [...], "hand": [...],
          "mana": 5, "origin": None}          # origin: 札 ID / 起点キー / None(自動)
  rep = run_candidate(rules, cand)            # 4枚組・5枚組・自動探索の出力のどれも同じ形
  rep["stage"]  # none(回帰なし) / certified(証明書のみ) / registered
"""
from __future__ import annotations

from collections import Counter
from pathlib import Path

from ..base import registry
from ..base.loopspec import LoopSpec
from ..eval import loop_entry as LE
from ..search.api import compose as C
from ..search.api import auto_origins, origin_key
from . import certify as Z
from .candidate import CandidateSpec
from . import minboard as MB
from . import submit as S
from .stage2 import win_cores

REPO = S.REPO
FIND = dict(laps_max=6, max_nodes=2500, tries=6, inner_first=True)   # inner_first: 1手の中で回る型（サガ）を周回の探索より先に調べる


_PAR: list = []    # fork した子プロセスが読む（起点ごとの (エンジン, 起点キー)）。引数で渡さず、局面の複製を避ける


def _find_one(i: int, find: dict):
    e0, k = _PAR[i]
    return C.find_loop(e0, k, **find)


def find_loops(origins: list, find: dict, workers: int = 1) -> list:
    """起点ごとの C.find_loop の結果のリスト（origins と同じ順）。workers>1 なら fork したプロセスで並列に回す
    （起点は互いに独立。結果は workers=1 と同じ。起点が None のものは None）。fork が使えない環境は逐次に戻す。"""
    live = [(e0, k) for e0, k in origins if e0 is not None]
    if workers <= 1 or len(live) <= 1:
        return [None if e0 is None else C.find_loop(e0, k, **find) for e0, k in origins]
    import multiprocessing as mp
    from concurrent.futures import ProcessPoolExecutor
    try:
        ctx = mp.get_context("fork")
    except ValueError:
        return [None if e0 is None else C.find_loop(e0, k, **find) for e0, k in origins]
    _PAR[:] = live
    try:
        with ProcessPoolExecutor(max_workers=min(workers, len(live)), mp_context=ctx) as ex:
            res = list(ex.map(_find_one, range(len(live)), [find] * len(live)))
    finally:
        _PAR.clear()
    it = iter(res)
    return [None if e0 is None else next(it) for e0, k in origins]


def _zones(spec: dict) -> dict:
    p0 = spec["p0"]
    return {z: list(p0.get(z) or []) for z in ("bz", "graveyard", "hand")}


def _fit_to_deck(board: dict, deck: list[str] | None, keep: set[str]) -> dict:
    """縮約した盤面の札のうち、指定デッキの枚数を超える札（縮約用の穴埋め札など、デッキに無い札）を、デッキに残っている札（keep=中核は除く）で代用する。
    足りなければ落とす。deck が None なら何もしない。"""
    if not deck:
        return board
    have, used = Counter(deck), Counter()
    out = {z: [] for z in board}
    over = []
    for z, ids in board.items():
        for c in ids:
            if used[c] < have[c]:
                used[c] += 1
                out[z].append((c, False))
            else:
                out[z].append((c, True))
    spare = [c for c, n in (have - used).items() if c not in keep for _ in range(n)]
    res = {}
    for z, items in out.items():
        res[z] = []
        for c, bad in items:
            if not bad:
                res[z].append(c)
            elif spare:
                res[z].append(spare.pop(0))
    return res


def _at_origin(eng, k: str):
    """起点キー k が自分（プレイヤー0）の選択肢に出る選択点まで、パスで進めたエンジンの複製。着く前に終われば None。"""
    e0 = eng.clone()
    while (d := e0.advance()) is not None and not (d["player"] == 0 and k in [o["key"] for o in d["options"]]):
        ks = [o["key"] for o in d["options"]]
        e0.answer([ks.index("pass")] if "pass" in ks else ([0] if d["min"] <= 1 <= d["max"] and ks else list(range(max(d["min"], 0)))[: d["max"]]))
    return e0 if d is not None else None


def run_candidate(rules, cand: "dict | CandidateSpec", *, shrink: bool = True, submit: bool = True, seed: int = 1, path=registry.PATH,
                  root: Path = REPO, find: dict | None = None, workers: int = 1, **submit_kw) -> dict:
    """候補 dict を最初から最後まで流す。戻り: {stage, origin, certificate, minimal, evidence, row, tests}。"""
    cand = CandidateSpec.coerce(cand)   # 知らないキーは ValueError（dict もそのまま渡せる）
    find = {**FIND, **(find or {})}
    cid, name, core = cand["id"], cand.get("name", cand["id"]), list(cand["core"])
    board = {z: list(cand.get(z) or []) for z in ("bz", "graveyard", "hand")}
    mana = cand.get("mana", 5)
    fold = cand.get("fold_gy")   # 指定した時だけ畳む（実績のある方式は、周の目録で求めたMの「必要部品＋枚数 n」）。墓地の穴埋めの区別を粗くして探索を速くする: "count"（枚数だけ）/ "type" / "effect"（効果の種類）。畳んだ盤面が新しい入口になり、証明書はその盤面で検証される
    if fold and board["graveyard"]:
        from dmsim.search.api import resolution as R
        board["graveyard"] = R.canonical_graveyard(board["graveyard"], {k for k, v in Counter(board["graveyard"]).items() if v == 1}, fold,
                                                   lambda k: tuple(rules.cards[k].types), lambda k: R.effect_signature(rules.cards[k]))
    entry, _ = S.build_entry(rules, id=cid, name=name, core=core, mana=mana, note=cand.get("note", ""), root=root, deck=cand.get("deck"), **board)
    ls = LoopSpec.from_json((root / entry).read_text(encoding="utf-8"))
    given = cand.get("origin")
    eng = LE.build(rules, ls, seed)
    if given:
        k = origin_key(given)
        origins = [(_at_origin(eng, k), k)]
    else:
        origins = auto_origins(eng)
    rep = {"id": cid, "folded": fold or None, "stage": "none", "origin": None, "certificate": None, "minimal": None, "evidence": None, "row": None, "tests": 0}
    hit = None
    origins = origins[: cand.get("max_origins", 8)]
    mode = cand.get("cycle", "auto")
    pre = find_loops(origins, find, workers) if (workers > 1 and mode is not True) else None   # 起点ごとの探索を並列に先回しする（採る起点は逐次と同じ：先頭から最初に見つかった起点）
    for oi, (e0, k) in enumerate(origins):
        if e0 is None:
            continue
        mode = cand.get("cycle", "auto")   # True: 周の目録だけ / "auto"(既定): 1周の回帰が無いか有限なら周の目録も試す / False: 1周の回帰だけ
        r = {"kind": "none"} if mode is True else (pre[oi] if pre is not None else C.find_loop(e0, k, **find))
        if mode is True or (mode == "auto" and r["kind"] != "infinite" and not r.get("inner")):   # 1手の中で回る型（inner）は周の目録の対象外（周に分かれず、目録を回すと長く掛かって閉じない）
            c = _cycle_loop(rules, e0, k, cand, rep)   # 周の組み合わせ（回復＋減らす）の回帰: 周の目録からサイクルを導いて回す（M も目録から求まる）
            if c["kind"] in MB.LOOP_KINDS:
                r = c
        if r["kind"] in MB.LOOP_KINDS:
            hit = (k, r)
            break
    if hit is None:
        return rep
    k, r = hit
    rep["origin"] = k
    if shrink and r.get("catalog_M"):   # 周の目録から導いたサイクルは、M（場・墓地の必要部品・穴埋めの枚数）を選択列から求め済み
        rep["minimal"] = {"from": "catalog_cycle", **r["catalog_M"]}
        shrink = False
    mb = None
    if shrink:   # 縮約して最小盤面 M にする（墓地は必要部品＋任意の n 枚）
        kw = {x: find[x] for x in ("laps_max", "max_nodes", "tries")}
        if r.get("inner"):   # inner は証明書の選択列を再生して成立を見る（周の目録も探索のやり直しも使わない）
            kw["inner_keys"] = r["moves"][0]
            kw["keep"] = {c["id"] for c in core}   # 証明書の選択は、中核の札は同じ札、それ以外は役割で当てはめる（縮約用の盤面は山札が filler で、引く札が変わる）
        try:
            mb = MB.minimal_board(rules, MB.board_spec(ls, seed), k, name=name, cycle=bool(cand.get("cycle", "auto")) and not r.get("inner"), **kw)
        except AssertionError:   # 縮約の判定が元の盤面で成り立たない（inner の証明書の再生が盤面の作り方でずれる）: 縮約せず渡された盤面を M とする
            if not r.get("inner"):
                rep["stage"], rep["note"] = "none", "縮約の判定が元の盤面で成り立たない（ループが再現しない）"
                return rep
            rep["minimal"] = {"from": "given_board", "note": "証明書の再生が縮約用の盤面で通らないので、渡された盤面を M とする"}
            mb = None
    if mb is None and r.get("inner") and shrink:
        board = _drop_win_on_field(rules, ls, board, core, k, r["moves"][0], me=0)   # 縮約が効かない経路でも、場の勝ち手段（part=win）は入口に入れない
    if mb is not None and shrink:
        board = _fit_to_deck(_zones(mb.spec), cand.get("deck"), {c["id"] for c in core})   # 縮約用の穴埋め札がデッキに無い時は、デッキの札で代用する
        rep["minimal"] = {"removed": len(mb.removed), "gy_required": dict(mb.gy_required), "gy_any": mb.gy_any, "hand_required": dict(mb.hand_required), "hand_any": mb.hand_any, "board": board}
        rep["tests"] = mb.tests
        entry, _ = S.build_entry(rules, id=cid, name=name, core=core, mana=mana, note=cand.get("note", ""), root=root, deck=cand.get("deck"), **board)
        ls = LoopSpec.from_json((root / entry).read_text(encoding="utf-8"))
        e1 = LE.build(rules, ls, seed)
        # 縮約後の盤面でも同じ起点から求め直す（auto_origins の鍵は盤面ごとに変わるので、起点キーで選択点まで進めて取る）。
        # 取れなければ証明書を作らない（縮約前の手を縮約後の入口に付けると再生できない）
        e0 = _at_origin(e1, k)
        r = C.find_loop(e0, k, **find) if e0 is not None else {"kind": "none"}
        if r["kind"] not in MB.LOOP_KINDS and cand.get("cycle") and e0 is not None:
            from dmsim.search.api import lapplan as LP
            c = LP.discover_cycle(e0, k, max_nodes=find["max_nodes"], required=frozenset())
            if c["kind"] == "infinite":
                r = {"kind": "infinite", "laps": c["moves"], "deltas": c["deltas"], "decks": c["decks"], "est_laps": None}
        if r["kind"] not in MB.LOOP_KINDS:
            rep["minimal"]["note"] = "縮約後の盤面で起点から回帰を求め直せない"
            return rep
    if not r.get("catalog_M") and not r.get("inner") and int(r.get("laps") or 0) < 2 and all(x >= 0 for x in r.get("deltas") or [0]):
        # 1周だけで山札も減らない＝何かを1回しただけ（手札を出し切るなど）。最小盤面で2周以上続かなければ回帰の証拠にしない
        rep["minimal"] = {**(rep["minimal"] or {}), "note": "最小盤面で1周しか続かず、山札も減らない（回帰の証拠にならない）"}
        return rep
    if r["kind"] == "infinite" and not r.get("catalog_M") and not r.get("inner") and e0 is not None:
        tail = Z.zone_deltas(e0, k, r.get("moves", []))[1:]   # 1周目は準備が混ざるので2周目以降
        if tail and sum(t["you"]["hand"] for t in tail) < 0:
            # 山札が減らなくても手札を毎周使い減らしているだけなら、いずれ止まる（回帰ではない）
            rep["minimal"] = {**(rep["minimal"] or {}), "note": "周ごとに手札を使い減らしている（回帰の証拠にならない）"}
            return rep
    cert = {"kind": r["kind"], "origin": k, "seed": seed, "M": {z: sorted(v) for z, v in board.items()}, "laps": r["laps"],
            "est_laps": r.get("est_laps"), "deltas": r["deltas"], "decks": r.get("decks", []),
            "moves": r.get("moves", []), "inner": bool(r.get("inner"))}
    if r.get("catalog_M"):
        cert.update(required_only=True, classify=r.get("classify"), won=r.get("won"))
        m = r["catalog_M"]   # 区別の段階: Mの必要部品は名前まで、残りの穴埋めは枚数だけ（周の目録で成功した方式。resolution.LEVELS の name / count）
        cert["resolution"] = {"graveyard": {"name": sorted(m.get("graveyard") or []), "count": int(m.get("n") or 0)}}
    if cand.get("wins", 0) and cert["kind"] in MB.LOOP_KINDS:   # 周ごとの蓄積（勝ち手段の自動選択の材料）
        cert["zone_deltas"] = Z.zone_deltas(e0, k, cert["moves"])
    rep["certificate"], rep["stage"] = cert, "certified"
    if submit and cert["kind"] in MB.LOOP_KINDS:
        kinds = (cert.get("classify") or {}).get("kinds") or []
        if "win" not in submit_kw and "loop_deck_out" in kinds:   # サイクルの正味の変化の分類から勝ち方を決める
            submit_kw = {**submit_kw, "win": "opp_deck_out"}
        ev, row = S.submit_board(rules, id=cid, name=name, core=core, mana=mana,
                                 note=(cand.get("note", "") + " " + Z.certificate_note(cert)).strip(), path=path, root=root,
                                 certificate=cert, deck=cand.get("deck"), cert_of=cand.get("cert_of"), **board, **submit_kw)
        rep.update(evidence=ev, row=row, stage="registered")
        for n, (h, core2) in enumerate(win_cores(rules, core, cert, top=cand["wins"]) if cand.get("wins") else [], 1):
            # 勝ちに変換する手が最小盤面に無い組へ、蓄積から引いた勝ち手段を part: win で足して段2を測る（#568）
            ev2, row2 = S.submit_board(rules, id=f"{cid}_w{n}", name=f"{name} + {h['name']}", core=core2, mana=mana,
                                       note=(cand.get("note", "") + " " + Z.certificate_note(cert)).strip(), path=path, root=root,
                                       certificate=cert, deck=cand.get("deck"), **board, **submit_kw)
            rep.setdefault("wins", []).append({"id": f"{cid}_w{n}", "win": h["id"], "name": h["name"], "evidence": ev2, "row": row2})
    return rep


def _drop_win_on_field(rules, ls, board: dict, core: list[dict], origin_key: str, inner_keys: list, *, me: int = 0) -> dict:
    """渡された盤面の場（bz）にある勝ち手段（core の part=win）を、証明書の再生が通る限り手札へ回して入口から外す。
    入口は「ループが始動する盤面」で、フィニッシュは段2（デッキにあればよい）。縮約が効かない経路（inner の given_board）で使う。"""
    wins = {c["id"] for c in core if c.get("part") == "win"}
    keep = {c["id"] for c in core}
    out = {z: list(v) for z, v in board.items()}
    for cid in [c for c in out.get("bz", []) if c in wins]:
        trial = {z: list(v) for z, v in out.items()}
        trial["bz"].remove(cid)
        trial["hand"] = trial.get("hand", []) + [cid]
        spec = LE.entry_spec(ls, 1)   # 山札も入口のまま（inner の証明書は山札から引く札に依るので、filler の山札では再生が通らない）
        spec["p0"]["bz"] = list(trial["bz"])
        spec["p0"]["hand"] = list(trial["hand"])
        if MB.loop_on_board(rules, origin_key, me=me, inner_keys=inner_keys, keep=keep)(spec):
            out = trial
    return out


def explain_stuck(rules, start_eng, end_eng, player: int = 0) -> dict:
    """閉路が閉じなかった時の説明: 起点と周の後の局面を成分で比べ、ずれた成分と、それを戻せる札の候補（追加部品）を返す。"""
    from dmsim.discovery import repair
    from dmsim.search.api import cycles as CY
    a, b = CY.components(start_eng, player), CY.components(end_eng, player)
    d = CY.diagnose(a, b)
    return {"differs": sorted(d["differs"]), "order_only": d["order_only"], "opp_deck": d["opp_deck"],
            "flows": repair.flows(a, b), "candidates": repair.restoring_cards(rules, a, b)[:20]}


def _cycle_loop(rules, e0, k, cand: dict, rep: dict) -> dict:
    """周の目録（search.cycles.catalog_cycle）でサイクルを導いて回し、find_loop と同じ形の結果にする。
    閉じれば kind=infinite（勝って終われば finite＋won）。閉じなければ explain_stuck の診断を rep["stuck"] に残す。"""
    from dmsim.search.api import cycles as CY
    c = CY.catalog_cycle(e0, k, budgets=tuple(cand.get("cycle_budgets", (30000, 90000))), rounds=cand.get("cycle_rounds", 2))
    rep["cycle"] = {"plan": c["plan"], "classify": c["classify"], "M": c.get("M"), "laps": len(c["laps"]), "nodes_used": c.get("nodes_used"), "stopped": c.get("stopped"), "result": c.get("result")}
    if not c["ok"]:
        end = e0
        for keys in c["laps"]:
            rr = C.replay(end, k, [tuple(x) if isinstance(x, list) else x for x in keys])
            if rr is None:
                break
            end = rr[0]
        rep["stuck"] = {**explain_stuck(rules, e0, end), "at": c.get("stuck")}
        return {"kind": "none"}
    decks = [v[0] for v in c["vectors"]]
    won = (c.get("result") or {}).get("winner") == 0
    return {"kind": "finite" if won else "infinite", "laps": len(c["laps"]), "moves": c["laps"], "decks": decks,
            "deltas": [b - a for a, b in zip(decks, decks[1:])], "est_laps": len(c["laps"]),
            "catalog_M": c.get("M"), "classify": c["classify"], "won": c.get("result")}
