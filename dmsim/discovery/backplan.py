"""逆算の計画（S3、大局観の0ターン目からの道筋）: 目標 M の各部品を、何ターン目に・どのマナで・どの札で出すかを逆にたどり、
ターンごとの中間目標の列にする。札の名前は持たない（経路は効果データから entryroute が拾う）。

目標 Goal の窓口（登録簿に依存しない）: from_minimal（入口の最小盤面の述語列）/ from_registry / from_loop_board（find_loop が見つけた盤面）/ from_yaml（手書き）。
部品ごとの入手方法: 手札から支払って出す(hand) / 手で出せる札(コスト root_cost 以下)から始まる踏み倒しの鎖(chain)。
鎖の誘発が出た時(enter)なら同じターン、攻撃時(attack)なら次のターン以降。1ターンに使えるマナは「そのターン数」（毎ターン1チャージの近似）。
部品ごとの方法の組み合わせを全部試し、全部品が最も早く揃うもの（同ターンなら使うマナが少ないもの）を選ぶ。
出力 Plan.steps = [{turn, cast:[札ID], mana, present:[述語…]}]、Plan.turn = M に届く最速ターン、unresolved = 方法が見つからない部品。
前提と限界: 手札に要る札は引けている前提（need_in_hand に出す）。攻撃できる条件(ACE: 同じ文明の4つ)は穴埋めの札のマナとターンに入れる。墓地の部品の準備は notes に条件として残し、時間には入れない。"""
from __future__ import annotations

import itertools
from dataclasses import dataclass, field

from . import entryroute as ER


@dataclass
class Part:
    card: str
    zone: str      # bz | graveyard
    n: int = 1


@dataclass
class Goal:
    parts: list
    source: str = ""

    @classmethod
    def from_minimal(cls, minimal: list[dict], source: str = "minimal") -> "Goal":
        parts = [Part(p["match"]["name"], p["zone"], p.get("n", 1)) for p in minimal
                 if p.get("zone") in ("bz", "graveyard") and p.get("owner", 0) == 0 and (p.get("match") or {}).get("name")]
        return cls(parts, source)

    @classmethod
    def from_registry(cls, combo_id: str, path=None) -> "Goal":
        from ..base import registry
        from ..eval import loop_entry as L
        row = registry.get(combo_id, path) if path else registry.get(combo_id)
        if row is None:
            raise KeyError(f"登録簿にない: {combo_id}")
        return cls.from_minimal(L.load(registry.entry_name(row))["minimal"], f"registry:{combo_id}")

    @classmethod
    def from_loop_board(cls, board: dict, source: str = "loop") -> "Goal":
        """find_loop などが見つけたループ盤面 {ゾーン: {札ID: 枚数} か [札ID…]} から。"""
        parts = []
        for z, v in board.items():
            if z not in ("bz", "graveyard"):
                continue
            cnt = v if isinstance(v, dict) else {c: v.count(c) for c in set(v)}
            parts += [Part(c, z, n) for c, n in cnt.items()]
        return cls(parts, source)

    @classmethod
    def from_yaml(cls, path) -> "Goal":
        import yaml
        d = yaml.safe_load(open(path, encoding="utf-8"))
        return cls([Part(p["card"], p.get("zone", "bz"), p.get("n", 1)) for p in d["parts"]], f"yaml:{path}")


@dataclass
class Plan:
    goal: Goal
    turn: int | None
    steps: list = field(default_factory=list)
    unresolved: list = field(default_factory=list)
    need_in_hand: list = field(default_factory=list)
    notes: list = field(default_factory=list)
    chosen: dict = field(default_factory=dict)
    hand_prob: float | None = None   # 手札に要る札が最速ターンまでの引きで全部そろう確率の見積もり（先攻、独立と見なす）
    reach_prob: float | None = None  # この1経路で最速ターンまでに M へ届く確率の見積もり = hand_prob × gy_prob（上限ではない。他経路・連鎖のミル・行動回数は未反映）
    signature: str = ""
    gy_prob: float | None = None   # 墓地に要る札がミルの引きで墓地に落ちる確率の見積もり（要る札が無ければ 1.0）

    def to_route(self, entry: str, name: str | None = None, weight: float = 100.0) -> dict:
        """中間目標の列を、大局観が読む経路(data/loops/route 形)にする。段=各ターン終わりに場にあるべき部品、最後が入口。"""
        stages, seen = [], set()
        for m in self.milestones():
            key = tuple(sorted(str(p) for p in m["all"]))
            if m["all"] and key not in seen:
                seen.add(key)
                stages.append({"name": f"{m['turn']}ターン目までに部品", "weight": weight, "all": m["all"]})
        stages.append({"name": "入口", "weight": 3 * weight, "entry": entry})
        return {"name": name or f"{entry}_plan", "generated": "backplan.Plan.to_route", "stages": stages}

    def to_route(self, entry: str, name: str | None = None, weight: float = 100.0) -> dict:
        """中間目標の列を、大局観が読む経路(data/loops/route 形)にする。段=各ターン終わりに場にあるべき部品、最後が入口。"""
        stages, seen = [], set()
        for m in self.milestones():
            key = tuple(sorted(str(p) for p in m["all"]))
            if m["all"] and key not in seen:
                seen.add(key)
                stages.append({"name": f"{m['turn']}ターン目までに部品", "weight": weight, "all": m["all"]})
        stages.append({"name": "入口", "weight": 3 * weight, "entry": entry})
        return {"name": name or f"{entry}_plan", "generated": "backplan.Plan.to_route", "stages": stages}

    def milestones(self) -> list[dict]:
        """ターンごとの中間目標（そのターン終わりに場にあるべき部品の述語）。"""
        return [{"turn": s["turn"], "all": list(s["present"])} for s in self.steps]


def _options(rules, edges, part: Part, root_cost: int, depth: int) -> list[dict]:
    """部品を場に出す方法 [{kind, root, cost, effects:[(札ID, 遅れ)]}]。"""
    c = rules.cards[part.card]
    opts = []
    for ch in ER.chains_to(rules, edges, part.card, "bz", max_cost=root_cost, depth=depth)[:4]:
        if not ch:
            opts.append({"kind": "hand", "trig": "hand", "root": part.card, "cost": c.cost or 0, "effects": [(part.card, 0)]})
            continue
        root = ch[0]["src"]
        eff, delay = ([] if ch[0]["trigger"] == "spell" else [(root, 0)]), 0
        for e in ch:
            delay += 1 if e["trigger"] == "attack" and e is not ch[0] else 0
            eff.append((e["dst"], delay))
        t0 = ch[0]["trigger"]
        opts.append({"kind": "chain", "trig": "spell" if t0 == "spell" else "attack" if t0 == "attack" else "enter", "root": root, "cost": rules.cards[root].cost or 0, "effects": eff,
                     "via": ER.describe_chain(rules, ch, part.card), "attack": any(e["trigger"] == "attack" for e in ch),
                     "ace": bool(ER.ace_needs(rules, {part.card: ch})), "civs": sorted(rules.cards[root].civs)})
    reds = {e["src"]: e for e in edges if e["kind"] == "gycast_reduce" and e["dst"] == part.card}
    for g in [e for e in edges if e["kind"] == "gycast" and e["dst"] == part.card and e["src"] != part.card]:
        E = g["src"]
        red = reds.get(E)
        cost = max((red or {}).get("min", 0), (c.cost or 0) + (red["amount"] if red else 0))
        aux = [{"kind": "hand", "trig": "hand", "root": E, "cost": rules.cards[E].cost or 0, "effects": [(E, 0)]}]
        for ch in ER.chains_to(rules, edges, E, "bz", max_cost=root_cost, depth=2)[:2]:
            if ch and ch[0]["trigger"] == "spell":
                aux.append({"kind": "chain", "trig": "spell", "root": ch[0]["src"], "cost": rules.cards[ch[0]["src"]].cost or 0, "effects": [],
                            "via": ER.describe_chain(rules, ch, E), "puts": E})
        for a in aux:
            opts.append({"kind": "gycast", "trig": "gycast", "root": part.card, "cost": cost, "effects": [(part.card, 0)], "needs": E, "aux": a,
                         "via": f"{rules.cards[E].name} が場にいる間、墓地の {c.name} をコスト{cost}で召喚（墓地にある前提）"})
    for e in [e for e in edges if e["kind"] == "reduce" and e["dst"] == part.card and e["src"] != part.card]:
        # コスト軽減: 軽減の持ち主が先に場に出ていれば手札の部品が安く出る（文明の支払いは軽減後も要る 112.2b。元から0なら不要）
        E, amt = e["src"], e.get("amount") or 0
        if amt < 0 and (c.cost or 0) > 0 and (rules.cards[E].cost or 0) <= root_cost:
            opts.append({"kind": "reduce", "trig": "hand", "root": part.card, "cost": max(1, (c.cost or 0) + amt), "effects": [(part.card, 0)],
                         "needs": E, "needs_cost": rules.cards[E].cost or 0, "via": f"{rules.cards[E].name} が場にいる間コスト{amt}"})
    if not any(o["kind"] == "hand" for o in opts):
        opts.append({"kind": "hand", "trig": "hand", "root": part.card, "cost": c.cost or 0, "effects": [(part.card, 0)]})
    return opts


def _simulate(parts, picks, horizon, fillers=0, filler_cost=0):
    """選んだ方法の組を1ターンずつ進める。1回の起動で出る札は1枚: 呪文は部品ごとに唱え直す(マナを毎回払う)、
    出た時の誘発は根の札が出たターンに1回だけ、攻撃時の誘発は根が出た次のターン以降に1ターン1回。
    根の札（手札から出す札・出た時/攻撃時の誘発の持ち主）は1回だけ払う。"""
    present_at: dict[str, int] = {}
    cast_turn: dict[str, int] = {}
    used: set = set()
    done = [False] * len(picks)
    steps, spent = [], 0
    fill_left, ace_ready = fillers, (0 if fillers else 1)
    roots = {}
    providers = {o["root"] for o in picks if o["trig"] in ("hand", "gycast")}   # 部品として手札・墓地から出る札
    rush: set = set()   # アビスラッシュで墓地から出した札は、出したターンに攻撃できる
    for o in picks:
        if o["trig"] in ("spell", "gycast"):
            continue
        if o["trig"] in ("enter", "attack") and o["root"] in providers:
            continue   # 誘発の持ち主が別の方法で部品として出るなら、手札から別に払わない
        roots.setdefault(o["root"], o)
        if o.get("needs") and o["kind"] == "reduce":   # 軽減の持ち主も手札から出す根にする
            roots.setdefault(o["needs"], {"trig": "hand", "root": o["needs"], "cost": o["needs_cost"], "effects": [(o["needs"], 0)]})

    def field_turn(r):
        return cast_turn.get(r, present_at.get(r))

    def put(o, at):
        for card, delay in o["effects"]:
            present_at[card] = min(present_at.get(card, 99), at + delay)
    for t in range(1, horizon + 1):
        mana, cast = t, []
        for r, o in sorted(roots.items(), key=lambda x: (1 if x[1].get("kind") == "reduce" else 0, x[1]["cost"])):
            if r not in cast_turn and o["cost"] <= mana and (o.get("kind") != "reduce" or o["needs"] in cast_turn):
                mana -= o["cost"]; spent += o["cost"]; cast.append(r); cast_turn[r] = t
        while fill_left and filler_cost <= mana:   # 攻撃できる条件(ACE)を満たす穴埋めの札
            mana -= filler_cost; spent += filler_cost; fill_left -= 1; cast.append("filler")
            if not fill_left:
                ace_ready = t
        for i, o in enumerate(picks):
            if done[i]:
                continue
            tr, r = o["trig"], o["root"]
            if tr == "spell" and o.get("puts") and o["cost"] <= mana and not any(d for d, q in zip(done, picks) if q is o):
                mana -= o["cost"]; spent += o["cost"]; cast.append(r); done[i] = True
                present_at[o["puts"]] = min(present_at.get(o["puts"], 99), t)
            elif tr == "hand" and r in cast_turn:
                done[i] = True; put(o, cast_turn[r])
            elif tr == "gycast" and present_at.get(o["needs"], 99) <= t and o["cost"] <= mana:
                mana -= o["cost"]; spent += o["cost"]; cast.append(o["root"] + ":gy"); done[i] = True; put(o, t); rush.add(o["root"])
            elif tr == "spell" and o["cost"] <= mana:
                mana -= o["cost"]; spent += o["cost"]; cast.append(r); done[i] = True; put(o, t)
            elif tr == "enter" and field_turn(r) is not None:
                done[i] = True
                if (r, field_turn(r)) not in used:
                    used.add((r, field_turn(r))); put(o, field_turn(r))
                else:
                    return None, steps, spent   # 出た時の誘発は1回だけ。2枚目の部品は出せない
            elif tr == "attack" and field_turn(r) is not None and (t > field_turn(r) or r in rush) and not fill_left and (not o.get("ace") or t > ace_ready) and (r, t) not in used:
                used.add((r, t)); done[i] = True; put(o, t)
        steps.append({"turn": t, "cast": cast, "mana": t - mana, "have": {c for c, a in present_at.items() if a <= t}})
        if all(present_at.get(p.card, 99) <= t for p in parts):
            return t, steps, spent
    return None, steps, spent


def _hyper_any(copies: int, deck: int, n: int) -> float:
    """山札 deck 枚のうち copies 枚ある札が、上から n 枚に1枚以上入る確率。"""
    if copies <= 0 or n <= 0:
        return 0.0
    if n >= deck:
        return 1.0
    miss = 1.0
    for i in range(n):
        miss *= max(0, deck - copies - i) / (deck - i)
    return 1.0 - miss


def _hyper_at_least(copies: int, deck: int, n: int, k: int) -> float:
    """山札 deck 枚のうち copies 枚ある札が、上から n 枚に k 枚以上入る確率（超幾何分布）。"""
    from math import comb
    if k <= 0:
        return 1.0
    n = min(n, deck)
    tot = comb(deck, n)
    return sum(comb(copies, j) * comb(deck - copies, n - j) for j in range(k, min(copies, n) + 1)) / tot if tot else 0.0


def hand_prob(pool: list[str], need_hand: list[str], turn: int, deck_size: int = 40, hand0: int = 5, tutors: dict | None = None) -> float:
    """手札に要る札 need_hand が、turn 目までに引けている確率（先攻: 初手 hand0 枚＋毎ターン1枚、札ごとは独立と見なす近似）。"""
    from collections import Counter
    n = hand0 + max(turn - 1, 0)
    p = 1.0
    for c, k in Counter(need_hand).items():
        # サーチ・回収（entryroute の tutor 辺）の発生源は、引けば c を手札に加えられるので c の枚数に足す（1枚で1枚の近似、マナは時間に入れていない）
        extra = sum(pool.count(t) for t in (tutors or {}).get(c, ()))
        p *= _hyper_at_least(pool.count(c) + extra, deck_size, n, k)
    return p


def _gy_prob(rules, combo, aux, pool, deck_size: int = 28, raw=None) -> float:
    """計画が「墓地にある」と仮定した札（墓地から出す部品・場に出すアビスベル等）の、ミル枚数に対する確率。
    ミル枚数 = 計画が唱えるミル呪文の数 × その札のミル枚数（効果データから読む）。札ごとの確率の積（独立の近似）。"""
    from . import basebuild as _B
    raw = raw if raw is not None else _B._raw_cards(rules)

    def mill_of(card):
        for op in ER._walk(raw.get(card, {}).get("spell") or []):
            if op.get("op") == "mill":
                return int(op.get("count", 0))
        return 0
    need, spells = {}, []
    for o in combo:
        if o["kind"] == "gycast":
            need[o["root"]] = 1
            a = o.get("aux") or {}
            if a.get("trig") == "spell":
                need[o["needs"]] = 1
    for o in list(combo) + list(aux):
        if o.get("trig") == "spell":
            spells.append(o["root"])
    n = sum(mill_of(c) for c in spells)
    if not need:
        return 1.0
    p = 1.0
    cnt = {c: list(pool).count(c) for c in need}
    for c in need:
        p *= _hyper_any(cnt.get(c, 0), deck_size, n)
    return p


def plan(rules, goal: Goal, pool: list[str], *, horizon: int = 8, root_cost: int = 5, depth: int = 3, by_turn: int | None = None) -> Plan:
    """目標 goal を pool（デッキの札）で最速に組む計画。"""
    out = plan_all(rules, goal, pool, horizon=horizon, root_cost=root_cost, depth=depth, by_turn=by_turn, top=1)
    return out[0] if out else Plan(goal, None, unresolved=[p.card for p in goal.parts if p.zone == "bz"], notes=["horizon 内に揃う方法が見つからない"])


ZONE_ORDER = ("hand", "graveyard", "mana", "shield", "bz")   # 手札→墓地→マナ→…の順に積む（手札に札を揃えてから墓地・マナを整える）


def staged_route(minimal: list[dict], entry: str, name: str | None = None, weight: float = 100.0) -> dict:
    """場・墓地の部品が無い入口（手札・マナ中心）用の経路: 入口の述語をゾーン順(ZONE_ORDER)に累積した段にする。
    探索には「手札にそろった」「墓地が整った」「マナが整った」の勾配が付く。札名は持たない（述語は入口の minimal をそのまま使う）。"""
    def zone_of(p):
        return p.get("zone") or (p.get("zones") or ["~"])[0]
    groups = {}
    for q in minimal:
        if q.get("owner", 0) == 0:
            groups.setdefault(zone_of(q), []).append(q)
    ordered = [z for z in ZONE_ORDER if z in groups] + [z for z in groups if z not in ZONE_ORDER]
    stages, acc = [], []
    for z in ordered:
        acc = acc + groups[z]
        stages.append({"name": f"{z}まで", "weight": weight, "all": list(acc)})
    stages.append({"name": "入口", "weight": 3 * weight, "entry": entry})
    return {"name": name or f"{entry}_staged", "generated": "backplan.staged_route", "stages": stages}


def route_signature(pl: "Plan") -> str:
    """経路の識別子（部品ごとの入手方法の根と種類）。対局ログの書き戻しのキー。札名の決め打ちはせず、計画の選択から機械的に作る。"""
    return "|".join(f"{c}={v['kind']}:{v['root']}" for c, v in sorted(pl.chosen.items()))


def plan_all(rules, goal: Goal, pool: list[str], *, horizon: int = 8, root_cost: int = 5, depth: int = 3, by_turn: int | None = None, top: int = 5) -> list:
    """部品ごとの入手方法の組み合わせのうち、揃う別々の経路を上位 top 本まで（速さ→マナ順。plan() の先頭と同じ）。各 Plan.signature で区別する。"""
    edges = ER.chain_edges(rules, pool)
    bz = [p for p in goal.parts if p.zone == "bz"]
    gy = [p for p in goal.parts if p.zone == "graveyard"]
    per = [_options(rules, edges, p, root_cost, depth) for p in bz]
    results: list = []
    from . import basebuild as _B2
    raw_cards = _B2._raw_cards(rules)
    for combo in itertools.product(*per) if per else [()]:
        fillers, fc = 0, 0
        if any(o.get("ace") for o in combo):
            field = {c for o in combo for c, d in o["effects"] if d == 0}
            fillers = max(0, ER.ACE_N - len(field))
            civs = set(next(o for o in combo if o.get("ace"))["civs"])
            costs = [rules.cards[c].cost or 0 for c in pool if c in rules.cards and (set(rules.cards[c].types or ()) & {"creature", "tamaseed"})
                     and set(rules.cards[c].civs or ()) & civs]
            fc = min(costs) if costs else 99
        aux, seen_aux = [], set()
        for o in combo:
            a = o.get("aux")
            if a and (a["root"], a["trig"]) not in seen_aux:
                seen_aux.add((a["root"], a["trig"])); aux.append(a)
        t, steps, spent = _simulate(bz, list(combo) + aux, horizon, fillers, fc)
        if t is None:
            continue
        if by_turn is None:
            key = (t, spent)
        else:   # by_turn ターン目までに成立する組のうち、墓地に要る札が落ちる確率が最大のもの（同じなら早く・マナが少ない方）
            if t > by_turn:
                continue
            key = (-round(_gy_prob(rules, combo, aux, pool, raw=raw_cards), 6), t, spent)
        results.append((key, combo, steps, aux))
    results.sort(key=lambda r: r[0])
    plans, seen_sig = [], set()
    for best in results:
        sig = "|".join(f"{p.card}={o['kind']}:{o['root']}:{o.get('needs','')}" for p, o in zip(bz, best[1]))
        if sig in seen_sig:
            continue
        seen_sig.add(sig)
        plans.append(_finish(rules, goal, bz, gy, pool, edges, best, by_turn, root_cost))
        if len(plans) >= top:
            break
    return plans


def _finish(rules, goal, bz, gy, pool, edges, best, by_turn, root_cost) -> Plan:
    from . import basebuild as _B3
    raw_cards = _B3._raw_cards(rules)
    notes, unresolved = [], []
    combo, steps, aux_all = best[1], best[2], best[3]
    t, spent = best[0][-2:] if by_turn is not None else best[0]
    out_steps = []
    for s in steps[:t]:
        pres = [{"zone": "bz", "match": {"name": c}, "n": 1} for c in sorted(s["have"])]
        out_steps.append({"turn": s["turn"], "cast": s["cast"], "mana": s["mana"], "present": pres})
    chosen = {p.card: {"kind": o["kind"], "root": o["root"], "via": o.get("via")} for p, o in zip(bz, combo)}
    need_hand = sorted({o["root"] for o in combo if o["trig"] != "spell"}) + sorted(o["root"] for o in combo if o["trig"] == "spell")   # 呪文は部品の数だけ要る
    for o in combo:
        if o["kind"] == "reduce":   # コスト軽減で下がった場合も文明の支払いは要る(112.2b)。コストは1未満にしない（元から0の札だけ支払い不要）
            civs = "/".join(sorted(rules.cards[o["root"]].civs))
            notes.append(f"コスト軽減: {o['root']} は軽減後もコスト{o['cost']}、{civs}のマナが1枚以上要る(112.2b)。{o['needs']} が先に場にいる前提")
    for p in gy:
        fills = ER.fill_roots(rules, edges, [p.card], root_cost)
        notes.append(f"墓地の部品 {p.card}×{p.n}: " + (f"墓地置きの起点 {sorted(fills)}" if fills else "墓地へ置く手段は未特定（時間に入れていない）"))
    via = " ".join(o.get("via") or "" for o in combo)
    if "attack" in via:
        notes.append("攻撃時の誘発は起点が攻撃できること(ACE: 同じ文明のクリーチャー/タマシード4つ)を満たす穴埋めの札のマナと、その次のターン以降として時間に入れた")
    if "graveyardから" in via:
        notes.append("条件(時間に入れていない): 鎖が墓地から出す札は、先に墓地にあること")
    notes.append(f"最速 {t} ターン目、使うマナ合計 {spent}（毎ターン1チャージの近似、手札に要る札は引けている前提）")
    gp = _gy_prob(rules, combo, aux_all, pool, raw=raw_cards)
    notes.append(f"墓地に要る札がミルの引きで落ちる確率の見積もり {gp:.2f}（山札28枚の近似・独立と見なす）")
    cast_hand = [c for st in out_steps for c in st["cast"] if ":" not in c]   # 手札から唱える札のみ（墓地から出す札 ':gy' は gy_prob 側。二重に数えない）
    tut: dict = {}
    for e in edges:
        if e["kind"] == "tutor" and e["src"] != e["dst"] and e["dst"] in cast_hand:
            tut.setdefault(e["dst"], set()).add(e["src"])
    hp = hand_prob(pool, cast_hand, t, deck_size=len(pool) or 40, tutors=tut)
    notes.append(f"最速 {t} ターン目までに「この1経路」で M へ届く確率の見積もり {hp * gp:.3f}（手札から唱える札が引ける {hp:.3f} × 墓地 {gp:.2f}。上限ではない: 他経路・連鎖によるミルの上振れ・行動回数は未反映）")
    pl = Plan(goal, t, out_steps, unresolved, need_hand, notes, chosen, gy_prob=gp)
    pl.hand_prob, pl.reach_prob = hp, round(hp * gp, 4)
    pl.signature = route_signature(pl)
    return pl


def plan_hooks(plan: Plan):
    """計画の手順を優先する口: (want, keep)。want(eng, me) = 今のターンまでの計画が唱える/出す札のうち、まだ場に無いものの定義ID（search.turn.ROUTE_WANT に差す。
    メインフェイズの手の並びで先頭にするだけで、候補は消さない）。keep = 計画に要る札（search.turn.KEEP_HAND 用: マナに置く並びを後回しにする）。"""
    by_turn = [(s["turn"], [c.split(":")[0] for c in s["cast"]]) for s in plan.steps]
    keep = set(plan.need_in_hand)

    def want(eng, me: int) -> set:
        my_turn = (eng.s.turn + 1) // 2
        due = {c for t, cs in by_turn if t <= my_turn for c in cs}
        on_field = {eng.s.cards[c].defn for c in eng.s.zones["bz"][me]}
        return due - on_field
    return want, (lambda eng, p: keep)
