"""ルールエンジン本体（総合ゲームルール Ver.1.53 準拠を目標とするプロトタイプ）。

構造（設計判断③⑤）:
- すべての処理は state.tasks（純データのスタック）上のタスクとして進む。Python のジェネレータや
  コールバックで「途中の処理」を持たないので、決定待ちのどの時点でも state を複製・保存・再開できる。
- 選択はすべて Decision として外に出す。エンジンが自分で決めるのは「選択肢が1つしかない」場合だけ。
- 状態変化は event タスクを通す: 置換（各イベント1回, 101.5/609.3）→ 同時に適用 → 状況起因処理 → 誘発して待機。
- 待機中の効果は「解決窓」ごとに持つ。通常は checkpoint（ターン進行・攻撃進行のタスク）で窓0を
  605.1 の順に解決し、効果の解決中には割り込まない（101.4d）。
  バトルの結果で誘発した効果（701.13b）や、効果中のブレイクで出た S・トリガー（101.4g）は
  内側の窓を開いて、その場で解決する。"""
from __future__ import annotations

import contextlib
import itertools
import os

from ..cards.defs import CardDef, Face, Rules
from .state import Card, GameState, rng_below
from .combat import CombatMixin
from .events import EventMixin
from .interpreter import InterpreterMixin
from ..base.types import Option, check_shape
from .registry import TASK_SHAPES, TASKS
from .selectors import SelectorMixin
from .turn import TurnMixin


CHECK = os.environ.get("DMSIM_CHECK") == "1"
_ENGINE_SEQ = itertools.count()   # 対戦（Engine 系統）ごとの通し番号。_gtoken の採番用
_MUTABLE_CHARS = ("civs", "types", "races", "keywords", "names", "allow", "deny", "require", "break_opts", "cost_may",
                  "no_leave", "cross_reduce", "declared_cost_reduce", "battle_indestructible_filters", "evo_gated", "s_back", "grant_tap_reduce")   # chars() の結果のうち、呼び出し側が書き換えうる可変の値


class IllegalAnswer(ValueError):
    pass


class Engine(SelectorMixin, EventMixin, InterpreterMixin, TurnMixin, CombatMixin):
    """ゲーム進行の中核。ルールごとの処理は各 Mixin と、registry に登録された task / op が受け持つ。"""

    def __init__(self, rules: Rules, state: GameState, *, step_limit: int = 20000, turn_limit: int = 80,
                 check: bool | None = None):
        self.rules = rules
        self._in_static_cond = 0
        self._threshold_busy = set()   # {power_ge: N} の評価中にパワーを見ているカード（再入防止。第3段・共通基盤）
        self._distinct_costing = set()   # distinct_cost_count の評価中に特性を見ているカード（再入防止、第145弾）
        self._chars_busy = set()   # chars() の評価中に特性を計算しているカード（再入防止。第170弾。参照先が評価中の時は印刷特性で見る）
        self._adding = set()
        self._link_merging = False
        self._xcache = rules.__dict__.setdefault("_affects_others_cache", {})   # 定義だけで決まるので複製間で共有
        # 盤面に依存するキャッシュ（Phase 8 の指紋キャッシュ等）の名前空間。_xcache は
        # Rules 共有なので、cid は対戦ごとに振り直され、盤面キーが他対戦と衝突しうる。
        # 盤面キーは必ずこのトークンを前置すること（Phase 9 で発見・修正）
        self._gtoken = next(_ENGINE_SEQ)
        self._batch_seq = 0   # 同時イベント束の通し番号（状態には入れない。replace_batch 用）
        self.check = CHECK if check is None else check   # タスクの形を毎回検査する（テスト・開発者モード用）
        self.s = state
        self._pw_busy = False
        self._affc: tuple | None = None   # chars_scope() の間だけ有効: 他のカードに mod を及ぼす常在型の発生源（バトルゾーン・シールド）と能力の一覧
        self._affc_building = False
        self._chcache: dict | None = None   # chars_scope() の間だけ有効な特性キャッシュ（状態が変わらない区間専用）
        self.step_limit = step_limit
        self.turn_limit = turn_limit
        self.log: list[dict] = []

    @classmethod
    def new_game(cls, rules: Rules, decks: list[list[str]], seed: int, first_player: int = 0, **kw) -> "Engine":
        cards: list[Card] = []
        zones = {z: [[], []] for z in rules.zones}
        for p, deck in enumerate(decks):
            for d in deck:
                if d not in rules.cards:
                    raise KeyError(f"unknown card {d}")
                c = Card(cid=len(cards), defn=d, owner=p, controller=p, zone="deck")
                cards.append(c)
                zones["deck"][p].append(c.cid)
        s = GameState(cards=cards, zones=zones, rng=seed & ((1 << 64) - 1), first_player=first_player,
                      active=first_player, turn=1)
        e = cls(rules, s, **kw)
        for p in (0, 1):
            e._shuffle(p)
            for _ in range(5):                       # 113.1 / 103
                e._raw_move(s.zones["deck"][p][0], "shield")
            for _ in range(5):
                e._raw_move(s.zones["deck"][p][0], "hand")
        s.deck_emptied = []
        s.pub = []                                   # 準備中のシャッフル等は公開イベントに数えない
        s.tasks.append(e.turn_task())
        return e

    def clone(self) -> "Engine":
        e = Engine(self.rules, self.s.clone(), step_limit=self.step_limit, turn_limit=self.turn_limit,
                   check=self.check)
        e._gtoken = self._gtoken   # 複製は同じ対戦なので盤面キャッシュの名前空間を共有する
        e._batch_seq = self._batch_seq
        e.log = list(self.log)
        return e

    def advance(self) -> dict | None:
        """次の Decision まで進める。ゲーム終了なら None。"""
        s = self.s
        while s.result is None:
            if s.waiting is not None:
                return s.waiting
            if not s.tasks:
                raise RuntimeError("task stack empty")
            t = s.tasks[-1]
            if t.get("cp") and any(p["win"] == 0 for p in s.pending):
                s.tasks.append({"t": "resolve_pending", "win": 0, "only_st": False})
                continue
            if self.check and TASK_SHAPES.get(t["t"]):
                check_shape(t, TASK_SHAPES[t["t"]])
            d = TASKS[t["t"]](self, t)
            if d is not None:
                s.waiting = d
                return d
            s.steps_this_turn += 1
            if s.steps_this_turn > self.step_limit:
                s.result = {"winner": None, "reason": "step_limit", "turn": s.turn}  # 強制ループ扱い → 無効試合
        return None

    def answer(self, choice: list[int] | int):
        d = self.s.waiting
        if d is None:
            raise IllegalAnswer("no decision pending")
        if isinstance(choice, int):
            choice = [choice]
        choice = list(choice)
        if len(set(choice)) != len(choice) or not (d["min"] <= len(choice) <= d["max"]) \
                or any(not 0 <= i < len(d["options"]) for i in choice):
            raise IllegalAnswer(f"bad choice {choice} for {d['kind']}")
        self.s.tasks[-1]["answer"] = choice
        self.s.waiting = None
        self.log.append({"p": d["player"], "kind": d["kind"], "choice": choice,
                         "keys": [d["options"][i]["key"] for i in choice]})

    def answer_by_keys(self, keys: list[str]):
        """選択肢をカードID ではなく意味（key）で指定する。ループの再生に使う。"""
        d = self.s.waiting
        opts = [o["key"] for o in d["options"]]
        choice, used = [], set()
        for k in keys:
            for i, ok in enumerate(opts):
                if ok == k and i not in used:
                    choice.append(i)
                    used.add(i)
                    break
            else:
                raise IllegalAnswer(f"key {k} not available in {opts}")
        self.answer(choice)

    def cdef(self, cid: int) -> CardDef:
        return self.rules.cards[self.s.cards[cid].defn]

    def fdef(self, cid: int, face: int | None = None) -> "CardDef | Face":
        """今使っている面の定義（ツインパクトはバトルゾーンではクリーチャー側, 810.4）。face で面を指定できる。"""
        c = self.s.cards[cid]
        if face is None and c.face >= 0:
            face = c.face
        return self.rules.cards[c.defn].face(face)

    def zshared(self, z: str) -> bool:
        return self.rules.zones[z]["shared"]

    def zlist(self, z: str, p: int) -> list[int]:
        return self.s.zones[z][0 if self.zshared(z) else p]

    def mut_zlist(self, z: str, p: int) -> list[int]:
        """書き込み用にゾーンのリストを返す（zlist の copy-on-write 版。実験B）。
        戻り値への append / remove などの変更が前提のときに使う。"""
        return self.s.mut_zone(z, p, self.zshared(z))

    def is_hyper(self, cid: int) -> bool:
        """ハイパーモードか（ハイパー化、または Zラッシュで解放された旗）。"""
        return self.s.cards[cid].hyper

    def bz_tops(self, controller: int | None = None) -> list[int]:
        return [c for c in self.s.zones["bz"][0]
                if self.s.cards[c].top_of < 0 and (controller is None or self.s.cards[c].controller == controller)
                and (not self.s.cards[c].link or self.link_rep(c) == c)]

    # ---- G・リンク ----
    LINK_SIDES = {"left_g_link": 0, "center_g_link": 1, "right_g_link": 2}

    def link_side(self, cid: int) -> int | None:
        """ゴッドのリンク位置（左0・中央1・右2）。ゴッドでなければ None。"""
        for kw, side in self.LINK_SIDES.items():
            if kw in self.fdef(cid).keywords:
                return side
        return None

    def link_spec(self, cid: int) -> list:
        """名前指定 G・リンク（第197弾）のリンク先指定 [{name, pos}]。無ければ空リスト。
        位置キーワード（左/中央/右）とは別系統で、対象はカード名で決まる。"""
        return self.fdef(cid).link_to or []

    def link_members(self, cid: int) -> list[int]:
        """cid がリンクしているグループの全カード（左→中央→右の順）。リンクしていなければ [cid]。"""
        c = self.s.cards[cid]
        if not c.link:
            return [cid]
        ms = [m for m in self.s.zones["bz"][0] if self.s.cards[m].link == c.link]
        return sorted(ms, key=lambda m: (self.link_side(m) is None, self.link_side(m) or 0))

    def link_rep(self, cid: int) -> int:
        """グループの代表（中央がいれば中央、なければ一番左）。グループはこの1体として扱う。"""
        ms = self.link_members(cid)
        for m in ms:
            if self.link_side(m) == 1:
                return m
        return ms[0]

    def unlink(self, cid: int):
        """1枚のリンクを外す。残りが1枚だけになれば、その1枚のリンクも解消する。"""
        c = self.s.cards[cid]
        gid = c.link
        c.link = 0
        if gid:
            rest = [m for m in self.s.zones["bz"][0] if self.s.cards[m].link == gid]
            if len(rest) <= 1:
                for m in rest:
                    self.s.cards[m].link = 0

    def card_names(self, cid: int) -> set[str]:
        """リンク照合用の名前集合（そのカード個別の名前。リンク統合の和集合は含めない）。

        印刷名（コピー中はモデルの名）＋ add_names ＋ G・リンク360の追加名（extra_name）。
        特性計算の再入中（常在型の範囲判定など）は再帰を避け、印刷名＋追加名で見る
        （add_names はその文脈では効かない。duplicate_name / names_of の現行範囲と同じ割り切り）。
        """
        if self._chars_busy or self._in_static_cond:
            names = {self.fdef(cid).name}
            if self.s.cards[cid].extra_name:
                names.add(self.s.cards[cid].extra_name)
            return names
        was = self._link_merging
        self._link_merging = True   # グループ全体の和集合ではなく個別の名前を見る
        try:
            return set(self._chars_calc(cid)["names"])
        finally:
            self._link_merging = was

    def is_linkable(self, cid: int) -> bool:
        """G・リンクを持ち、リンク可能なカードか（位置型・名前指定型・360のいずれか）。"""
        return (self.link_side(cid) is not None or bool(self.link_spec(cid))
                or "g_link_360" in self.fdef(cid).keywords)

    def link_name_match(self, cid: int, other: int) -> bool:
        """名前指定リンクの照合: cid の link_to が other のグループ内の名前を指すか、
        グループ内の誰かの link_to が cid の名前を指すか。どちらも名前集合
        （card_names。G・リンク360の追加名・add_names 含む）で見る。"""
        my_names = self.card_names(cid)
        my_spec = {x["name"] for x in self.link_spec(cid) if "name" in x}
        for m in self.link_members(other):
            if my_spec & self.card_names(m):
                return True
            if {x["name"] for x in self.link_spec(m) if "name" in x} & my_names:
                return True
        return False

    # ---- 特性・許可 ----
    def _ignored(self) -> dict[int, set[str]]:
        """無視されている能力（cid → 能力の種類の集合）。608.4 / 608.5。
        無視の発生源をタイムスタンプ順（先にバトルゾーンに出た／先に解決された順）に適用し、
        すでに無視された発生源の無視効果は働かない。これで無視し合うループは起きない。"""
        s = self.s
        ig = self.rules.ignore_defs
        cards = s.cards
        # 速い判定: 無視の発生源が無ければ空（バトルゾーンの全カードで見る。重なった下のカードを含む上位集合なので結果は同じ）
        if not any(cards[o].defn in ig for o in s.zones["bz"][0]) and \
                not any(ce["mod"].get("ignore") for ce in s.continuous):
            return {}
        srcs = []
        tops = self.bz_tops()
        if not any(ce["mod"].get("ignore") for ce in s.continuous) and \
                not any(s.cards[o].defn in self.rules.ignore_defs for o in tops):
            return {}
        for o in tops:
            for ab in self.fdef(o).abilities:
                if ab["kind"] == "static" and "ignore" in ab.get("mod", {}):
                    srcs.append((s.cards[o].entered_seq, o, ab))
        for ce in s.continuous:
            if "ignore" in ce["mod"]:
                srcs.append((ce["id"], None, ce))
        out: dict[int, set[str]] = {}
        for _, o, x in sorted(srcs, key=lambda z: z[0]):
            if o is not None and out.get(o, set()) & {"static", "all"}:
                continue
            kinds = x["mod"]["ignore"]
            for c in self.bz_tops():
                if o is not None:
                    env = {"you": s.cards[o].controller, "self": s.ref(o)}
                    hit = self._subject_match(x.get("affects", {}), c, env, None, base=True)
                else:
                    hit = self._ce_applies(x, c, s.ref(c))
                if hit:
                    out.setdefault(c, set()).update(kinds)
        return out

    def _power_when(self, pw: dict, ref, env_self) -> int:
        """攻撃中／ブロック中／攻撃されている間だけのパワー修整（mod power_when）。攻撃クリーチャーに指定されてから攻撃の終わりまで、
        ブロッククリーチャーはブロックの宣言からその攻撃の終わりまでが対象（バトルをしていない間も含む）。
        not_attacking（第280弾）は attacking の否定: 進行中の攻撃の攻撃クリーチャーでない間ずっと付く
        （ブロック中・攻撃されている間・どの攻撃も無い間を含む）。
        attacked（第654弾）は攻撃対象のクリーチャーである間だけ: 攻撃の宣言からその攻撃の終わりまで。
        opponent_filter（第364弾）: バトルの相手（blocking では攻撃クリーチャー、attacking では
        攻撃対象のクリーチャー、attacked では攻撃クリーチャー）がフィルタに合う時だけ付く。相手がプレイヤー（クリーチャーでない）
        の時や not_attacking では付かない。"""
        hit = False
        for t in self.s.tasks:
            if t["t"] != "attack":
                continue
            if pw["when"] == "not_attacking":
                if "opponent_filter" in pw:
                    return 0   # 攻撃していない間はバトルの相手が定まらない（第364弾）
                if t["attacker"] == ref:
                    return 0   # 自分が攻撃クリーチャーである間は付かない
                hit = True
                continue
            if pw["when"] == "attacking":
                if t["attacker"] != ref:
                    continue
                opp = t["target"] if isinstance(t.get("target"), list) else None
            elif pw["when"] == "attacked":   # 攻撃対象のクリーチャーである間だけ。相手は攻撃クリーチャー
                if t.get("target") != ref:
                    continue
                opp = t["attacker"]
            else:   # blocking: ブロック宣言から攻撃の終わりまで。相手は攻撃クリーチャー
                if not (t.get("blocked") and t["target"] == ref):
                    continue
                opp = t["attacker"]
            if "opponent_filter" in pw and (opp is None or not self.filter_match(opp[0], pw["opponent_filter"])):
                continue   # バトルの相手がフィルタに合わない（第364弾。battle_power の opponent_filter と同義）
            hit = True
            break
        if pw["when"] == "not_attacking":
            hit = True   # 攻撃タスクが無い、または自分が攻撃クリーチャーでない攻撃しか無い
        if not hit:
            return 0
        if "count" not in pw:
            return pw["amount"]
        if self._pw_busy:   # 数える対象の特性を調べる途中で、またこの修整を計算しない（無限再帰を避ける。数え方にパワーの条件があれば修整前の値で見る）
            return 0
        self._pw_busy = True
        try:
            return pw["amount"] * self.count_of(pw["count"], env_self)
        finally:
            self._pw_busy = False

    def _ce_applies(self, ce, cid, ref) -> bool:
        if ce.get("cond") is not None:   # 第862弾: modify 継続条件
            src = ce.get("src")
            env = {"you": ce.get("controller", 0), "self": self.s.ref(src) if src is not None else None, "vars": {}}
            if not self.eval_cond(ce["cond"], env):
                return False
        if ce.get("duration") == "while_source_in_bz":   # 第791弾: 発生源が離れたら効かない
            src = ce.get("src")
            if src is None or self.s.cards[src].zone != "bz":
                return False
        if ce.get("duration") == "while_source_tapped":   # 第861弾: 発生源がタップしている間だけ
            src = ce.get("src")
            if src is None or self.s.cards[src].zone != "bz" or not self.s.cards[src].tapped:
                return False
        if ce["affected"] is not None:
            return ref in ce["affected"]
        f = ce["filter"]
        c = self.s.cards[cid]
        if c.zone not in self.zones_of(f["zone"]):
            return False
        if f["owner"] != "any" and c.controller != f["owner"]:
            return False
        return self.filter_match(cid, f["filter"], base=True)

    def _copy_of(self, cid: int) -> dict | None:
        """第896弾: op become のコピー効果。bz にある間だけ、モデルの印刷特性の
        スナップショットを返す。_ce_applies で affected・cond・期間を照合する。"""
        if self.s.cards[cid].zone != "bz":
            return None
        ref = self.s.ref(cid)
        for ce in self.s.continuous:
            if "copy" in ce and self._ce_applies(ce, cid, ref):
                return ce["copy"]
        return None

    def hand_revealed(self, p: int) -> bool:
        """第872弾: p の手札が表向き公開されているか（相手の bz の reveal_hand 常在型）。"""
        return any(self.chars_ro(c).get("reveal_hand") for c in self.bz_tops(1 - p))

    def look_replacement_active(self, player: int) -> bool:
        """dm26ex2-056「相手が自身の山札を1枚以上見る時または表向きにする時、相手は
        かわりに自身の山札の上から1枚を表向きにする」が player（見る／表向きにする側）
        に効くか。発生源は player の相手のバトルゾーンの常在型 mod.look_replacement。
        封印時は abilities が空になるので自動で無効。複数枚あっても真偽だけなので冪等。
        強制効果なので諮問は無い。公開札は山札内に表向き状態として残さず、
        note_public の reveal 記録だけを残す（裁定未確認の意味論。カード notes 参照）。"""
        opp = 1 - player
        for src in self.bz_tops(opp):
            for _, ab in self.abilities(src, "static"):
                if ab.get("zone", "bz") != "bz":
                    continue
                if not (ab.get("mod") or {}).get("look_replacement"):
                    continue
                if "if" in ab and not self._static_cond(
                        ab["if"], {"you": opp, "self": self.s.ref(src), "vars": {}}):
                    continue
                return True
        return False

    def abilities(self, cid: int, kind: str | None = None) -> list[tuple[int, dict]]:
        """(添字, 能力) の列。無視されている能力は除く（608.4）。
        継続的効果の mod.gain で得た能力は負の添字（-1, -2, ...）で返す。
        第912弾: 手札のカードにも mod.gain が届く（バトルゾーンの常在型が
        affects: {zone: hand} で与える能力）。誘発の収集は _collect_triggers
        が手札のカードも発生源に加える（gainable の時）。
        become で写したモデルの能力も負の添字（-1000-）で返す。
        超魂X（choukon: true 印つき能力）は札自身の能力でもあり、下にあれば一番上の
        クリーチャーへも負の添字（-5000-）で追加される（koba 判断 2026-12-16: 札自身にも働く。
        第903弾の「自身には働かない」を戻した）。コピーで写したモデルの choukon 能力は従来どおり除く。"""
        if self.s.cards[cid].zone == "bz" and self.s.cards[cid].seals:
            return []   # 封印されているクリーチャーの能力は機能しない（封印が外れた時点から見える）
        fd0 = self.fdef(cid)
        pc = self.rules.__dict__.get("_abil_plain")
        if pc is None:
            pc = {}
            try:
                self.rules._abil_plain = pc
            except AttributeError:
                pass
        pk = (id(fd0), kind)
        hit = pc.get(pk)
        if hit is None:   # ゲート付きの能力（sst/stp/dswitch/...）が1つも無い定義は、状態に依らない種類別の一覧を使い回す
            gates = ("sst", "stp", "dswitch", "sforce", "accel", "fort_e", "odrive")
            plain = not any(ab.get(g) for ab in fd0.abilities for g in gates)
            hit = pc[pk] = (plain, [(i, ab) for i, ab in enumerate(fd0.abilities) if (kind is None or ab["kind"] == kind)], fd0)
        out = list(hit[1]) if hit[0] else [(i, ab) for i, ab in enumerate(fd0.abilities)
               if (kind is None or ab["kind"] == kind)
               and (not ab.get("sst") or self.s.cards[cid].sst)   # スーパー・S・トリガーの追加能力は印がある時だけ
               and (not ab.get("stp") or self.s.cards[cid].stp)   # S・トリガー・プラスも同様
               and (not ab.get("dswitch")
                    or (not self.s.cards[cid].dswitched and self.permits(cid, "d_switch")))   # Dスイッチ（第151弾）: 使用済み・禁止中は能力自体が出ない（kind 照合の後ろで permits を見るので chars 計算とは再帰しない）
               and (not ab.get("sforce") or self._sforce_active(cid))   # シールド・フォース（第166弾）: 紐付いたシールドがシールドゾーンにある間だけ機能する
               and (not ab.get("accel") or self._accel_active(cid))   # アクセル（第175弾）: クロスギアがクロスされている間だけ機能する
               and (not ab.get("fort_e") or self._fort_e_active(cid, ab["fort_e"]))   # フォートE（第168弾）: 召喚時に指定種族のマナをタップしていた時だけ機能する
               and (not ab.get("odrive")
                    or (ab["odrive"] is True and self.s.cards[cid].odrive)
                    or (isinstance(ab.get("odrive"), str) and ab["odrive"] in self.s.cards[cid].odrive_civs))]   # O・ドライブで得る能力（odrive: <文明> はその文明をタップした時だけ）
        cp = self._copy_of(cid)
        if cp is not None:   # 第896弾: コピー中はモデルの印刷能力が基本列。ゲートはコピー側の状態で評価する
            # 添字は負数（-1000-）にする：gain の付与能力と同じく、pending_ability が
            # 自分の定義の abilities[i] を引かず inline の能力そのものを使うため。
            # gain の -1, -2, ... とは重ならない範囲にする。
            out = [(-1000 - i, ab) for i, ab in enumerate(cp["abilities"])
                   if (kind is None or ab["kind"] == kind)
                   and not ab.get("choukon")   # 第903弾: 写したモデルの超魂X能力も、写した側自身の能力ではない
                   and (not ab.get("sst") or self.s.cards[cid].sst)
                   and (not ab.get("stp") or self.s.cards[cid].stp)
                   and (not ab.get("dswitch")
                        or (not self.s.cards[cid].dswitched and self.permits(cid, "d_switch")))
                   and (not ab.get("sforce") or self._sforce_active(cid))
                   and (not ab.get("accel") or self._accel_active(cid))
                   and (not ab.get("fort_e") or self._fort_e_active(cid, ab["fort_e"]))
                   and (not ab.get("odrive")
                        or (ab["odrive"] is True and self.s.cards[cid].odrive)
                        or (isinstance(ab.get("odrive"), str) and ab["odrive"] in self.s.cards[cid].odrive_civs))]
        if self.s.cards[cid].zone == "bz" and kind != "static":
            ref = self.s.ref(cid)
            k = 0
            for ce in self.s.continuous:
                for ab in ce["mod"].get("gain", []):
                    k += 1
                    if (kind is None or ab["kind"] == kind) and self._ce_applies(ce, cid, ref):
                        out.append((-k, ab))
                src = ce.get("add_from")      # ダイナモ: 発生源のクリーチャーの能力（ダイナモ自身は除く）を加える
                if src and src[0] != cid and self.s.alive(src) and kind != "static" and self._ce_applies(ce, cid, ref):
                    for ab in self.fdef(src[0]).abilities:
                        if ab.get("keyword") != "dynamo" and (kind is None or ab["kind"] == kind) and ab["kind"] != "static":
                            k += 1
                            out.append((-k, ab))
            # 常在型能力の mod.gain（第240弾）: 静的な付与も能力として得る。適用判定は chars 計算と揃える
            env_self = {"you": self.s.cards[cid].controller, "self": ref}
            sg = self.rules.__dict__.get("_self_gain")
            if sg is None:
                sg = {}
                try:
                    self.rules._self_gain = sg
                except AttributeError:
                    pass
            fd1 = self.fdef(cid)
            sgl = sg.get(id(fd1))
            if sgl is None:
                sgl = sg[id(fd1)] = ([ab for ab in fd1.abilities if ab.get("kind") == "static" and ab.get("affects") == "self" and "gain" in (ab.get("mod") or {})], fd1)
            for ab in sgl[0]:   # 自分自身への付与（affects: self）。該当する能力だけを前計算
                if ab.get("kind") == "static" and ab.get("affects") == "self" and "gain" in (ab.get("mod") or {}) \
                        and ("if" not in ab or self._static_cond(ab["if"], env_self)):
                    for gab in ab["mod"]["gain"]:
                        if kind is None or gab["kind"] == kind:
                            k += 1
                            out.append((-k, gab))
            cards = self.s.cards
            aff_others = self._affects_others
            asrc = self._aff_sources()
            if asrc is not None:
                bz_list, sh_list = asrc
            else:
                bz_list = [(src, ab) for src in self.s.zones["bz"][0] if cards[src].top_of < 0 and aff_others(src)
                           for _, ab in self.abilities(src, "static")]
                sh_list = [(src, ab) for p in (0, 1) for src in self.s.zones["shield"][p] if aff_others(src)
                           for _, ab in self.abilities(src, "static")]
            for src, ab in bz_list:   # バトルゾーンの発生源から
                if ab.get("zone", "bz") != "bz" or "gain" not in (ab.get("mod") or {}):
                    continue
                aff = ab.get("affects", {})
                if aff == "self":
                    continue   # 他人への self 付与は無い（自分自身は上で処理）
                env = {"you": cards[src].controller, "self": self.s.ref(src)}
                if (aff.get("zone", "bz") if isinstance(aff, dict) else "bz") != "bz":
                    continue
                if self._subject_match(aff, cid, env, None, base=True) and \
                        ("if" not in ab or self._static_cond(ab["if"], env)):
                    for gab in ab["mod"]["gain"]:
                        if kind is None or gab["kind"] == kind:
                            k += 1
                            out.append((-k, gab))
            for src, ab in sh_list:   # シールドゾーンの発生源から（zone: shield の常在型だけ）
                if ab.get("zone") != "shield" or "gain" not in (ab.get("mod") or {}):
                    continue
                aff = ab.get("affects", {})
                if aff == "self":
                    continue
                env = {"you": cards[src].controller, "self": self.s.ref(src)}
                if (aff.get("zone", "bz") if isinstance(aff, dict) else "bz") != "bz":
                    continue
                if self._subject_match(aff, cid, env, None, base=True) and \
                        ("if" not in ab or self._static_cond(ab["if"], env)):
                    for gab in ab["mod"]["gain"]:
                        if kind is None or gab["kind"] == kind:
                            k += 1
                            out.append((-k, gab))
        if self.s.cards[cid].zone == "hand" and kind != "static":
            # 第912弾: 手札への能力付与（ability_grant_to_hand）。バトルゾーンの
            # 常在型が affects: {zone: hand}＋mod.gain で手札のカードに能力を与える。
            # 適用判定は bz の gain と揃える（_subject_match＋static if）。継続的
            # 効果の gain は _ce_applies が既にゾーンを見るため同じ分岐で扱う。
            # 付与能力は負の添字（-1, -2, ...）で返す（bz の gain と同じ作法）。
            ref = self.s.ref(cid)
            k = 0
            for ce in self.s.continuous:
                for ab in ce["mod"].get("gain", []):
                    k += 1
                    if (kind is None or ab["kind"] == kind) and self._ce_applies(ce, cid, ref):
                        out.append((-k, ab))
            cards = self.s.cards
            asrc = self._aff_sources()
            if asrc is not None:
                bz_list, _sh_list = asrc
            else:
                bz_list = [(src, ab) for src in self.s.zones["bz"][0] if cards[src].top_of < 0 and self._affects_others(src)
                           for _, ab in self.abilities(src, "static")]
            for src, ab in bz_list:   # バトルゾーンの発生源から（zone: hand の常在型だけ）
                if ab.get("zone", "bz") != "bz" or "gain" not in (ab.get("mod") or {}):
                    continue
                aff = ab.get("affects", {})
                if aff == "self":
                    continue
                env = {"you": cards[src].controller, "self": self.s.ref(src)}
                if (aff.get("zone", "bz") if isinstance(aff, dict) else "bz") != "hand":
                    continue
                if self._subject_match(aff, cid, env, None, base=True) and \
                        ("if" not in ab or self._static_cond(ab["if"], env)):
                    for gab in ab["mod"]["gain"]:
                        if kind is None or gab["kind"] == kind:
                            k += 1
                            out.append((-k, gab))
        if self.s.cards[cid].zone == "bz" and self.s.cards[cid].under:
            k = 5000   # 超魂X: 下に重なっているカードの choukon 印つき能力は、一番上のクリーチャーが得る
            for u in self.s.cards[cid].under:
                for ab in self.fdef(u).abilities:
                    if ab.get("choukon") and (kind is None or ab["kind"] == kind):
                        k += 1
                        out.append((-k, ab))
        if self.s.cards[cid].zone == "bz" and kind in (None, "trigger"):
            # copy_q（dmr03-008）: 自定義に copy_q の常在型がある時だけ、バトルゾーンの
            # 供給源（owner・filter 一致、自身除く。判定は印刷特性 base）の印刷 q 能力を
            # 得る。abilities(donor) は呼ばない（gain で得た q はコピーせず、再帰もしない）。
            # 添字は安定負添字 -20000 - donor_cid*64 - j（gain -1-／become -1000-／
            # choukon -5000- と重ならず、供給源・能力ごとに別枠。once_per_turn も別枠になる）
            cq_cache = self.rules.__dict__.get("_copy_q_specs")
            if cq_cache is None:
                cq_cache = {}
                try:
                    self.rules._copy_q_specs = cq_cache
                except AttributeError:
                    pass
            fdq = self.fdef(cid)
            specs = cq_cache.get(id(fdq))
            if specs is None:
                specs = cq_cache[id(fdq)] = ([ab for ab in fdq.abilities
                                              if ab.get("kind") == "static" and "copy_q" in ab], fdq)
            if specs[0]:
                ctrl = self.s.cards[cid].controller
                env_self = {"you": ctrl, "self": self.s.ref(cid)}
                for ab in specs[0]:
                    if "if" in ab and not self._static_cond(ab["if"], env_self):
                        continue
                    cq = ab["copy_q"]
                    owner = cq.get("owner", "you")
                    for donor in self.bz_tops():
                        if donor == cid:
                            continue
                        dctrl = self.s.cards[donor].controller
                        if owner == "you" and dctrl != ctrl:
                            continue
                        if owner == "opp" and dctrl == ctrl:
                            continue
                        if not self.filter_match(donor, cq["filter"], base=True):
                            continue
                        for j, dab in enumerate(self.fdef(donor).abilities):
                            if dab.get("q") and dab.get("kind") == "trigger":
                                out.append((-20000 - donor * 64 - j, dab))
        if out and self.s.cards[cid].zone == "bz":
            # 第620弾: deny: [use_ability] の間、そのクリーチャーの「使う」能力（誘発・起動・宣言・
            # サイレント・[P]）は出ない。常在型・置換効果・state は「使う」ものではないので残す。
            # permits は chars_ro（キャッシュあり）経由で、常在型の収集は kind="static" なので再帰しない
            # （d_switch のゲートと同じ構造）。得た能力（負の添字）も同じ列で絞る。
            if any(ab["kind"] in ("trigger", "activate", "declare", "silent", "partner")
                   for _, ab in out) and not self.permits(cid, "use_ability"):
                out = [(i, ab) for i, ab in out
                       if ab["kind"] not in ("trigger", "activate", "declare", "silent", "partner")]
            ign = self._ignored().get(cid)
            if ign:
                out = [(i, ab) for i, ab in out if not ({"all", ab["kind"]} & ign)]
            iids = self._ignored_ids(cid)
            if iids:
                out = [(i, ab) for i, ab in out if ab.get("id") not in iids]
        if out and any(ab.get("keyword") == "g_strike" for _, ab in out) \
                and not self.permits(cid, "g_strike"):
            # 第797弾: deny g_strike の間、G・ストライク能力は出ない
            out = [(i, ab) for i, ab in out if ab.get("keyword") != "g_strike"]
        return out

    # ---- 第916弾: ignore_effects_from の実行時 enforcement ----
    def _ignore_src_props(self, src_cid: int):
        """効果の発生源カードの印刷コスト／文明（ignore_effects_from の照合用。定義から読むので再帰しない）。"""
        c = self.s.cards[src_cid]
        f = self.cdef(src_cid).face(c.face)
        return f.cost, list(f.civs or [])

    def _ignore_spec_matches(self, spec: dict, src_cid: int) -> bool:
        """ignore_effects_from の1仕様が発生源に当たるか（全キーを AND で照合）。"""
        cost, civs = self._ignore_src_props(src_cid)
        if "cost_le" in spec:
            if not isinstance(cost, int) or cost > spec["cost_le"]:
                return False
        if spec.get("not_multicolor") and len(civs) > 1:
            return False
        return True

    def _ignores_effect_from(self, target_cid: int, src, spec=None) -> bool:
        """対象カードが発生源の効果を無視するか。src は参照 [cid, gen]／cid／その列。
        spec 省略時は対象の特性 ignore_effects_from を読む（chars 計算中は呼び出し側が
        own_ign を渡すこと）。自分の効果は無視しない。"""
        if spec is None:
            spec = self.chars_ro(target_cid).get("ignore_effects_from")
        if not spec or not src:
            return False
        if isinstance(src, (list, tuple)):
            first = src[0] if src else None
            src_cid = first[0] if isinstance(first, (list, tuple)) else first
        else:
            src_cid = src
        if src_cid is None or src_cid == target_cid:
            return False
        return self._ignore_spec_matches(spec, src_cid)

    def _ignores_ce(self, target_cid: int, ce: dict, spec=None) -> bool:
        """継続的効果 ce を対象が無視するか。発生源は ce['src']（無ければ判定できず無視しない）。"""
        src = ce.get("src")
        if src is None:
            return False
        return self._ignores_effect_from(target_cid, src, spec)

    def _gained_statics(self, cid: int, lists=None) -> list[dict]:
        """常在型 mod.gain で得る常在型能力（第244弾）。第240弾の abilities() 展開と
        同じ適用判定を、定義レベルの走査で再帰なしに行う（chars 集約とバトル時の
        パワー修整から使う。封印されている発生源は除く）。
        lists: (bz_list, sh_list) があれば発生源の常在型はそれを使う（chars スコープ内）。"""
        if self.s.cards[cid].zone != "bz" or self.s.cards[cid].seals:
            return []
        ref = self.s.ref(cid)
        env_self = {"you": self.s.cards[cid].controller, "self": ref}
        out = []
        for ab in self.fdef(cid).abilities:   # 自分自身への付与（affects: self）
            if ab.get("kind") == "static" and ab.get("affects") == "self" and "gain" in (ab.get("mod") or {}) \
                    and ("if" not in ab or self._static_cond(ab["if"], env_self)):
                out += [g for g in ab["mod"]["gain"] if g.get("kind") == "static"]
        cards = self.s.cards
        if lists is not None:
            pairs = [(src, ab, "bz") for src, ab in lists[0]] + [(src, ab, "shield") for src, ab in lists[1]]
        else:
            pairs = []
            for zone_name in ("bz", "shield"):
                srcs = self.s.zones["bz"][0] if zone_name == "bz" else \
                    [c for p in (0, 1) for c in self.s.zones["shield"][p]]
                for src in srcs:
                    if cards[src].seals or (zone_name == "bz" and cards[src].top_of >= 0):
                        continue
                    for ab in self.fdef(src).abilities:
                        if ab.get("kind") == "static":
                            pairs.append((src, ab, zone_name))
        for src, ab, zone_name in pairs:
            if ab.get("kind") != "static" or "gain" not in (ab.get("mod") or {}):
                continue
            if ab.get("zone", "bz") != zone_name:
                continue
            aff = ab.get("affects", {})
            if aff == "self":
                continue
            if (aff.get("zone", "bz") if isinstance(aff, dict) else "bz") != "bz":
                continue
            env = {"you": cards[src].controller, "self": self.s.ref(src)}
            if self._subject_match(aff, cid, env, None, base=True) and \
                    ("if" not in ab or self._static_cond(ab["if"], env)):
                out += [g for g in ab["mod"]["gain"] if g.get("kind") == "static"]
        return out

    def _fort_e_tapped(self, cid: int, spec: dict) -> list:
        """フォートE: 召喚時にタップしたマナのうち、指定種族に合うものの参照（[cid, gen] の列）。

        種族は召喚時のスナップショットで照合する（タップしたマナが後から動いても、
        召喚という出来事の条件は変わらない）。power_of は複数参照で最大値を返すため、
        「タップした〜のいずれかよりパワーが小さい」は power_le: {sum: [power_of, -1]} で書ける。
        """
        races = set(spec.get("races", []))
        return [list(e["ref"]) for e in self.s.cards[cid].summon_tapped
                if races & set(e.get("races", [])) and self.s.alive(e["ref"])]

    def _fort_e_active(self, cid: int, spec) -> bool:
        if not isinstance(spec, dict):
            return False
        return bool(self._fort_e_tapped(cid, spec))

    def _accel_active(self, cid: int) -> bool:
        """アクセル: このクリーチャーにクロスギアが1枚でもクロスされているか（第175弾）。
        状態だけを見るので chars() の評価中でも再帰しない。"""
        return bool(self.crossed_gears(self.s.ref(cid)))

    def _ace_active(self, cid: int) -> bool:
        """ACEタマシード（第179弾）: 自分の、同じ文明のクリーチャーまたはタマシードが
        バトルゾーンに合計4つ以上あればクリーチャーとして扱う。自分自身も数える。
        定義の特性（fdef）だけで数えるので chars() の評価中でも再帰しない。"""
        c = self.s.cards[cid]
        if c.zone != "bz":
            return False
        civs = set(self.fdef(cid).civs)
        n = 0
        for other in self.s.zones["bz"][0]:   # bz は共有ゾーン: controller で絞る
            oc = self.s.cards[other]
            if oc.controller != c.controller:
                continue
            od = self.fdef(other)
            if (("creature" in od.types) or ("tamaseed" in od.types)) and (set(od.civs) & civs):
                n += 1
        return n >= 4

    def _sforce_active(self, cid: int) -> bool:
        """シールド・フォース: このクリーチャーに紐付いたシールドが今もシールドゾーンにあるか。"""
        s = self.s
        ref = list(s.ref(cid))
        for sh in s.zones["shield"][s.cards[cid].controller]:
            sf = s.cards[sh].sforce_of
            if sf is not None and list(sf) == ref:
                return True
        return False

    def _shield_break_chooser(self, victim: int, by: int) -> int:
        """ブレイクされるシールドの選択者（第663弾: キュロロ型）。
        被害者のバトルゾーンに break_chooser: victim の常在型があれば被害者が選ぶ。
        それ以外は攻撃者（by）が選ぶ。victim_optional（第784弾）は h_break 側で諮問する。"""
        for src in self.bz_tops(victim) + self.bz_tops(by):
            for _, ab in self.abilities(src, "static"):
                bc = ab.get("mod", {}).get("break_chooser")
                if ab.get("zone", "bz") != "bz" or bc not in ("victim", "victim_always"):
                    continue
                if bc == "victim" and self.s.cards[src].controller != victim:
                    continue   # victim は被害者の場にある時だけ。victim_always（第794弾）はどちらの場でも
                if "if" in ab:
                    env = {"you": self.s.cards[src].controller, "self": self.s.ref(src)}
                    if not self._static_cond(ab["if"], env):
                        continue
                return victim
        return by

    def _shield_chooser_optional(self, victim: int) -> bool:
        """第784弾: break_chooser: victim_optional（「かわりに自分が選んでもよい」）があるか。"""
        for src in self.bz_tops(victim):
            for _, ab in self.abilities(src, "static"):
                if ab.get("zone", "bz") != "bz" or ab.get("mod", {}).get("break_chooser") != "victim_optional":
                    continue
                if "if" in ab:
                    env = {"you": self.s.cards[src].controller, "self": self.s.ref(src)}
                    if not self._static_cond(ab["if"], env):
                        continue
                return True
        return False

    def _ignored_ids(self, cid: int) -> set[str]:
        """id で指定して無視されている能力（「真上の▪️能力を無視する」など）。
        発生源は自身の常在型（条件つき含む）と、このクリーチャーに及ぶ継続的効果。"""
        s = self.s
        c = s.cards[cid]
        if c.zone != "bz":
            return set()
        k = ("ign_ids", c.defn, c.face)
        has = self._xcache.get(k)
        if has is None:   # 定義だけで決まる: この面に ignore_ids の常在型があるか
            has = self._xcache[k] = any(ab["kind"] == "static" and ab.get("mod", {}).get("ignore_ids")
                                        for ab in self.fdef(cid).abilities)
        if not has and not s.continuous:
            return set()
        out: set[str] = set()
        env_self = {"you": c.controller, "self": s.ref(cid)}
        for ab in self.fdef(cid).abilities:
            if ab["kind"] == "static" and ab.get("affects") == "self" and ab.get("zone", "bz") == c.zone \
                    and ab.get("mod", {}).get("ignore_ids") \
                    and ("if" not in ab or self._static_cond(ab["if"], env_self)):
                out.update(ab["mod"]["ignore_ids"])
        ref = s.ref(cid)
        for ce in s.continuous:
            if ce["mod"].get("ignore_ids") and self._ce_applies(ce, cid, ref):
                out.update(ce["mod"]["ignore_ids"])
        return out

    def _static_cond(self, cond, env) -> bool:
        """常在型能力の条件。条件の評価中にさらに別の常在型の条件を評価する入れ子では、カード数えを定義の特性で見る（互いの条件を参照し合って再帰しない）。"""
        self._in_static_cond += 1
        try:
            return self.eval_cond(cond, env)
        finally:
            self._in_static_cond -= 1

    def _affects_others(self, cid: int) -> bool:
        """この面が他のカードに及ぶ mod 付きの常在型能力を持つか（定義だけで決まるのでキャッシュする）。"""
        c = self.s.cards[cid]
        r = self._xcache.get((c.defn, c.face))      # 面の定義は (defn, face) で決まる。fdef の面オブジェクト生成を避ける
        if r is not None:
            return r
        d = self.fdef(cid)
        r = self._xcache.get(id(d))
        if r is None:
            r = self._xcache[id(d)] = any(
                ab["kind"] == "static" and "mod" in ab and ab.get("affects") != "self" for ab in d.abilities)
        self._xcache[(c.defn, c.face)] = r
        return r

    @contextlib.contextmanager
    def chars_scope(self):
        """状態を一切変更しない区間（選択肢の列挙など）で chars() の結果を使い回す。
        区間内で状態を書き換える処理を呼んではならない。DMSIM_CHECK=1 では使い回した値を毎回再計算と比べる。
        入れ子の評価中（_in_static_cond / _pw_busy）は値が変わるので使わない。区間の入れ子は外側が優先。"""
        if self._chcache is not None:
            yield
            return
        self._chcache = {}
        self._affc = None
        try:
            yield
        finally:
            self._chcache = None
            self._affc = None

    def chars(self, cid: int, face: int | None = None) -> dict:
        """特性の計算（chars_scope の間は同一状態の結果を使い回す）。返す辞書は呼び出し側が自由に書き換えてよい（コピーを返す）。"""
        cc = self._chcache
        if cc is None or self._in_static_cond or self._pw_busy:
            return self._chars_calc(cid, face)
        out = self.chars_ro(cid, face).copy()
        for k2 in _MUTABLE_CHARS:
            v = out.get(k2)
            if isinstance(v, (dict, list, set)):   # s_back のように文字列のこともある（第534弾）
                out[k2] = v.copy()
        return out

    def chars_ro(self, cid: int, face: int | None = None) -> dict:
        """chars() と同じ値を、書き換えない前提でコピーなしに返す（読み取り専用の呼び出し側向け。返した辞書を変更してはならない）。"""
        cc = self._chcache
        if cc is None or self._in_static_cond or self._pw_busy:
            return self._chars_calc(cid, face)
        k = (cid, face)
        r = cc.get(k)
        if r is None:
            r = cc[k] = self._chars_calc(cid, face)
        elif self.check:
            fresh = self._chars_calc(cid, face)
            assert fresh == r, f"chars cache stale: cid={cid} face={face}"
        return r

    def _aff_sources(self):
        """他のカードに mod を及ぼす常在型の発生源。(バトルゾーン, シールド) それぞれ [(発生源, 能力)]。
        chars_scope の間だけ使い回す（状態が変わらない区間）。入れ子の評価中や作成中は None（毎回その場で見る）。"""
        if self._chcache is None or self._in_static_cond or self._pw_busy or self._affc_building:
            return None
        if self._affc is None:
            self._affc_building = True
            try:
                cards = self.s.cards
                aff = self._affects_others
                bz = [(src, ab) for src in self.s.zones["bz"][0] if cards[src].top_of < 0 and aff(src)
                      for _, ab in self.abilities(src, "static")]
                sh = [(src, ab) for p in (0, 1) for src in self.s.zones["shield"][p] if aff(src)
                      for _, ab in self.abilities(src, "static")]
                self._affc = (bz, sh)
            finally:
                self._affc_building = False
        return self._affc

    def _threshold_power(self, cid: int) -> int:
        """条件アトム {power_ge: N} 用の「再帰しないパワー」: 印刷パワーに、適用範囲が合う常在型と
        継続的効果の power 修整（power_when 含む）を重ねた値。常在型の if は通常どおり評価するが、
        評価の連鎖がこのカード自身に戻ってきたら（_threshold_busy）印刷パワーだけを返すため、
        条件を評価している常在型自身の修整は数に入らない（＝「印刷パワー＋他の常在修整」）。
        {power_of: "self"} を常在型の if に書くと chars が再入して無限再帰する（ラウンド187で実証）のへの対処。"""
        if cid in self._threshold_busy:
            return self.fdef(cid).power
        self._threshold_busy.add(cid)
        try:
            c = self.s.cards[cid]
            d = self.fdef(cid)
            if c.zone == "bz" and c.seals:
                return d.power   # 封印されているクリーチャーはパワーも印刷どおり（chars と同じ扱い）
            p = d.power
            ref = self.s.ref(cid)
            env_self = {"you": c.controller, "self": ref}
            own = self.abilities(cid, "static")
            mods = [ab["mod"] for _, ab in own
                    if ab["kind"] == "static" and ab.get("affects") == "self" and ab.get("zone", "bz") == c.zone and "mod" in ab
                    and ("if" not in ab or self._static_cond(ab["if"], env_self))]
            cards = self.s.cards
            for src in self.s.zones["bz"][0]:   # _chars_calc と同じ集め方（バトルゾーン→シールドゾーン→継続的効果→付与キーワード）
                if cards[src].top_of >= 0 or not self._affects_others(src):
                    continue
                for _, ab in self.abilities(src, "static"):
                    aff = ab.get("affects", {})
                    if ab.get("zone", "bz") != "bz":
                        continue
                    if "mod" in ab and aff != "self" and (aff.get("zone", "bz") if isinstance(aff, dict) else "bz") in (c.zone, "any"):
                        env = {"you": self.s.cards[src].controller, "self": self.s.ref(src)}
                        if self._subject_match(aff, cid, env, None, base=True) and \
                                ("if" not in ab or self._static_cond(ab["if"], env)):
                            mods.append(ab["mod"])
            for zp in (0, 1):
                for src in self.s.zones["shield"][zp]:
                    if not self._affects_others(src):
                        continue
                    for _, ab in self.abilities(src, "static"):
                        aff = ab.get("affects", {})
                        if ab.get("zone") != "shield" or "mod" not in ab or aff == "self":
                            continue
                        if (aff.get("zone", "bz") if isinstance(aff, dict) else "bz") != c.zone:
                            continue
                        env = {"you": self.s.cards[src].controller, "self": self.s.ref(src)}
                        if self._subject_match(aff, cid, env, None, base=True) and \
                                ("if" not in ab or self._static_cond(ab["if"], env)):
                            mods.append(ab["mod"])
            mods += [{**ce["mod"], "power": ce["mod"].get("power", 0) + ce["double_power"].get(cid, 0)}
                     if "double_power" in ce else ce["mod"]
                     for ce in self.s.continuous if self._ce_applies(ce, cid, ref)]
            granted = set()
            for m in mods:
                granted.update(k for k in m.get("grant", []) if k not in self.fdef(cid).keywords)
            for kw in sorted(granted):
                mods += [ab["mod"] for ab in self.rules.keywords[kw]["abilities"]
                         if ab["kind"] == "static" and ab.get("affects") == "self" and "mod" in ab
                         and ab.get("zone", "bz") == c.zone]
            for m in mods:
                pw = m.get("power", 0)
                if isinstance(pw, dict):
                    p += pw["amount"] * (self.count_of(pw["count"], env_self) if "count" in pw else 1)
                else:
                    p += pw
                if "power_when" in m:
                    p += self._power_when(m["power_when"], ref, env_self)
            return p
        finally:
            self._threshold_busy.discard(cid)

    def _chars_calc(self, cid: int, face: int | None = None) -> dict:
        """特性の計算。複数の継続的効果は同時に適用する（608.1）。MTG のようなレイヤーはない。
        常在型能力の効果は固定されず常に範囲を見直す（608.3a）。解決で生成された効果は生成時の範囲に固定（110.2e）。
        許可・禁止（allow / deny）と breaks もここで集める。ルール側はキーワード名を見ない。"""
        c = self.s.cards[cid]
        d = self.fdef(cid, face)
        if face is None and c.zone == "bz" and c.seals:
            # 封印されているクリーチャーは無視される: 種族・タイプ・キーワードを持たず、能力も機能しない
            # （パワーは印刷どおり返し、パワー0の状況起因処理で破壊されないようにする）
            return {"power": d.power, "cost": d.cost, "civs": list(d.civs), "types": [], "races": [],
                    "keywords": set(), "name": d.name,
                    "names": [d.name] + ([c.extra_name] if c.extra_name and c.extra_name != d.name else []),
                    "allow": [], "deny": [], "require": [],
                    "breaks": 0, "break_opts": [], "breaks_add": 0, "pay_cost": d.cost, "sac_reduce": 0, "sac_gated": [],
                    "evo_reduce": 0, "evo_reduce_min": 0, "evo_gated": [],
                    "opt_reduce": None, "cost_may": [], "grant_tap_reduce": [], "no_leave": [], "cross_reduce": [], "must_be_attacked": False,
                    "must_be_attacked_first": False, "must_be_blocked": False, "must_be_chosen": False, "must_be_chosen_max_bundle": False, "negate_cost_reduction": False, "reveal_hand": False, "mana_producer": False, "enters_untapped": False, "grant_alt_cost": [], "ignore_effects_from": None, "must_attack_creature": False,
                    "must_attack_creature_first": False, "player_rush": False, "unblockable_vs_creatures": False,
                    "battle_indestructible": False, "battle_indestructible_blocking": False, "win_all_battles": False, "battle_by_cost": False, "ignore_no_leave": False, "ignore_deny": [], "galaxy_shield": None, "mugen_climb": None, "declared_cost_reduce": [], "grant_alt_cost": [], "ignore_effects_from": None, "crystal_soul": 0, "mana_number": None,
                    "ignore_cannot_attack": None,
                    "s_back": None}
        ch = {"power": d.power, "cost": d.cost, "civs": list(d.civs), "types": list(d.types),
              "races": list(d.races), "keywords": set(d.keywords), "name": d.name, "names": [d.name],
              "allow": [], "deny": [], "require": [], "breaks": 1, "break_opts": [], "breaks_add": 0, "pay_cost": d.cost, "sac_reduce": 0, "sac_gated": [], "evo_reduce": 0, "evo_reduce_min": 0, "evo_gated": [], "opt_reduce": None, "cost_may": [], "grant_tap_reduce": [], "no_leave": [], "cross_reduce": [], "must_be_attacked": False, "must_be_attacked_first": False,
              "must_be_blocked": False, "must_be_chosen": False, "must_be_chosen_max_bundle": False, "negate_cost_reduction": False, "reveal_hand": False, "mana_producer": False, "enters_untapped": False, "grant_alt_cost": [], "ignore_effects_from": None, "must_attack_creature": False, "must_attack_creature_first": False, "player_rush": False, "unblockable_vs_creatures": False,
              "battle_indestructible": False, "battle_indestructible_blocking": False, "battle_indestructible_filters": [], "win_all_battles": False, "battle_by_cost": False,
              "indestructible": False, "declared_cost_reduce": [], "grant_alt_cost": [], "ignore_effects_from": None, "crystal_soul": d.crystal_soul, "mana_number": None, "ignore_cannot_attack": None, "s_back": None}
        tkey = self._chars_template_key(cid, face, c, d)
        if tkey is not None:
            t = self._xcache.get(tkey)
            if t is not None:
                out = t.copy()
                for k2 in _MUTABLE_CHARS:
                    v = out.get(k2)
                    if v is not None:
                        out[k2] = v.copy()
                if self.check:
                    self._chars_busy.add(cid)
                    try:
                        fresh = self._chars_calc_body(cid, face, c, d, ch)
                    finally:
                        self._chars_busy.discard(cid)
                    assert fresh == out, f"chars template stale: cid={cid} {tkey}"
                return out
        self._chars_busy.add(cid)
        try:
            r = self._chars_calc_body(cid, face, c, d, ch)
        finally:
            self._chars_busy.discard(cid)
        if tkey is not None:
            t = r.copy()
            for k2 in _MUTABLE_CHARS:
                v = t.get(k2)
                if v is not None:
                    t[k2] = v.copy()
            self._xcache[tkey] = t
        return r

    def _chars_template_key(self, cid, face, c, d):
        """特性が定義とゾーンだけで決まる時の使い回しの鍵（状態をまたいで使える）。決まらない時は None。
        条件: 継続的効果が無い・他に及ぶ常在型の発生源が無い・この面に mod つきの常在型が無い・ACE／G・リンクでない。
        この時 mod は空で、特性は (定義, 面, ゾーン, 下にカードがあるか) で決まる。DMSIM_CHECK=1 では毎回計算と比べる。
        G・リンク360の追加名（extra_name）がある間も特性は状態で決まるので使わない
        （names リストを共有テンプレートへ汚染させないためでもある）。"""
        if self.s.continuous or c.link or c.extra_name:
            return None
        fd = self.fdef(cid, face)
        sk = ("static_mod", c.defn, c.face, face)
        has = self._xcache.get(sk)
        if has is None:
            def fixed(ab):   # 自分自身への、条件もゲートも数え上げも無い定数の mod（ブロッカー等のキーワードの常在型）
                if ab["kind"] != "static" or "mod" not in ab:
                    return True
                if ab.get("affects") != "self" or "if" in ab or any(ab.get(g) for g in ("sst", "stp", "dswitch", "sforce", "accel", "fort_e", "odrive")):
                    return False
                m = ab["mod"]
                if "power_when" in m or "cost_may" in m or "grant_tap_reduce" in m or "ignore" in m or "ignore_ids" in m or "ignore_cannot_attack" in m or "grant" in m:
                    return False
                if any(isinstance(m.get(k), dict) for k in ("power", "breaks", "breaks_add", "cost")):
                    return False
                return not any(isinstance(e, dict) and e.get("once") for e in m.get("allow", []))
            abs_ = list(fd.abilities) + list(self.rules.cards[c.defn].abilities)
            has = self._xcache[sk] = bool(getattr(d, "ace", False)) or not all(fixed(ab) for ab in abs_)
        if has:
            return None
        ig = self.rules.ignore_defs
        if ig and any(self.s.cards[o].defn in ig for o in self.s.zones["bz"][0]):
            return None
        asrc = self._aff_sources()
        if asrc is None:
            cards = self.s.cards
            aff = self._affects_others
            if any(cards[src].top_of < 0 and aff(src) for src in self.s.zones["bz"][0]) or \
                    any(aff(src) for p in (0, 1) for src in self.s.zones["shield"][p]):
                return None
        elif asrc[0] or asrc[1]:
            return None
        return ("chars_t", c.defn, c.face, face, c.zone, bool(c.under), bool(c.seals))

    def _chars_calc_body(self, cid: int, face: int | None, c, d, ch: dict) -> dict:
        """_chars_calc の本体（_chars_busy に cid を入れた状態で呼ぶ）。"""
        if (d.neo or d.grave_evo) and c.zone == "bz" and c.under and "evolution" not in ch["types"]:
            ch["types"].append("evolution")   # NEO進化・墓地進化: カードが下にあれば進化クリーチャーとして扱う
        if d.ace and "creature" not in ch["types"] and (c.zone != "bz" or self._ace_active(cid)):
            ch["types"].append("creature")   # ACEタマシード（第179弾）: バトルゾーンでは条件を満たす間だけクリーチャーとして扱う。他のゾーンでは「タマシード/クリーチャー」のカード（公式のカードタイプ）なので墓地・手札でもクリーチャー
        if face is None:
            cp = self._copy_of(cid)
            if cp is not None:   # 第896弾: コピー中はモデルの印刷特性が基本テンプレート（own statics の前に置き換える）
                ch["power"] = cp["power"]
                ch["cost"] = cp["cost"]
                ch["pay_cost"] = cp["cost"]
                ch["civs"] = list(cp["civs"])
                ch["types"] = list(cp["types"])
                ch["races"] = list(cp["races"])
                ch["keywords"] = set(cp["keywords"])
                ch["name"] = cp["name"]
                ch["names"] = [cp["name"]]
                ch["crystal_soul"] = cp["crystal_soul"]
        own = self.abilities(cid, "static") if face is None else list(enumerate(d.abilities))
        ref = self.s.ref(cid)
        env_self = {"you": c.controller, "self": ref}
        mods = [ab["mod"] for _, ab in own
                if ab["kind"] == "static" and ab.get("affects") == "self" and ab.get("zone", "bz") == c.zone and "mod" in ab
                and ("if" not in ab or self._static_cond(ab["if"], env_self))]   # 条件つきの常在型（例:「墓地が13枚より少なければ攻撃できない」）は常に見直す
        own_ign = None   # 第916弾: 自身の ignore_effects_from（他カードの常在型・継続的効果の除外用。own_ign が無ければ下の判定は短絡で素通りする）
        for m in mods:
            if isinstance(m, dict) and m.get("ignore_effects_from"):
                own_ign = m["ignore_effects_from"]
                break
        cards = self.s.cards
        aff_others = self._affects_others
        asrc = self._aff_sources()
        if asrc is not None:
            bz_list, sh_list = asrc
        else:
            bz_list = [(src, ab) for src in self.s.zones["bz"][0] if cards[src].top_of < 0 and aff_others(src)
                       for _, ab in self.abilities(src, "static")]
            sh_list = [(src, ab) for p in (0, 1) for src in self.s.zones["shield"][p] if aff_others(src)
                       for _, ab in self.abilities(src, "static")]
        for src, ab in bz_list:   # バトルゾーンの常在型能力（重ねたカードの下は除く）。affects.zone で他のゾーンのカードにも及ぶ
            aff = ab.get("affects", {})
            if ab.get("zone", "bz") != "bz":
                continue   # 別のゾーンで働く常在型（シールド・ゴーの静的など）は、バトルゾーンの発生源からは働かない
            if "mod" in ab and aff != "self" and (aff.get("zone", "bz") if isinstance(aff, dict) else "bz") in (c.zone, "any"):
                env = {"you": self.s.cards[src].controller, "self": self.s.ref(src)}
                if self._subject_match(aff, cid, env, None, base=True) and \
                        ("if" not in ab or self._static_cond(ab["if"], env)) and \
                        not (own_ign and self._ignores_effect_from(cid, src, own_ign)):
                    mods.append(ab["mod"])
        for src, ab in sh_list:   # シールドゾーンから働く常在型（G・城など。zone: shield を宣言した能力だけ）
            aff = ab.get("affects", {})
            if ab.get("zone") != "shield" or "mod" not in ab or aff == "self":
                continue
            if (aff.get("zone", "bz") if isinstance(aff, dict) else "bz") != c.zone:
                continue
            env = {"you": self.s.cards[src].controller, "self": self.s.ref(src)}
            if self._subject_match(aff, cid, env, None, base=True) and \
                    ("if" not in ab or self._static_cond(ab["if"], env)) and \
                    not (own_ign and self._ignores_effect_from(cid, src, own_ign)):
                mods.append(ab["mod"])
        mods += [{**ce["mod"], "power": ce["mod"].get("power", 0) + ce["double_power"].get(cid, 0)}
                 if "double_power" in ce else ce["mod"]
                 for ce in self.s.continuous
                 if self._ce_applies(ce, cid, ref) and not (own_ign and self._ignores_ce(cid, ce, own_ign))]
        granted = set()
        for m in mods:
            granted.update(k for k in m.get("grant", []) if k not in ch["keywords"])
        for kw in sorted(granted):   # 与えられたキーワードの常在型能力も働く（1段だけ）
            mods += [ab["mod"] for ab in self.rules.keywords[kw]["abilities"]
                     if ab["kind"] == "static" and ab.get("affects") == "self" and "mod" in ab
                     and ab.get("zone", "bz") == c.zone]
        # 常在型 mod.gain で得た常在型能力の mod（第244弾）: 持ち主自身に働く形
        # （affects 無し／"self"／{ref: self}）だけを集める。持ち主以外に及ぶ形は対象外
        for gab in self._gained_statics(cid, (bz_list, sh_list)):
            ga = gab.get("affects")
            if (ga is None or ga == "self" or ga == {"ref": "self"}) and "mod" in gab \
                    and gab.get("zone", "bz") == c.zone \
                    and ("if" not in gab or self._static_cond(gab["if"], env_self)):
                mods.append(gab["mod"])
        for ce in self.s.continuous:   # 継続的効果（modify）の gain で得た常在型も同様
            if "gain" not in (ce.get("mod") or {}) or not self._ce_applies(ce, cid, ref):
                continue
            for gab in ce["mod"]["gain"]:
                ga = gab.get("affects")
                if gab.get("kind") == "static" and "mod" in gab \
                        and (ga is None or ga == "self" or ga == {"ref": "self"}) \
                        and gab.get("zone", "bz") == c.zone \
                        and ("if" not in gab or self._static_cond(gab["if"], env_self)):
                    mods.append(gab["mod"])
        src_of = None   # 発生源つきで記録する mod（cost_may / 回数制限つき allow）の発生源マップ
        if any("cost_may" in m or "grant_tap_reduce" in m or any(isinstance(e, dict) and e.get("once") for e in m.get("allow", [])) for m in mods):
            src_of = {}
            for _, ab in own:
                if ab["kind"] == "static" and ab.get("affects") == "self" and ab.get("zone", "bz") == c.zone and "mod" in ab:
                    src_of[id(ab["mod"])] = cid
            for src in self.s.zones["bz"][0]:
                if cards[src].top_of >= 0 or not self._affects_others(src):
                    continue
                for _, ab in self.abilities(src, "static"):
                    if "mod" in ab:
                        src_of[id(ab["mod"])] = src
            for ce in self.s.continuous:   # 継続的効果（modify）の mod も発生源に帰属させる（第50弾）
                if ce.get("src") is not None:
                    src_of[id(ce["mod"])] = ce["src"]
        power_sets = []   # 「パワーをXにする」置換（第272弾）: 加算のすべてを上書きするため最後に適用する
        breaks_cap = None   # ブレイク数の上限（第336弾）: 適用される上限のうち最小のもの
        for m in mods:
            pw = m.get("power", 0)
            if isinstance(pw, dict):   # {amount, count}: 「〜ひとつにつき +N」
                ch["power"] += pw["amount"] * (self.count_of(pw["count"], env_self) if "count" in pw else 1)
            else:
                ch["power"] += pw
            if "power_set" in m:   # 第272弾: 「パワーを－∞にする」。複数あれば最小のものを採る
                power_sets.append(m["power_set"])
            if "power_when" in m:
                ch["power"] += self._power_when(m["power_when"], ref, env_self)
            ch["keywords"].update(m.get("grant", []))
            for e in m.get("allow", []):   # 回数制限つき許可は発生源を付けて記録する（選択肢側で使用済みを判定）
                ch["allow"].append({**e, "src": (src_of or {}).get(id(m), cid)}
                                    if isinstance(e, dict) and e.get("once") else e)
            ch["deny"] += m.get("deny", [])
            ch["require"] += m.get("require", [])
            _ica = m.get("ignore_cannot_attack")   # 「攻撃できない能力／効果を無効にする」（第765弾）。true は attack_player/attack_creature の禁止を両方、"player" はプレイヤー攻撃の禁止だけを permits で読み飛ばす。召喚酔いは _can_attack 側の判定なので対象外
            if _ica is True:
                ch["ignore_cannot_attack"] = "all"
            elif _ica == "player" and ch["ignore_cannot_attack"] != "all":
                ch["ignore_cannot_attack"] = "player"
            if "no_leave" in m:   # 「バトルゾーンを離れない」（第49弾）。true は無条件、辞書は例外の指定
                nl = m["no_leave"]
                ch["no_leave"].append({} if nl is True else dict(nl))
            if "cross_reduce" in m:   # クロスのコスト軽減（第241弾）。ギア側・ホスト側の両方から集める
                ch["cross_reduce"].append(dict(m["cross_reduce"]))
            _mba = m.get("must_be_attacked")
            if isinstance(_mba, dict):   # 「各ターン、相手のクリーチャーがはじめて攻撃するなら、可能ならこのクリーチャーを攻撃する」（第160弾）: そのクリーチャーの初回攻撃だけ攻撃先を制限する
                ch["must_be_attacked_first"] = True
            elif _mba:   # 「相手のクリーチャーが攻撃する時、可能ならこのクリーチャーを攻撃する」（第51弾）
                ch["must_be_attacked"] = True
            if m.get("must_be_blocked"):   # 「可能ならブロックされる」（第426弾）: 攻撃側の特性。ブロック宣言の強制は combat 側（phase 2）
                ch["must_be_blocked"] = True
            if m.get("unblockable_vs_creatures"):   # 「クリーチャーを攻撃するときブロックされない」（第428弾）: 攻撃側の特性。消費は combat 側（phase 2）
                ch["unblockable_vs_creatures"] = True
            if m.get("must_be_chosen"):   # 「相手が選ぶ時、可能ならこのクリーチャーを選ぶ」（第199弾）
                ch["must_be_chosen"] = True
            if m.get("first_be_chosen_protection"):
                ch["first_be_chosen_protection"] = True
            if m.get("abare_chain_second"):
                ch["abare_chain_second"] = True
            if m.get("must_be_chosen_max_bundle"):   # 第860弾: 束サイズ最大の選択強制
                ch["must_be_chosen_max_bundle"] = True
            if m.get("negate_cost_reduction"):   # 第865弾
                ch["negate_cost_reduction"] = True
            if m.get("reveal_hand"):   # 第872弾: 手札を表向きにしてプレイする
                ch["reveal_hand"] = True
            if m.get("mana_producer"):   # 第877弾: バトルゾーンにあればマナとしてタップできる
                ch["mana_producer"] = True
            if m.get("enters_untapped"):   # 第878弾: タップして出る時かわりにアンタップして出る
                ch["enters_untapped"] = True
            if m.get("grant_alt_cost"):   # 第882弾: 他カードへの代替コスト付与
                ch["grant_alt_cost"].append(m["grant_alt_cost"])
            if m.get("ignore_effects_from"):   # 第887弾: コストN以下の能力・呪文効果を無視
                ch["ignore_effects_from"] = m["ignore_effects_from"]
            if m.get("player_rush"):   # 出たターンにプレイヤーだけは攻撃できる（第261弾）
                ch["player_rush"] = True
            _mac = m.get("must_attack_creature")
            if isinstance(_mac, dict) and "filter" in _mac:
                pass   # 第787弾: フィルタ形は combat の _taunt_filter が直接見る
            elif isinstance(_mac, dict):   # 「可能ならクリーチャーを攻撃する」（第171弾）: そのクリーチャーの初回攻撃だけ、攻撃できるクリーチャーがいればプレイヤーを攻撃できない
                ch["must_attack_creature_first"] = True
            elif _mac:   # 常時: 攻撃できるクリーチャーがいればプレイヤーを攻撃できない
                ch["must_attack_creature"] = True
            if m.get("battle_indestructible") is True:   # 「バトル中、このクリーチャーは破壊されない」（第59弾）
                ch["battle_indestructible"] = True
            elif isinstance(m.get("battle_indestructible"), dict):   # 「〜とのバトル中、破壊されない」（第122弾）: 相手はバトル時に判定
                if m["battle_indestructible"].get("when") == "blocking":   # 「ブロック中、このクリーチャーは破壊されない」（第698弾）: ブロック状態はバトル時に判定
                    ch["battle_indestructible_blocking"] = True
                else:
                    ch["battle_indestructible_filters"].append(m["battle_indestructible"]["opponent_filter"])
            if m.get("win_all_battles"):   # 「このクリーチャーはすべてのバトルに勝つ」（第61弾）
                ch["win_all_battles"] = True
            if m.get("battle_by_cost"):   # 第815弾
                ch["battle_by_cost"] = True
            if m.get("ignore_no_leave"):   # 第816弾
                ch["ignore_no_leave"] = True
            if m.get("ignore_deny"):   # 第820弾
                ch["ignore_deny"] = list(m["ignore_deny"])
            if m.get("galaxy_shield"):   # 第822弾
                ch["galaxy_shield"] = m["galaxy_shield"]
            if m.get("mugen_climb"):   # 第914弾
                ch["mugen_climb"] = m["mugen_climb"]
            if m.get("declared_cost_reduce"):   # 第849弾
                ch["declared_cost_reduce"].append(m["declared_cost_reduce"])
            if m.get("indestructible"):   # 「破壊されない」（第127弾）
                ch["indestructible"] = True
            if m.get("crystal_soul"):   # 水晶ソウルの付与（第154弾）: 自前宣言と競合したら大きい方
                ch["crystal_soul"] = max(ch["crystal_soul"], m["crystal_soul"])
            if "s_back" in m:   # S・バックの付与（第534弾）: 印刷値（cdef の s_back）より優先する。重なったら後に現れたものを採る
                ch["s_back"] = m["s_back"]
            if "mana_number" in m:   # マナの数字の変更（第212弾）: 「Nにする」置換。重なったら大きい方を採る。0への置換もありうる（第236弾: 未設定は None で区別）
                cur = ch["mana_number"]
                ch["mana_number"] = m["mana_number"] if cur is None else max(cur, m["mana_number"])
            if "set_civs" in m:   # 第867弾: 文明置換
                ch["civs"] = list(m["set_civs"])
            for cv in m.get("add_civs", []):   # 文明追加（第62弾）
                if cv not in ch["civs"]:
                    ch["civs"].append(cv)
            if "races" in m:   # 第659弾: 種族置換（「〜はすべてドラゴンになる」）。add_races の追加より先に置き換える
                ch["races"] = list(m["races"])
            for tp in m.get("remove_types", []):   # 第824弾
                if tp in ch["types"]:
                    ch["types"].remove(tp)
            for tp in m.get("add_types", []):   # 第796弾: カードタイプ追加（「カードタイプにクリーチャーを追加する」）
                if tp not in ch["types"]:
                    ch["types"].append(tp)
            for r in m.get("add_races", []):   # 種族追加（「種族に〜を追加する」）
                if r not in ch["races"]:
                    ch["races"].append(r)
            for nm in m.get("add_names", []):   # 名前の追加（「名前は《〜》も持つ」。バンドC2 U97）。主名（name）は変えず、名前の集合（names）に足す
                if nm not in ch["names"]:
                    ch["names"].append(nm)
            if "breaks_add" in m:   # 「シールドをさらにN枚ブレイクする／N枚少なくブレイクする」相対指定（負値も可）。集約の最後に break_opts の各値へ加算する
                # 辞書形 {amount, count}（第170弾）: 「〜1枚につき、さらに1枚ブレイクする」（dmc59-006 型）
                ba = m["breaks_add"]
                if isinstance(ba, dict):
                    ch["breaks_add"] += ba["amount"] * self.count_of(ba["count"], env_self)
                else:
                    ch["breaks_add"] += ba
            if "breaks_max" in m:   # ブレイク数の上限（第336弾）: 「攻撃1回につきシールドをN枚しかブレイクできない」。集約の最後に適用する
                breaks_cap = m["breaks_max"] if breaks_cap is None else min(breaks_cap, m["breaks_max"])
            if "breaks" in m:   # ブレイカー能力ごとのブレイク数（509.2b）。使う能力は攻撃時に選ぶ（509.2c）
                b = m["breaks"]
                if isinstance(b, dict):   # dict 形式はすべて「base + 値」（base は既定1、第145弾）: {count} は base+数（クルー・ブレイカー、第130弾）、
                    # {amount, count} は base+係数×数（dmd10-008 型）、式形式 {civ_count: ...} は base+式の値（第79弾、dmc34-025 型）。
                    # バラエティ・ブレイカーは {distinct_cost_count: ..., base: 0} でちょうど種類数になる
                    v = b.get("amount", 1) * self.count_of(b["count"], env_self) if "count" in b else self.count_of(b, env_self)
                    n = b.get("base", 1) + v
                    ch["break_opts"].append(n)
                    ch["breaks"] = max(ch["breaks"], n)
                else:
                    ch["break_opts"].append(b)
                    ch["breaks"] = max(ch["breaks"], b)
            elif "breaks" not in m:
                ch["breaks"] = max(ch["breaks"], 1)
        for ce in self.s.continuous:     # ダイナモ: 発生源のクリーチャーのパワーと能力（常在型の許可・禁止・ブレイク数・キーワード）を加える
            src = ce.get("add_from")
            if src and src[0] != cid and self.s.alive(src) and src[0] not in self._adding and self._ce_applies(ce, cid, ref):
                self._adding.add(src[0])
                try:
                    sc = self.chars(src[0])
                finally:
                    self._adding.discard(src[0])
                ch["power"] += sc["power"]
                ch["keywords"].update(sc["keywords"])
                for k in ("allow", "deny", "require", "break_opts"):
                    ch[k] += sc[k]
                ch["no_leave"] += sc["no_leave"]
                ch["must_be_attacked"] = ch["must_be_attacked"] or sc["must_be_attacked"]
                ch["must_be_attacked_first"] = ch["must_be_attacked_first"] or sc.get("must_be_attacked_first", False)
                ch["must_be_blocked"] = ch["must_be_blocked"] or sc.get("must_be_blocked", False)
                ch["unblockable_vs_creatures"] = ch["unblockable_vs_creatures"] or sc.get("unblockable_vs_creatures", False)
                ch["must_attack_creature"] = ch["must_attack_creature"] or sc["must_attack_creature"]
                ch["must_attack_creature_first"] = ch["must_attack_creature_first"] or sc.get("must_attack_creature_first", False)
                ch["battle_indestructible"] = ch["battle_indestructible"] or sc["battle_indestructible"]
                ch["battle_indestructible_filters"] += sc.get("battle_indestructible_filters", [])
                ch["win_all_battles"] = ch["win_all_battles"] or sc["win_all_battles"]
                ch["indestructible"] = ch["indestructible"] or sc.get("indestructible", False)
                ch["breaks"] = max(ch["breaks"], sc["breaks"])
        if any("cost_may" in m for m in mods):   # 任意のコスト軽減（cost_may）の発生源を引く（once の使用記録用）
            for m in mods:
                if "cost_may" in m:
                    ch["cost_may"].append({**m["cost_may"], "src": (src_of or {}).get(id(m), cid)})
        if any("grant_tap_reduce" in m for m in mods):   # 第904弾: ハイパーエナジー付与の発生源を引く（once の使用記録用）
            for m in mods:
                if "grant_tap_reduce" in m:
                    ch["grant_tap_reduce"].append({**m["grant_tap_reduce"], "src": (src_of or {}).get(id(m), cid)})
        cost_min = 0
        for m in mods:      # 支払うコストの増減（コスト参照の cost は変えない: 「コスト5以下」はカードのコストで見る）
            if "cost" in m:
                cm = m["cost"]
                if isinstance(cm, dict):
                    n = self.count_of(cm["count"], env_self) if "count" in cm else 1
                    ch["pay_cost"] += cm["amount"] * n
                else:
                    ch["pay_cost"] += cm
            cost_min = max(cost_min, m.get("cost_min", 0))
            sr = m.get("sac_reduce", 0)
            if isinstance(sr, dict):   # dict 形: 合計には amount を入れる。{amount, for}（第292弾）の内訳だけ sac_gated へ。{amount, cost_min}（dmex01-042 の既存形）はゲート無しとして合計にだけ入る
                ch["sac_reduce"] += sr["amount"]
                if "for" in sr:
                    ch["sac_gated"].append([sr["amount"], sr["for"]])
            else:
                ch["sac_reduce"] += sr
            if "evo_reduce" in m:   # 第234弾: このカードから進化するクリーチャーへの軽減付与
                if "filter" in m["evo_reduce"]:   # 第505弾: 進化する側への条件つきは内訳を evo_gated へ（sac_gated と同型）
                    ch["evo_gated"].append([m["evo_reduce"]["amount"], m["evo_reduce"]["filter"],
                                             m["evo_reduce"].get("min", 0)])
                else:
                    ch["evo_reduce"] += m["evo_reduce"]["amount"]
                    ch["evo_reduce_min"] = max(ch["evo_reduce_min"], m["evo_reduce"].get("min", 0))
            if "opt_reduce" in m:
                ch["opt_reduce"] = m["opt_reduce"]
        _cset = [m["cost_set"] for m in mods if "cost_set" in m]   # 第837弾: 支払いコストの固定値置換（「かわりに8になる」）
        if _cset:
            ch["pay_cost"] = max(_cset)
        ch["pay_cost"] = max(cost_min, ch["pay_cost"])        # コストは0より小さくならない（既定）
        for m in mods:      # パワード・ブレイカー: 最終パワー N ごとに1つ多くブレイクする（ブレイカー能力の1つ）
            if m.get("breaks_per_power"):
                n = 1 + max(0, ch["power"]) // m["breaks_per_power"]
                ch["break_opts"].append(n)
                ch["breaks"] = max(ch["breaks"], n)
        _bmul = 1
        for m in mods:      # 第834弾: ブレイク数乗算
            if m.get("breaks_mul"):
                _bmul *= m["breaks_mul"]
        if _bmul != 1:
            if not ch["break_opts"]:
                ch["break_opts"] = [ch["breaks"]]
            ch["break_opts"] = [v * _bmul for v in ch["break_opts"]]
            ch["breaks"] = max(ch["break_opts"])
        if ch["breaks_add"]:   # 相対ブレイク（breaks_add）: max 合成の後に、使う能力の値すべて（能力が無い場合の既定1を含む）へ加算する。
            # 509.2c の選択肢も加算後の集合になる。0 未満にはならない。breaks_add が 0 のカードでは従来と完全一致する
            if not ch["break_opts"]:
                ch["break_opts"] = [ch["breaks"]]
            ch["break_opts"] = [max(0, v + ch["breaks_add"]) for v in ch["break_opts"]]
            ch["breaks"] = max(ch["break_opts"])
        # 第781弾: 「ブレイカー能力を無視する」（ignore_keywords: [breaker] の常在型が場にあれば、
        # ブレイカー族によるブレイク数を既定の1に戻す。breaks_add 等の相対加算は残す）
        if "creature" in ch["types"] and c.zone == "bz" and any(
                "breaker" in ab.get("mod", {}).get("ignore_keywords", [])
                for src in self.bz_tops() for _, ab in self.abilities(src, "static")):
            ch["break_opts"] = [max(0, 1 + ch["breaks_add"])]
            ch["breaks"] = ch["break_opts"][0]
            ch["keywords"] = {k for k in ch["keywords"] if "breaker" not in k}
        if breaks_cap is not None:   # ブレイク数の上限（第336弾）: max 合成と breaks_add の後に、使う能力の値すべてを上限で切り取る
            ch["break_opts"] = [min(v, breaks_cap) for v in ch["break_opts"]]
            ch["breaks"] = min(ch["breaks"], breaks_cap)
        if face is None and c.extra_name and c.extra_name not in ch["names"]:
            # G・リンク360の追加名: コピー・mod（add_names 含む）の適用後に、印刷名に加えて持つ
            ch["names"].append(c.extra_name)
        if c.link and c.zone == "bz" and not self._link_merging:   # G・リンク: グループ全員の特性を統合する
            members = [m for m in self.link_members(cid) if m != cid]
            if members:
                self._link_merging = True
                try:
                    parts = [self.chars(m) for m in members]
                finally:
                    self._link_merging = False
                for p in parts:
                    ch["power"] += p["power"]
                    ch["cost"] += p["cost"]
                    ch["pay_cost"] += p["pay_cost"]
                    ch["civs"] += [x for x in p["civs"] if x not in ch["civs"]]
                    ch["types"] += [x for x in p["types"] if x not in ch["types"]]
                    ch["races"] += [x for x in p["races"] if x not in ch["races"]]
                    ch["names"] += [x for x in p["names"] if x not in ch["names"]]   # 名前も和集合（代表が別中央でも追加名が見える。通常リンクにも効く）
                    ch["keywords"].update(p["keywords"])
                    ch["allow"] += p["allow"]
                    ch["deny"] += p["deny"]
                    ch["require"] += p["require"]
                    ch["no_leave"] += p["no_leave"]
                    ch["break_opts"] += p["break_opts"]
                    ch["breaks"] = max(ch["breaks"], p["breaks"])
                    ch["breaks_add"] = max(ch["breaks_add"], p["breaks_add"])   # リンク統合でも伝播させる（breaks と同じく max。メンバー側の break_opts は各メンバーの計算で加算済み）
                    ch["crystal_soul"] = max(ch["crystal_soul"], p["crystal_soul"])
                    ch["sac_reduce"] += p["sac_reduce"]
                    ch["sac_gated"] += p["sac_gated"]
                    ch["evo_gated"] += p["evo_gated"]
        if power_sets:   # 第272弾: パワー置換は加算・ダイナモ・リンク統合のすべてを上書きする
            ch["power"] = min(power_sets)
        ch["keywords"] = sorted(ch["keywords"])   # 状態（LKI）に入るので JSON にできる形で返す
        return ch

    def _dream_duplicate(self, cid: int) -> bool:
        """817.2: cid がドリーム・エレメントで、その持ち主のバトルゾーンに同名のドリーム・エレメントが既にあるか。
        既に複数ある状態は残る（817.3）ので、ここは「新しく出す」時の可否だけを決める。"""
        if "dream_creature" not in self.fdef(cid).types:
            return False
        s = self.s
        name = self.cdef(cid).name
        owner = s.cards[cid].owner
        for p in (0, 1):
            for x in self.bz_tops(p):
                if x != cid and s.cards[x].owner == owner and "dream_creature" in self.fdef(x).types \
                        and self.cdef(x).name == name:
                    return True
        return False

    def _permits_face(self, cid: int, action: str, face: int | None) -> bool:
        return self.permits(cid, action, face=face)

    def permits(self, cid: int, action: str, other: int | None = None, face: int | None = None,
                by_player: int | None = None) -> bool:
        """101.2:「できない」は「できる」に勝つ。禁止 → 許可 → 既定値の順に見る。
        other は相手側のカード（攻撃先・攻撃クリーチャー・ブロッカー）。要素の other フィルタはそれに当てる。"""
        if action == "enter_bz" and self._dream_duplicate(cid):
            return False   # 817.2: ドリーム・エレメントは、同名のドリーム・エレメントが自分のバトルゾーンにある間、出せない
        ch = self.chars_ro(cid, face)

        def hit(entries):
            for e in entries:
                if isinstance(e, str):
                    if e == action:
                        return True
                elif e["action"] == action and (other is None or self.filter_match(other, self._other_filter(e.get("other", {}), cid))) and self._only_ok(e, other) \
                        and ("by" not in e or (by_player is not None and (by_player != self.s.cards[cid].controller) == (e["by"] == "opp"))):   # 第769弾: by は行為の主体（持ち主から見た you/opp）
                    if "max_per_turn" in e:   # 第182弾（実行制限・回数型）: そのターンに count 種の出来事を
                        # max_per_turn 回以上していれば禁止。count 省略時は action 名を履歴 kind とする
                        kind = e.get("count", e["action"])
                        if self.s.turn_counters.get(f"hist:{kind}:{self.s.cards[cid].controller}", 0) >= e["max_per_turn"]:
                            return True
                    else:
                        return True
            return False
        if hit(ch["deny"]) and action not in (ch.get("ignore_deny") or []):   # 第820弾
            _ig = ch.get("ignore_cannot_attack")   # 第765弾: 「攻撃できない効果は無効になる」類は、その範囲では禁止が無かったことにする（101.2 の例外ではなく効果による無効化）
            if not (action in ("attack_player", "attack_creature")
                    and (_ig == "all" or (_ig == "player" and action == "attack_player"))):
                return False
        if hit(ch["allow"]):
            return True
        return self.rules.actions[action]["default"]

    def _only_ok(self, e, other) -> bool:
        """allow/deny 項目の only（第275弾・attack_specific_target）: 「選んだそのクリーチャー
        だけを攻撃できる」のように、許可・禁止を特定のカードだけに絞る。値の {var: 名前} は
        継続的効果の生成時に _bake_refs で参照の列へベイクされる。only が無い項目は常に対象を
        問わない。未ベイク（辞書のまま）・対象なし・対象が列に無ければ、その項目は当たらない。"""
        if not isinstance(e, dict) or "only" not in e:
            return True
        only = e["only"]
        if other is None or not isinstance(only, list):
            return False
        ref = list(self.s.ref(other))
        return any(isinstance(r, (list, tuple)) and list(r) == ref for r in only)

    def _other_filter(self, f: dict, cid: int) -> dict:
        """allow/deny の other フィルタ: 値が式なら許可側のカード（self）を基準に評価する（第126弾。candidates と同じ前評価）。"""
        if not any(isinstance(v, dict) for v in f.values()):
            return f
        env = {"you": self.s.cards[cid].controller, "self": self.s.ref(cid)}
        return {k: self.eval_expr(v, env) if isinstance(v, dict) else v for k, v in f.items()}

    def _duration(self, dur: str, env: dict) -> str:
        if dur == "until_next_own_turn_start":
            return f"until_turn_start:{env['you']}"
        if dur == "until_next_own_turn_end":   # 第276弾: 次の自分のターンの終わりまで
            return f"until_turn_end:{env['you']}:{self.s.turn}"
        if dur == "until_next_opp_turn_end":   # 第276弾: 次の相手のターンの終わりまで
            return f"until_turn_end:{1 - env['you']}:{self.s.turn}"
        return dur

    def _mark_key(self, name: str, scope: str, env: dict) -> str:
        """mark の印のキー合成（op mark と cond marked で共用。バンドB 基盤 mark-scope）。
        scope: turn（既定。turn_counters に名前そのまま）/ attack（その攻撃の中だけ。current_attack で修飾）/
        game（game_counters に名前＋プレイヤー番号。ターン開始で消えない。使用履歴はプレイヤーごとのもの
        なので、相手の使用で自分の印が立つことはない。第216弾）。of_self の接尾辞は op_mark 側で付ける。"""
        if scope == "attack":
            return f"{name}:atk{self.s.turn_counters.get('current_attack', 0)}"
        if scope == "game":
            return f"{name}:{env['you']}"
        return name

    def ask(self, t: dict, player: int, kind: str, options: list[dict], mn: int = 1, mx: int = 1, prompt: str = ""):
        """(answer, None) か (None, Decision) を返す。選択肢が一意なら決定を出さない。"""
        if "answer" in t:
            return t.pop("answer"), None
        if mn == mx == len(options) and kind != "order_cards":
            return list(range(len(options))), None
        if self.check:
            for o in options:
                check_shape(o, Option)
        return None, {"player": player, "kind": kind, "options": options, "min": mn, "max": mx, "prompt": prompt}

    def _push(self, *tasks):
        """引数の先頭から順に実行されるように積む。"""
        for t in reversed(tasks):
            self.s.tasks.append(t)

    def _pop(self, t):
        assert self.s.tasks[-1] is t
        self.s.tasks.pop()

    def note_public(self, kind: str, cid: int | None = None, viewers=None, *, player: int | None = None,
                    zone: str | None = None):
        """公開イベントを s.pub に追記する（公平探索が「誰が何を見たか」を信念に残すための記録）。
        kind: "reveal"（相手にも見せた）/ "look"（viewers だけが見た）/ "face_up"（表向きにした）/
              "shuffle"（player の zone を切り直した。それまでの位置の知識は無効）。
        viewers: 見たプレイヤーのリスト。None なら全員。cid があれば、その時点の gen・defn・zone・位置を記録する。"""
        s = self.s
        rec = {"n": len(s.pub), "turn": s.turn, "kind": kind,
               "viewers": [0, 1] if viewers is None else sorted(viewers)}
        if cid is not None:
            c = s.cards[cid]
            lst = s.zones[c.zone][0 if self.zshared(c.zone) else c.owner] if c.zone in s.zones else []
            rec.update(cid=cid, gen=c.gen, defn=c.defn, owner=c.owner, zone=c.zone,
                       idx=lst.index(cid) if cid in lst else -1)
        if player is not None:
            rec["player"] = player
        if zone is not None:
            rec["zone"] = zone
        s.pub.append(rec)

    def _shuffle(self, p: int, zone: str = "deck"):
        if zone == "deck" and any(not self.permits(c, "shuffle_deck") for c in self.s.zones["deck"][p]):
            return   # 第850弾: 山札の順序を変えられない
        self.note_public("shuffle", player=p, zone=zone)
        lst = self.mut_zlist(zone, p)   # clone と共有している並びを直接入れ替えると、探索の中の切り直しが元の局面の山札まで変える
        for i in range(len(lst) - 1, 0, -1):
            j = rng_below(self.s, i + 1)
            lst[i], lst[j] = lst[j], lst[i]

    def _raw_move(self, cid: int, to: str, position: str = "top", controller: int | None = None):
        """イベントを通さない移動（ゲーム準備用と、イベント適用の内部処理）。"""
        s = self.s
        c = s.mut_card(cid)
        frm = c.zone
        held_from = c.entered_from if frm == "hold" else ""
        if c.zone == "hold":
            s.hold.remove(cid)
        else:
            lst = self.mut_zlist(c.zone, c.controller if self.zshared(c.zone) else c.owner)
            if cid in lst:      # シールドの束の下のカードはゾーンの並びに入っていない（113.2）
                lst.remove(cid)
            if not (to == "deck" and c.zone == "deck"):   # 山札の中での並べ替え（見たカードを下に置く等）は山札から離れない
                self._note_deck(c)
        if c.link and to != "bz":                   # G・リンク: バトルゾーンを離れたらリンクから外れる
            self.unlink(cid)
        c.gen += 1                                  # 新しいオブジェクトになる（400.5）
        if to != "mana":
            c.face_down = False                     # 裏向きはマナゾーンにある間だけの状態（水晶武装）
        c.zone = to
        c.tapped = to == "mana" and len(self.cdef(cid).civs) > 1   # 多色カードはタップしてマナに置かれる（405.1）
        c.face_up = self.rules.zones[to]["public"]
        c.controller = c.owner if controller is None else controller
        c.entered_turn = s.turn if to == "bz" else -1
        c.entered_from = (held_from or frm) if to == "bz" else ""   # 保留を経由した札は保留の前のゾーン
        c.face = -1
        if to == "bz":
            s.seq += 1
            c.entered_seq = s.seq
            if self.cdef(cid).faces:
                c.face = 0          # ツインパクトはクリーチャー側としてバトルゾーンにある（810.4）
        if c.top_of >= 0:   # 下のカードだけが動く時は、上のカードの under から外す（メテオバーン等で下だけが離れる場合）
            t = s.mut_card(c.top_of)
            if cid in t.under:
                t.under.remove(cid)
        c.under, c.top_of = [], -1
        c.exlife_of = None                          # 一度離れたシールドは紐付けが外れる
        c.sforce_of = None                          # シールド・フォースの紐付けも同様
        c.fortifies = None                          # 城の要塞化先も同様（第178弾）
        c.no_untap_next = False                     # ゾーン移動で新しいオブジェクトになるので凍結の印も消える
        c.hyper = False                             # ハイパーモードも新しいオブジェクトでは解ける
        c.flipped = False                           # 裏返しも新しいオブジェクトでは表に戻る
        if to != "hand" and frm in ("hand", "hold"):
            c.strigger_off = False                  # S・トリガーの印は手札にある間だけ有効（手札を離れたら消える。バンドC2 U68）
            c.strigger_on = False
        c.sst = False                               # スーパー・S・トリガーの追加能力の印も消える
        c.stp = False                               # S・トリガー・プラスの印も消える
        c.odrive = False                            # O・ドライブの印も消える
        c.odrive_civs = []
        c.summon_tapped = []                        # フォートEの召喚時タップ記録も消える
        c.summon_fuel = []                          # 第189弾: 召喚時の支払い行動で選んだカードも消える
        c.stack_bases = []                          # 第231弾: 直接の進化元の記録も消える
        c.bazurenda = 0                             # バズレンダの追加支払い回数も消える
        c.vivid = False                             # ビビッドローの表向きも消える（引いたターンの記録 drawn_turn は残す）
        c.dswitched = False                         # Dスイッチの使用済みも消える（新しいオブジェクトとして出直したら再び使える。第151弾）
        c.extra_name = ""                           # G・リンク360の追加名も消える（離れて再出場したら選び直し）
        dest = self.mut_zlist(to, c.controller if self.zshared(to) else c.owner)
        if isinstance(position, dict) and "from_top" in position:   # 第772弾: 山札の上からN枚目に挿入
            dest.insert(min(position["from_top"] - 1, len(dest)), cid)
        elif position == "top" and self.rules.zones[to]["ordered"]:
            dest.insert(0, cid)
        else:
            dest.append(cid)

    def _to_hold(self, cid: int):
        """保留状態にする（409, 601.1b）。gen は変えない（まだ移動していない）。"""
        c = self.s.mut_card(cid)
        self.mut_zlist(c.zone, c.owner).remove(cid)
        self._note_deck(c)
        c.entered_from = c.zone   # 保留の前のゾーン（「墓地から出た」の照合用。バトルゾーンに出る時に使う）
        c.zone = "hold"
        self.s.hold.append(cid)

    def _note_deck(self, c: Card):
        """山札の最後の1枚が離れた瞬間を記録する。後で山札にカードが戻っても敗北は取り消されない（104.2b）。"""
        if c.zone == "deck" and not self.s.zones["deck"][c.owner] and c.owner not in self.s.deck_emptied:
            self.s.deck_emptied.append(c.owner)

    @staticmethod
    def _rel(who, env: dict) -> int:
        if isinstance(who, dict):   # {var: 名前}: choose_player（第192弾）が入れた相対指定を引く
            return Engine._rel(env["vars"][who["var"]], env)
        you = env["you"]
        return {"you": you, "opp": 1 - you}[who]
