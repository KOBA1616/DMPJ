"""セレクタ・式・条件の評価（効果DSLの「何を」「いくつ」「いつなら」）。"""
from __future__ import annotations

from .state import rng_below
from .registry import read_only
from dmsim.cards.cardstore import illustrator_map, rarity_map
from ..cards.defs import SOULS


def _civ_list(v) -> list:
    """filter の civs 系の値の正規化: 式の前評価で文明名の文字列になった場合（{declared: c} 等）は
    単一文明のリストとして扱う（バンドB U3）。文字列でもリストでもない値（未宣言の既定値など）は空＝一致しない。"""
    if isinstance(v, str):
        return [v]
    if isinstance(v, list):
        return v
    return []


def _has_knight_magic(ops) -> bool:
    """ナイト・マジックのイディオムが呪文本体 ops の列にあるか（第740弾）。
    「バトルゾーンに自分のナイトがあれば、この呪文の能力をもう一度使ってもよい」は
    {op: if, cond: {exists: {zone: bz, owner: you, filter: {race_has: ナイト}}},
     then: [{op: may, body: 本体}]} として書かれる（第738弾の登録イディオム）。"""
    for o in ops or []:
        if not isinstance(o, dict) or o.get("op") != "if":
            continue
        ex = (o.get("cond") or {}).get("exists")
        if not isinstance(ex, dict) or ex.get("zone") != "bz" or ex.get("owner") != "you":
            continue
        if (ex.get("filter") or {}).get("race_has") != "ナイト":
            continue
        if any(isinstance(t, dict) and t.get("op") == "may" for t in o.get("then") or []):
            return True
    return False


def _pattern_of(d, name: str) -> bool:
    """keyword_patterns の定型能力をカード定義が持つか（pattern フィルタの判定。第528弾）。
    mach_fighter: 「出たターンの間、タップまたはアンタップしているクリーチャーを攻撃できる」の
    誘発形（move→bz・subject: self で自分に attack_creature の other {tapped: false} を許可）。
    静的な同許可（「タップされていないクリーチャーを攻撃できる」）は誘発でないので当たらない。
    joe: J・O・E（手札の常在型 opt_reduce で then: deck_bottom_draw）。
    bad: B・A・D（手札の常在型 opt_reduce で then: destroy。第666弾）。
    knight_magic: ナイト・マジック（呪文本体・ツインパクトは呪文面に if＋may 再実行
    イディオム。第740弾）。"""
    if name == "knight_magic":
        bodies = [d.spell] + [f.spell for f in getattr(d, "faces", [])]
        return any(_has_knight_magic(b) for b in bodies)
    if name == "joe":
        return any(isinstance((ab.get("mod") or {}).get("opt_reduce"), dict)
                   and ab["mod"]["opt_reduce"].get("then") == "deck_bottom_draw"
                   for ab in d.abilities)
    if name == "bad":
        return any(isinstance((ab.get("mod") or {}).get("opt_reduce"), dict)
                   and ab["mod"]["opt_reduce"].get("then") == "destroy"
                   for ab in d.abilities)
    if name == "mach_fighter":
        for ab in d.abilities:
            if ab.get("kind") != "trigger":
                continue
            w = ab.get("when") or {}
            if w.get("event") != "move" or w.get("to") != "bz" or w.get("subject") != "self":
                continue
            for o in ab.get("effect") or []:
                if o.get("op") != "modify" or (o.get("select") or {}).get("ref") != "self":
                    continue
                for a in (o.get("mod") or {}).get("allow") or []:
                    if isinstance(a, dict) and a.get("action") == "attack_creature" \
                            and (a.get("other") or {}).get("tapped") is False:
                        return True
        return False
    return False


def _requires_evolution(ef: dict) -> bool:
    """進化元フィルタが進化クリーチャーを要求するか（究極進化の述語。第265弾）。
    types に evolution を含む場合に真。any_of は全分岐が要求する場合に真。"""
    if "evolution" in (ef.get("types") or []):
        return True
    subs = ef.get("any_of")
    if subs:
        return bool(subs) and all(_requires_evolution(s) for s in subs)
    return False


class SelectorMixin:
    def crossed_gears(self, ref) -> list[int]:
        """ref [cid, gen] にクロスされている、バトルゾーンのクロスギア（303.3）。
        参照は gen まで完全一致で見る。宿主が離れた後の古い参照（LKI）にも当たる。"""
        if not ref:
            return []
        want = list(ref)
        return [cid for p in (0, 1) for cid in self.bz_tops(p)
                if self.s.cards[cid].crossed is not None and list(self.s.cards[cid].crossed) == want]

    def gear_gears(self, ref) -> list[int]:
        """ref に付いている、オーラ以外の付着物（クロスギア・ドラグハート・ウエポン）。"""
        return [cid for cid in self.crossed_gears(ref) if "aura" not in self.fdef(cid).types]

    def crossed_host(self, ref) -> int | None:
        """ギアの参照 ref がクロスしているクリーチャーの cid。クロスしていなければ None。"""
        if not ref:
            return None
        g = self.s.cards[ref[0]].crossed
        return g[0] if g is not None and self.s.alive(g) else None

    def _refs_of(self, v, env) -> list:
        """crossed_to / host_of の参照指定（"self" / 変数名 / セレクタ）から参照の列を作る。"""
        if isinstance(v, dict):
            return [self.s.ref(c) for c in self.candidates(v, env)]
        refs = [env.get("self")] if v == "self" else env.get("vars", {}).get(v, [])
        # alive で落とさない: crossed_to / host_of は宿主が離れた後の LKI 参照で
        # 引くのが用途（crossed_gears が gen 完全一致で照合する。第195弾:
        # 破壊されたクリーチャーにクロスしてあったギアを拾うため）
        return [r for r in refs if r]

    def _expr_refs(self, v, env):
        """cost_of / power_of の参照先を ref のリストにする。
        値は変数名（文字列）または {ref: 名前}。 "self" は自分自身を指す。
        "event.<キー>" はイベントレコードの参照（event.opponent 等。バンドB U7 の基盤 expr-event-ref）。
        "crossed" はこのクロスギアをクロスしているクリーチャー（第170弾）。"""
        name = v.get("ref") if isinstance(v, dict) else v
        if name == "self":
            return [env["self"]] if env.get("self") else []
        if name == "crossed":
            if env.get("self"):
                g = self.s.cards[env["self"][0]].crossed
                return [g] if g else []
            return []
        if isinstance(name, str) and name.startswith("event.") and env.get("event"):
            r = env["event"].get(name.split(".", 1)[1])
            return [r] if isinstance(r, list) else []
        return list(env.get("vars", {}).get(name, []))

    def _resolve_filter_exprs(self, f, env):
        """フィルタの辞書値のうち式だけを解決時に計算する（第908弾）。
        cost_le: {cost_of: ...} 等の式値は eval_expr で数値化する一方、
        cost_eq_ref / linkable_to の {ref: ...}、power_mod の {mod, eq}、
        evolve_from_filter の {race_has: ...} は参照指定形・リテラルであって
        式ではないので素通しする。従来は辞書値をすべて eval_expr に通して
        いたため {ref: ...} は bad expr で落ち、cost_eq_ref 付き select は
        この経路で壊れていた（第880弾の潜在バグ。filter_match 直では動く）。
        式とみなすのは単一キーかつキーが _EXPR_KEYS にある辞書だけ
        （実データの全数スキャンで確認した形に一致）。"""
        if not f or not any(isinstance(v, dict) for v in f.values()):
            return f
        return {k: self.eval_expr(v, env)
                if isinstance(v, dict) and len(v) == 1
                and next(iter(v)) in self._EXPR_KEYS else v
                for k, v in f.items()}

    def _chars_val(self, cid: int, key: str):
        """参照先の特性1項目。評価中のカード（_chars_busy）は印刷特性で見る（再入防止。第145弾の
        distinct_cost_count と同じ作法。affects フィルタの races_of: crossed 等が評価中の宿主を指す時に要る）"""
        if cid in self._chars_busy:
            d = self.fdef(cid)
            return {"cost": d.cost, "power": d.power, "name": d.name, "races": list(d.races), "civs": list(d.civs)}[key]
        ch = self.chars_ro(cid)
        return list(ch["races"]) if key == "races" else list(ch["civs"]) if key == "civs" else ch[key]

    def eval_expr(self, x, env):
        if isinstance(x, int):
            return x
        if isinstance(x, dict):
            if "count" in x:
                return self._count_candidates(x["count"], env)
            if "civ_count" in x:   # 対象カード群にある文明の種類数（多色カードは持つ文明をすべて数える）
                return len({cv for c in self.candidates(x["civ_count"], env) for cv in self.chars_ro(c)["civs"]})
            if "distinct_cost_count" in x:   # 対象カード群にあるコストの種類数（同じコストは1つに数える。第145弾、バラバラエティ）
                # 数える対象に発生源自身が含まれるのがこのファミリーの常形（「自分のエレメント」「自分のクリーチャー」）で、
                # 素朴に chars を呼ぶと自身の常在条件・ブレイク数の評価から再入して無限再帰する（candidates の列挙中の
                # filter_match 経由でも再入する）。評価中（_distinct_costing）のカードは定義（印刷）特性・コストで見る。
                # chars の cost はリンク統合時を除き印刷コストと同一なので、数え方そのものは変わらない。
                added = []
                src = (env.get("self") or [None])[0]
                if src is not None and src not in self._distinct_costing:
                    self._distinct_costing.add(src)
                    added.append(src)
                try:
                    costs = set()
                    for c in self.candidates(x["distinct_cost_count"], env):
                        if c in self._distinct_costing:
                            costs.add(self.fdef(c).cost)
                            continue
                        self._distinct_costing.add(c)
                        try:
                            costs.add(self.chars_ro(c)["cost"])
                        finally:
                            self._distinct_costing.discard(c)
                    return len(costs)
                finally:
                    for c in added:
                        self._distinct_costing.discard(c)
            if "max_name_count" in x:   # 第805弾: 対象カード群で最も多い同名の枚数
                from collections import Counter
                names = Counter(self.cdef(c).name for c in self.candidates(x["max_name_count"], env))
                return max(names.values(), default=0)
            if "distinct_type_count" in x:   # 対象カード群にあるカードタイプの種類数（多重タイプはすべて数える。第212弾）
                # distinct_cost_count と同じ作法: 評価中のカードは印刷特性で見る（再入防止）
                added = []
                src = (env.get("self") or [None])[0]
                if src is not None and src not in self._distinct_costing:
                    self._distinct_costing.add(src)
                    added.append(src)
                try:
                    types = set()
                    for c in self.candidates(x["distinct_type_count"], env):
                        if c in self._distinct_costing:
                            types.update(self.fdef(c).types)
                            continue
                        self._distinct_costing.add(c)
                        try:
                            types.update(self.chars_ro(c)["types"])
                        finally:
                            self._distinct_costing.discard(c)
                    return len(types)
                finally:
                    for c in added:
                        self._distinct_costing.discard(c)
            if "distinct_race_count" in x:   # 対象カード群にある種族の種類数（多重種族はすべて数える。第405弾）
                # distinct_type_count と同じ作法: 評価中のカードは印刷特性で見る（再入防止）
                # {selector, exclude_races?} 形（第406弾）は、数えた種族名の集合から
                # exclude_races を差し引く（種族名単位の除外。対象カード自体は候補に残る）
                spec = x["distinct_race_count"]
                sel = spec["selector"] if isinstance(spec, dict) and "selector" in spec else spec
                exclude = set(spec.get("exclude_races") or ()) if isinstance(spec, dict) else set()
                added = []
                src = (env.get("self") or [None])[0]
                if src is not None and src not in self._distinct_costing:
                    self._distinct_costing.add(src)
                    added.append(src)
                try:
                    races = set()
                    for c in self.candidates(sel, env):
                        if c in self._distinct_costing:
                            races.update(self.fdef(c).races)
                            continue
                        self._distinct_costing.add(c)
                        try:
                            races.update(self.chars_ro(c)["races"])
                        finally:
                            self._distinct_costing.discard(c)
                    return len(races - exclude)
                finally:
                    for c in added:
                        self._distinct_costing.discard(c)
            if "total_cost" in x:   # 対象カード群のコストの合計（公開集合の保持。バンドC1 U39）
                return sum(self.chars(c)["cost"] for c in self.candidates(x["total_cost"], env))
            if "total_power" in x:   # 対象カード群のパワーの合計（バンドC1 U39。U17 の「下のカードの合計パワー」でも使う）
                return sum(self.chars(c)["power"] for c in self.candidates(x["total_power"], env))
            if "max_power" in x:   # 対象カード群の最大パワー（対象が無ければ0。第219弾）
                return max((self.chars(c)["power"] for c in self.candidates(x["max_power"], env)), default=0)
            if "max_printed_power" in x:   # 第842弾: カードに書かれた一番大きいパワー（印刷値、修整なし）
                return max((self.fdef(c).power or 0 for c in self.candidates(x["max_printed_power"], env)), default=0)
            if "link_count" in x:   # このカードがリンクしているカードの枚数（リンクしていなければ1）
                return len(self.link_members(env["self"][0])) if env.get("self") else 0
            if "seals" in x:   # そのプレイヤーの封印の総数（自分のカードに付いている封印を全部数える）
                p = self._rel(x["seals"].get("owner", "you"), env)
                return sum(len(self.s.cards[c].seals) for c in self.bz_tops(p))
            if "seals_on" in x:   # self に付いている封印の数
                return len(self.s.cards[env["self"][0]].seals) if env.get("self") else 0
            if "bazurenda_uses" in x:   # バズレンダの [OL] 能力の使用回数（1＋追加で支払った回数。第516弾）
                return 1 + self.s.cards[env["self"][0]].bazurenda if env.get("self") else 0
            if "crossed_count" in x:   # そのカードにクロスされているギアの数（第170弾）。破壊された時の LKI 参照（古い gen）にも当たる
                return sum(len(self.crossed_gears(r)) for r in self._expr_refs(x["crossed_count"], env))
            if "distinct_soul_count" in x:   # そのカードと下のカードが持つ異なるソウルの数（dm25ex3-rp4006「3つの異なるソウル」）
                souls = set()
                for r in self._expr_refs(x["distinct_soul_count"], env):
                    for c in [r[0]] + list(self.s.cards[r[0]].under):
                        souls |= self._souls_of(c)
                return len(souls)
            if "bundles" in x:   # シールドの束の数（束の中身のカードは数えない。113.2）。face_up: true は「表向きのカードを含む束」だけ、false は「表向きのカードを含まない束」だけを数える
                spec = x["bundles"]
                tops = self.zlist("shield", self._rel(spec.get("owner", "you"), env))
                w = self._waiting_cids()   # 113.6a: 待機状態の束はシールドの数に数えない
                if w:
                    tops = [t for t in tops if t not in w]
                if "face_up" not in spec:
                    return len(tops)
                want = bool(spec["face_up"])
                return sum(1 for t in tops
                           if any(self.s.cards[c].face_up for c in [t] + self.s.cards[t].under) == want)
            if "entered" in x:   # このターン、そのプレイヤーがバトルゾーンに出したクリーチャーの数
                spec = x["entered"]
                lst = list(self.s.turn_counters.get(f"entered:{self._rel(spec.get('owner', 'you'), env)}", []))
                if spec.get("other") and env.get("self"):   # 「自分の他のクリーチャー」: 自分自身は数えない
                    lst = [c for c in lst if c != env["self"][0]]
                f = spec.get("filter")
                if f:   # 第515弾: 特性で絞る（「このターン自分の同名が出ていなければ」等。照合は問い合わせ時点の特性）
                    f = self._resolve_filter_exprs(f, env)
                    lst = [c for c in lst if self.filter_match(c, f, env=env)]
                return len(lst)
            if "drew" in x:   # このターン、そのプレイヤーがカードを引いた枚数（第142弾）
                spec = x["drew"]
                return self.s.turn_counters.get(f"drew:{self._rel(spec.get('owner', 'you'), env)}", 0)
            if "var" in x:
                v = env.get("vars", {}).get(x["var"], [])
                return v if isinstance(v, int) else len(v)   # 数を数えた変数（ガチンコの勝ち数など）はそのまま
            if "declared" in x:   # 宣言した値（choose_number / choose_name / choose_civ。GameState.declares から読む。バンドC2 U97）
                return self.s.declares.get(x["declared"], 0)   # 未宣言は 0（数・名前・文明のどの読みでも「一致しない」側に倒れる既定値）
            if "turn_count" in x:   # このターンに〜した回数（履歴カウンタ基盤。バンドC1 U19）
                return self._turn_count(x["turn_count"], env)
            if "used_count" in x:   # 「使った」履歴（唱えた呪文＋via: generate で実行したカード）の特性つき数え（バンドC1 U19）
                spec = x["used_count"]
                lst = self.s.turn_counters.get(f"hist:used:{self._rel(spec.get('owner', 'you'), env)}", [])
                f = spec.get("filter")
                return len(lst) if not f else sum(1 for snap in lst if self._snapshot_match(snap, f))
            if "prev_shield_added" in x:   # 前のターンに、そのプレイヤーがシールドを加えた回数（バンドB U18。prev_counters の hist:shield_put を読む）
                spec = x["prev_shield_added"]
                return self.s.prev_counters.get(f"hist:shield_put:{self._rel(spec.get('owner', 'you'), env)}", 0)
            if "spell_cost_of" in x or "creature_cost_of" in x:   # 第821弾: ツインパクト反対面コスト
                key = "spell_cost_of" if "spell_cost_of" in x else "creature_cost_of"
                want = "spell" if key == "spell_cost_of" else "creature"
                vals = []
                for c in self._expr_refs(x[key], env):
                    d = self.cdef(c[0])
                    for f in (d.faces or [d]):
                        if want in f.types:
                            vals.append(f.cost or 0)
                return max(vals, default=0)
            if "cost_of" in x:   # 参照カード（複数なら最大）のコスト
                return max((self._chars_val(c[0], "cost") for c in self._expr_refs(x["cost_of"], env)), default=0)
            if "power_of" in x:   # 参照カード（複数なら最大）の現在パワー（第116弾で追加。cost_of の対）
                return max((self._chars_val(c[0], "power") for c in self._expr_refs(x["power_of"], env)), default=0)
            if "name_of" in x:   # 参照カードのカード名（「そのクリーチャーと同じ名前の〜」フィルタ用、第140弾。複数なら先頭）
                refs = self._expr_refs(x["name_of"], env)
                return self._chars_val(refs[0][0], "name") if refs else ""
            if "race" in x:   # choose_race で選んだ種族名
                return [env.get("races", {})[x["race"]]]
            if "races_of" in x:   # 変数に束縛したカードの種族（「種族をひとつ選ぶ」の代わりに、場のカード1体を選んでその種族とする）。"self" / "crossed"（このギアをクロスしているクリーチャー。第170弾）も可
                return sorted({r for c in self._expr_refs(x["races_of"], env) for r in self._chars_val(c[0], "races")})
            if "civs_of" in x:   # 参照カードの文明（「そのカードと同じ文明の〜」フィルタ用、races_of の対。第288弾）。複数なら和集合
                v = x["civs_of"]
                if isinstance(v, dict) and set(v) != {"ref"}:   # セレクタ形（第537弾）: ゾーン内のカード群の文明の和集合（「自分のクリーチャーと同じ文明」）
                    return sorted({cv for c in self.candidates(v, env) for cv in self._chars_val(c, "civs")})
                return sorted({cv for c in self._expr_refs(v, env) for cv in self._chars_val(c[0], "civs")})
            if "names_of" in x:   # 参照カード群の名前の集合（「シールドにある表向きのクリーチャーと同じ名前」のような集合参照、name_of の集合版。第756弾）。filter の name に渡すと「いずれかの名前と一致」で照合する
                v = x["names_of"]
                if isinstance(v, dict) and set(v) != {"ref"}:   # セレクタ形（civs_of と同じ）: ゾーン内のカード群の名前の和集合
                    return sorted({self._chars_val(c, "name") for c in self.candidates(v, env)})
                return sorted({self._chars_val(c[0], "name") for c in self._expr_refs(v, env)})
            if "mod" in x:   # 第855弾: 剰余
                return self.eval_expr(x["mod"][0], env) % x["mod"][1]
            if "sum" in x:
                return sum(self.eval_expr(v, env) for v in x["sum"])
            if "mul" in x:
                r = 1
                for v in x["mul"]:
                    r *= self.eval_expr(v, env)
                return r
            if "min" in x:   # 第545弾: 小さい方（「召喚していれば」の二値化など、上限で抑える用）
                return min(self.eval_expr(v, env) for v in x["min"])
            if "max" in x:   # 第545弾: 大きい方（min の対）
                return max(self.eval_expr(v, env) for v in x["max"])
        raise ValueError(f"bad expr {x}")

    # count_of が式として評価する単一キーの辞書（バンドB U18 の一般化: 履歴式も mod の count に書ける）
    _EXPR_KEYS = {"count", "civ_count", "distinct_cost_count", "distinct_type_count", "distinct_race_count", "max_name_count", "link_count", "seals", "seals_on",
                  "crossed_count", "distinct_soul_count",
                  "entered", "drew", "turn_count", "used_count", "prev_shield_added", "bazurenda_uses",
                  "var", "cost_of", "spell_cost_of", "creature_cost_of", "power_of", "name_of", "race", "races_of", "civs_of", "names_of", "sum", "mul", "min", "max", "mod", "bundles", "declared",
                  "total_cost", "total_power", "max_power", "max_printed_power"}

    # 従来から複合キー辞書（{distinct_cost_count: ..., base: 0} 等）でも式として読んでいたキー。
    # 単一キー制限をかけると variety breaker の mod が壊れるため、これらは従来どおりキー有無で判定する
    _LEGACY_EXPR_KEYS = {"civ_count", "distinct_cost_count", "sum", "var", "bundles"}

    def _waiting_cids(self) -> set[int]:
        """113.6a の待機状態にあるシールドのカード集合（束のトップ＋その下すべて）。

        待機状態はブレイクタスクが宣言窓の間だけ t["st_waiting"] で保持する
        （h_break が開閉する。窓を開いているブレイクタスクは同時に1つだけ:
        窓はそのタスク自身の呼び出しの中に閉じていて、宣言の Decision が
        返っている間は他のタスクが実行されない）。待機状態のシールドは
        シールドゾーンにあるが、シールドの数にもシールドゾーンにある
        カードの枚数にも数えない（113.6a）。"""
        s = self.s
        for t in reversed(s.tasks):
            if t.get("t") == "break" and t.get("st_waiting"):
                out = set()
                for c in t.get("chosen", []):
                    if s.cards[c].zone == "shield":
                        out.add(c)
                        out.update(s.cards[c].under)
                return out
        return set()

    def _count_candidates(self, sel, env) -> int:
        """セレクタの候補を「枚数」として数える（113.6a の待機状態を除く）。
        exists・選択などの候補列挙そのものには効かせない（待機状態の
        シールドはシールドゾーンに「ある」）。"""
        cands = self.candidates(sel, env)
        w = self._waiting_cids()
        if w:
            cands = [c for c in cands if c not in w]
        return len(cands)

    def count_of(self, v, env):
        """mod の count の評価: セレクタなら体数、式（civ_count / distinct_cost_count / sum / 履歴式等）ならその値。"""
        if isinstance(v, dict) and (any(k in v for k in self._LEGACY_EXPR_KEYS)
                                    or (len(v) == 1 and next(iter(v)) in self._EXPR_KEYS)):
            return self.eval_expr(v, env)
        return self._count_candidates(v, env)

    def _turn_count(self, spec: dict, env) -> int:
        """式 {turn_count: spec} の評価。記録は events の _record_history が turn_counters の hist: キーに集約する。
        kind: attack は攻撃クリーチャーの cid リスト（hist:attackers）から数える（other / filter 対応のため）。
        distinct: true（第387弾）はリストを cid で重複排除してから数える（体数読み）。
        attack_by / attack_on / tap_by はクリーチャー単位（ref で指す）。broke_by_self は env の self 固定（owner を持たない）。"""
        s = self.s
        kind = spec["kind"]
        if kind in ("attack_by", "attack_on", "tap_by"):
            return sum(s.turn_counters.get(f"hist:{kind}:{r[0]}", 0)
                       for r in self._expr_refs(spec.get("ref"), env))
        if kind == "broke_by_self":
            return s.turn_counters.get(f"hist:broke_by:{env['self'][0]}", 0) if env.get("self") else 0
        if kind == "broke_by_self_attack":   # 第185弾: その攻撃中に self がブレイクした枚数（broke_count の攻撃番号区切り）
            return s.turn_counters.get(f"broke_count:{env['self'][0]}:atk{s.turn_counters.get('current_attack', 0)}", 0) if env.get("self") else 0
        owner = spec.get("owner", "you")
        players = (0, 1) if owner == "any" else (self._rel(owner, env),)
        if kind == "dynamo_tap":   # 第322弾: このターンに「ダイナモ」能力を使うためにタップしたダイナモの体数（op_modify の add_of 適用で記録した cid リスト。重複なし）
            total = 0
            for p in players:
                lst = s.turn_counters.get(f"dynamo_tap:{p}", [])
                total += len(lst) if isinstance(lst, list) else lst
            return total
        if kind == "attack":
            total = 0
            for p in players:
                lst = list(s.turn_counters.get(f"hist:attackers:{p}", []))
                if spec.get("distinct"):   # 第387弾: 「攻撃したクリーチャー1体につき」は体数（同一クリーチャーの再攻撃は1体。公式QA 47928）
                    lst = list(dict.fromkeys(lst))
                if spec.get("other") and env.get("self"):
                    lst = [c for c in lst if c != env["self"][0]]
                f = spec.get("filter")
                if f:
                    f = self._resolve_filter_exprs(f, env)
                    lst = [c for c in lst if self.filter_match(c, f, env=env)]   # フィルタは問い合わせ時点の特性で照合する（バンドA の設計既定）
                total += len(lst)
            return total
        if kind == "summon" and spec.get("filter"):   # 第518弾: 召喚したクリーチャーを種類で絞る（cid リスト方式。enter_unpaid と同じ）
            total = 0
            for p in players:
                lst = list(s.turn_counters.get(f"summoned:{p}", []))
                f = spec["filter"]
                f = self._resolve_filter_exprs(f, env)
                lst = [c for c in lst if self.filter_match(c, f, env=env)]   # フィルタは問い合わせ時点の特性で照合する（attack と同じ既定）
                total += len(lst)
            return total
        if kind == "enter_unpaid":   # 第348弾: cid リスト＋filter 対応（attack と同じ方式）
            total = 0
            for p in players:
                lst = list(s.turn_counters.get(f"enter_unpaid:{p}", []))
                f = spec.get("filter")
                if f:
                    f = self._resolve_filter_exprs(f, env)
                    lst = [c for c in lst if self.filter_match(c, f, env=env)]
                total += len(lst)
            return total
        if kind == "cast_unpaid":   # 第835弾: cid リスト＋filter 対応（enter_unpaid と同じ方式）
            total = 0
            for p in players:
                lst = list(s.turn_counters.get(f"cast_unpaid:{p}", []))
                f = spec.get("filter")
                if f:
                    f = self._resolve_filter_exprs(f, env)
                    lst = [c for c in lst if self.filter_match(c, f, env=env)]
                total += len(lst)
            return total
        if kind == "graveyard_put":   # 第764弾: このターンに墓地に置かれたカード（行き先が墓地の全移動。cid リスト＋filter 対応。記録は events の _record_history）
            total = 0
            for p in players:
                lst = list(s.turn_counters.get(f"grave_put:{p}", []))
                f = spec.get("filter")
                if f:
                    f = self._resolve_filter_exprs(f, env)
                    lst = [c for c in lst if self.filter_match(c, f, env=env)]
                total += len(lst)
            return total
        if kind == "shield_to_graveyard":   # 第512弾: このターンにシールドゾーンから墓地に置かれたカード（cid リスト＋filter 対応。enter_unpaid と同じ方式。記録は events の _record_history）
            total = 0
            for p in players:
                lst = list(s.turn_counters.get(f"shield_grave:{p}", []))
                f = spec.get("filter")
                if f:
                    f = self._resolve_filter_exprs(f, env)
                    lst = [c for c in lst if self.filter_match(c, f, env=env)]
                total += len(lst)
            return total
        frm = spec.get("from")   # 第214弾: 移動元ゾーンで絞る（hist:<kind>_from_<zone>）
        key = f"hist:{kind}_from_{frm}" if frm else f"hist:{kind}"
        return sum(s.turn_counters.get(f"{key}:{p}", 0) for p in players)

    @staticmethod
    def _snapshot_match(snap: dict, f: dict) -> bool:
        """「使った」履歴の特性スナップショット（印刷特性 {cost, types, civs}）への簡易照合（バンドC1 U19）。
        filter の特性部分（types / civs / cost_ge / cost_le）だけを見る。"""
        if "types" in f and not set(f["types"]) & set(snap["types"]):
            return False
        if "civs" in f and not set(f["civs"]) & set(snap["civs"]):
            return False
        if "cost_ge" in f and snap["cost"] < f["cost_ge"]:
            return False
        if "cost_le" in f and snap["cost"] > f["cost_le"]:
            return False
        return True

    def _is_oni_time_cmp(self, cmpv) -> bool:
        # 第909弾: 鬼タイム条件の形か。sum(count shield you, count shield opp)
        # <= 6（sum の順序不問）。converted 全数スキャンでこの形は47件すべて
        # 鬼タイム条件で、他の用途の同形 cmp は0件。
        try:
            a, op, b = cmpv
        except (TypeError, ValueError):
            return False
        if op != "<=" or b != 6:
            return False
        if not isinstance(a, dict) or set(a) != {"sum"}:
            return False
        parts = a["sum"]
        if not isinstance(parts, list) or len(parts) != 2:
            return False
        want = {frozenset({"zone": "shield", "owner": "you"}.items()),
                frozenset({"zone": "shield", "owner": "opp"}.items())}
        got = set()
        for p in parts:
            if not isinstance(p, dict) or set(p) != {"count"}:
                return False
            if not isinstance(p["count"], dict):
                return False
            got.add(frozenset(p["count"].items()))
        return got == want

    def _souls_of(self, cid: int) -> set:
        """カードが持つソウル特性の集合。souls 欄（第913弾）と、種族欄に書かれた
        ソウル名（旧変換。データ遡及はしない）の和集合で見る。"""
        fd = self.fdef(cid)
        return set(fd.souls or ()) | (set(fd.races or ()) & SOULS)

    def _races_with_souls(self, cid: int, ch: dict) -> list:
        """種族照合用の種族列。現在の種族（特性値）に souls 欄のソウル特性を
        和集合として足す（「(H・ソウル)クリーチャー」は種族欄・souls 欄の
        どちらに書かれていても当たる）。"""
        souls = self.fdef(cid).souls or ()
        if not souls:
            return ch["races"]
        return list(ch["races"]) + [x for x in souls if x not in ch["races"]]

    def eval_cond(self, c, env) -> bool:
        if "exists" in c:
            return bool(self.candidates(c["exists"], env))
        if "cmp" in c:
            # 第909弾: 鬼タイムの上書き旗。op oni_time が立てた
            # turn_counters の oni_time:<player> があれば、そのプレイヤーの
            # 鬼タイム条件はシールド合計にかかわらず満たすものとして扱う。
            if self._is_oni_time_cmp(c["cmp"]) \
                    and self.s.turn_counters.get(f"oni_time:{env.get('you')}"):
                return True
            a, op, b = c["cmp"]
            a, b = self.eval_expr(a, env), self.eval_expr(b, env)
            return {"<": a < b, "<=": a <= b, "==": a == b, ">=": a >= b, ">": a > b}[op]
        if "not" in c:
            return not self.eval_cond(c["not"], env)
        if "all" in c:
            return all(self.eval_cond(x, env) for x in c["all"])
        if "any" in c:
            return any(self.eval_cond(x, env) for x in c["any"])
        if "power_ge" in c:   # このカード自身のパワーが N 以上か（常在型の条件用）。特性計算の再入で無限再帰しないよう、印刷パワー＋他の常在修整で見る（_threshold_power）
            return bool(env.get("self")) and self.s.alive(env["self"]) \
                and self._threshold_power(env["self"][0]) >= c["power_ge"]
        if "extra_turn" in c:   # このターンが追加ターンか（第263弾。h_turn が extra_turns からの開始時に立てる）
            return bool(self.s.extra_turn) == bool(c["extra_turn"])
        if "marked" in c:   # mark した印があるか（「そのターンに他のファイナル革命を使っていなければ」）。
            # 辞書形 {name, scope} はスコープつき（バンドB 基盤 mark-scope）: scope: game は game_counters を読み、ターン開始で消えない
            v = c["marked"]
            if isinstance(v, dict):
                scope = v.get("scope", "turn")
                store = self.s.game_counters if scope == "game" else self.s.turn_counters
                return bool(store.get(self._mark_key(v["name"], scope, env)))
            return bool(self.s.turn_counters.get(v))
        if "flipped" in c:   # このカード自身が裏返しか（両面フィールドの裏側。op flip が旗を立てる）
            return bool(env.get("self")) and self.s.alive(env["self"]) and self.s.cards[env["self"][0]].flipped == c["flipped"]
        if "self_marked" in c:   # このカード自身がこのターンに mark した印があるか（ターボラッシュ）
            return bool(self.s.turn_counters.get(f"{c['self_marked']}:{env['self'][0]}:{env['self'][1]}"))
        if "is_turn" in c:
            return self.s.active == self._rel(c["is_turn"], env)
        if "second_player" in c:   # 第819弾: 自分が後攻か（ターン2の開始時点で active でない側が後攻）
            return (env["you"] == 1) == bool(c["second_player"])
        if "ref_is_self" in c:   # 第875弾: 選ばれた束がこのカード自身か
            var = (env.get("vars") or {}).get(c["ref_is_self"]) or []
            return bool(env.get("self")) and any(list(r) == list(env["self"]) for r in var if isinstance(r, (list, tuple)))
        if "first_own_turn" in c:   # 第812弾: 自分の最初のターンか
            return (self.s.active == env["you"] and self.s.turn <= 2) == bool(c["first_own_turn"])
        if "face_up" in c:   # このカード自身が表向きか（表向きシールドのギャラクシールド等）
            return bool(env.get("self")) and self.s.alive(env["self"]) and self.s.cards[env["self"][0]].face_up == c["face_up"]
        if "hyper" in c:   # このカード自身がハイパーモードか（ハイパー化の旗と Zラッシュの窓の両方を見る）
            return bool(env.get("self")) and self.s.alive(env["self"]) and self.is_hyper(env["self"][0]) == c["hyper"]
        if "alt_paid" in c:   # 代替コストで実行した（「この呪文を[代替]支払って唱えたら」）
            paid = bool(env.get("alt_paid")) or bool((env.get("event") or {}).get("alt"))
            return paid == bool(c["alt_paid"])
        if "vivid_paid" in c:   # ビビッドローで実行した（第54弾。「ビビッドロー能力を使って唱えていれば」）
            paid = bool(env.get("vivid_paid")) or bool((env.get("event") or {}).get("vivid"))
            return paid == bool(c["vivid_paid"])
        if "ddd_paid" in c:   # D・D・D で実行した（第149弾。「この呪文を『D・D・D』で唱えたなら」）
            paid = bool(env.get("ddd_paid")) or (env.get("event") or {}).get("via") == "d_d_d"
            return paid == bool(c["ddd_paid"])
        if "cast_via_named" in c:   # 第902弾: この呪文を特定カードの能力で唱えたか（h_play が env["cast_via"] に能力の主の ref、env["cast_from"] に唱えた元のゾーンを置く。op_play_free が PlayTask に via_card を刻む）
            v = c["cast_via_named"]
            ref = env.get("cast_via")
            if not isinstance(ref, (list, tuple)) or not ref:
                return False
            if self.cdef(ref[0]).name != v["name"]:   # 印刷名で照合（add_names は見ない。能力の主は印刷名のカード）
                return False
            if "from" in v and env.get("cast_from") != v["from"]:
                return False
            return True
        if "subject_tapped" in c:   # イベントの対象が移動直前にタップしていたか（第330弾。「破壊された時、これがタップされていれば」: 対象自身の lki を読む）
            lki = (env.get("event") or {}).get("lki") or {}
            return bool(lki.get("tapped")) == bool(c["subject_tapped"])
        if "tapped" in c:   # このカード自身がタップしているか（第687弾。常在型の条件用。face_up と同形）
            return bool(env.get("self")) and self.s.alive(env["self"]) and self.s.cards[env["self"][0]].tapped == c["tapped"]
        if "holy_field" in c:   # ホーリー・フィールド条件。成立は「自分のシールド数が相手以上」（従来の cmp 形と同一の数え方。待機状態の除外も _count_candidates 経由で同じ）か、このカード自身が mod holy_field の継続的効果（ラーサ型の付与）に当たっている時。affected は解決時固定の参照列で、ゾーンは見ない（破壊されて墓地で誘発する能力にも付与が及ぶ。gen が変われば新しいオブジェクトとして及ばない）
            ok = self._count_candidates({"zone": "shield", "owner": "you"}, env) \
                >= self._count_candidates({"zone": "shield", "owner": "opp"}, env)
            if not ok and env.get("self"):
                refs = [list(env["self"])]
                lki = (env.get("event") or {}).get("lki") or {}
                if lki.get("ref") and lki["ref"][0] == refs[0][0]:
                    # 墓地で機能する誘発（zone: graveyard）は発生源の env self が
                    # 移動後の gen になる。付与を受けたのは移動前の姿なので、
                    # イベントの lki 参照でも照合する（破壊時誘発が典型）
                    refs.append(list(lki["ref"]))
                ok = any((ce.get("mod") or {}).get("holy_field")
                         and self._ce_applies(ce, ref[0], ref)
                         for ce in self.s.continuous for ref in refs)
            return ok == bool(c["holy_field"])
        raise ValueError(f"bad cond {c}")

    def filter_match(self, cid: int, f: dict, lki: dict | None = None, base: bool = False,
                     env: dict | None = None) -> bool:
        if base or self._in_static_cond > 1 or cid in self._distinct_costing or cid in self._chars_busy:   # 常在型能力の範囲・入れ子の条件の判定中は特性計算を再帰させない（_distinct_costing は第145弾の数え中。_chars_busy は第170弾: 自身の常在型の if が自身をフィルタで見る時）
            d = self.fdef(cid)
            ch = {"power": d.power, "cost": d.cost, "civs": d.civs, "types": d.types, "races": d.races,
                  "keywords": set(d.keywords), "name": d.name,
                  "names": [d.name] + ([self.s.cards[cid].extra_name]
                                        if self.s.cards[cid].extra_name
                                        and self.s.cards[cid].extra_name != d.name else [])}   # G・リンク360の追加名は印刷特性で見る時も名前集合に入る
            if getattr(d, "ace", False) and "creature" not in d.types and (self.s.cards[cid].zone != "bz" or self._ace_active(cid)):
                ch["types"] = list(d.types) + ["creature"]   # 印刷特性で見る時も、ACEタマシードはクリーチャーでもある（常在型の範囲の判定で自分自身を見落とさない）
        else:
            ch = lki["chars"] if lki else self.chars(cid)
        names = ch.get("names") or [ch["name"]]   # 名前の集合（主名＋add_names。バンドC2 U97）
        c = self.s.cards[cid]
        is_sealed = c.zone == "bz" and bool(c.seals)
        if "sealed" in f:
            if is_sealed != bool(f["sealed"]):
                return False
        elif is_sealed and lki is None and not base and not getattr(self, "_seal_ok", 0):
            return False   # 封印されているクリーチャーは無視される（封印を対象にする効果だけが sealed で指す）
        if "any_of" in f and not any(self.filter_match(cid, sub, lki, base, env) for sub in f["any_of"]):
            return False
        if "types" in f and not set(f["types"]) & set(ch["types"]):
            return False
        if "not_types" in f and set(f["not_types"]) & set(ch["types"]):
            return False
        if "race_has" in f:
            # 第716弾: 値が式の評価結果（未宣言の {declared:} は 0）など文字列でない時は一致しない
            # （「一致しない」側に倒れる declares の既定値と同義。文字列以外を in で照合すると TypeError）。
            rh = f["race_has"]
            if isinstance(rh, dict) and "declared" in rh:   # 第841弾
                rh = self.s.declares.get(rh["declared"], 0)
            if not isinstance(rh, str) or not any(rh in r for r in self._races_with_souls(cid, ch)):
                return False
        if "not_race_has" in f:
            pats = f["not_race_has"] if isinstance(f["not_race_has"], list) else [f["not_race_has"]]
            pats = [self.s.declares.get(p["declared"], 0) if isinstance(p, dict) and "declared" in p else p for p in pats]   # 第841弾
            pats = [p for p in pats if isinstance(p, str)]   # 第716弾: race_has と同型のガード
            if any(p in r for p in pats for r in self._races_with_souls(cid, ch)):
                return False
        if "name_has" in f:   # リスト形（第764弾）: すべての部分文字列を含む（「名前に《ゼン》と《アク》とある」用。文字列形は従来どおり）
            pats = f["name_has"] if isinstance(f["name_has"], list) else [f["name_has"]]
            if not all(any(p in nm for nm in names) for p in pats if isinstance(p, str)):
                return False
        if "twinpact" in f and bool(self.cdef(cid).faces) != bool(f["twinpact"]):
            return False
        if "vividraw" in f:
            d = self.cdef(cid)
            has = bool(d.vividraw) or any(fc.vividraw for fc in d.faces)
            if has != bool(f["vividraw"]):
                return False
        if "fushigi" in f:
            d = self.cdef(cid)
            has = bool(d.fushigi) or any(fc.fushigi for fc in d.faces)
            if has != bool(f["fushigi"]):
                return False
        if "civs" in f and not set(_civ_list(f["civs"])) & set(ch["civs"]):
            return False
        if "civs_all" in f and not set(_civ_list(f["civs_all"])) <= set(ch["civs"]):
            return False
        if "not_civs" in f and set(_civ_list(f["not_civs"])) & set(ch["civs"]):
            return False
        if "races" in f and not set(f["races"]) & set(self._races_with_souls(cid, ch)):
            return False
        if "races_all" in f and not set([f["races_all"]] if isinstance(f["races_all"], str) else f["races_all"]) <= set(self._races_with_souls(cid, ch)):
            return False
        if "name" in f:   # 追加の名前（add_names）にも当たる。リスト形（{names_of: ...} の評価結果。第756弾）は「いずれかの名前と一致」
            want = f["name"] if isinstance(f["name"], list) else [f["name"]]
            if not any(w in names for w in want):
                return False
        if "not_name" in f and f["not_name"] in names:
            return False
        if "name_not_has" in f:   # 第764弾: 名前にその文字列を含まない（name_has の否定。進化元の「名前に《・》を含まない」用）
            pats = f["name_not_has"] if isinstance(f["name_not_has"], list) else [f["name_not_has"]]
            if any(isinstance(p, str) and any(p in nm for nm in names) for p in pats):
                return False
        for k, lstkey in (("destroyed_this_turn", "destroyed"), ("left_bz_this_turn", "left_bz")):
            if k in f:   # 第764弾: このターンの移動履歴（events の _record_history が turn_counters に残す cid リスト）で照合
                lst = self.s.turn_counters.get(f"{lstkey}:{c.controller}", [])
                if (cid in lst) != bool(f[k]):
                    return False
        if "name_suffix" in f:   # 第764弾: 名前の末尾がその文字列か（「名前の最後が『ん』の音」用。リスト形はいずれかの末尾に一致）
            sufs = f["name_suffix"] if isinstance(f["name_suffix"], list) else [f["name_suffix"]]
            if not any(nm.endswith(suf) for suf in sufs for nm in names if isinstance(suf, str)):
                return False
        if "duplicate_name" in f:   # 第764弾: 同じゾーン・同じ側に同名のカードが他にもあるか（「同じ名前のクリーチャーが2体以上あれば、それらをすべて」用）
            side = c.controller if c.zone == "bz" else c.owner
            myname = self.cdef(cid).name
            dup = any(o != cid and self.cdef(o).name == myname
                      for o in self.s.zones[c.zone][side])
            if dup != bool(f["duplicate_name"]):
                return False
        for k, key, cmp in (("cost_le", "cost", int.__le__), ("cost_ge", "cost", int.__ge__),
                            ("power_le", "power", int.__le__), ("power_ge", "power", int.__ge__)):
            if k in f and not cmp(ch[key], f[k]):
                return False
        if "cost_odd" in f and ((ch["cost"] or 0) % 2 == 1) != bool(f["cost_odd"]):   # 第692弾: コストが奇数か
            return False
        if "power_mod" in f:   # 第767弾: パワーの剰余（現在のパワーで判定。「最後の三桁が500」用）
            pm = f["power_mod"]
            if ch["power"] is None or ch["power"] % pm["mod"] != pm["eq"]:
                return False
        if "spell_cost_le" in f or "spell_cost_ge" in f:   # 呪文面（ツインパクトの呪文側）のコスト（第184弾）
            d = self.cdef(cid)
            sp = next((fc for fc in d.faces if "spell" in fc.types), None)
            if sp is None:
                return False
            if "spell_cost_le" in f and not sp.cost <= f["spell_cost_le"]:
                return False
            if "spell_cost_ge" in f and not sp.cost >= f["spell_cost_ge"]:
                return False
        if "multicolor" in f and (len(ch["civs"]) > 1) != f["multicolor"]:
            return False
        if "colorless" in f and (len(ch["civs"]) == 0 or list(ch["civs"]) == ["zero"]) != f["colorless"]:
            return False
        if "hyper" in f and self.is_hyper(cid) != f["hyper"]:   # ハイパーモード状態か（第220弾）
            return False
        if "exlife" in f and (c.exlife_of is not None) != f["exlife"]:   # EXライフで紐付いたシールドか（第237弾）
            return False
        if "tapped" in f and (lki["tapped"] if lki else c.tapped) != f["tapped"]:
            return False
        if any(k in f for k in ("crossed", "crossed_ge", "crossed_le", "crossed_name", "gear_ge", "gear_le")):   # クロス／付着状態（第170弾＋gear）
            # クリーチャー: そのカードにクロスされているギア。クロスギア自身: クロスされているか（crossed は自分がクロスされているか、枚数系は0）。
            # lki（離れた後の姿）がある時は離れる前の参照で数える（破壊された時の「クロスされていたギアの数」）。
            ref = lki["ref"] if lki else self.s.ref(cid)
            gears = self.crossed_gears(ref)
            if "cross_gear" in ch["types"]:
                is_crossed = c.crossed is not None and self.s.alive(c.crossed)
                n = 0
            else:
                is_crossed = bool(gears)
                n = len(gears)
            if "crossed" in f and is_crossed != bool(f["crossed"]):
                return False
            if "crossed_ge" in f and n < f["crossed_ge"]:
                return False
            if "crossed_le" in f and n > f["crossed_le"]:
                return False
            if "crossed_name" in f and f["crossed_name"] not in {nm for g in gears for nm in self.chars_ro(g)["names"]}:
                return False
            if "gear_ge" in f or "gear_le" in f:
                ng = len(self.gear_gears(ref)) if not (set(ch["types"]) & {"cross_gear", "aura", "dragheart"}) else 0
                if "gear_ge" in f and ng < f["gear_ge"]:
                    return False
                if "gear_le" in f and ng > f["gear_le"]:
                    return False
        if "face_down" in f and c.face_down != f["face_down"]:
            return False
        if "face_up" in f and bool(c.face_up) != bool(f["face_up"]):
            return False   # シールドゾーンの「表向きのカード」を絞る（シールド・ゴーの条件用）
        if "neo" in f and bool(self.fdef(cid).neo) != f["neo"]:
            return False
        if "evolution" in f and ("evolution" in self.fdef(cid).types) != bool(f["evolution"]):
            return False   # 「進化ではないクリーチャー」等（進化はタイプで表す）
        if "ultimate_evolution" in f:   # 「究極進化クリーチャー」（第265弾）: 自身の evolve_from が進化クリーチャーを要求する
            ef = self.fdef(cid).evolve_from
            efs = ef if isinstance(ef, list) else ([ef] if ef else [])
            if any(_requires_evolution(sub) for sub in efs) != bool(f["ultimate_evolution"]):
                return False
        if "evo_source_of" in f:   # 「そのクリーチャーの進化元になれるカード」（第177弾・超魂レイド）。
            # 対象は env の参照（"self" / 変数名）で指定する。env が無い文脈（常在型の条件・
            # when の照合など）では解決できないので一致しない。判定は _evo_sources と同型:
            # クリーチャーであること＋対象の evolve_from（zone を除く）のいずれかに合うこと。
            if env is None:
                return False
            refs = self._refs_of(f["evo_source_of"], env)
            if not refs:
                return False
            if "creature" not in ch["types"]:
                if base or cid in self._chars_busy or self._in_static_cond > 1:
                    return False
                if not self.permits(cid, "evolve_base"):
                    return False
            ef = self.fdef(refs[0][0]).evolve_from
            if ef is None:
                return False
            efs = ef if isinstance(ef, list) else [ef]
            if not any(self.filter_match(cid, {k: v for k, v in sub.items() if k != "zone"},
                                         lki, base, env)
                       or self._evo_match(cid, {k: v for k, v in sub.items() if k != "zone"},
                                          evo=refs[0][0]) for sub in efs):
                return False
        if "evolves_from" in f:   # 「そのクリーチャーから進化できるカード」（第337弾）。evo_source_of の鏡像:
            # 候補自身の evolve_from（zone を除く）のいずれかに参照カードが合うこと
            if env is None:
                return False
            refs = self._refs_of(f["evolves_from"], env)
            if not refs:
                return False
            ef = self.fdef(cid).evolve_from
            if ef is None:
                return False
            efs = ef if isinstance(ef, list) else [ef]
            if not any(self.filter_match(refs[0][0], {k: v for k, v in sub.items() if k != "zone"},
                                         None, base, env)
                       or self._evo_match(refs[0][0], {k: v for k, v in sub.items() if k != "zone"},
                                          evo=cid) for sub in efs):
                return False
        if "evolve_from_filter" in f:
            # 第809弾: 候補自身の evolve_from 条件が指定フィルタに合う（「ドラゴンから進化するクリーチャー」）
            ef = self.fdef(cid).evolve_from
            efs = ef if isinstance(ef, list) else ([ef] if ef else [])
            want = f["evolve_from_filter"]
            if not any(all(sub.get(k) == v for k, v in want.items()) for sub in efs):
                return False
        if "linked_god" in f:
            linked = self.link_side(cid) is not None and len(self.link_members(cid)) >= 2
            if linked != bool(f["linked_god"]):
                return False   # 「リンクしているゴッド」: リンク位置を持ち、実際に2体以上でリンクしている
        if "linked_with_names" in f:
            names = set().union(*(self.card_names(m) for m in self.link_members(cid) if m != cid)) \
                if len(self.link_members(cid)) > 1 else set()
            if not set(f["linked_with_names"]) <= names:
                return False   # 第859弾: 特定名とリンクしている（名前集合で照合。G・リンク360の追加名・add_names も当たる）
        if "linkable_with_bz_god" in f:
            # 第874弾: バトルゾーンにある自分のゴッドとリンクできるゴッドか
            owner = env.get("you", c.controller) if env else c.controller
            ok = False
            for m in self.bz_tops(owner):
                if m == cid:
                    continue
                # 名前指定リンク（どちらかの link_to が相手の名前集合を指す。グループ内も見る）
                if self.link_name_match(cid, m):
                    ok = True; break
                # 位置リンク（左/中央/右が異なるゴッド同士）
                sa, sb = self.link_side(cid), self.link_side(m)
                if sa is not None and sb is not None and sa != sb:
                    # 既に同位置がリンク済みなら不可
                    if sa not in [self.link_side(x) for x in self.link_members(m)]:
                        ok = True; break
            if ok != bool(f["linkable_with_bz_god"]):
                return False
        if "linkable_to" in f:
            # 第876弾: 参照束縛つきリンク可否（そのゴッドにリンクできる）
            refs = (env.get("vars") or {}).get(f["linkable_to"].get("ref")) if isinstance(f["linkable_to"], dict) else None
            ok = False
            for r in (refs or []):
                if not isinstance(r, (list, tuple)) or not self.s.alive(r):
                    continue
                m = r[0]
                if self.s.cards[m].zone != "bz":
                    continue
                if self.link_name_match(cid, m):
                    ok = True; break
                sa, sb = self.link_side(cid), self.link_side(m)
                if sa is not None and sb is not None and sa != sb and sa not in [self.link_side(x) for x in self.link_members(m)]:
                    ok = True; break
            if not ok:
                return False
        if "cost_eq_ref" in f:
            # 第880弾: 参照カードと同じコスト。第908弾: {ref: 名前} は
            # _expr_refs で解決する（vars／self／event.* を統一。第880弾の
            # vars 形は従来どおり動く。置換の env は vars が空で event に
            # 唱えられた呪文が入るため、{ref: "event.subject"} が要る）。
            refs = self._expr_refs(f["cost_eq_ref"], env) if env else None
            if not refs or ch["cost"] not in [self.chars_ro(r[0])["cost"] for r in refs if isinstance(r, (list, tuple))]:
                return False
        if "souls_share_ref" in f:
            # 第913弾: 参照カードとソウルを1つ以上共有する。ソウルは印刷特性
            # （souls 欄＋種族欄のソウル名の和集合）で見る。cost_eq_ref と同じく env が無ければ不一致。
            refs = self._expr_refs(f["souls_share_ref"], env) if env else None
            mine = self._souls_of(cid)
            if not refs or not any(mine & self._souls_of(r[0])
                                   for r in refs if isinstance(r, (list, tuple))):
                return False
        if "sideways" in f:
            if bool(getattr(c, "sideways", False)) != bool(f["sideways"]):
                return False
        if "link_members_ge" in f:
            if len(self.link_members(cid)) < f["link_members_ge"]:
                return False
        if "fortifying" in f:   # 「シールドを要塞化している城」（第178弾）: この城が今シールドを要塞化している
            is_f = c.fortifies is not None and self.s.alive(c.fortifies) \
                and self.s.cards[c.fortifies[0]].zone == "shield"
            if is_f != bool(f["fortifying"]):
                return False
        if "fortified" in f:   # 「要塞化されたシールド」（第178弾）: どの城かに要塞化されている
            forts = [x for x in self.bz_tops()
                     if self.s.cards[x].fortifies is not None and list(self.s.cards[x].fortifies) == list(self.s.ref(cid))]
            if bool(forts) != bool(f["fortified"]):
                return False
        if "entered_from" in f and c.entered_from != f["entered_from"]:
            return False   # 「自分の墓地から出た」等: バトルゾーンに出る直前のゾーン
        if "entered_this_turn" in f:
            if (c.entered_turn == self.s.turn) != bool(f["entered_this_turn"]):
                return False   # 「このターン中に出た」: entered_turn はバトルゾーンに出たターン（それ以外は -1）
        if "attacked_this_turn" in f:
            attacked = any(cid in self.s.turn_counters.get(f"hist:attackers:{p}", []) for p in (0, 1))
            if attacked != bool(f["attacked_this_turn"]):   # 第828弾
                return False
        if "was_attacked_this_turn" in f:
            was = self.s.turn_counters.get(f"hist:attack_on:{cid}", 0) > 0
            if was != bool(f["was_attacked_this_turn"]):   # 第857弾: 被攻撃履歴
                return False
        if "bundle_size_ge" in f or "bundle_size_le" in f:
            # 第843弾: 束に含まれるカード枚数（自身＋下のカード）
            n = 1 + len(c.under)
            if "bundle_size_ge" in f and n < f["bundle_size_ge"]:
                return False
            if "bundle_size_le" in f and n > f["bundle_size_le"]:
                return False
        if "victory" in f:
            has = "victory" in (self.fdef(cid).keywords or []) or "Victory Icon" in (self.fdef(cid).text or "")
            if has != bool(f["victory"]):   # 第829弾
                return False
        if "rarity" in f:
            # 第893弾: 印刷レアリティ。定義に明記があればそれ（プロト札など）、無ければ
            # by_product の公式データ写像で補う。写像に無い ID は一致しない。
            want = f["rarity"] if isinstance(f["rarity"], list) else [f["rarity"]]
            cd = self.cdef(cid)
            r = getattr(cd, "rarity", None) or rarity_map().get(cd.id)
            if r not in want:
                return False
        if "illustrator" in f:
            # 第895弾: イラストレーター名（完全一致）。定義に明記があればそれ（プロト札など）、無ければ
            # by_product の公式データ写像で補う。写像に無い ID は一致しない。
            want = f["illustrator"] if isinstance(f["illustrator"], list) else [f["illustrator"]]
            cd = self.cdef(cid)
            v = getattr(cd, "illustrator", None) or illustrator_map().get(cd.id)
            if v not in want:
                return False
        if "has_ability" in f:
            # 第825弾: 定型能力を持つ（mana_bakutan 等の面欄・キーワード・pattern）
            want = f["has_ability"]
            fd = self.fdef(cid)
            has = bool(getattr(fd, want, None)) or want in (fd.keywords or [])
            if has != True:
                return False
        if "civs_subset_of_mana" in f:
            # 第840弾: その文明がすべて自分のマナゾーンにある（env の you 基準、無ければ持ち主基準）
            p = env["you"] if env and isinstance(env.get("you"), int) else c.owner
            mana_civs = set()
            for m in self.s.zones["mana"][p]:
                mana_civs |= set(self.chars_ro(m)["civs"])
            if (set(ch["civs"]) <= mana_civs) != bool(f["civs_subset_of_mana"]):
                return False
        if "text_has" in f:
            if f["text_has"] not in (self.fdef(cid).text or ""):   # 第819弾
                return False
        if "deck_top" in f:
            top = c.zone == "deck" and self.s.zones["deck"][c.owner] and self.s.zones["deck"][c.owner][0] == cid
            if top != bool(f["deck_top"]):   # 第810弾: 山札の一番上
                return False
        if "grave_evo" in f:
            if bool(getattr(self.fdef(cid), "grave_evo", False)) != bool(f["grave_evo"]):   # 第803弾
                return False
        if "has_cip" in f:
            # 「このクリーチャーが出た時」で始まる能力を持つ（第795弾）
            has = any(ab.get("kind") == "trigger" and (ab.get("when") or {}).get("event") == "move"
                      and (ab.get("when") or {}).get("subject") == "self"
                      and (ab.get("when") or {}).get("to") == "bz"
                      for _, ab in self.abilities(cid))
            if has != bool(f["has_cip"]):
                return False
        if "entered_prev_own_turn" in f:
            # 「この前の自分のターンに出た」（第792弾）: 自分のターンは2ターン周期
            prev = self.s.turn - 2
            if (c.entered_turn == prev and prev >= 1) != bool(f["entered_prev_own_turn"]):
                return False
        if "mugen_climb" in f and (self.fdef(cid).mugen_climb is not None) != bool(f["mugen_climb"]):
            return False   # 「『ムゲンクライム』能力を持つカード」
        if "partner" in f:   # [P]能力を持つカード（キズナのパートナー。第260弾で追加）
            has_p = any(ab.get("kind") == "partner" for ab in self.fdef(cid).abilities)
            if has_p != bool(f["partner"]):
                return False
        if "sforce" in f:   # 「『シールド・フォース』能力を持つクリーチャー」（第509弾で追加）: 定義に sforce_link の誘発か sforce 印の能力があるかで判定する（紐付けの有無ではない）
            has_sf = any(ab.get("sforce") or any(o.get("op") == "sforce_link" for o in ab.get("effect", []))
                         for ab in self.fdef(cid).abilities)
            if has_sf != bool(f["sforce"]):
                return False
        if "holy_field" in f:   # 「ホーリー・フィールド」を持つカード: 定義の能力に if: {holy_field: true} があるかで判定（sforce と同型の定義判定。条件の成立有無や付与の有無は見ない）
            has_hf = any((ab.get("if") or {}) == {"holy_field": True}
                         for ab in self.fdef(cid).abilities)
            if has_hf != bool(f["holy_field"]):
                return False
        if "castle" in f:   # 「城」（第773弾）: 定義に castle_link 能力を持つか g_castle 型かで判定（要塞化の有無ではない）
            d = self.fdef(cid)
            is_castle = "g_castle" in d.types or any(
                any(o.get("op") == "castle_link" for o in ab.get("effect", []))
                for ab in d.abilities)
            if is_castle != bool(f["castle"]):
                return False
        if "attacking" in f:   # 「攻撃しているクリーチャー」（第780弾）: 進行中の攻撃タスクの攻撃側
            is_atk = any(t.get("t") == "attack" and t.get("attacker", [None])[0] == cid
                         and not t.get("cancelled") for t in self.s.tasks)
            if is_atk != bool(f["attacking"]):
                return False
        if "can_attack" in f:   # 「攻撃できるクリーチャー」（第774弾）: タップ・召喚酔い・攻撃禁止を見た判定
            can = (c.zone == "bz" and not c.tapped and "creature" in ch["types"]
                   and (c.entered_turn != self.s.turn or self.permits(cid, "attack_summoning_sick"))
                   and (self.permits(cid, "attack_player") or self.permits(cid, "attack_creature")))
            if can != bool(f["can_attack"]):
                return False
        if "pattern" in f and not _pattern_of(self.fdef(cid), f["pattern"]):
            return False   # 「『マッハファイター』を持つ」「『J・O・E』能力を持つ」（第528弾）: keyword_patterns の展開形を定義に持つかで判定する（sforce と同型の定義判定）
        if "vanilla" in f:   # 「カードに能力が書かれていない」: 能力もキーワードも無く、進化・NEO 等の書かれた仕組みも持たない
            d = self.fdef(cid)
            is_v = not d.abilities and not d.keywords and "evolution" not in d.types \
                and not getattr(d, "neo", False) and not getattr(d, "star", False) \
                and not getattr(d, "grave_evo", False) and not getattr(d, "hyper", False)
            if is_v != f["vanilla"]:
                return False
        if "keyword" in f and f["keyword"] not in ch["keywords"]:
            return False
        if "not_keyword" in f and f["not_keyword"] in ch["keywords"]:
            return False   # 「『ブロッカー』以外のクリーチャー」等、キーワードを持たない側（第316弾）。判定は keyword と同じく付与分を含む特性値で見る
        return True

    def zones_of(self, z) -> list[str]:
        """セレクタ・範囲の zone: 名前 / 名前の配列（どれか） / "any"（バトルゾーン以外を含むすべてのゾーン）。"""
        if z == "any":
            return [k for k in self.rules.zones]
        return [z] if isinstance(z, str) else list(z)

    def _under_base(self, v, env) -> int | None:
        """under_of（クリーチャーの下にあるカード）で指す元クリーチャー。v は "self" / 変数名 / セレクタ。"""
        if isinstance(v, dict):
            cids = self.candidates(v, env)
            return cids[0] if cids else None
        refs = [env.get("self")] if v == "self" else env.get("vars", {}).get(v, [])
        refs = [r for r in refs if r and self.s.alive(r)]
        return refs[0][0] if refs else None

    @read_only
    def candidates(self, sel: dict, env: dict) -> list[int]:
        s = self.s
        if "under_of" in sel:   # 「バトルゾーンのクリーチャーの下にあるカード」（メテオバーンなど）
            base = self._under_base(sel["under_of"], env)
            if base is None:
                return []
            out = [c for c in s.cards[base].under
                   if not (sel.get("other") and env.get("self") and c == env["self"][0])]
            f = sel.get("filter", {})
            f = self._resolve_filter_exprs(f, env)
            return [c for c in out if self.filter_match(c, f, env=env)]
        if "bundle_of" in sel:   # 「シールドの束に含まれるカード」（第148弾）: 解決した束（トップ）ごとに [トップ]＋その下すべてを候補にする。覆われている表向きカードも数え・選択の対象になる（ユーザー決定 2026-11-08）
            v = sel["bundle_of"]
            if isinstance(v, dict):
                tops = self.candidates(v, env)
            else:
                refs = [env.get("self")] if v == "self" else env.get("vars", {}).get(v, [])
                tops = [r[0] for r in refs if r and s.alive(r)]
            out = []
            for tp in tops:
                while s.cards[tp].top_of >= 0:   # 束の中のカードが指されたら、その束のトップへたどる
                    tp = s.cards[tp].top_of
                for c in [tp] + list(s.cards[tp].under):
                    if c not in out:
                        out.append(c)
            f = sel.get("filter", {})
            f = self._resolve_filter_exprs(f, env)
            return [c for c in out if self.filter_match(c, f, env=env)]
        if "exlife_of" in sel:   # 「EXライフ」シールド: そのクリーチャーに紐付いた、今もシールドゾーンにあるカード
            refs = [env["self"]] if sel["exlife_of"] == "self" else env.get("vars", {}).get(sel["exlife_of"], [])
            refs = [r for r in refs if r and s.alive(r)]
            return [c for p in (0, 1) for c in self.zlist("shield", p)
                    if s.cards[c].exlife_of is not None and list(s.cards[c].exlife_of) in [list(r) for r in refs]]
        if "castle_of" in sel:   # 「その城が要塞化しているシールド」（第178弾）: 城の fortifies が今もシールドゾーンにあるもの
            refs = [env["self"]] if sel["castle_of"] == "self" else env.get("vars", {}).get(sel["castle_of"], [])
            refs = [r for r in refs if r and s.alive(r)]
            out = []
            for r in refs:
                f = s.cards[r[0]].fortifies
                if f is not None and s.alive(f) and s.cards[f[0]].zone == "shield" and f[0] not in out:
                    out.append(f[0])
            return out
        if "crossed_to" in sel:   # 「そのクリーチャーにクロスされているクロスギア」（第170弾）。値は "self" / 変数名 / セレクタ
            out = []
            for r in self._refs_of(sel["crossed_to"], env):
                for g in self.crossed_gears(r):
                    if g not in out:
                        out.append(g)
            f = sel.get("filter", {})
            f = self._resolve_filter_exprs(f, env)
            return [c for c in out if self.filter_match(c, f, env=env)]
        if "host_of" in sel:   # 「そのクロスギアをクロスしているクリーチャー」（第170弾）。値は "self" / 変数名 / セレクタ
            out = []
            for r in self._refs_of(sel["host_of"], env):
                h = self.crossed_host(r)
                if h is not None and h not in out:
                    out.append(h)
            f = sel.get("filter", {})
            f = self._resolve_filter_exprs(f, env)
            return [c for c in out if self.filter_match(c, f, env=env)]
        if "ref" in sel:
            r = sel["ref"]
            if isinstance(r, list):   # 第917弾: 複数の変数を束ねる（「相手の手札1枚と相手のクリーチャー1体」を1回の移動で扱う）
                refs = [x for nm in r for x in env.get("vars", {}).get(nm, [])]
            elif r == "self":
                refs = [env["self"]]
            elif r == "self_moved":   # このカード自身が離れた後の姿（ちょうど1回ゾーンを移った時だけ）。ラスト・バースト等
                c = s.cards[env["self"][0]]
                return [c.cid] if c.gen == env["self"][1] + 1 and c.zone != "bz" else []
            elif r == "self_entered":   # 実行されてバトルゾーンに出たこのカード自身（B・A・D / J・O・E の終了時処理）
                c = s.cards[env["self"][0]]
                return [c.cid] if c.gen == env["self"][1] + 1 and c.zone == "bz" else []
            elif r == "fuel":   # 第189弾: 召喚時の支払い行動（opt_reduce.do）で選んだカード
                refs = [list(x) for x in s.cards[env["self"][0]].summon_fuel]
            elif r == "crossed":   # このクロスギアをクロスしているクリーチャー（303.3a）
                g = s.cards[env["self"][0]].crossed
                refs = [g] if g else []
            elif r == "event.was_under":   # 離れる時に下にあったカードすべて（第294弾）: レコードの was_under（参照の列）そのものが対象。以後の filter / zone 併記で「墓地から」等に絞れる
                v = (env.get("event") or {}).get("was_under")
                refs = [list(x) for x in v] if isinstance(v, list) else []
            elif r in ("event.target", "event.attacker", "event.opponent", "event.shield", "event.top", "event.under"):   # 攻撃された（攻撃先の）クリーチャー / ブロックされた（攻撃）クリーチャー / バトルの相手 / ブレイクされるシールド（第146弾）/ 進化で上に乗ったクリーチャー（第150弾）/ 離れる時に下にあったクリーチャー（leave_under_untap）
                v = env["event"].get(r.split(".")[1])
                refs = [v] if isinstance(v, list) else []
            elif r in ("event.subject", "subject"):   # subject は event.subject の別名（変換データが両形を使う）
                refs = [env["event"]["subject"]]
            elif r == "event.subject_moved":   # 置換で移動した後の subject（gen が1増えた姿。捨てる置換で出た後の付与用）
                subj = env["event"]["subject"]
                c = s.cards[subj[0]]
                return [c.cid] if c.gen == subj[1] + 1 else []
            else:
                refs = env.get("vars", {}).get(r, [])
            f = sel.get("filter")   # 「その中の水のカード」: 変数のカードをさらに絞る
            f = self._resolve_filter_exprs(f, env)
            # zone を併記したら、そのゾーンにあるものだけ（第169弾。「そのカードが手札にあれば捨てる」
            # のような、移動済みかどうかを区別する選択に使う。従来は zone が無視されていたが、
            # ref＋zone の併記は実データに無く、素の読みどおりに絞る）
            zs = self.zones_of(sel["zone"]) if "zone" in sel else None
            return [x[0] for x in refs if s.alive(x) and (not f or self.filter_match(x[0], f, env=env))
                    and (zs is None or s.cards[x[0]].zone in zs)]
        if "owner_of" in sel:   # 「持ち主の〜」「そのプレイヤーの〜」: 変数のカードの持ち主
            refs = env.get("vars", {}).get(sel["owner_of"], [])
            players = [p for p in (s.active, 1 - s.active) if p in {s.cards[r[0]].owner for r in refs}]
        else:
            owner = sel.get("owner", "you")
            # 両プレイヤーのカードを順に処理する時はターン・プレイヤーから（114.2a, 409.1e）
            players = [s.active, 1 - s.active] if owner == "any" else [self._rel(owner, env)]
        out = []
        for p in players:
            lst = []
            zs = self.zones_of(sel["zone"])
            for z in zs:
                part = self.bz_tops(p) if z == "bz" else self.zlist(z, p)
                if "from_top" in sel and len(zs) > 1 and z == "deck":      # 複数ゾーン指定の from_top は山札だけに効く（手札または山札の上1枚）
                    part = part[: self.eval_expr(sel["from_top"], env)]
                if "from_bottom" in sel and len(zs) > 1 and z == "deck":   # from_bottom も山札だけに効く（第287弾）
                    n = self.eval_expr(sel["from_bottom"], env)
                    part = part[max(0, len(part) - n):]
                lst += part
            if "from_top" in sel and len(zs) == 1:
                lst = lst[: self.eval_expr(sel["from_top"], env)]
            if "from_bottom" in sel and len(zs) == 1:   # 山札の一番下から N 枚（第287弾。山札リストは上が先頭）
                n = self.eval_expr(sel["from_bottom"], env)
                lst = lst[max(0, len(lst) - n):]
            f = sel.get("filter", {})
            f = self._resolve_filter_exprs(f, env)
            for cid in lst:
                if sel.get("other") and env.get("self") and cid == env["self"][0]:
                    continue
                if self.filter_match(cid, f, env=env):
                    out.append(cid)
        if "exclude" in sel:   # 「〜以外の」参照除外（C1 U35）: ゾーン経路の候補（filter 適用後）から、exclude が指すカードをすべて引く。ref／under_of 等の特殊経路には適用しない
            ex = sel["exclude"]
            excluded = set()
            for sub in (ex if isinstance(ex, list) else [ex]):
                excluded.update(self.candidates(sub, env))
            out = [c for c in out if c not in excluded]
        if "extremal" in sel and out:   # 「パワーが一番小さい／大きいクリーチャー」（第162弾）: 候補の中で現在パワー（常在型の修整込み）が最小／最大のものだけに絞る。同点はすべて残し、どちらを選ぶかは chooser の選択に委ねる
            # min_cost / max_cost は「コストが一番小さい／大きいカード」（第508弾）: 現在コストで同じ絞り込みをする
            if sel["extremal"].endswith("bundle_size"):   # 第860弾
                pw = {c: 1 + len(self.s.cards[c].under) for c in out}
            else:
                key = "power" if sel["extremal"].endswith("power") else "cost"
                pw = {c: self.chars_ro(c)[key] for c in out}
            edge = min(pw.values()) if sel["extremal"].startswith("min") else max(pw.values())
            out = [c for c in out if pw[c] == edge]
        return out

    def _card_option(self, cid: int, look: bool = False, **extra) -> dict:
        c = self.s.cards[cid]
        hidden = c.zone in ("shield", "deck") and not look
        o = {"cid": cid, "key": c.zone if hidden else f"{c.zone}:{c.defn}:{int(c.tapped)}",
             "name": "?" if hidden else self.cdef(cid).name}
        o.update(extra)
        return o

    def _choose_rec(self, c: int, chooser: int, env: dict) -> dict:
        """choose イベントのレコード。効果の帰属（by＝効果の解決者、cause_kind／
        cause_defn／cause_types＝発生源の種別・defn・印刷タイプ）を env から載せる
        （dmr03-008「相手の呪文の効果または相手のクリーチャーの能力によって…
        相手が選ぶ時」の when.cause 照合用。ev_task の move 等の帰属と同形）。"""
        rec = {"ev": "choose", "subject": self.s.ref(c), "player": chooser,
               "controller": self.s.cards[c].controller}
        if isinstance(env.get("you"), int):
            rec["by"] = env["you"]
        if env.get("self"):
            src = env["self"][0]
            cause = self.s.cards[src].defn
            types = list(self.fdef(src).types or [])
            rec["cause"] = cause
            rec["cause_defn"] = cause
            rec["cause_kind"] = "spell" if "spell" in types else "ability"
            rec["cause_types"] = types
        return rec

    def _apply_look_replacement(self, t: dict, sel: dict, env: dict, cands: list[int],
                                no_ignore: bool, reveal_deck: bool):
        """look_replacement（dm26ex2-056）の select 経路。見る／表向きにする行為に当たる
        選択だけ、選ぶ側（chooser）の自身の山札から来る候補を「山札の上1枚（条件に
        合えば）」に切り詰め、その1枚を表向きにした記録（note_public reveal）を残す。
        後続処理はその1枚に対して続行する。戻り値は (候補, 表向きにした cid か None)。

        見る行為とみなす形:
        - look: true（通常選択・合計制限／逐次選択・count: all／from_top 無 count の
          束縛形を含む。deny look_at_deck の先例が通常経路だけだった穴を踏まない）
        - choose の reveal: true で山札形（reveal_deck。op_choose が渡す）
        - look 無しの山札サーチ: zone に deck を含み from_top／from_bottom が無く
          filter 付きで count が all でない選択は、山札全体から選ぶ＝見る行為
          （converted 内100件超）。filter 無し（盲目選択と符号化が区別できない形）、
          count: all（条件に合うすべてを束縛／移動する内部参照寄りの形）、
          chooser: random（見ないで選ぶ）は対象外。
        山札の持ち主が chooser 自身でない候補（相手の山札を見る形 owner: opp・
        chooser: you 等）は対象外。複数ゾーン／owner: any では chooser 自身の山札分
        だけを切り詰め、他ゾーン・相手の山札分はそのまま残す。
        上1枚が filter 等に合わなければ山札分は空になる（2枚目以降は見られない）。
        extremal は切り詰めた後のプール内での最端として扱うため、適格判定では外す。
        ask の再入で reveal 記録が重複しないよう t の os に印を付ける。"""
        if "zone" not in sel or "deck" not in self.zones_of(sel["zone"]):
            return cands, None
        if any(k in sel for k in ("ref", "under_of", "bundle_of", "crossed_to",
                                  "host_of", "exlife_of", "castle_of")):
            return cands, None   # 既に束縛されたカード群の参照は見る行為ではない
        if sel.get("count", 1) == 0:
            return cands, None   # 0枚選ぶ形は見る行為が起きない
        ch = sel.get("chooser", "you")
        if ch == "random":
            return cands, None   # 見ないで選ぶ
        chooser = 1 - env["you"] if ch == "opponent" else self._rel(ch, env)
        search = bool(sel.get("filter")) and "from_top" not in sel \
            and "from_bottom" not in sel and sel.get("count", 1) != "all"
        if not (sel.get("look") or reveal_deck or search):
            return cands, None
        # 選択範囲に chooser 自身の山札が含まれるか（含まれなければ相手の山札を見る形）
        if "owner_of" in sel:
            refs = env.get("vars", {}).get(sel["owner_of"], [])
            owners = {self.s.cards[r[0]].owner for r in refs if r}
        elif sel.get("owner", "you") == "any":
            owners = {0, 1}
        else:
            owners = {self._rel(sel.get("owner", "you"), env)}
        if chooser not in owners:
            return cands, None
        if not self.look_replacement_active(chooser):
            return cands, None
        deck = self.s.zones["deck"][chooser]
        if not deck:
            return cands, None   # 山札0枚は何も起きない
        top = deck[0]
        qual_sel = {"zone": "deck",
                    "owner": "you" if chooser == env["you"] else "opp"}
        for k in ("filter", "other", "exclude"):
            if k in sel:
                qual_sel[k] = sel[k]
        qual = top in self.candidates(qual_sel, env)
        if qual and not no_ignore and env.get("self"):
            src = env["self"]
            src_cid = src[0] if isinstance(src, (list, tuple)) else src
            if self._ignores_effect_from(top, src_cid):
                qual = False
        out, inserted = [], False
        for c in cands:
            if self.s.cards[c].zone == "deck" and self.s.cards[c].owner == chooser:
                if qual and not inserted:
                    out.append(top)
                    inserted = True
                continue
            out.append(c)
        if qual and not inserted:
            out.append(top)   # 候補が空でも上1枚が条件に合えばそれがプール
        os_ = t.setdefault("os", {})
        if os_.get("look_repl_noted") != [chooser, top]:
            os_["look_repl_noted"] = [chooser, top]
            self.note_public("reveal", top)
        return out, top

    def select(self, t: dict, sel: dict, env: dict, no_ignore: bool = False,
               reveal_deck: bool = False):
        """セレクタを解決して (cids, None) か (None, Decision) を返す。
        選べる範囲で可能な限り選ぶ（605.2b）。「すべて」は選んだことにならない。
        no_ignore（第916弾）: 対象ではなく発生源・モデル・重ね先を選ぶ時は、ignore_effects_from の
        除外をしない（進化元・クロス先・インベイド先・become／copy_abilities のモデル・choose の記録用選択）。"""
        if "chosen" in t.get("os", {}):
            return t["os"]["chosen"], None
        cands = self.candidates(sel, env)
        if not no_ignore:   # 第916弾: 効果の発生源を無視するカードは対象から外す（count: all／ref 経路も含む）
            src = env.get("self")
            if src:
                cands = [c for c in cands if not self._ignores_effect_from(c, src)]
        # look_replacement: 見る／表向きにする／山札サーチの選択は、候補生成の直後
        # （count: all・from_top 束縛の早期 return より前）で上1枚に切り詰める
        cands, look_repl_top = self._apply_look_replacement(
            t, sel, env, cands, no_ignore, reveal_deck)
        # count: any = 「好きな枚数」（0枚から候補の全部まで選べる）。count: all + up_to: true と同じ
        any_n = sel.get("count") == "any" or (sel.get("count") == "all" and sel.get("up_to"))
        if ("ref" in sel and "count" not in sel) or ("under_of" in sel and "count" not in sel) \
                or ("bundle_of" in sel and "count" not in sel) \
                or ("crossed_to" in sel and "count" not in sel) or ("host_of" in sel and "count" not in sel) \
                or ("from_top" in sel and "count" not in sel) or ("from_bottom" in sel and "count" not in sel) \
                or (sel.get("count", 1) == "all" and not any_n):
            return cands, None
        n = len(cands) if any_n else self.eval_expr(sel.get("count", 1), env)
        mx = min(n, len(cands))
        mn = 0 if sel.get("up_to") or any_n else mx
        if mx == 0:
            return [], None
        # 第185弾: chooser: random（「見ないで選ぶ」）は決定を出さず、効果の使用者が
        # 無作為に選ぶ（従来は _rel が KeyError になり、先行カードも実行時に壊れていた）。
        # opponent は opp の同義語（dm06-005 の既存形）。be_chosen の照合は
        # 効果の使用者（random 時は you）基準で行う。
        ch = sel.get("chooser", "you")
        chooser = env["you"] if ch == "random" else (1 - env["you"] if ch == "opponent"
                                                      else self._rel(ch, env))
        if ch != "random":   # 第778弾: 「相手が選ぶ時、かわりに自分が選ぶ」（choice_replacement 常在型）
            for src in self.bz_tops() + [c for p in (0, 1) for c in self.zlist("shield", p) if self.s.cards[c].face_up]:
                sctrl = self.s.cards[src].controller
                if sctrl == chooser:
                    continue
                for _, ab in self.abilities(src, "static"):
                    cr = ab.get("mod", {}).get("choice_replacement")
                    if not cr:
                        continue
                    if "if" in ab and not self._static_cond(ab["if"], {"you": sctrl, "self": self.s.ref(src), "vars": {}}):
                        continue
                    if any(("zone" not in cr or self.s.cards[c].zone == cr["zone"])
                           and ("filter" not in cr or self.filter_match(c, cr["filter"], env=env))
                           for c in cands):
                        chooser = sctrl
                        break
                if chooser == sctrl:
                    break
        # 相手に選ばれないクリーチャーは候補から外す（be_chosen）。自分のカードを自分が選ぶ時は関係ない。
        # 範囲つきの保護（deny の {action: be_chosen, other: <発生源フィルタ>}）は、選択の発生源
        # （解決中のカード = env の self）を other として照合する（第164弾。それ以外は発生源なし）
        src = env.get("self") or []
        first = src[0] if src else None
        src_cid = first[0] if isinstance(first, (list, tuple)) else first   # self は cid の列（参照 [cid, gen] の場合もある）
        cands = [c for c in cands if self.s.cards[c].zone != "bz" or self.s.cards[c].controller == chooser
                 or self.permits(c, "be_chosen", other=src_cid)]
        # 「各ターン、はじめて相手が使ったカードの効果で、相手はこのクリーチャーを
        # 選べない」（dm23ex3-005）: 選択の発生源（env の self）が、選ぶ側がそのターン
        # 最初に使ったカード（first_used）の時だけ候補から外す。2枚目以降のカードの
        # 効果や、既に場にあるカードの能力では選べる。再入時は同じ除外を保つ。
        # count: all / ref 経路は「選ぶ」ではないためここを通らず保護は効かない
        # （すべて破壊する効果では破壊される。カード notes に明記）。
        os_ = t.setdefault("os", {})
        if "first_chosen_excluded" in os_:
            excluded = os_["first_chosen_excluded"]
        else:
            first_used = self.s.turn_counters.get(f"first_used:{chooser}")
            excluded = [c for c in cands if self.s.cards[c].zone == "bz"
                        and self.s.cards[c].controller != chooser
                        and self.chars_ro(c).get("first_be_chosen_protection")
                        and src_cid is not None and src_cid == first_used]
            if excluded:   # 空の時は状態に書かない（Rust 等価性。first_used はターン内不変なので再計算で同じ）
                os_["first_chosen_excluded"] = excluded
        if excluded:
            cands = [c for c in cands if c not in excluded]
        # 「可能ならこのクリーチャーを選ぶ」（第199弾）: 選ぶ側と別のコントローラーの候補の中に
        # must_be_chosen を持つクリーチャーがいれば、そのコントローラーの他のクリーチャーは
        # 候補から外す（このクリーチャー自体が候補にいない効果では制限しない）
        must_by_ctrl: dict[int, set[int]] = {}
        for c in cands:
            card = self.s.cards[c]
            if card.zone == "bz" and card.controller != chooser and self.chars_ro(c).get("must_be_chosen"):
                must_by_ctrl.setdefault(card.controller, set()).add(c)
        if must_by_ctrl:
            cands = [c for c in cands
                     if self.s.cards[c].zone != "bz"
                     or self.s.cards[c].controller not in must_by_ctrl
                     or c in must_by_ctrl[self.s.cards[c].controller]]
        # 第860弾: 束サイズ最大の選択強制（カワイさ一番）
        maxb_ctrl = {self.s.cards[c].controller for c in cands
                     if self.s.cards[c].zone == "bz" and self.s.cards[c].controller != chooser
                     and self.chars_ro(c).get("must_be_chosen_max_bundle")}
        for ctrl in maxb_ctrl:
            pool = [c for c in cands if self.s.cards[c].zone == "bz" and self.s.cards[c].controller == ctrl]
            if pool:
                edge = max(1 + len(self.s.cards[c].under) for c in pool)
                cands = [c for c in cands if self.s.cards[c].zone != "bz"
                         or self.s.cards[c].controller != ctrl
                         or 1 + len(self.s.cards[c].under) == edge]
        if "distinct_from" in sel:   # 「自分のどのクリーチャーともコストが異なる」（第147弾・型1）: 参照集合のコストと重なる候補を外す。
            # 評価は選択開始時に1回だけ（＝出す前の場。選んだカードが出た後に場のコストが増えても残りの選択には影響しない）
            ref_costs = {self.chars_ro(c)["cost"] for c in self.candidates(sel["distinct_from"], env)}
            cands = [c for c in cands if self.chars_ro(c)["cost"] not in ref_costs]
        n = min(n, len(cands))
        if sel.get("chooser") == "random":   # 第185弾: 「見ないで選ぶ」。決定を出さず無作為に n 枚選ぶ
            pool = list(cands)
            picked = [pool.pop(rng_below(self.s, len(pool))) for _ in range(min(n, len(pool)))]
            t.setdefault("os", {})["chosen"] = picked
            return picked, None
        if "total_cost_le" in sel or "total_cost_ge" in sel or "total_power_le" in sel or "total_power_ge" in sel \
                or sel.get("distinct_costs") or sel.get("distinct_names") or sel.get("distinct_races") or sel.get("distinct_types"):   # 合計制限つきの「好きな数」選択: 1枚ずつ積み上げる。軸はコスト／パワー（第144弾で一般化）。distinct_costs は「コストが異なる」制約の述語として同じ分岐に乗る（第147弾・型2／型3）。distinct_names は「名前が異なる」制約の同型（第263弾）。distinct_races は「種族が異なる」制約の同型（第633弾）
            # 軸ごとの (特性キー, 上限, 下限)。パワーは chars の現在パワー（常在型の修整込み）を使う
            limits = []
            if "total_cost_le" in sel or "total_cost_ge" in sel:
                limits.append(("cost",
                               self.eval_expr(sel["total_cost_le"], env) if "total_cost_le" in sel else None,
                               self.eval_expr(sel["total_cost_ge"], env) if "total_cost_ge" in sel else None))
            if "total_power_le" in sel or "total_power_ge" in sel:
                limits.append(("power",
                               self.eval_expr(sel["total_power_le"], env) if "total_power_le" in sel else None,
                               self.eval_expr(sel["total_power_ge"], env) if "total_power_ge" in sel else None))

            def _totals(picked):
                return {k: sum(self.chars_ro(x)[k] for x in picked) for k, _, _ in limits}

            distinct = bool(sel.get("distinct_costs"))
            distinct_names = bool(sel.get("distinct_names"))
            distinct_races = bool(sel.get("distinct_races"))
            distinct_types = bool(sel.get("distinct_types"))   # 第806弾

            def _fits(picked, c, totals=None):
                if distinct and self.chars_ro(c)["cost"] in {self.chars_ro(x)["cost"] for x in picked}:
                    return False   # 「コストが異なる」: 既に選んだカードと同じコストは選べない（ハイパーエナジー支払いの used 述語と同じ形）
                if distinct_names and self.chars_ro(c)["name"] in {self.chars_ro(x)["name"] for x in picked}:
                    return False   # 「名前が異なる」: 既に選んだカードと同じ名前は選べない（第263弾。龍マナ武装の Jack-Pot）
                if distinct_types:
                    picked_types = set()
                    for x in picked:
                        picked_types.update(self.chars_ro(x).get("types") or [])
                    if set(self.chars_ro(c).get("types") or []) & picked_types:
                        return False
                if distinct_races:
                    # 「種族が異なる」: 既に選んだカードと種族を1つでも共有するカードは選べない（第633弾。種族選別。多重種族はすべて数える）
                    picked_races = set()
                    for x in picked:
                        picked_races.update(self.chars_ro(x).get("races") or [])
                    if set(self.chars_ro(c).get("races") or []) & picked_races:
                        return False
                totals = totals if totals is not None else _totals(picked)
                return all(le is None or totals[k] + self.chars_ro(c)[k] <= le for k, le, _ in limits)

            # 「N体まで」と併記された場合の枚数上限。count が無い「好きな数」は上限なし（従来どおり）
            cap = n if ("count" in sel and not any_n and sel.get("count") != "all") else None
            # 型3（全コスト網羅）: distinct_costs かつ count が固定（any／up_to でない）なら、必要数に達するまで止められない。
            # この規則は distinct の時だけに適用し、既存の total 系の can_stop の意味は変えない
            need = n if (distinct and not any_n and not sel.get("up_to") and "count" in sel) else None
            os = t.setdefault("os", {})
            picked: list[int] = []
            for ans in os.get("tc_answers", []):   # 済んだ段の答えを再生する（ask の再入対策）
                if cap is not None and len(picked) >= cap:
                    break
                rest = [c for c in cands if c not in picked]
                rest = [c for c in rest if _fits(picked, c)]
                if not ans:
                    break
                picked.append(rest[ans[0]])
            else:
                while True:
                    if cap is not None and len(picked) >= cap:
                        break
                    totals = _totals(picked)
                    rest = [c for c in cands if c not in picked]
                    rest = [c for c in rest if _fits(picked, c, totals)]
                    can_stop = all(ge is None or totals[k] >= ge for k, _, ge in limits)
                    if not can_stop and any(ge is not None and totals[k] < ge
                                            and totals[k] + sum(self.chars_ro(c)[k] for c in rest) < ge
                                            for k, _, ge in limits):
                        can_stop = True   # どう選んでも下限に届かない時は打ち切る
                    if need is not None and len(picked) < need:
                        # 全コスト網羅（型3）: 必要数に達するまで止められない。rest は distinct 述語で絞り済みなので、
                        # 残りのコストの種類数は rest のコスト集合の大きさ。どう選んでも届かない時は打ち切る（ge の同型）
                        can_stop = len(picked) + len({self.chars_ro(c)["cost"] for c in rest}) < need
                    if not rest:
                        break
                    a, d = self.ask(t, chooser, "choose_cards",
                                    [self._card_option(c, sel.get("look", False) or c == look_repl_top) for c in rest], 0 if can_stop else 1, 1)
                    if d:
                        return None, d
                    os.setdefault("tc_answers", []).append(a)
                    if not a:
                        break
                    if a[0] >= len(rest):   # 上と同じ（隠れた札の中身が変わって候補が減った）。今の候補で聞き直す
                        os["tc_answers"].pop()
                        continue
                    picked.append(rest[a[0]])
            chosen = picked
            t.setdefault("os", {})["chosen"] = chosen
            picked_opp = [c for c in chosen if self.s.cards[c].zone == "bz" and self.s.cards[c].controller != chooser]
            for c in picked_opp:   # 「相手がこのクリーチャーを選んだ時」
                self._collect_triggers(self._choose_rec(c, chooser, env))
            return chosen, None
        mx = n
        mn = 0 if sel.get("up_to") or any_n else mx
        if mx == 0:
            return [], None
        _look = sel.get("look", False)
        if _look and look_repl_top is None and any(
                self.s.cards[c].zone == "deck" and not self.permits(c, "look_at_deck")
                for c in cands):
            _look = False   # 第788弾: 「誰も山札を見ることはできない」（置換で表向きになった1枚は公開済みなので見える）
        opts = [self._card_option(c, _look or c == look_repl_top) for c in cands]
        a, d = self.ask(t, chooser, "choose_cards", opts, mn, mx)
        if d:
            return None, d
        if any(i >= len(cands) for i in a):
            # 隠れた札（山札の上など）を条件で絞る候補は、公平探索で隠れた中身が決定の時と答えの時で違うと数が変わる。
            # 範囲外の答えは捨て、足りなければ今の候補で聞き直す
            a = [i for i in a if i < len(cands)]
            if len(a) < mn:
                a, d = self.ask(t, chooser, "choose_cards", opts, mn, mx)
                if d:
                    return None, d
        chosen = [cands[i] for i in a]
        t.setdefault("os", {})["chosen"] = chosen
        picked = [c for c in chosen if self.s.cards[c].zone == "bz" and self.s.cards[c].controller != chooser]
        for c in picked:   # 「相手がこのクリーチャーを選んだ時」。イベントの束は作らず、誘発だけを待機させる
            self._collect_triggers(self._choose_rec(c, chooser, env))
        return chosen, None
