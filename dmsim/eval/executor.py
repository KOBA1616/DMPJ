"""手順実行器（S4、2026-12-03）: 入口の局面 M に着いた後を「手順どおりに実行したら何割勝てるか」で測る（段2の判定）。

探索の強さは測らない。手順は次の2つ（どちらも選択肢の key で書いた、山札の並びを見ない条件つきの手順）:
- loop_moves : 証明書の周ごとの選択列（find_loop の結果。compose.replay で再生）
- win_moves  : ループの後に勝ちまでつなぐ自分の選択列（基準の1局を公平探索で回して記録。record_win_moves）
実行は自分の決定ごとに、次の手順の種類と key が今の選択肢にあればその手を取る（機械的）。無ければ「分岐が外れた」として
記録し、そこから公平探索（FAIR）に切り替えて続ける（fallback。探索で勝てたかは別の欄）。山札の並びは一切見ない。

内訳 cause（勝てなかった、または探索に頼った局の理由）:
  loop_replay  … 証明書のループが再生できない（引きなどで選択肢が変わった）
  win_step     … 勝ち手順の途中で選択肢が合わない（分岐が外れた）
  need_card    … 手順に要る中核の札がこの局では選択肢に無い（引けていない・別の所にある）
  fallback_lost… 外れた後に探索に切り替えたが勝ち切れなかった
  no_win_moves … 勝ち手順が未記録（ループの後は最初から探索）
  opp          … 手順どおり最後まで実行したが相手の妨害などで勝てなかった
"""
from __future__ import annotations

import os
import sys

import random
from collections import Counter

from ..engine import Engine, IllegalAnswer, scenario
from ..search.api import compose as C
from ..search.api import roles as R
from ..search.api import auto_origins, origin_key
from ..search.api import charge_only_policy, own_turn
from . import loop_entry as le
from . import ruler_control as rc


def build_start(rules, ls, seed: int, opp_level: int = 0):
    """入口 M の局面（シードで配り直し、相手の盾にトリガーを置く）。ruler_control.run_one と同じ作り方。"""
    deck = rc._deck(ls)
    spec = rc._entry_spec(rc.vary(rules, ls, seed), deck, seed)
    opp = None
    if opp_level:
        from ..search.api import resistance
        opp, odeck = resistance(opp_level)
        spec["p1"] = dict(spec["p1"], shield=random.Random(seed * 104729 + opp_level).sample(odeck, opp.shields))
    return scenario.build(rules, spec, first_player=0), deck, opp


WINDOW = 8   # 台本の先読み幅（取れない手を飛ばして先の手を取れる範囲）


def _core_ids(ls) -> set:
    return set(le.core_ids(ls))


def _core_key(keys, core: set) -> bool:
    return any(len(k.split(":")) > 1 and k.split(":")[1] in core for k in keys)


def _noise(kind: str, keys, core: set) -> bool:
    """手順に入れない選択: 中核の札に関係しない、チャージ・メインの手（穴埋めの札のチャージ・使用。手札次第で変わる雑音）。"""
    return kind in ("charge", "main") and bool(keys) and "pass" not in keys and not _core_key(keys, core)


_norm = R.norm
pick = R.pick   # 役割での当てはめは search/roles.py の共通の仕組み


def tail_cycle(moves: list, max_period: int = 8) -> list | None:
    """台本の末尾が同じ手の繰り返し（ループの周）なら、その1周分を返す。回す周の数は局ごとに違う（相手の山札の枚数など）ので、
    台本が尽きたら周を足して続けるために使う。2周以上続いていなければ None。"""
    for p in range(1, max_period + 1):
        if len(moves) >= 2 * p and all(moves[-1 - k] == moves[-1 - k - p] for k in range(p)):
            return [list(m) for m in moves[-p:]]
    return None


def find_certificate_live(eng, seed: int = 0, fair: bool = True, **find) -> dict | None:
    """今の局面（M に着いた局面）から起点を自動で取って find_loop を回し、ループ手順を返す（無ければ None）。
    入口の手作り盤面と形が違う M（墓地が薄い等）でも、その局面に合う周を作る。fair=True なら見えない札を決定化した複製で探す（山札を見ない）。"""
    from ..search.api import determinized_copy
    base = determinized_copy(eng, 0, seed) if fair else eng.clone()
    for e0, k in auto_origins(base)[:8]:
        if e0 is None:
            continue
        r = C.find_loop(e0, k, **{"laps_max": 6, "max_nodes": 2500, "tries": 6, "inner_first": True, **find})
        if r["kind"] in ("finite", "infinite") and r.get("moves"):
            return {"origin": k, "moves": r["moves"], "laps": r["laps"], "kind": r["kind"], "inner": bool(r.get("inner"))}
    return None


def find_certificate(rules, ls, seed: int = 1, **find) -> dict | None:
    """入口の局面から起点を自動で取って find_loop を回し、ループ手順 {origin, moves, laps, kind} を返す（無ければ None）。"""
    eng = le.build(rules, ls, seed)
    for e0, k in auto_origins(eng)[:8]:
        if e0 is None:
            continue
        r = C.find_loop(e0, k, **{"laps_max": 6, "max_nodes": 2500, "tries": 6, "inner_first": True, **find})
        if r["kind"] in ("finite", "infinite") and r.get("moves"):
            return {"origin": k, "moves": r["moves"], "laps": r["laps"], "kind": r["kind"], "inner": bool(r.get("inner"))}
    return None


def _default_answer(d) -> list[int]:
    """起点まで進める間の既定の答え。パスがあればパス、並べ替えは全部をそのままの順、それ以外は最小枚数を先頭から。"""
    ks = [o["key"] for o in d["options"]]
    if "pass" in ks:
        return [ks.index("pass")]
    if d["kind"] == "order_cards":
        return list(range(len(ks)))
    return list(range(max(1, d.get("min", 1))))[: max(1, d.get("max", 1))]


plain_answer = _default_answer   # 公開名（通しのテスト・他の呼び手用）


def _to_origin(e, k: str):
    e0 = e.clone()
    try:
        while (d := e0.advance()) is not None and not (d["player"] == 0 and k in [o["key"] for o in d["options"]]):
            e0.answer(_default_answer(d))
    except IllegalAnswer:   # 自然な到達局面で保留中の選択（order_cards など）が既定の答えで通らない時は、起点が取れなかった扱い
        return None
    return e0 if d is not None else None


def _settle_pending(cur, roles, limit: int = 30):
    """M に着いたのが効果の解決の途中（任意効果の確認・山札や手札から札を選ぶ等）の時: 役割の既定で答えて、通常の選択点（main・charge・attack）まで進める。
    確認は yes、札選びは役割の並び（compose の近似と同じ）、並べ替えは今の並び。相手の選択は既定。"""
    from ..search.api import compose as _C
    core = set(roles[0]) if roles else set()
    for _ in range(limit):
        d = cur.advance()
        if d is None or cur.s.result or d["kind"] in ("main", "charge", "attack"):
            break
        if d["player"] != 0:
            cur.answer(_default_answer(d))
            continue
        ks = [o["key"] for o in d["options"]]
        if d["kind"] == "yes_no":
            cur.answer([ks.index("yes") if "yes" in ks else 0])
        elif d["kind"] == "choose_cards":
            n_ = max(d["min"], min(d["max"], 1))
            cur.answer(_C._role_order(cur, d, core, True)[:n_])
        else:
            cur.answer(_default_answer(d))
    return cur

SETTLE_KINDS = ("order_pending", "choose_cards", "choose_shields", "choose_replacement", "pay_mana", "yes_no")


def _settle_until(cur, d, origin: str, cap: int = 20):
    """M に着いた局面が効果の解決の途中（誘発の順番決め・対象選び・置換など）で周の起点 origin を選べない時、
    自分のターンの間だけ、途中の質問に既定で答えて先へ進める（自分: 先頭の選択肢、相手: compose の既定）。
    origin が選べる決定に着くか、メイン・攻撃などの手番の決定・ターンが変わる・勝負がつく・cap 回で止める。戻り: 止まった時の決定（または None）。"""
    turn = cur.s.turn
    for _ in range(cap):
        if d is None or cur.s.result or cur.s.turn != turn or origin in [o["key"] for o in d["options"]]:
            return d
        if d["player"] != 0:
            cur.answer(C._opp_default(d))
        elif d["kind"] not in SETTLE_KINDS:
            return d
        elif d["kind"] == "choose_shields":   # 割る盾の数は決まっている（min=max）。先頭から
            cur.answer(list(range(len(d["options"])))[: d["min"]])
        elif d["kind"] == "choose_cards":
            cur.answer(list(range(len(d["options"])))[: max(d["min"], min(d["max"], 1))])
        elif d["kind"] == "yes_no":
            ks = [o["key"] for o in d["options"]]
            cur.answer([ks.index("yes") if "yes" in ks else 0])
        else:   # order_pending・choose_replacement・pay_mana は先頭
            cur.answer([0])
        d = cur.advance()
    return d


def _charge_to_origin(cur, k, roles):
    """M に着いたのがチャージの選択の前（ターンの頭）で、周の起点 k がまだ選べない時: チャージを1回済ませて起点が選べる局面にする。
    チャージする札は核でない札を先に（核の札は周で使う）、次に核の札、最後にチャージしない。起点が選べるようにならなければ元の局面のまま。"""
    d = cur.advance()
    if d is None or d["player"] != 0 or d["kind"] != "charge":
        return cur
    keys = [o["key"] for o in d["options"]]
    if k in keys:
        return cur
    core = set(roles[0]) if roles else set()
    for o in sorted(keys, key=lambda x: (x == "pass", x.split(":", 1)[-1] in core)):
        c = cur.clone()
        c.answer_by_keys([o])
        d2 = c.advance()
        if d2 is not None and d2["player"] == 0 and k in [q["key"] for q in d2["options"]]:
            if os.environ.get("DMSIM_DBG_EXEC"):
                print("LAPCHARGE", o, file=sys.stderr)
            return c
    return cur


def cert_laps(e, cert: dict, max_laps: int = 60, roles: tuple | None = None):
    """M の局面から、証明書の1周を起点が打てる限り繰り返し再生する（資源が尽きる・周が再生できない・勝ちが決まるまで）。戻り (局面, 回した周)。"""
    cur, n, k = e.clone(), 0, cert["origin"]
    partial = 0
    lap = [tuple(x) if isinstance(x, list) else x for x in cert["moves"][-1]]
    try:
        cur = _settle_pending(cur, roles)
    except IllegalAnswer:
        cur = e.clone()
    cur = _charge_to_origin(cur, k, roles)
    while n < max_laps:
        d = cur.advance()
        if os.environ.get("DMSIM_DBG_EXEC"):
            print("LAP?", n, d and d["kind"], d and [o["key"] for o in d["options"]][:10], k, file=sys.stderr)
        if d is not None and not cur.s.result and k not in [o["key"] for o in d["options"]]:
            d = _settle_until(cur, d, k)
            if os.environ.get("DMSIM_DBG_EXEC"):
                print("LAPSETTLED", d and d["kind"], d and d["player"], d and [o["key"] for o in d["options"]][:8], "turn", cur.s.turn, file=sys.stderr)
        if d is None or cur.s.result or d["player"] != 0 or k not in [o["key"] for o in d["options"]]:
            break
        r = C.replay(cur, k, lap, roles=roles)
        if os.environ.get("DMSIM_DBG_EXEC"):
            print("LAPRES", n, r is None, bool(roles), len(lap), lap[:3], file=sys.stderr)
        if r is None:
            break
        cur, n = r[0], n + 1
        if r[1] == "result":
            break
        if r[1] == "partial":
            partial += 1
            if partial >= 3:   # 途中で切れる周が続いたら（資源が尽きた）打ち切る
                break
    if n == 0:   # 1周も回せなかった: 途中の質問に既定で答えた局面ではなく、元の局面を返す（公平探索に選ばせる）
        return e.clone(), 0
    if os.environ.get("DMSIM_DBG_EXEC"):
        z = lambda zn: sorted(cur.s.cards[c].defn for c in cur.zlist(zn, 0))
        print("LAPEND", n, partial, "deck", len(cur.zlist("deck", 0)), "bz", z("bz"), "hand", z("hand"), "mana", len(cur.zlist("mana", 0)), "grave", len(cur.zlist("graveyard", 0)), file=sys.stderr)
    return cur, n


def _run_loops(e, cert: dict, laps: int | None):
    """証明書の周を順に再生。戻り (局面, 回した周, 外れた周 or None)。"""
    cur, n = e, 0
    k = cert["origin"]
    for i, keys in enumerate(cert["moves"][: laps or None]):
        r = C.replay(cur, k, [tuple(x) if isinstance(x, list) else x for x in keys])
        if r is None:
            return cur, n, i
        cur, n = r[0], n + 1
        if r[1] == "result":
            break
        if i + 1 < len(cert["moves"]) and (cur.advance() is None):
            break
    return cur, n, None


def record_win_moves(rules, ls, cert: dict, seed: int, *, max_turn: int = 4, budget: int | None = None, opp_level: int = 0) -> list | None:
    """基準の1局: 入口 M から勝つまで回して、自分の選択（ループの周も含む全部）を [kind, [keys]] の列で記録する。勝てなければ None。
    ループ部分だけを証明書で別に再生するのは、段1の確認（execute の loop_laps）に使う。"""
    from ..play_api import play_cheat
    from .lockcheck import lock_probe
    e, deck, opp = build_start(rules, ls, seed, opp_level)
    cur = e
    at = len(cur.log)
    # 基準の記録は手順を作る作業（証明書を作るのと同じ）なので、速い探索（CHEAT）で1局回して選択を取る。実行（execute）は山札を見ない
    res, eng = play_cheat(rules, deck, [], seed, first_player=0, max_turn=max_turn, budget=le.measure_budget(ls, budget),
                          start=cur.clone(), lock_judge=lock_probe, opp=opp)
    if (eng.s.result or {}).get("winner") != 0:
        return None
    return [[x["kind"], x["keys"]] for x in eng.log[at:] if x["p"] == 0]


def _where(s, defn: str) -> str:
    """自分(0)の札 defn がいるゾーン名（複数あれば使える所を優先）。無ければ none。"""
    found = [z for z, pl in s.zones.items() for cid in (pl[0] if pl else []) if s.cards[cid].defn == defn]
    return next((z for z in ("hand", "bz") if z in found), found[0] if found else "none")


def execute(rules, ls, cert: dict, win_moves: list | None, seed: int, *, max_turn: int = 4, budget: int | None = None, opp_level: int = 0,
            fallback: bool = False, start=None, wait: bool = True, tutors: dict | None = None,
            stop_at: int | None = None, check_loop: bool = True, loop_more: bool = False) -> dict:
    """1局の手順実行。start を渡すとその局面（M に着いた Engine）から実行する。fallback=True なら外れた所から公平探索（FAIR、1局が重い）で続けて勝てたかも記録する（既定は手順だけ）。戻り: {seed, m, loop_laps, win, procedural, fallback, win_turn, cause, miss}。"""
    from ..search.api import fair_game
    cert = {**cert, "origin": origin_key(cert["origin"])}   # 札 ID だけの起点は攻撃の起点キーにする（登録簿の証明書はこの形がある）
    e, deck, opp = build_start(rules, ls, seed, opp_level)
    if start is not None:   # 通常開幕から M に着いた局面（reach_bound.replay_game など）をそのまま使う。入口から作り直さない
        e = start.clone()
    opp_pol = opp.policy if opp is not None else charge_only_policy
    if opp is not None and start is None:
        opp.setup(e)
    out = {"seed": seed, "m": True, "loop_laps": 0, "win": False, "procedural": False, "fallback": False, "win_turn": None, "cause": None, "miss": None}
    e0 = _to_origin(e.clone(), cert["origin"]) if check_loop else e.clone()   # check_loop=False: 縮約した勝ち用の盤面 M' はループの起点を持たなくてよい
    if e0 is None:
        out.update(m=False, cause="loop_replay", miss={"phase": "origin"})
        return out
    _, out["loop_laps"], miss = _run_loops(e0, cert, None) if check_loop else (None, 0, None)   # 証明書のループがこの局面で再生できるか（段1の確認。手順の実行とは別）
    cur = e
    if miss is not None:
        out["loop_miss"] = miss
    if False:
        pass
    elif win_moves is None:
        out.update(cause="no_win_moves")
    else:
        scripts = [list(x) for x in win_moves] if win_moves and isinstance(win_moves[0][0], list) else [list(win_moves)]
        ptr, core, idset = [0] * len(scripts), _core_ids(ls), set(rules.cards)

        def match(t: int, d, have):
            """台本 t の次の取れる手（先の WINDOW 手まで）の位置。周の途中で尽きたら周を足す。"""
            sc = scripts[t]
            if ptr[t] >= len(sc) and (cyc := tail_cycle(sc)):
                sc.extend(cyc)
            rng = range(ptr[t], min(ptr[t] + WINDOW, len(sc)))
            exact = next((j for j in rng if sc[j][0] == d["kind"] and all(w in have for w in sc[j][1])), None)   # 同じ key を優先
            if exact is not None:
                return exact
            return next((j for j in rng if sc[j][0] == d["kind"] and pick(sc[j][1], have, core, idset) is not None), None)   # 無ければ役割が同じ手
        def skip_same(kind: str):
            """近似で答えた手（台本に同じ手が無かった）の分だけ、台本の次が同じ種類の手なら進める。進めないと台本がその手で止まり続ける。"""
            for t in range(len(scripts)):
                if ptr[t] < len(scripts[t]) and scripts[t][ptr[t]][0] == kind:
                    ptr[t] += 1
        while True:
            d = cur.advance()
            if d is None or cur.s.result:
                break
            if d["player"] != 0:
                cur.answer(opp_pol(cur, d))
                continue
            have = [o["key"] for o in d["options"]]
            # 台本の組: 今の選択肢で取れる手が最も手前にある台本の手を取り、同じ手を持つ台本は進める（引きで分岐する手順に対応）
            cands = [(j - ptr[t], t, j) for t in range(len(scripts)) if (j := match(t, d, have)) is not None]
            if not cands and d["kind"] in ("main", "attack") and any(ptr[t] < len(scripts[t]) and scripts[t][ptr[t]][0] == "charge" for t in range(len(scripts))) and out.get("skipped_charge", 0) < 4:
                # 台本の次がチャージなのに、もうチャージの段階を過ぎている（その局では先のターンに済んだ）: その手は落として続ける
                out["skipped_charge"] = out.get("skipped_charge", 0) + 1
                skip_same("charge")
                continue
            if not cands:
                if os.environ.get("DMSIM_DBG_EXEC"):
                    print("NOCAND", d["kind"], own_turn(cur, 0), have[:10], [(ptr[t], len(scripts[t])) for t in range(len(scripts))], len(cur.zlist("deck", 0)), file=sys.stderr)
                if d["kind"] == "charge":
                    filler = next((q for q, k in enumerate(have) if k != "pass" and not _core_key([k], core)), have.index("pass") if "pass" in have else 0)
                    cur.answer([filler])
                    skip_same("charge")
                    continue
                if d["kind"] == "choose_cards":
                    # 札を選ぶ手: 台本の札が今は無い時、同じ枚数を「台本の札があればそれ、無ければ先頭から」選ぶ（近似。approx に数える）
                    want = next((sc[q][1] for t, sc in enumerate(scripts) for q in range(ptr[t], min(ptr[t] + WINDOW, len(sc))) if sc[q][0] == "choose_cards"), [])
                    n = max(d["min"], min(d["max"], len(want) or d["min"]))
                    order = [x for x, k in enumerate(have) if k in want] + [x for x, k in enumerate(have) if k not in want]
                    cur.answer(order[:n])
                    out["approx"] = out.get("approx", 0) + 1
                    pass
                    continue
                if d["kind"] == "attack":
                    # 攻撃の手: 台本の攻撃者（穴埋め札など）が今は無い時、同じ攻撃先（プレイヤー）へ別のクリーチャーで攻撃する（近似。approx に数える）
                    wt = {w.split(":")[-1] for t in range(len(scripts)) for q in range(ptr[t], min(ptr[t] + WINDOW, len(scripts[t]))) if scripts[t][q][0] == "attack" for w in scripts[t][q][1]}
                    alt = next((x for x, k in enumerate(have) if k != "pass" and k.split(":")[-1] in wt), None)
                    if alt is not None:
                        cur.answer([alt])
                        out["approx"] = out.get("approx", 0) + 1
                        continue
                if d["kind"] == "order_cards":
                    # 並べ替え: 台本と今の札が違う時は、中核の札を前にして並べる（近似。approx に数える）
                    order = [x for x, k in enumerate(have) if _core_key([k], core)] + [x for x, k in enumerate(have) if not _core_key([k], core)]
                    cur.answer(order)
                    out["approx"] = out.get("approx", 0) + 1
                    skip_same("order_cards")
                    continue
                if d["kind"] == "attack" and all(ptr[t] >= len(scripts[t]) for t in range(len(scripts))) and out.get("finish_attacks", 0) < 30:
                    # 台本を使い切ったのに決着していない: 勝ち手段は攻撃の続き（シールドを割り切る）。プレイヤーへ攻撃できる限り攻撃する
                    alt = next((x for x, k in enumerate(have) if k.startswith("attack:") and k.endswith(":player")), None)
                    if alt is not None:
                        out["finish_attacks"] = out.get("finish_attacks", 0) + 1
                        cur.answer([alt])
                        continue
                if d["kind"] == "main" and "pass" in have and out.get("passes", 0) < 6 and (all(ptr[t] >= len(scripts[t]) for t in range(len(scripts))) or any(scripts[t][ptr[t]][0] == "attack" for t in range(len(scripts)) if ptr[t] < len(scripts[t]))):
                    # 台本の次が攻撃なのにメインの局面: 手を打ち終えている（出す札が違う・無い）。パスして攻撃へ進む
                    out["passes"] = out.get("passes", 0) + 1
                    cur.answer([have.index("pass")])
                    continue
                if d["kind"] == "main" and out.get("catchup", 0) < 4:
                    # メインの手: 台本の先の手（攻撃など）に要る札が手札にあるのに台本がそこへ進めない時、その札を出して追いつく（引き順で出す順が変わる局）
                    up = {tok for t in range(len(scripts)) for q in range(ptr[t], min(ptr[t] + WINDOW, len(scripts[t]))) for w in scripts[t][q][1] for tok in w.split(":")[1:] if tok in core}
                    alt = next((x for x, k in enumerate(have) if k.split(":")[0] in ("play", "hyper") and k.split(":")[1] in up), None)
                    if alt is not None:
                        cur.answer([alt])
                        out["catchup"] = out.get("catchup", 0) + 1
                        out["approx"] = out.get("approx", 0) + 1
                        continue
                if d["kind"] == "choose_replacement":
                    # 置換の選び: 台本に無い時は最初の置換を使う（decline は最後）。近似
                    cur.answer([next((x for x, k in enumerate(have) if k != "decline"), 0)])
                    out["approx"] = out.get("approx", 0) + 1
                    skip_same("choose_replacement")
                    continue
                if d["kind"] == "order_pending":
                    # 誘発の処理順: 台本と違う誘発の並びなら、中核の札の誘発を先にして並べる（近似）
                    cur.answer([next((x for x, k in enumerate(have) if _core_key([k], core)), 0)])
                    out["approx"] = out.get("approx", 0) + 1
                    skip_same("order_pending")
                    continue
                if d["kind"] == "yes_no" and "yes" in have:
                    # 任意効果の確認: 台本に無い（引き順で追加の誘発が出た）時は、台本の直近の同種の答え（無ければ yes）に合わせる。近似
                    last = next((sc[q][1][0] for sc in scripts for q in range(min(ptr[0], len(sc)) - 1, -1, -1) if sc[q][0] == "yes_no"), "yes")
                    cur.answer([have.index(last) if last in have else have.index("yes")])
                    out["approx"] = out.get("approx", 0) + 1
                    pass
                    continue
                if d["kind"] == "choose_shields":
                    cur.answer(list(range(d["min"])))   # 割るシールドの選び（どれでも同じ。山札を見ない先頭から）
                    continue
                if d["kind"] == "pay_mana":
                    cur.answer([0])   # 支払いの札の組は交換できる資源の選び方。手順に縛らず既定の払い方にする
                    continue
                if loop_more and cert.get("moves") and out.get("extra_laps", 0) < 60 and d["kind"] == "main" and cert["origin"] in have \
                        and all(ptr[t] >= len(scripts[t]) for t in range(len(scripts))):
                    # 手順が尽きたが勝っていない: 資源（自分の山札）が減り続ける限り、証明書の周を足して回す（勝ち条件が成立するか、周が再生できなくなるまで）
                    deck0 = len(cur.zlist("deck", 0))
                    r_ = C.replay(cur, cert["origin"], [tuple(x) if isinstance(x, list) else x for x in cert["moves"][-1]])
                    if r_ is not None:
                        cur = r_[0]
                        out["extra_laps"] = out.get("extra_laps", 0) + 1
                        if r_[1] == "result" or len(cur.zlist("deck", 0)) < deck0 or out["extra_laps"] < 3:
                            continue
                why = "手順の終わり" if all(ptr[t] >= len(scripts[t]) for t in range(len(scripts))) else "取れる手が無い"
                nxt = [scripts[t][ptr[t]] for t in range(len(scripts)) if ptr[t] < len(scripts[t])]
                need = {tok for st in nxt for w in st[1] for tok in w.replace(",", ":").split(":") if tok in core}
                avail = {tok for h in have for tok in h.replace(",", ":").split(":")}
                if need - avail:
                    why = "引きで必要な中核の札が無い: " + ",".join(sorted(need - avail))   # 手順の分岐ではなく、この局では引けていない資源
                if need - avail and d["kind"] == "main" and tutors and out.get("tutored", 0) < 3:
                    # サーチ・回収を先に使う: 要る中核札が無い時、その札を探せる札（tutors={要る札: [発生源の札ID]}）が手札にあれば先に出す（引き待ちより先）
                    src = next((x for x, k in enumerate(have) if k.split(":")[0] in ("play", "hyper") and any(k.split(":")[1] in tutors.get(c, ()) for c in need - avail)), None)
                    if src is not None:
                        cur.answer([src])
                        out["tutored"] = out.get("tutored", 0) + 1
                        continue
                late = d["kind"] == "attack" and any(st[0] == "main" for st in nxt)   # 台本の次がメインの手なのに攻撃の局面まで進んだ（メインで取れなかった）: 次のターンのメインを待つ
                if (need - avail or late) and d["kind"] in ("main", "attack") and "pass" in have and wait and out.get("waits", 0) < 6:
                    # 引き待ち: 手順に要る中核の札がまだ無い。パスして次のターンの引きを待つ（ターンをまたいで続ける。max_turn を超えたら打ち切り）
                    out["waits"] = out.get("waits", 0) + 1
                    cur.answer([have.index("pass")])
                    if own_turn(cur, 0) > max_turn:
                        out.update(cause="need_card", miss={"phase": "win", "why": "引き待ちで max_turn を超えた", "need": sorted(need - avail)})
                        break
                    continue
                wanted = {tok for st in nxt for w in st[1] for tok in w.replace(",", ":").split(":")[1:] if tok in idset}
                out["where"] = {c: _where(cur.s, c) for c in sorted(wanted)}   # 台本が次に要る札が今どこにあるか（札が無い／札はあるが打てない の切り分け）
                if wanted and not need:
                    out["held"] = any(z in ("hand", "bz") for z in out["where"].values())   # True: 札は使える所にあるのに打てない（マナ・条件）／False: まだ引けていない・別の所にある
                out.update(cause="need_card" if need - avail else "win_step", miss={"phase": "win", "step": min(ptr), "why": why, "have": [d["kind"], have[:8]],
                                                   "want": [scripts[t][ptr[t]] for t in range(len(scripts)) if ptr[t] < len(scripts[t])][:2]})
                break
            _, t0, j0 = min(cands)
            kind, want = scripts[t0][j0]
            try:
                ans = pick(want, have, core, idset)
                if ans is None:   # key は全部あるが重複の数が足りない（match は個数を見ない）。取れない手として扱う
                    raise IllegalAnswer("duplicate count")
                cur.answer(ans)
            except IllegalAnswer:   # 同じ key の選択肢の数が足りない（重複札の選び方）。取れない手として分岐の外れに数える
                if kind == "choose_cards" and out.get("approx", 0) < 40:   # 札選びだけは枚数を合わせた近似で続ける
                    n = max(d["min"], min(d["max"], len(want) or d["min"]))
                    try:
                        cur.answer(([x for x, k in enumerate(have) if k in want] + [x for x, k in enumerate(have) if k not in want])[:n])
                        out["approx"] = out.get("approx", 0) + 1
                        ptr[t0] = j0 + 1
                        continue
                    except IllegalAnswer:
                        pass
                out.update(cause="win_step", miss={"phase": "win", "step": j0, "want": [kind, want], "have": [d["kind"], have[:8]], "why": "選択肢の重複数が合わない"})
                break
            if j0 > ptr[t0]:
                out.setdefault("skipped", []).extend(scripts[t0][ptr[t0]:j0])   # 台本の飛ばした手（その局では取れなかった）
            out["script"] = t0
            for t in range(len(scripts)):   # 同じ手を持つ台本は、その手の次へ進める
                jt = next((q for q in range(ptr[t], min(ptr[t] + WINDOW, len(scripts[t])))
                           if scripts[t][q][0] == kind and [_norm(w, core, idset) for w in scripts[t][q][1]] == [_norm(w, core, idset) for w in want]), None)
                if jt is not None:
                    ptr[t] = jt + 1
            if own_turn(cur, 0) > max_turn:
                break
            if stop_at is not None and max(ptr) >= stop_at:   # 台本の stop_at 手目まで進めた局面を返す（M' の切り出し用）
                out["engine"] = cur.clone()
                return out
    r = cur.s.result or {}
    if r.get("winner") == 0:
        wt = own_turn(cur, 0, r.get("turn"))
        if wt > max_turn:   # 引き待ちでターンをまたいだ結果 max_turn を超えて勝った局は、3〜4Tキル率に数えない（遅い勝ちとして記録だけ残す）
            out.update(cause="over_turn", win_turn=wt)
            return out
        out.update(win=True, procedural=out["cause"] is None, win_turn=wt)
        return out
    out["final"] = {   # 勝てなかった局の終局の様子（原因の分類用の診断。勝ち切りの判定には使わない）
        "own_turn": own_turn(cur, 0), "winner": (cur.s.result or {}).get("winner"),
        "opp_shields": len(cur.zlist("shield", 1)), "opp_bz": len(cur.zlist("bz", 1)), "my_bz": len(cur.zlist("bz", 0)),
        "script_left": [len(scripts[t]) - ptr[t] for t in range(len(scripts))] if win_moves is not None else None,
        "approx": out.get("approx", 0), "skipped": len(out.get("skipped", [])), "passes": out.get("passes", 0), "finish_attacks": out.get("finish_attacks", 0)}
    if out["cause"] is None:
        out["cause"] = "opp"
    # 外れた所（または手順の終わり）から公平探索で続ける。手順で勝てたかとは別に、探索で勝てたかを記録する
    if not r and fallback:
        res, eng = fair_game(rules, deck, [], seed, 0, max_turn, le.measure_budget(ls, budget), start=cur.clone(), opp=opp)
        out["fallback"] = True
        rr = eng.s.result or {}
        if rr.get("winner") == 0:
            out.update(win=True, win_turn=own_turn(eng, 0, rr.get("turn")))
        elif out["cause"] != "opp":
            out["cause"] = "fallback_lost"
    return out


def build_scripts(rules, ls, cert: dict, ref_seeds=range(1, 6), *, max_turn: int = 4, budget: int | None = None, opp_level: int = 0,
                  n_scripts: int = 1, select_ref: bool = True) -> tuple[list, list]:
    """基準の局ごとに台本（勝ち手順）を記録して (台本の組, 使った基準の局) を返す。勝てなかった局は入れない。measure_procedure と measure_kill（通し）が共有する。"""
    win_moves, ref = [], []
    for s in ref_seeds:   # 基準の局ごとに台本を記録し、台本の組（ライブラリ）にする。勝てなかった局は入れない
        w = record_win_moves(rules, ls, cert, s, max_turn=max_turn, budget=budget, opp_level=opp_level)
        if w:
            win_moves.append(w)
            ref.append(s)
            if len(win_moves) >= (n_scripts if not select_ref else max(n_scripts, len(list(ref_seeds)))):
                break
    if select_ref and len(win_moves) > n_scripts:
        # 参照局の絞り込み: 引きに依存する局（その局でしか成り立たない手順）を避け、基準の局どうしで手順どおりに最も多く勝てる台本を選ぶ
        score = [sum(execute(rules, ls, cert, [w], s, max_turn=max_turn, budget=budget, opp_level=opp_level)["procedural"] for s in ref) for w in win_moves]
        order = sorted(range(len(win_moves)), key=lambda i: (-score[i], i))[:n_scripts]
        win_moves, ref = [win_moves[i] for i in order], [ref[i] for i in order]
    return win_moves, ref


def measure_procedure(rules, name: str, seeds, *, cert: dict | None = None, ref_seeds=range(1, 6), max_turn: int = 4,
                      budget: int | None = None, opp_level: int = 0, entry_ls=None, fallback: bool = False, n_scripts: int = 1, select_ref: bool = True, tutors: dict | None = None) -> dict:
    """入口 name の手順実行の成功率。証明書が無ければ find_certificate、勝ち手順は基準の局（ref_seeds で勝てた局から n_scripts 本）から記録する。台本を複数にする組（ライブラリ）は、今の単純な合流では改善しなかった（saga・ジャシン帝で測定、2026-12-03）ので既定は1本。
    戻り: {rate（手順どおりに勝った）, rate_with_fallback（探索に頼った分も含む）, win_turns, causes, rows}。"""
    ls = entry_ls or le.load(name)
    cert = cert or find_certificate(rules, ls)
    if cert is None:
        return {"entry": name, "error": "ループが見つからない（証明書なし）", "rate": 0.0}
    win_moves, ref = build_scripts(rules, ls, cert, ref_seeds, max_turn=max_turn, budget=budget, opp_level=opp_level, n_scripts=n_scripts, select_ref=select_ref)
    win_moves = win_moves or None
    seeds = list(seeds)
    rows = [execute(rules, ls, cert, win_moves, s, max_turn=max_turn, budget=budget, opp_level=opp_level, fallback=fallback, tutors=tutors) for s in seeds]
    n = len(rows) or 1
    return {"entry": name, "ref_seeds": ref, "scripts": len(win_moves or []), "laps": len(cert["moves"]), "games": len(rows),
            "rate": round(sum(r["procedural"] for r in rows) / n, 4),
            "rate_exact": round(sum(r["procedural"] and not r.get("approx") for r in rows) / n, 4),   # 札の選び直し（approx）なしで勝った割合
            "rate_with_fallback": round(sum(r["win"] for r in rows) / n, 4),
            "win_turns": dict(sorted(Counter(r["win_turn"] for r in rows if r["win"]).items())),
            "causes": dict(Counter(r["cause"] for r in rows if r["cause"])), "rows": rows}


def _seg_script(trace: list) -> list:
    """自分の選択の記録 [(kind, keys), ...] を、通常の選択点（main・charge・attack）ごとの区切りに分ける。区切りの先頭がその手（起点）。"""
    segs: list = []
    for kind, keys in trace:
        kind, keys = kind, list(keys)
        if kind in C.END_KINDS or not segs:
            segs.append([(kind, keys)])
        else:
            segs[-1].append((kind, keys))
    return [s for s in segs if s[0][0] in C.END_KINDS and s[0][1]]


def _origin_like(have: list, want: str):
    """起点の key が今の選択肢に無い時、同じ種類・同じ札の手（末尾の番号だけ違う）で当てはめる。"""
    if want in have:
        return want
    head = ":".join(want.split(":")[:2])
    k = next((h for h in have if ":".join(h.split(":")[:2]) == head), None)
    if k is None and want.startswith("charge:"):   # マナに置く札は何でもよい（役割の近似。核の札は残す並びは呼び出し側に任せる）
        k = next((h for h in have if h.startswith("charge:")), None)
    return k


def script_replay(e, trace: list, roles: tuple | None = None):
    """山札可視で勝てた局の M 以後の手順（自分の選択の記録）を、札の役割で今の局面に当てはめる。
    手ごとに区切って再生し、起点が打てない・途中で外れた手は飛ばす。戻り (局面, 再生できた手の数, 手の総数)。"""
    segs = _seg_script(trace)
    cur = e.clone()
    if os.environ.get("DMSIM_SCRIPT_EXIT", "0") == "1":
        # 連鎖を抜ける条件を台本と効果データから決める: 連鎖の後に出した札（最初の手より後の play）と、デッキにあるドロー置換の勝ち手段
        from ..search.api import access as _A
        need = {k.split(":")[1] for sg in segs[1:] for k in [sg[0][1][0]] if k.startswith("play:")}
        _cs = cur.s.cards.values() if isinstance(cur.s.cards, dict) else cur.s.cards
        need |= {c.defn for c in _cs if getattr(c, "owner", getattr(c, "controller", None)) == 0 and _A.draw_win(cur.rules, c.defn)}
        C.EXIT_NEED = need
    else:
        C.EXIT_NEED = None
    try:
        cur = _settle_pending(cur, roles)
    except IllegalAnswer:
        cur = e.clone()
    done = 0
    for seg in segs:
        d = cur.advance()
        if d is None or cur.s.result:
            break
        guard = 0
        while d is not None and not cur.s.result and d["player"] != 0 and guard < 200:   # 相手の番は既定で進める
            cur.answer(_default_answer(d))
            d, guard = cur.advance(), guard + 1
        if d is None or cur.s.result or d["player"] != 0:
            break
        if d["kind"] not in C.END_KINDS:
            cur = _settle_pending(cur, roles)
            d = cur.advance()
            if d is None or cur.s.result or d["player"] != 0:
                break
        have = [o["key"] for o in d["options"]]
        if os.environ.get("DMSIM_DBG_EXEC"):
            print("SCRIPT-AT", d["kind"], seg[0][1][0], have[:6], file=sys.stderr)
        k = _origin_like(have, seg[0][1][0])
        if k is None:
            if os.environ.get("DMSIM_DBG_EXEC"):
                print("SCRIPT-NOORIGIN", seg[0][1][0], have[:8], file=sys.stderr)
            continue
        try:
            r = C.replay(cur, k, [tuple(x) for x in seg[1:]], roles=roles, guard=False)   # 台本は勝てた局の手順なので、山札の残りが少なくても止めない（勝ち手段を引くまで掘る手順がある）
        except IllegalAnswer:
            r = None
        if r is None:
            continue
        cur, done = r[0], done + 1
        if r[1] == "result":
            break
    return cur, done, len(segs)
