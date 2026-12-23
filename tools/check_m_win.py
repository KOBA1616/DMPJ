"""入口の最小盤面 M が勝ちにつながるかの点検（登録簿・入口は書き換えない。測るだけ）。

1局ずつ、通常の開幕から山札可視で M に着いた局面を作り、そこから自分の4ターン目までに勝てるかを、予算を段階的に上げて調べる。
勝てない局は、着いた局面に足りない物を1種類ずつ足して（反実仮想）、何があれば勝てるかで理由を分ける。どれも札の名前は見ない。

  python tools/check_m_win.py reach saga_user_v1 auto/saga_user_v1_m[,ENTRY..] --seeds 108-147 --workers 4 --out FILE.jsonl
  python tools/check_m_win.py synth ENTRY[,ENTRY..] --seeds 1-8 --out FILE.jsonl      # 入口の M だけを普通の枚数で置いた局面から
  python tools/check_m_win.py mprime saga_user_v1 auto/saga_user_v1_m --seeds 111 --out FILE.jsonl     # 勝った局から「勝ちが決まる盤面」M' を自動で求める
  python tools/check_m_win.py split saga_user_v1 auto/saga_user_v1_m --mprime-file FILE.jsonl --seeds 108-147   # M→M' と M'→勝ち に分けて数える
  python tools/check_m_win.py summary FILE.jsonl [FILE..]

行の中身:
  base[予算]  … M からそのまま探した勝ちのターン（turn=TurnSearch の各予算、beam=複数ターンのビーム。どれも山札可視）
  need[何を]  … 足した時に勝てたターン。untap=着いたターンの自分のマナを全部未タップに戻す / mana=未タップのマナを7枚まで足す /
                turn1,turn2=ターンを1つ・2つ延ばす / all=mana と turn2 の両方
  shuffle     … 着いた局面の見えない札（自分の山札の順、相手の盾と山札）を混ぜ直した時に勝てる割合（M そのものの強さ。1つの山札順の運を除く）
  open        … M を通らず開幕から直接探した時の勝ちのターン（M に着くことが勝ちを増やしているかの比較用）
"""
from __future__ import annotations

import argparse
import json
import random
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

BUDGETS = (300, 1500, 6000)
EDIT_KINDS = ("charge", "main", "attack")   # この選択点なら、局面を変えた後に選択肢を作り直せる


def seeds_of(txt: str) -> list[int]:
    out = []
    for p in txt.split(","):
        a, _, b = p.partition("-")
        out += list(range(int(a), int(b or a) + 1))
    return out


# ---- 勝ち探し（山札可視） ----
def win_turn(rules, deck, eng, opp, *, max_own_turn: int, budget: int):
    """eng から play_cheat（TurnSearch、1ターンずつ）で自分の max_own_turn ターン目までに勝てたターン（無ければ None）と記録。"""
    from dmsim.eval.lockcheck import lock_probe
    from dmsim.play_api import play_cheat
    from dmsim.search.api import own_turn
    # 相手の準備（盾の枚数合わせ）は開幕で済んでいる。play_game がもう一度行うと、割った盾が戻ってしまうので、方策だけ渡す
    res, fe = play_cheat(rules, deck, [], 0, first_player=eng.s.first_player, max_turn=max_own_turn, budget=budget, start=eng.clone(),
                         lock_judge=lock_probe, opp=PolicyOnly(opp) if opp is not None else None)
    rr = fe.s.result or {}
    t = own_turn(fe, 0, rr.get("turn")) if rr.get("winner") == 0 else (res.kill_turn if res.kind == "lock" else None)
    return (t if t is not None and t <= max_own_turn else None), res, fe


class PolicyOnly:
    """相手モデルの方策だけを使う包み（setup は何もしない）。"""

    def __init__(self, opp):
        self._o = opp

    def setup(self, eng, p: int = 1) -> None:
        return None

    def policy(self, eng, d):
        return self._o.policy(eng, d)


def beam_win(eng, opp, *, max_own_turn: int, width: int, depth: int = 60):
    """複数ターンをまたぐビームで勝ちを探す（1ターンごとに最善を決め打つ TurnSearch の取りこぼしを補う）。"""
    from dmsim.eval.goal import WinGoal
    from dmsim.play_api import global_turns
    from dmsim.search.api import own_turn, reach_target
    # 通しターンの上限: 自分の max_own_turn ターン目まで
    r = reach_target(eng.clone(), {}, 0, width=width, max_depth=depth, max_turn=global_turns(max_own_turn), goal=WinGoal(0, True),
                     opp_policy=opp.policy if opp is not None else None)
    if not r.reached:
        return None, None
    t = own_turn(r.engine, 0, (r.engine.s.result or {}).get("turn"))
    return (t if t <= max_own_turn else None), r.engine


# ---- 反実仮想 ----
def editable(eng) -> bool:
    d = eng.advance()
    return d is not None and d["player"] == 0 and eng.s.active == 0 and d["kind"] in EDIT_KINDS


def _redo(e):
    """局面を変えた後に、今の選択点の選択肢を作り直す。"""
    e.s.waiting = None
    e.advance()
    return e


def with_untap(eng):
    e = eng.clone()
    for c in list(e.zlist("mana", 0)):
        if e.s.cards[c].tapped:
            e.s.mut_card(c).tapped = False
    return _redo(e)


def add_cards(eng, zone: str, defns, *, untapped: bool = True):
    """自分の zone に札を新しく足す（山札は減らさない）。選択肢は作り直さない（呼び手が _redo する）。"""
    from dmsim.engine.state import Card
    s = eng.s
    for x in defns:
        c = Card(cid=len(s.cards), defn=x, owner=0, controller=0, zone="deck")
        s.cards.append(c)
        owned = s.__dict__.get("_cow_cards")
        if owned is not None:
            owned.add(c.cid)
        s.mut_zone("deck", 0).append(c.cid)
        if zone == "deck":   # 山札の下に足すだけ
            continue
        eng._raw_move(c.cid, zone, controller=0)
        if untapped:
            s.mut_card(c.cid).tapped = False
        if zone == "bz":
            s.mut_card(c.cid).entered_turn = 0
    return eng


def mana_fill(rules, deck, n: int) -> list[str]:
    """足すマナ n 枚: デッキの文明を多い順に回して、その文明を持つ札（多色を先に）を1枚ずつ。"""
    civ = Counter(v for c in deck for v in rules.cards[c].civs if v != "zero")
    order = [c for c, _ in civ.most_common()] or [None]
    pools = {v: sorted({c for c in deck if v is None or v in rules.cards[c].civs}, key=lambda c: (-len(rules.cards[c].civs), c)) for v in order}
    return [pools[order[i % len(order)]][0] for i in range(n)]


def with_mana(rules, deck, eng, upto: int = 7):
    e = with_untap(eng)
    k = upto - len(e.zlist("mana", 0))
    if k > 0:
        add_cards(e, "mana", mana_fill(rules, deck, k))
    return _redo(e)


def shuffled(eng, k: int):
    """見えない札（自分の山札の順、相手の盾と山札の中身）を混ぜ直した写し。枚数は変えない。"""
    e = eng.clone()
    rng = random.Random(k * 7919 + 101)
    own = e.s.mut_zone("deck", 0)
    rng.shuffle(own)
    sh, dk = e.s.mut_zone("shield", 1), e.s.mut_zone("deck", 1)
    ids = list(sh) + list(dk)
    defs = [e.s.cards[c].defn for c in ids]
    rng.shuffle(defs)
    for c, x in zip(ids, defs):
        e.s.mut_card(c).defn = x
    return _redo(e) if editable(eng.clone()) else e


def snap(e, rules):
    from dmsim.search.api import own_turn
    z = lambda n, p=0: sorted(e.s.cards[c].defn for c in e.zlist(n, p) if n != "bz" or (e.s.cards[c].controller == p and e.s.cards[c].top_of < 0))
    d = e.clone().advance()
    return {"own_turn": own_turn(e, 0), "decision": d and d["kind"], "deck": len(e.zlist("deck", 0)), "hand": z("hand"), "bz": z("bz"), "graveyard": z("graveyard"),
            "mana": len(e.zlist("mana", 0)), "untapped": sum(1 for c in e.zlist("mana", 0) if not e.s.cards[c].tapped), "opp_shields": len(e.zlist("shield", 1))}


def probe(rules, deck, eng, opp, *, T: int = 4, budgets=BUDGETS, widths=(100,), shuffles: int = 8, need: bool = True) -> dict:
    """局面 eng（M に着いた所）の点検。戻りは行の一部。"""
    out: dict = {"base": {}, "need": {}, "kind": None, "loops": None, "nodes": {}}
    won = None
    for b in budgets:
        t, res, _fe = win_turn(rules, deck, eng, opp, max_own_turn=T, budget=b)
        out["base"][f"turn{b}"] = t
        out["nodes"][f"turn{b}"] = res.nodes
        if res.error:
            out.setdefault("errors", []).append(res.error[:120])
        if t is not None:
            won, out["kind"], out["loops"] = t, res.kind, len(res.loops)
            break
        if res.nodes < b:   # 全ターンの合計が1ターン分の予算に届かない = どのターンも調べ尽くした: 予算を上げても同じ
            out["exhausted"] = b
            break
    if won is None:
        for w in widths:
            t, fe = beam_win(eng, opp, max_own_turn=T, width=w)
            out["base"][f"beam{w}"] = t
            if t is not None:
                won, out["kind"] = t, (fe.s.result or {}).get("reason")
                break
    out["win"] = won
    if won is None and need:
        ed = editable(eng.clone())
        out["editable"] = ed
        b = min(1500, max(budgets))
        cases = [("turn1", lambda: eng, T + 1), ("turn2", lambda: eng, T + 2)]
        if ed:
            cases = [("untap", lambda: with_untap(eng), T), ("mana", lambda: with_mana(rules, deck, eng), T)] + cases + [("all", lambda: with_mana(rules, deck, eng), T + 2)]
        for name, mk, tt in cases:
            t, res, _ = win_turn(rules, deck, mk(), opp, max_own_turn=tt, budget=b)
            if t is None:
                t, _ = beam_win(mk(), opp, max_own_turn=tt, width=widths[0])
            out["need"][name] = t
    if shuffles:
        w = 0
        for k in range(shuffles):
            w += win_turn(rules, deck, shuffled(eng, k), opp, max_own_turn=T, budget=min(1500, max(budgets)))[0] is not None
        out["shuffle"] = [w, shuffles]
    return out


# ---- 開幕から ----
def _opening(rules, deck, sd, opp_level):
    from dmsim.engine import Engine
    from dmsim.search.api import resistance
    opp, odeck = resistance(opp_level)
    e = Engine.new_game(rules, [deck, list(odeck)], sd, sd % 2)
    if opp is not None:
        opp.setup(e)
    return e, opp


def ready_of(eng, entry: str, T: int) -> str | None:
    """着いた M から締め切りまでに周の起点を打てるか（eval.reach_bound.loop_ready の理由。now / in_lap / next / no_origin / no_cert）。"""
    from dmsim.discovery.killrate import auto_entries
    from dmsim.eval import loop_entry as L
    from dmsim.eval.reach_bound import loop_ready
    from dmsim.play_api import global_turns
    base = entry.partition("@")[0]
    if ":" in base:
        return None
    cert = auto_entries(with_apparent=True).get(base) or (auto_entries(with_apparent=True).get(CERT_OF[base]) if base in CERT_OF else None)
    return loop_ready(eng.clone(), cert, set(L.core_ids(L.load(base))), deadline_turn=global_turns(T))["why"]


CERT_OF: dict = {}   # 登録簿に無い試験入口 → 証明書を借りる入口（--cert-of で渡す）


def reach_row(rules, deck_name, deck, entry, goal, sd, *, T=4, opp_level=1, width=300, budgets=BUDGETS, widths=(100,), shuffles=8, need: bool = True) -> dict:
    from dmsim.play_api import global_turns
    from dmsim.search.api import own_turn, reach_target
    t0 = time.time()
    e, opp = _opening(rules, deck, sd, opp_level)
    row = {"mode": "reach", "deck": deck_name, "entry": entry, "seed": sd, "first": sd % 2 == 0}
    if goal is None:   # M を通らない基準
        t, res, _ = win_turn(rules, deck, e, opp, max_own_turn=T, budget=1500)
        if t is None:
            t, _ = beam_win(e, opp, max_own_turn=T, width=widths[0])
        row.update(entry="(開幕から直接)", reached=True, win=t, sec=round(time.time() - t0, 1))
        return row
    r = reach_target(e, {}, 0, width=width, max_turn=global_turns(T), goal=goal, opp_policy=opp.policy if opp else None, settled=True)
    row["reached"] = r.reached
    if r.reached:
        row["m_turn"] = own_turn(r.engine, 0)
        row["at_m"] = snap(r.engine, rules)
        row["ready"] = ready_of(r.engine, entry, T)
        if not budgets:   # 着いたかと始められるかだけ数える
            return {**row, "win": None, "sec": round(time.time() - t0, 1)}
        row.update(probe(rules, deck, r.engine, opp, T=T, budgets=budgets, widths=widths, shuffles=shuffles, need=need))
    row["sec"] = round(time.time() - t0, 1)
    return row


def goal_maker(rules, name: str):
    """到達目標の名前 → seed を受けて目標を返す関数。
      ENTRY            … 入口の M そのまま
      ENTRY@mana=4     … M に「未タップのマナ4枚（ターンの頭ならチャージ分も数える）」を足す
      ENTRY@mana=origin … 足すマナの枚数を、証明書の起点の手のコストにする
      ENTRY@parts=A|B+C … M に「A か B」と「C」が手札・場・墓地のどこかにあることを足す（mana と , で並べられる）
      mprime:FILE      … FILE（mode=mprime の行）で求めた M' のどれか。同じ seed の行から作った M' は使わない"""
    from dmsim.eval import goal as G
    from dmsim.eval.entrycheck import ExtraGoal
    if name == "(open)":
        return lambda sd: None
    if name.startswith("mprime:"):
        rows = [json.loads(x) for x in open(name.split(":", 1)[1], encoding="utf-8")]
        return lambda sd: G.AnyGoal([MPrimeGoal(rules, r["mprime"]) for r in rows if r.get("mprime") and r["seed"] != sd])
    base, _, ext = name.partition("@")
    g = G.entry_goals([base])[1]
    if not ext:
        return lambda sd: g
    kw = dict(x.split("=", 1) for x in ext.split(","))
    if kw.get("mana") == "origin":
        from dmsim.discovery.killrate import auto_entries
        from dmsim.eval.entrycheck import origin_cost
        kw["mana"] = origin_cost(rules, auto_entries(with_apparent=True).get(CERT_OF.get(base, base)))
    e = ExtraGoal(g, untapped=int(kw.get("mana", 0)), parts=[p.split("|") for p in kw["parts"].split("+")] if kw.get("parts") else ())
    return lambda sd: e


# ---- 入口の M だけを普通の枚数で置いた局面 ----
def synth_state(rules, ls, sd: int, at: int, opp_level: int = 1, first: bool = True):
    """自分の at ターン目の頭に、M の札だけがそろっている局面。マナは at-1 枚（毎ターンのチャージ分）、手札は「引いた枚数 − 使った枚数」まで、
    残りは入口のデッキからシードで配る。M の証明に使った盤面のマナ・余りの札は使わない（M の条件だけで勝てるかを見る）。"""
    from dmsim.engine import scenario
    from dmsim.eval import loop_entry as L
    from dmsim.search.api import resistance
    rng = random.Random(sd * 104729 + at)
    left = Counter(L.deck_of(ls))
    put = {"bz": [], "graveyard": [], "hand": [], "mana": []}

    def fits(cid, m):
        d = rules.cards[cid]
        return ("name" not in m or m["name"] in (cid, d.id)) and all(k not in m or set(m[k]) & set(getattr(d, k)) for k in ("types", "civs", "races"))
    for p in sorted((p for p in ls.minimal if p.owner == 0 and p.op != "<="), key=lambda p: "name" not in p.match):
        z = p.zone or ("graveyard" if "graveyard" in p.zones else p.zones[0])
        have = sum(fits(c, p.match) for zz in ([p.zone] if p.zone else p.zones) for c in put.get(zz, []))
        for _ in range(p.n - have):
            pool = sorted(c for c in left if left[c] > 0 and fits(c, p.match))
            if not pool or z not in put:
                return None, None, None
            c = pool[rng.randrange(len(pool))]
            put[z].append(c)
            left[c] -= 1
    rest = sorted(left.elements())
    rng.shuffle(rest)
    while len(put["mana"]) < at - 1:
        put["mana"].append(rest.pop())
    seen = 5 + at - (1 if first else 0)   # 初手5枚＋引いた枚数（at ターン目のドローまで）
    used = sum(len(v) for z, v in put.items() if z != "hand")
    while len(put["hand"]) < seen - used:
        put["hand"].append(rest.pop())
    shield = [rest.pop() for _ in range(5)]
    opp, odeck = resistance(opp_level)
    od = list(odeck)
    rng.shuffle(od)
    k = max(0, at - 1)
    p1 = {"shield": od[:5], "mana": od[5:5 + k], "hand": od[5 + k:10 + k], "deck": od[10 + k:]}
    deck = L.deck_of(ls)
    e = scenario.build(rules, {"p0": {**{z: v for z, v in put.items() if v}, "shield": shield, "deck": rest}, "p1": p1, "deck_size": 0, "deck_exact": [True, True], "seed": sd},
                       first_player=0 if first else 1)
    for p in (0, 1):   # 山札の順をシードで決める
        z = e.s.mut_zone("deck", p)
        rng.shuffle(z)
    e.s.turn = 2 * at - 1 if first else 2 * at
    e.s.active = 0
    return e, opp, deck


def synth_row(rules, entry, ls, sd, at, *, T=4, budgets=BUDGETS, widths=(100,), shuffles=0, mprime: bool = False) -> dict:
    t0 = time.time()
    row = {"mode": "synth", "entry": entry, "seed": sd, "m_turn": at}
    e, opp, deck = synth_state(rules, ls, sd, at)
    if e is None:
        row["reached"] = False
        return row
    row["reached"] = True
    e.advance()
    row["at_m"] = snap(e, rules)
    row.update(mprime_of(rules, deck, e, opp, T=T) if mprime else probe(rules, deck, e, opp, T=T, budgets=budgets, widths=widths, shuffles=shuffles))
    row["sec"] = round(time.time() - t0, 1)
    return row


# ---- 勝ちが決まる盤面 M'（勝ち筋から自動で求める。勝ち方の種類を問わない） ----
def p_win(rules, deck, eng, opp, *, T: int, n: int = 0, ks=None, budget: int = 1500, stop: int | None = None) -> int:
    """見えない札を混ぜ直した n 通り（ks を渡せばその番号の混ぜ方）のうち、T ターン目までに勝てる数。stop 回外したら打ち切る。"""
    w = miss = 0
    for k in ks if ks is not None else range(n):
        if win_turn(rules, deck, shuffled(eng, k), opp, max_own_turn=T, budget=budget)[0] is not None:
            w += 1
        else:
            miss += 1
            if stop is not None and miss >= stop:
                break
    return w


def locate_mprime(rules, deck, m_eng, win_eng, opp, *, T: int, n: int = 8, need: int = 7):
    """M の局面 m_eng から勝った局面 win_eng までの手順をたどり、「見えない札をどう混ぜ直しても（n 通り中 need 以上）勝てる」が最後まで続く
    最初の決定点を M' とする。後ろから調べる。戻り: (M' の局面, 手順の何手目か, 全体の手数) / 無ければ None。"""
    cur, script, pos = m_eng.clone(), win_eng.log[len(m_eng.log):], []
    for i, a in enumerate(script):
        d = cur.advance()
        if d is None or cur.s.result:
            break
        if d["player"] == 0 and cur.s.active == 0 and d["kind"] in EDIT_KINDS:
            pos.append((i, cur.clone()))
        try:
            cur.answer_by_keys(list(a["keys"]))
        except Exception:   # noqa: BLE001  記録が再生できない（同名の札の選び分けなど）: そこまでで調べる
            break
    best = None
    for i, c in reversed(pos):
        if p_win(rules, deck, c, opp, T=T, n=n, stop=n - need + 1) < need:
            break
        best = (c, i, len(script))
    return best


def next_move(eng, script) -> list | None:
    """M' からの手順で、チャージとパスを除いた最初の自分の手 [種類, 選択肢の鍵]。この手を打てることも M' の条件にする（フェイズ・マナの文明・召喚酔いをまとめて見る）。"""
    for a in script:
        if a["p"] == 0 and a["kind"] in ("main", "attack") and a["keys"] and a["keys"] != ["pass"]:
            return [a["kind"], a["keys"][0]]
    return None


def can_play(eng, kind: str, key: str | None) -> bool:
    """今の手番のうちに、種類 kind の選択で key（None ならパス以外の何か）を選べるか。チャージの選択ならチャージしない場合とする場合を試す。"""
    d = eng.clone().advance()
    if d is None or d["player"] != 0 or eng.s.active != 0:
        return False
    ks = [o["key"] for o in d["options"]]
    if d["kind"] == kind:
        return key in ks if key is not None else any(k != "pass" for k in ks)
    if d["kind"] == "charge" or (d["kind"] == "main" and kind == "attack"):
        for i, k in enumerate(ks):
            if d["kind"] == "main" and k != "pass":
                continue
            e = eng.clone()
            e.advance()
            e.answer([i])
            d2 = e.advance()
            if d2 is not None and d2["kind"] != "charge" and d2["player"] == 0 and can_play(e, kind, key):
                return True
    return False


def blanked(eng, cid: int, blank: str = "T001"):
    e = eng.clone()
    e.s.mut_card(cid).defn = blank
    return _redo(e)


def dropped(eng, cid: int):
    """札を使わないゾーンへ除いた写し（枚数が要るかを見る）。"""
    e = eng.clone()
    e._raw_move(cid, "gr")
    return _redo(e)


def shrink_mprime(rules, deck, eng, opp, *, T: int, n: int = 4) -> dict:
    """M' の局面から、名前の要らない札をただの札に替え、枚数も要らない札を除いて、勝ちに要る条件だけを残す。
    戻り: {named: {ゾーン: {札ID: 枚数}}, count: {ゾーン: 名前を問わない枚数}, untapped, deck_max（山札の残りが効く時だけ）, opp_shields（盾の枚数が効く時だけ）}"""
    ks = [k for k in range(2 * n) if p_win(rules, deck, eng, opp, T=T, ks=[k])][:n]   # 元の局面で勝てる混ぜ方だけで比べる
    cnt = lambda e: p_win(rules, deck, e, opp, T=T, ks=ks) if editable(e.clone()) else 0
    ok = lambda e: editable(e.clone()) and p_win(rules, deck, e, opp, T=T, ks=ks, stop=1) == len(ks)
    cur = eng.clone()
    named: dict = {}
    count: dict = {}
    for z in ("hand", "graveyard", "bz"):
        blanks = []
        for c in [c for c in list(cur.zlist(z, 0)) if z != "bz" or (cur.s.cards[c].controller == 0 and cur.s.cards[c].top_of < 0)]:
            t = blanked(cur, c)
            if ok(t):
                cur = t
                blanks.append(c)
            else:
                named.setdefault(z, Counter())[cur.s.cards[c].defn] += 1
        while blanks:
            t = dropped(cur, blanks[-1])
            if not ok(t):
                break
            cur = t
            blanks.pop()
        if blanks:
            count[z] = len(blanks)
    un = [c for c in cur.zlist("mana", 0) if not cur.s.cards[c].tapped]
    while un:
        t = cur.clone()
        t.s.mut_card(un[-1]).tapped = True
        t = _redo(t)
        if not ok(t):
            break
        cur = t
        un.pop()
    out = {"named": {z: dict(v) for z, v in named.items()}, "count": count, "untapped": len(un), "own_turn": snap(eng, rules)["own_turn"]}
    more = cur.clone()
    add_cards(more, "deck", random.Random(7).sample(list(deck), 6))
    if cnt(_redo(more)) <= len(ks) // 2:   # 引く札が変わる分の揺れを除くため、半分以上外した時だけ条件にする
        out["deck_max"] = len(eng.zlist("deck", 0))
    wall = cur.clone()
    k = 0
    for c in list(wall.zlist("deck", 1))[:3]:
        wall._raw_move(c, "shield", controller=1)
        k += 1
    if k and cnt(_redo(wall)) <= len(ks) // 2:
        out["opp_shields"] = len(eng.zlist("shield", 1))
    return out


class MPrimeGoal:
    """shrink_mprime の条件を到達目標にする（met / fraction）。"""

    def __init__(self, rules, spec: dict):
        self.rules, self.sp = rules, spec

    def _terms(self, e):
        from dmsim.engine.view import defns_of, tapped_of
        sp = self.sp
        for z in set(sp["named"]) | set(sp["count"]):
            here = Counter(defns_of(e, z, 0))
            used = 0
            for c, n in sp["named"].get(z, {}).items():
                yield min(here[c], n), n
                used += min(here[c], n)
            if z in sp["count"]:
                yield min(sum(here.values()) - used, sp["count"][z]), sp["count"][z]
        if sp["untapped"]:
            yield min(sum(1 for c in e.zlist("mana", 0) if not tapped_of(e, c)), sp["untapped"]), sp["untapped"]
        if "deck_max" in sp:
            n = len(e.zlist("deck", 0))
            yield (0 if n == 0 else 3 if n <= sp["deck_max"] else 3 * max(0.0, 1 - (n - sp["deck_max"]) / 30)), 3
        if "opp_shields" in sp:
            n = len(e.zlist("shield", 1))
            yield (3 if n <= sp["opp_shields"] else 3 * max(0.0, 1 - (n - sp["opp_shields"]) / 5)), 3

    def met(self, e) -> bool:
        from dmsim.search.api import own_turn
        if own_turn(e, 0) > self.sp["own_turn"] or not all(a >= b for a, b in self._terms(e)):
            return False
        nx = self.sp.get("next")
        if not nx:
            return True
        named = {c for v in self.sp["named"].values() for c in v}
        return can_play(e, nx[0], nx[1] if any(x in named for x in nx[1].split(":")) else None)

    def fraction(self, e) -> float:
        t = list(self._terms(e))
        return sum(a for a, _ in t) / (sum(b for _, b in t) or 1)


def mprime_row(rules, deck_name, deck, entry, goal, sd, *, T=4, opp_level=1, width=300, budget=1500) -> dict:
    """1局: M に着く → 勝ち筋を探す → M' を求めて縮める。"""
    from dmsim.play_api import global_turns
    from dmsim.search.api import own_turn, reach_target
    t0 = time.time()
    e, opp = _opening(rules, deck, sd, opp_level)
    row = {"mode": "mprime", "deck": deck_name, "entry": entry, "seed": sd}
    m = e
    if goal is not None:
        r = reach_target(e, {}, 0, width=width, max_turn=global_turns(T), goal=goal, opp_policy=opp.policy if opp else None, settled=True)
        if not r.reached:
            return {**row, "reached": False}
        m = r.engine
    row["reached"] = True
    row["m_turn"] = own_turn(m, 0) if goal is not None else None
    row.update(mprime_of(rules, deck, m, opp, T=T, budget=budget))
    row["sec"] = round(time.time() - t0, 1)
    return row


def mprime_of(rules, deck, m, opp, *, T=4, budget=1500) -> dict:
    """局面 m から勝ち筋を探し、M' を求めて縮める。勝てなければ win=None だけ。"""
    t, res, fe = win_turn(rules, deck, m, opp, max_own_turn=T, budget=budget)
    row: dict = {"lock": res.kind == "lock"}
    if t is None:
        t, fe = beam_win(m, opp, max_own_turn=T, width=100)
    row["win"] = t
    if t is None:
        return row
    row["kind"] = (fe.s.result or {}).get("reason") or res.kind
    mp = locate_mprime(rules, deck, m, fe, opp, T=t)
    row["mprime"] = None
    if mp is not None:
        row["step"], row["steps"] = mp[1], mp[2]
        row["at_mprime"] = snap(mp[0], rules)
        row["mprime"] = {**shrink_mprime(rules, deck, mp[0], opp, T=t), "next": next_move(mp[0], fe.log[len(m.log) + mp[1]:])}
    return row


def split_row(rules, deck_name, deck, entry, goal, mgoal, sd, *, T=4, opp_level=1, width=300) -> dict:
    """1局を M→M' と M'→勝ち に分ける: M に着く → そこから M'（mgoal、他の seed の勝ち筋から作った物）を目標に探す → 着いた局面から勝ちを探す。"""
    from dmsim.play_api import global_turns
    from dmsim.search.api import own_turn, reach_target
    t0 = time.time()
    e, opp = _opening(rules, deck, sd, opp_level)
    pol = opp.policy if opp else None
    row = {"mode": "split", "deck": deck_name, "entry": entry, "seed": sd, "mprime": False, "win": None}
    r = reach_target(e, {}, 0, width=width, max_turn=global_turns(T), goal=goal, opp_policy=pol, settled=True) if goal is not None else None
    row["reached"] = r is None or r.reached
    if row["reached"]:
        m = r.engine if r is not None else e
        row["m_turn"] = own_turn(m, 0) if r is not None else None
        q = reach_target(m, {}, 0, width=width, max_turn=global_turns(T), goal=mgoal, opp_policy=pol, settled=True)
        row["mprime"] = q.reached
        if q.reached:
            row["mprime_turn"] = own_turn(q.engine, 0)
            row["at_mprime"] = snap(q.engine, rules)
            row["win"] = win_turn(rules, deck, q.engine, opp, max_own_turn=T, budget=1500)[0]
    row["sec"] = round(time.time() - t0, 1)
    return row


# ---- まとめ ----
def reason(r: dict) -> str:
    """勝てない局の理由（上から順に当てはめる）。"""
    base = r["base"]
    if r["win"] is not None:
        return "win" if base.get("turn300") is not None else "budget"
    n = r["need"]
    if n.get("untap") is not None:
        return "untap"
    if n.get("mana") is not None and n.get("turn1") is None:
        return "mana"
    if n.get("turn1") is not None:
        return "mana_or_turn1" if n.get("mana") is not None else "turn1"
    if n.get("turn2") is not None:
        return "turn2"
    if n.get("all") is not None:
        return "mana_and_turn"
    return "cards"


def summary(paths) -> list[dict]:
    rows = [json.loads(x) for p in paths for x in open(p, encoding="utf-8")]
    groups = defaultdict(list)
    for r in rows:
        groups[(r.get("deck") or "-", r["entry"])].append(r)
    out = []
    for (d, e), rs in sorted(groups.items()):
        got = [r for r in rs if r["reached"]]
        g = {"deck": d, "entry": e, "games": len(rs), "reached": len(got), "win": sum(r.get("win") is not None for r in got)}
        if got and got[0].get("ready"):
            g["ready"] = dict(Counter(r["ready"] for r in got))
        if got and "base" in got[0]:
            g["reasons"] = dict(Counter(reason(r) for r in got))
            g["by_turn"] = {t: [sum(r["win"] is not None for r in got if r["m_turn"] == t), sum(r["m_turn"] == t for r in got)] for t in sorted({r["m_turn"] for r in got})}
            sh = [r["shuffle"] for r in got if r.get("shuffle")]
            if sh:
                g["shuffle"] = round(sum(a for a, _ in sh) / sum(b for _, b in sh), 3)
            g["kinds"] = dict(Counter(r["kind"] for r in got if r["win"] is not None))
        out.append(g)
        print(json.dumps(g, ensure_ascii=False))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=("reach", "synth", "mprime", "split", "summary"))
    ap.add_argument("args", nargs="+")
    ap.add_argument("--seeds", default="101-108")
    ap.add_argument("--at", default="2,3,4", help="synth: M がそろう自分のターン")
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--width", type=int, default=300)
    ap.add_argument("--budgets", default=",".join(map(str, BUDGETS)), help="空にすると、勝ち探しをせず到達と始められるかだけを数える")
    ap.add_argument("--shuffles", type=int, default=8)
    ap.add_argument("--no-need", action="store_true", help="勝てない局の理由（何を足せば勝てるか）を調べない")
    ap.add_argument("--cert-of", default="", help="登録簿に無い試験入口の証明書を借りる先（試験入口=入口 を , で並べる）")
    ap.add_argument("--mprime-file", default=None, help="split: M' を読む mprime の行のファイル")
    ap.add_argument("--mprime", action="store_true", help="synth: 点検の代わりに M' を求める")
    ap.add_argument("--open", action="store_true", help="reach: M を通らず開幕から直接勝ちを探す基準も測る")
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    if a.mode == "summary":
        summary(a.args)
        return 0
    sys.path.insert(0, str(ROOT / "tests"))
    from _conv_cache import full_rules

    from dmsim.base.parallel import imap_ordered
    from dmsim.cards.decks import load_deck
    from dmsim.eval import loop_entry as L
    rules = full_rules()
    CERT_OF.update(x.split("=", 1) for x in a.cert_of.split(",") if x)
    budgets = tuple(int(x) for x in a.budgets.split(",") if x)
    seeds = seeds_of(a.seeds)
    if a.mode in ("reach", "mprime", "split"):
        dn, entries = a.args[0], [x for x in ",".join(a.args[1:]).split(",") if x]
        deck = list(load_deck(str(ROOT / "data/decks" / f"{dn}.yaml")))
        goals = {x: goal_maker(rules, x) for x in entries + (["(open)"] if a.open else [])}
        jobs = [(x, sd) for sd in seeds for x in goals]
        fn = (lambda j: mprime_row(rules, dn, deck, j[0], goals[j[0]](j[1]), j[1], width=a.width)) if a.mode == "mprime" else lambda j: reach_row(rules, dn, deck, j[0], goals[j[0]](j[1]), j[1], width=a.width, budgets=budgets, shuffles=a.shuffles, need=not a.no_need)
        if a.mode == "split":
            mg = goal_maker(rules, f"mprime:{a.mprime_file}")
            fn = lambda j: split_row(rules, dn, deck, j[0], goals[j[0]](j[1]), mg(j[1]), j[1], width=a.width)
    else:
        lss = {x: L.load(x) for x in ",".join(a.args).split(",") if x}
        jobs = [(x, sd, int(t)) for x in lss for t in a.at.split(",") for sd in seeds]
        fn = lambda j: synth_row(rules, j[0], lss[j[0]], j[1], j[2], budgets=budgets, shuffles=a.shuffles, mprime=a.mprime)
    out = open(a.out, "a", encoding="utf-8") if a.out else None
    for row in imap_ordered(fn, jobs, workers=a.workers):
        s = json.dumps(row, ensure_ascii=False, default=str)
        if out:
            out.write(s + "\n")
            out.flush()
        else:
            print(s[:700], flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
