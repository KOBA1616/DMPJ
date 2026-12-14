"""ターン構造（500〜512）、カードの実行（601）、マナ支払い（112.2a）。

ターンはステップの列（data/rules/turn.yaml）で、各ステップの処理は @step で登録する。
ターンが始まる時に state.step_mods（効果による「飛ばす」「もう一度行う」）を反映した列を作る。
"""
from __future__ import annotations

import itertools

from ..base.types import ActivateTask, CrossTask, HyperTask, PlayTask, TurnTask, UntapLimitTask
from .registry import STEPS, read_only, step, task


class TurnMixin:
    def turn_task(self) -> dict:
        return {"t": "turn", "steps": self._build_steps(self.s.active), "i": 0, "sub": 0, "cp": True}

    def _build_steps(self, p: int) -> list[str]:
        """このターンのステップ列。使った step_mod は turns を 1 減らし、0 になったら消す。"""
        out = []
        for name in self.rules.steps:
            mods = [m for m in self.s.step_mods if m["player"] == p and m["step"] == name]
            if any(m["mode"] == "skip" for m in mods):
                pass
            else:
                out.append(name)
                out += [name for m in mods if m["mode"] == "extra"]
            for m in mods:
                m["turns"] -= 1
        self.s.step_mods = [m for m in self.s.step_mods if m["turns"] > 0]
        return out

    def _step_done(self, t):
        t["i"] += 1
        t["sub"] = 0

    def _expire(self, duration: str):
        """期限の切れた継続的効果を消す。修整が切れてパワー0以下になったら、その場で破壊する（703.4c）。
        状況起因処理のタスクを積むので、呼んだ側はこの後に自分のタスクを積まないこと。"""
        n = len(self.s.continuous)
        self.s.continuous = [c for c in self.s.continuous if c["duration"] != duration]
        self.s.delayed = [d for d in self.s.delayed if d["duration"] != duration]
        if len(self.s.continuous) != n:
            self._sba()

    def _expire_turn_end(self):
        """第276弾: until_turn_end:{player}:{created} の期限切れ。「次の自分の／相手の
        ターンの終わりまで」は、そのプレイヤーの、生成ターンより後のターンの終了時に
        切れる（生成がそのプレイヤーのターン中なら次のそのプレイヤーのターン、相手の
        ターン中なら直後のそのプレイヤーのターン。追加ターンもそのプレイヤーの
        ターンとして数える）。_expire と同じく、呼んだ側はこの後に自分のタスクを
        積まないこと。"""
        s = self.s

        def live(e):
            d = e.get("duration") or ""
            if d.startswith("until_turn_end:"):
                _, p, c = d.split(":")
                return not (int(p) == s.active and s.turn > int(c))
            return True

        n = len(s.continuous)
        s.continuous = [c for c in s.continuous if live(c)]
        s.delayed = [d for d in s.delayed if live(d)]
        if len(s.continuous) != n:
            self._sba()

    def _distinct_hand_options(self, p, verb):
        """同じカード名の手札は区別しない（対称な選択肢の正規化）。"""
        seen, out = set(), []
        for cid in self.zlist("hand", p):
            dfn = self.s.cards[cid].defn
            if dfn not in seen:
                seen.add(dfn)
                out.append({"key": f"{verb}:{dfn}", "cid": cid, "name": self.cdef(cid).name})
        return out

    def _alt_step_cands(self, st, p, cid):
        """代替コストの do ステップの候補（第292弾で owner を honor するよう修正）。

        ステップは {zone, owner?, filter?, count, ...} の選択仕様で、owner は
        支払うプレイヤー基準（省略時は "you"＝支払う側）。bz は共有ゾーンの
        ため、従来は相手のカードまで候補に入り、相手のカードを破壊して
        代替コストを支払えてしまっていた（owner キーはデータに書かれて
        いたが、エンジンが読んでいなかった）。"""
        owner = st.get("owner", "you")
        op = p if owner == "you" else 1 - p
        return [c for c in self.zlist(st["zone"], p)
                if c != cid and self.s.cards[c].controller == op
                and self.filter_match(c, st.get("filter", {}))]

    def _play_options(self, p) -> list[dict]:
        """メインステップで実行できるカード。ツインパクトは面ごとに別の選択肢（810.3）。"""
        out = []
        for o in self._distinct_hand_options(p, "play"):
            cid = o["cid"]
            d = self.cdef(cid)
            for fi, f in ([(None, d)] if not d.faces else list(enumerate(d.faces))):
                if not self._can_play_face(cid, p, fi):
                    continue
                key = o["key"] if fi is None else f"{o['key']}:{fi}"
                opt = {"key": key, "cid": cid, "name": f.name}
                if fi is not None:
                    opt["face"] = fi
                out.append(opt)
            for fi, f in ([(None, d)] if not d.faces else list(enumerate(d.faces))):
                # G・ゼロ: コストを支払わずに召喚／唱える。従来はクリーチャーだけだったが、
                # 呪文も free_if で登録されている（dm23rp1-t10 等15枚）のに選択肢が出ず、
                # 無料で唱えられなかったため、呪文も同じ条件で :free を出す（第167弾）。
                # 下の cast_free 許可の分岐が重複を弾くので、キーは同じ :free でよい。
                if f.free_if and self.eval_cond(f.free_if, {"you": p, "self": self.s.ref(cid), "vars": {}}) \
                        and ((f.is_creature() and (self.permits(cid, "summon") or (f.is_tamaseed_creature() and self.permits(cid, "generate"))))
                             or ("spell" in f.types and self.permits(cid, "cast"))
                             or (f.is_permanent() and self.permits(cid, "generate"))):   # クロスギアの G・ゼロ（第224弾: クルト・アーム型。ジェネレートも無料になる）
                    opt = {"key": f"{o['key']}:free" if fi is None else f"{o['key']}:{fi}:free", "cid": cid,
                           "name": f.name, "free": True}   # G・ゼロ: コストを支払わずに召喚／唱える
                    if fi is not None:
                        opt["face"] = fi
                    out.append(opt)
            for fi, f in ([(None, d)] if not d.faces else list(enumerate(d.faces))):
                if "spell" in f.types and self.permits(cid, "cast") and self.permits(cid, "cast_free"):
                    fk = f"{o['key']}:free" if fi is None else f"{o['key']}:{fi}:free"
                    if all(x["key"] != fk for x in out):   # 無償詠唱（アカシック3など）: コストを支払わずに唱える選択肢
                        opt = {"key": fk, "cid": cid, "name": f.name, "free": True}
                        if fi is not None:
                            opt["face"] = fi
                        out.append(opt)
            for fi, f in ([(None, d)] if not d.faces else list(enumerate(d.faces))):
                # 第510弾: 常在の許可による手札からの無料召喚（allow {action: summon, free}）。
                # G・ゼロ（free_if）と同じ :free キーを使うので、重複はキーで弾く
                if f.is_creature() and self.permits(cid, "summon"):
                    grant = self._hand_summon_grant(cid)
                    if grant is None:
                        continue
                    fk = f"{o['key']}:free" if fi is None else f"{o['key']}:{fi}:free"
                    if all(x["key"] != fk for x in out):
                        opt = {"key": fk, "cid": cid, "name": f.name, "free": True, **grant}
                        if fi is not None:
                            opt["face"] = fi
                        out.append(opt)
            for fi, f in ([(None, d)] if not d.faces else list(enumerate(d.faces))):
                if f.neo and f.evolve_from and self._evo_sources(cid, p, fi):   # NEO進化: 重ねて出す選択肢
                    opt = {"key": f"{o['key']}:neo" if fi is None else f"{o['key']}:{fi}:neo", "cid": cid,
                           "name": f.name, "neo": True}
                    if fi is not None:
                        opt["face"] = fi
                    out.append(opt)
            for fi, f in ([(None, d)] if not d.faces else list(enumerate(d.faces))):
                if f.grave_evo and f.evolve_from and self._evo_sources(cid, p, fi):   # 墓地進化: 自分の墓地のクリーチャーの上に重ねて出す選択肢
                    opt = {"key": f"{o['key']}:gevo" if fi is None else f"{o['key']}:{fi}:gevo", "cid": cid,
                           "name": f.name, "grave_evo": True}
                    if fi is not None:
                        opt["face"] = fi
                    out.append(opt)
            for fi, f in ([(None, d)] if not d.faces else list(enumerate(d.faces))):
                ac = f.alt_cost   # 代替コスト: 別額を払う / 行動で払う（if があれば条件成立時のみ提示）
                if ac and ac.get("from_zone", "hand") != "hand":
                    continue   # 第864弾: 起点ゾーン限定（墓地等は別ループ）
                if ac:
                    if "if" in ac and not self.eval_cond(ac["if"], {"you": p, "self": self.s.ref(cid), "vars": {}}):
                        continue
                    # 第292弾: 混合形（cost＋do）では金額側と行動側の両方が
                    # 支払える時だけ提示する（従来は cost があれば do 側を
                    # 見ておらず、生贄不足でも提示され実行時に潰れていた）
                    ok = True
                    if "cost" in ac:
                        ok = bool(self._mana_choices(cid, p, fi, cost=ac["cost"], limit=1, civs=ac.get("civs")))
                    if ok and "do" in ac:
                        ok = all(sum(1 for c in self._alt_step_cands(st, p, cid)
                                     if not st.get("tap") or not self.s.cards[c].tapped) >= st["count"]
                                 for st in ac["do"])
                    if ok:
                        opt = {"key": f"{o['key']}:alt" if fi is None else f"{o['key']}:{fi}:alt",
                               "cid": cid, "name": f.name, "alt": True}
                        if fi is not None:
                            opt["face"] = fi
                        out.append(opt)
                vd = f.vividraw   # ビビッドロー: 表向きにしたカードは代替コストで実行できる
                if vd and self.s.cards[cid].vivid and self._mana_choices(cid, p, fi, cost=self._declared_cost(p, "vividraw", vd["cost"]), limit=1, civs=vd["civs"]):
                    opt = {"key": f"{o['key']}:vivid" if fi is None else f"{o['key']}:{fi}:vivid",
                           "cid": cid, "name": f.name, "vivid": True}
                    if fi is not None:
                        opt["face"] = fi
                    out.append(opt)
                gs = f.galaxy_shield or self.chars_ro(cid).get("galaxy_shield")   # ギャラクシールド（第822弾: 付与形）: 代替コストで表向きにシールド化する選択肢
                if gs and self._mana_choices(cid, p, fi, cost=gs["cost"], limit=1, civs=gs["civs"]):
                    opt = {"key": f"{o['key']}:gshield" if fi is None else f"{o['key']}:{fi}:gshield", "cid": cid,
                           "name": f.name, "gshield": True}
                    if fi is not None:
                        opt["face"] = fi
                    out.append(opt)
            for fi, f in ([(None, d)] if not d.faces else list(enumerate(d.faces))):
                ps = f.pandora_shift   # パンドラ・シフト: 代替コストで超次元ゾーンに置く選択肢（2026-12-15 解禁）
                if ps and self._mana_choices(cid, p, fi, cost=ps["cost"], limit=1, civs=ps["civs"]):
                    opt = {"key": f"{o['key']}:pandora" if fi is None else f"{o['key']}:{fi}:pandora", "cid": cid,
                           "name": f.name, "pandora": True}
                    if fi is not None:
                        opt["face"] = fi
                    out.append(opt)
                mc = f.mugen_climb or self.chars_ro(cid).get("mugen_climb")   # 第914弾: 付与形も見る（第822弾の galaxy_shield と同形）。ムゲンクライム: 自分のクリーチャーをタップし代替コストを払って手札/墓地から実行
                if mc and self._climb_ready(cid, p, fi, mc):
                    opt = {"key": f"{o['key']}:climb" if fi is None else f"{o['key']}:{fi}:climb", "cid": cid,
                           "name": f.name, "climb": True}
                    if fi is not None:
                        opt["face"] = fi
                    out.append(opt)
        seen_alt = set()   # 第864弾: alt_cost from_zone: graveyard（2026-12-15: hyper も）
        for cid in self.zlist("graveyard", p) + self.zlist("hyper", p):
            dn = self.s.cards[cid].defn
            if dn in seen_alt:
                continue
            d = self.cdef(cid)
            for fi, f in ([(None, d)] if not d.faces else list(enumerate(d.faces))):
                ac = f.alt_cost
                if not ac or ac.get("from_zone") not in ("graveyard", "hyper") or ac.get("from_zone") != self.s.cards[cid].zone:
                    continue
                if "if" in ac and not self.eval_cond(ac["if"], {"you": p, "self": self.s.ref(cid), "vars": {}}):
                    continue
                ok = True
                if "cost" in ac:
                    ok = bool(self._mana_choices(cid, p, fi, cost=ac["cost"], limit=1, civs=ac.get("civs")))
                if ok and "do" in ac:
                    ok = all(sum(1 for c in self._alt_step_cands(st, p, cid)
                                 if not st.get("tap") or not self.s.cards[c].tapped) >= st["count"]
                             for st in ac["do"])
                if ok:
                    seen_alt.add(dn)
                    opt = {"key": f"play:{dn}:alt" if fi is None else f"play:{dn}:{fi}:alt",
                           "cid": cid, "name": f.name, "alt": True}
                    if fi is not None:
                        opt["face"] = fi
                    out.append(opt)
        seen_mc = set()   # ムゲンクライム: 墓地からも実行できる
        for cid in self.zlist("graveyard", p):
            dn = self.s.cards[cid].defn
            if dn in seen_mc:
                continue
            d = self.cdef(cid)
            for fi, f in ([(None, d)] if not d.faces else list(enumerate(d.faces))):
                mc = f.mugen_climb or self.chars_ro(cid).get("mugen_climb")   # 第914弾: 付与形も見る
                if mc and self._climb_ready(cid, p, fi, mc):
                    seen_mc.add(dn)
                    opt = {"key": f"play:{dn}:climb" if fi is None else f"play:{dn}:{fi}:climb",
                           "cid": cid, "name": f.name, "climb": True}
                    if fi is not None:
                        opt["face"] = fi
                    out.append(opt)
        seen = set()   # アビスラッシュ等: 墓地から召喚できるカードも選択肢に出す
        for cid in self.zlist("graveyard", p):
            dn = self.s.cards[cid].defn
            if dn in seen:
                continue
            grant = self._grave_summon_grant(cid)
            if grant is None:
                continue
            seen.add(dn)
            d = self.cdef(cid)
            for fi, f in ([(None, d)] if not d.faces else list(enumerate(d.faces))):
                if self._can_play_face(cid, p, fi):
                    opt = {"key": f"play:{dn}:rush" if fi is None else f"play:{dn}:{fi}:rush",
                           "cid": cid, "name": f.name, "rush": True}
                    if "abyss_rush" not in d.keywords and "abyss_rush" in self.chars_ro(cid)["keywords"]:
                        opt["abyss"] = True   # 他の札から与えられたアビスラッシュ（墓地にある間だけの付与なので、出す前に記録する）
                    if grant.get("once_src") is not None:
                        opt["once_src"] = grant["once_src"]
                    if fi is not None:
                        opt["face"] = fi
                    out.append(opt)
        seen_f = set()   # フシギバース: 墓地から、自分のクリーチャー1体をマナに置いて差額で召喚
        for cid in self.zlist("graveyard", p):
            dn = self.s.cards[cid].defn
            if dn in seen_f:
                continue
            d = self.cdef(cid)
            for fi, f in ([(None, d)] if not d.faces else list(enumerate(d.faces))):
                fg = f.fushigi
                if not fg:
                    continue
                bases = [c for c in self.bz_tops(p) if not self.s.cards[c].tapped]
                if not bases:
                    continue
                cheapest = max(fg.get("min", 1), fg["cost"] - max(self.chars_ro(b)["cost"] for b in bases))
                if self._mana_choices(cid, p, fi, cost=cheapest, limit=1, civs=fg["civs"]):
                    seen_f.add(dn)
                    opt = {"key": f"play:{dn}:fushigi" if fi is None else f"play:{dn}:{fi}:fushigi",
                           "cid": cid, "name": f.name, "fushigi": True}
                    if fi is not None:
                        opt["face"] = fi
                    out.append(opt)
        seen_r = set()   # リサイクル（第172弾）: 墓地から代替コストで唱える。civs 省略時はカード自身の文明
        for cid in self.zlist("graveyard", p):
            dn = self.s.cards[cid].defn
            if dn in seen_r:
                continue
            d = self.cdef(cid)
            for fi, f in ([(None, d)] if not d.faces else list(enumerate(d.faces))):
                rc = f.recycle
                if not rc or "spell" not in f.types or not self.permits(cid, "cast"):
                    continue
                if self._mana_choices(cid, p, fi, cost=rc["cost"], limit=1, civs=rc.get("civs")):
                    seen_r.add(dn)
                    opt = {"key": f"play:{dn}:recycle" if fi is None else f"play:{dn}:{fi}:recycle",
                           "cid": cid, "name": f.name, "recycle": True}
                    if fi is not None:
                        opt["face"] = fi
                    out.append(opt)
        seen_g = set()   # 墓地から通常コストで唱える（第226弾）: 自身の grave_cast、または常在の許可（cast_from_graveyard）
        for cid in self.zlist("graveyard", p):
            dn = self.s.cards[cid].defn
            if dn in seen_g or dn in seen_r:
                continue
            d = self.cdef(cid)
            for fi, f in ([(None, d)] if not d.faces else list(enumerate(d.faces))):
                if "spell" not in f.types or not self.permits(cid, "cast"):
                    continue
                grant = {} if f.grave_cast else self._grave_cast_grant(cid)
                if grant is None:
                    continue
                if self._mana_choices(cid, p, fi, limit=1):
                    seen_g.add(dn)
                    opt = {"key": f"play:{dn}:grave" if fi is None else f"play:{dn}:{fi}:grave",
                           "cid": cid, "name": f.name, "grave_cast": True, **grant}
                    if fi is not None:
                        opt["face"] = fi
                    out.append(opt)
        seen_gg = set()   # 第789弾: 墓地からタマシード等を実行する（generate_from_graveyard 許可）
        for cid in self.zlist("graveyard", p):
            dn = self.s.cards[cid].defn
            if dn in seen_gg or not self.permits(cid, "generate_from_graveyard"):
                continue
            d = self.cdef(cid)
            for fi, f in ([(None, d)] if not d.faces else list(enumerate(d.faces))):
                if "spell" in f.types or "creature" in f.types:
                    continue
                if self._can_play_face(cid, p, fi):
                    seen_gg.add(dn)
                    opt = {"key": f"play:{dn}:ggrave" if fi is None else f"play:{dn}:{fi}:ggrave",
                           "cid": cid, "name": f.name}
                    if fi is not None:
                        opt["face"] = fi
                    out.append(opt)
        seen_gm = set()   # 第801弾: マナゾーンからタマシード等を実行する（generate_from_mana 許可）
        for cid in self.zlist("mana", p):
            dn = self.s.cards[cid].defn
            if dn in seen_gm or not self.permits(cid, "generate_from_mana"):
                continue
            d = self.cdef(cid)
            for fi, f in ([(None, d)] if not d.faces else list(enumerate(d.faces))):
                if "spell" in f.types or "creature" in f.types:
                    continue
                if self._can_play_face(cid, p, fi):
                    seen_gm.add(dn)
                    opt = {"key": f"play:{dn}:gmana" if fi is None else f"play:{dn}:{fi}:gmana",
                           "cid": cid, "name": f.name}
                    if fi is not None:
                        opt["face"] = fi
                    out.append(opt)
        seen_cm = set()   # 自分のマナゾーンから通常コストで唱える（第470弾）: 自身の mana_cast
        for cid in self.zlist("mana", p):
            dn = self.s.cards[cid].defn
            if dn in seen_cm:
                continue
            d = self.cdef(cid)
            for fi, f in ([(None, d)] if not d.faces else list(enumerate(d.faces))):
                if "spell" not in f.types or not (f.mana_cast or self.permits(cid, "cast_from_mana")) or not self.permits(cid, "cast"):
                    continue
                if self._mana_choices(cid, p, fi, limit=1):
                    seen_cm.add(dn)
                    opt = {"key": f"play:{dn}:mcast" if fi is None else f"play:{dn}:{fi}:mcast",
                           "cid": cid, "name": f.name, "mana_cast": True}
                    if fi is not None:
                        opt["face"] = fi
                    out.append(opt)
        seen_n = set()   # 輪廻∞（第267弾）: バトルゾーンにある自分のツインパクト・クリーチャーの呪文側を、置いたまま通常コストで唱える
        for cid in self.bz_tops(p):
            dn = self.s.cards[cid].defn
            if dn in seen_n:
                continue
            d = self.cdef(cid)
            if not d.faces or not d.faces[0].rinne:
                continue
            f = d.faces[1]
            if "spell" not in f.types or not self.permits(cid, "cast"):
                continue
            if self._mana_choices(cid, p, 1, limit=1):
                seen_n.add(dn)
                opt = {"key": f"play:{dn}:1:rinne", "cid": cid, "name": f.name, "face": 1, "rinne": True}
                out.append(opt)
        seen_m = set()   # マナゾーンから召喚できるカードも選択肢に出す（通常コスト）
        for cid in self.zlist("mana", p):
            dn = self.s.cards[cid].defn
            if dn in seen_m or not self.permits(cid, "summon_from_mana"):
                continue
            grant = self._mana_summon_grant(cid)
            if grant is None:   # 回数制限つき許可しかなく、使い切っている
                continue
            seen_m.add(dn)
            d = self.cdef(cid)
            for fi, f in ([(None, d)] if not d.faces else list(enumerate(d.faces))):
                if self._can_play_face(cid, p, fi):
                    opt = {"key": f"play:{dn}:msum" if fi is None else f"play:{dn}:{fi}:msum",
                           "cid": cid, "name": f.name, "rush": True}
                    if grant.get("once_src") is not None:
                        opt["once_src"] = grant["once_src"]
                    if grant.get("free"):
                        opt["free"] = True   # 第510弾: 許可側の条件で無料になる召喚（ディスタス等）
                    if fi is not None:
                        opt["face"] = fi
                    out.append(opt)
        seen_b = set()   # マナ爆誕（第191弾）: カード自身の能力で、自分のマナゾーンから固定コストで召喚できる
        for cid in self.zlist("mana", p):
            dn = self.s.cards[cid].defn
            if dn in seen_b or not self.permits(cid, "summon"):
                continue
            d = self.cdef(cid)
            for fi, f in ([(None, d)] if not d.faces else list(enumerate(d.faces))):
                mb = f.mana_bakutan
                if mb is None or "creature" not in f.types or "evolution" in f.types:
                    continue
                # コスト0はマナをタップしないので文明の要求も無い。それ以外はカード自身の文明を含む支払い
                if self._mana_choices(cid, p, fi, cost=mb, limit=1, civs=f.civs if mb > 0 else []):
                    seen_b.add(dn)
                    opt = {"key": f"play:{dn}:bakutan" if fi is None else f"play:{dn}:{fi}:bakutan",
                           "cid": cid, "name": f.name, "rush": True, "bakutan": True}
                    if fi is not None:
                        opt["face"] = fi
                    out.append(opt)
        seen_d = set()   # 山札の上から使う（第334弾）: 常在の許可（summon/cast/generate_from_deck_top）。一番上の1枚だけが対象
        for cid in self.zlist("deck", p)[:1]:
            dn = self.s.cards[cid].defn
            if dn in seen_d:
                continue
            d = self.cdef(cid)
            for fi, f in ([(None, d)] if not d.faces else list(enumerate(d.faces))):
                action = self._play_action(f, cid)
                grant = self._deck_top_grant(cid, f"{action}_from_deck_top")
                if grant is None:
                    continue
                if self._can_play_face(cid, p, fi):
                    seen_d.add(dn)
                    opt = {"key": f"play:{dn}:dtop" if fi is None else f"play:{dn}:{fi}:dtop",
                           "cid": cid, "name": f.name, "dtop": True}
                    if grant.get("once_src") is not None:
                        opt["once_src"] = grant["once_src"]
                    if fi is not None:
                        opt["face"] = fi
                    out.append(opt)
        seen_h = set()   # 超次元ゾーンから実行する（2026-12-15 解禁: summon/cast/generate_from_hyper 許可。通常コスト）
        for cid in self.zlist("hyper", p):
            dn = self.s.cards[cid].defn
            if dn in seen_h:
                continue
            d = self.cdef(cid)
            for fi, f in ([(None, d)] if not d.faces else list(enumerate(d.faces))):
                action = self._play_action(f, cid)
                grant = self._hyper_play_grant(cid, f"{action}_from_hyper")
                if grant is None:
                    continue
                if self._can_play_face(cid, p, fi):
                    seen_h.add(dn)
                    opt = {"key": f"play:{dn}:hyper" if fi is None else f"play:{dn}:{fi}:hyper",
                           "cid": cid, "name": f.name}
                    if grant.get("once_src") is not None:
                        opt["once_src"] = grant["once_src"]
                    if grant.get("free"):
                        opt["free"] = True
                    if fi is not None:
                        opt["face"] = fi
                    out.append(opt)
        lim = self._cast_limit(p)   # 第261弾: 呪文を唱える回数の制限に達していたら呪文の選択肢を出さない
        if lim is not None and self.s.turn_counters.get(f"casts:{p}", 0) >= lim:
            out = [o for o in out if "spell" not in self.cdef(o["cid"]).face(o.get("face")).types]
        elim = self._enter_limit(p)   # 第452弾: クリーチャーを出せる体数の制限に達していたらクリーチャーの選択肢を出さない
        if elim is not None and len(self.s.turn_counters.get(f"entered:{p}", [])) >= elim:
            out = [o for o in out if "creature" not in self.cdef(o["cid"]).face(o.get("face")).types]
        if not self._aura_hosts(p):   # オーラは付け先の自分のクリーチャーがいなければ実行できない
            out = [o for o in out if "aura" not in self.cdef(o["cid"]).face(o.get("face")).types]
        return out

    def _grave_summon_grant(self, cid) -> dict | None:
        """墓地から召喚する許可の状態。無制限なら {}、回数制限つき（ターン1回・未使用）なら {"once_src": 発生源}、
        許可が無い／使い切っていれば None。"""
        limited = None
        for e in self.chars_ro(cid)["allow"]:
            if isinstance(e, str):
                if e == "summon_from_graveyard":
                    return {}
            elif e.get("action") == "summon_from_graveyard":
                if not e.get("once"):
                    return {}
                if not self.s.turn_counters.get(f"summon_once:{e.get('src')}"):
                    limited = e.get("src")
        return {"once_src": limited} if limited is not None else None

    def _grave_cast_grant(self, cid) -> dict | None:
        """墓地から唱える許可の状態（第226弾。第37弾の墓地召喚版と同じ方式）。
        無制限なら {}、回数制限つき（ターン1回・未使用）なら {"once_src": 発生源}、
        許可が無い／使い切っていれば None。"""
        limited = None
        for e in self.chars_ro(cid)["allow"]:
            if isinstance(e, str):
                if e == "cast_from_graveyard":
                    return {}
            elif e.get("action") == "cast_from_graveyard":
                if not e.get("once"):
                    return {}
                if not self.s.turn_counters.get(f"cast_once:{e.get('src')}"):
                    limited = e.get("src")
        return {"once_src": limited} if limited is not None else None

    def _deck_top_grant(self, cid, action) -> dict | None:
        """山札の上から使う許可の状態（第334弾。第226弾の墓地版と同じ方式）。
        無制限なら {}、回数制限つき（ターン1回・未使用）なら {"once_src": 発生源}、
        許可が無い／使い切っていれば None。action は summon/cast/generate_from_deck_top。
        generate の once は消費する側の印が無いため、現状は summon/cast のみ使う。"""
        limited = None
        kind = action.split("_")[0]   # summon / cast / generate
        for e in self.chars_ro(cid)["allow"]:
            if isinstance(e, str):
                if e == action:
                    return {}
            elif e.get("action") == action:
                if not e.get("once"):
                    return {}
                if not self.s.turn_counters.get(f"{kind}_once:{e.get('src')}"):
                    limited = e.get("src")
        return {"once_src": limited} if limited is not None else None

    def _hyper_play_grant(self, cid, action) -> dict | None:
        """超次元ゾーンから実行する許可の状態（2026-12-15 解禁。第334弾の山札上版と同方式）。
        無制限なら {}、回数制限つき（ターン1回・未使用）なら {"once_src": 発生源}、
        許可が無い／使い切っていれば None。free 指定があれば "free": True も付く。"""
        kind = action.split("_")[0]   # summon / cast / generate
        limited = None
        free = False
        for e in self.chars_ro(cid)["allow"]:
            if isinstance(e, str):
                if e == action:
                    return {}
            elif e.get("action") == action:
                if not e.get("once"):
                    return {"free": True} if self._allow_free(e, cid) else {}
                if not self.s.turn_counters.get(f"{kind}_once:{e.get('src')}"):
                    limited = e.get("src")
                    free = free or self._allow_free(e, cid)
        if limited is None:
            return None
        g = {"once_src": limited}
        if free:
            g["free"] = True
        return g

    def _action_limit(self, p, kind) -> int | None:
        """プレイヤー p に今かかっている攻撃/ブロック回数の制限（第254弾。無ければ None）。

        s.action_limits の保留のうち、対象が p で kind（attack / block）の値を持つものの最小値。
        opp_next_turn の保留は、p 自身のターンにだけ効く。"""
        out = None
        for e in self.s.action_limits:
            if e["player"] != p or e.get(kind) is None:
                continue
            if e["until"] == "opp_next_turn" and self.s.active != p:
                continue
            out = e[kind] if out is None else min(out, e[kind])
        return out

    def _cast_limit(self, p) -> int | None:
        """プレイヤー p に今かかっている呪文を唱える回数の制限（第261弾。無ければ None）。

        相手のバトルゾーンにある cast_limit 常在型の最小値。both: true
        （第527弾。「プレイヤーは〜」型）の常在型は自陣営からも効く。"""
        out = None
        for src in self.bz_tops(1 - p):
            for _, ab in self.abilities(src, "static"):
                cl = ab.get("cast_limit")
                if cl is not None:
                    out = cl["count"] if out is None else min(out, cl["count"])
        for src in self.bz_tops(p):
            for _, ab in self.abilities(src, "static"):
                cl = ab.get("cast_limit")
                if cl is not None and cl.get("both"):
                    out = cl["count"] if out is None else min(out, cl["count"])
        return out

    def _enter_limit(self, p) -> int | None:
        """プレイヤー p に今かかっているクリーチャー出場体数の制限（第452弾。無ければ None）。

        相手のバトルゾーンにある enter_limit 常在型と、効果で保留された
        enter_limits（第453弾。applies_turn が今のターンに一致するもの）の
        最小値。both: true（第527弾。「プレイヤーは〜」型）の常在型は
        自陣営からも効く。対象カードの文面
        （「相手のターン中、相手は〜体までしか出せない」「相手は、自身のターンに
        1体しか〜出せない」）どおり、制限が効くのは p 自身のターンだけ。
        出場の数えは turn_counters の entered:{p}（このターンにバトルゾーンに
        出たクリーチャー全件。効果による出場も数える）。"""
        if self.s.active != p:
            return None
        out = None
        for src in self.bz_tops(1 - p):
            for _, ab in self.abilities(src, "static"):
                el = ab.get("enter_limit")
                if el is None:
                    continue
                if "if" in ab and not self.eval_cond(
                        ab["if"], {"you": self.s.cards[src].controller,
                                   "self": self.s.ref(src), "vars": {}}):
                    continue   # 条件つき enter_limit（第461弾）: 条件が成り立つ間だけ効く（_untap_caps の if 評価と同型）
                out = el["count"] if out is None else min(out, el["count"])
        for src in self.bz_tops(p):   # 第527弾: both: true（「プレイヤーは〜」型）は自陣営からも効く
            for _, ab in self.abilities(src, "static"):
                el = ab.get("enter_limit")
                if el is None or not el.get("both"):
                    continue
                if "if" in ab and not self.eval_cond(
                        ab["if"], {"you": self.s.cards[src].controller,
                                   "self": self.s.ref(src), "vars": {}}):
                    continue
                out = el["count"] if out is None else min(out, el["count"])
        for e in self.s.enter_limits:   # 第453弾: 効果で保留された出場制限（次の相手のターンだけ効く）
            if e["player"] == p and e.get("until") == "opp_next_turn" \
                    and self.s.turn == e["applies_turn"]:
                out = e["count"] if out is None else min(out, e["count"])
        return out

    def _untap_caps(self, a) -> dict:
        """プレイヤー a のこのターン開始時に効くアンタップ上限 {zone: count}（第227弾）。

        相手のバトルゾーンの常在 untap_limit（能力の if を発生源側で評価）と、
        効果で保留された s.untap_caps（ここで消費する）の最小値をゾーンごとに取る。"""
        caps: dict[str, int] = {}
        for c in self.bz_tops(1 - a):
            for _, ab in self.abilities(c, "static"):
                ul = ab.get("untap_limit")
                if not ul:
                    continue
                if "if" in ab and not self.eval_cond(
                        ab["if"], {"you": self.s.cards[c].controller,
                                   "self": self.s.ref(c), "vars": {}}):
                    continue
                z = ul["zone"]
                caps[z] = min(caps[z], ul["count"]) if z in caps else ul["count"]
        keep = []
        for e in self.s.untap_caps:
            if e["player"] == a:
                z = e["zone"]
                caps[z] = min(caps[z], e["count"]) if z in caps else e["count"]
            else:
                keep.append(e)
        self.s.untap_caps = keep
        return caps

    def _allow_free(self, e, cid) -> bool:
        """allow 項目の free 指定（第510弾）: true なら無条件に無料、辞書なら
        そのカードがフィルタに合う時だけ無料。"""
        fv = e.get("free")
        if fv is True:
            return True
        if isinstance(fv, dict):
            return self.filter_match(cid, fv)
        return False

    def _mana_summon_grant(self, cid) -> dict | None:
        """マナゾーンから召喚する許可の状態（第50弾。第37弾の墓地版と同じ方式）。
        無制限なら {}、回数制限つき（ターン1回・未使用）なら {"once_src": 発生源}、
        許可が無い／使い切っていれば None。無料になる場合は "free": True も付く（第510弾）。"""
        limited = None
        free = False
        for e in self.chars_ro(cid)["allow"]:
            if isinstance(e, str):
                if e == "summon_from_mana":
                    return {}
            elif e.get("action") == "summon_from_mana":
                if not e.get("once"):
                    return {"free": True} if self._allow_free(e, cid) else {}
                if not self.s.turn_counters.get(f"summon_once:{e.get('src')}"):
                    limited = e.get("src")
                    free = free or self._allow_free(e, cid)
        if limited is None:
            return None
        g = {"once_src": limited}
        if free:
            g["free"] = True
        return g

    def _hand_summon_grant(self, cid) -> dict | None:
        """手札からコストを支払わずに召喚する許可の状態（第510弾）。
        allow の {action: summon, free: ...} 項目だけを見る（通常の召喚は素の権利なので、
        free の付いていない項目は対象外）。無制限なら {}、回数制限つき（ターン1回・未使用）
        なら {"once_src": 発生源}、許可が無い／使い切っていれば None。"""
        limited = None
        for e in self.chars_ro(cid)["allow"]:
            if isinstance(e, str) or e.get("action") != "summon" or "free" not in e:
                continue
            if not self._allow_free(e, cid):
                continue
            if not e.get("once"):
                return {}
            if not self.s.turn_counters.get(f"summon_once:{e.get('src')}"):
                limited = e.get("src")
        return {"once_src": limited} if limited is not None else None

    def _climb_ready(self, cid, p, fi, mc) -> bool:
        """ムゲンクライムの前提: 代替コストが払えて、タップできる自分のクリーチャーが足りる。"""
        f = self.cdef(cid).face(fi)
        action = self._play_action(f, cid)
        if not self.permits(cid, action):
            return False
        pool = [c for c in self.bz_tops(p) if not self.s.cards[c].tapped
                and "creature" in self.chars_ro(c)["types"]]
        return len(pool) >= mc["tap"] and bool(self._mana_choices(cid, p, fi, cost=mc["cost"], limit=1, civs=mc["civs"]))

    def _cross_costs(self, g, host) -> list[int]:
        """クロスの支払いコストの候補（_mana_choices の cost 引数として返す値の列。第241弾）。
        ギア側の cross_reduce（host フィルタで対象を見る）とホスト側の cross_reduce
        （gear フィルタでギアを見る）を集める。may の項目は「最大N少なくしてもよい」で
        0..amount の任意の軽減を選べるので、達成可能な実コストの範囲をすべて返す。"""
        chg = self.chars_ro(g)
        chh = self.chars_ro(host)
        mand, opt, floor = 0, 0, 0
        alts = []
        for e in list(chg.get("cross_reduce", [])):
            if "host" in e and not self.filter_match(host, e["host"]):
                continue
            if "alt_cost" in e:
                alts.append(e["alt_cost"])   # 第869弾: 代替クロスコスト（通常と並ぶ選択肢）
            elif e.get("may"):
                opt += e["amount"]
            else:
                mand += e["amount"]
            floor = max(floor, e.get("min", 0))
        for e in list(chh.get("cross_reduce", [])):
            if "gear" in e and not self.filter_match(g, e["gear"]):
                continue
            if "alt_cost" in e:
                alts.append(e["alt_cost"])
            elif e.get("may"):
                opt += e["amount"]
            else:
                mand += e["amount"]
            floor = max(floor, e.get("min", 0))
        hi = chg["pay_cost"] - mand
        lo = max(floor, hi - opt)
        base = self.cdef(g).cost - chg["pay_cost"]
        return sorted({eff + base for eff in range(lo, hi + 1)} | {a + base for a in alts})

    def _cross_options(self, p) -> list[dict]:
        """メインステップに、バトルゾーンのクロスギアのマナコストをもう一度支払って自分のクリーチャーにクロスする（303.3b, 504.2）。
        すでにクロスしているクリーチャー自身にはクロスしなおせない（303.4a）。"""
        out = []
        for g in self.bz_tops(p):
            if "cross_gear" not in self.chars_ro(g)["types"]:
                continue
            cur = self.s.cards[g].crossed
            for c in self.bz_tops(p):
                if "creature" in self.chars_ro(c)["types"] and not (cur and cur == self.s.ref(c)):
                    if any(self._mana_choices(g, p, cost=cp, limit=1) for cp in self._cross_costs(g, c)):
                        out.append({"key": f"cross:{self.s.cards[g].defn}:{self.s.cards[c].defn}", "cid": g, "target": self.s.ref(c)})
                    # コストを支払わずにクロスできる許可（第195弾）: ギア側・クリーチャー側
                    # どちらの allow でもよい（other は相手側カードに当てる）
                    if self.permits(g, "cross_free", c) or self.permits(c, "cross_free", g):
                        out.append({"key": f"cross:{self.s.cards[g].defn}:{self.s.cards[c].defn}:free", "cid": g, "target": self.s.ref(c), "free": True})
        return out

    def _aura_hosts(self, p) -> list[int]:
        """オーラの付け先候補: 自分のバトルゾーンのクリーチャー（トップだけ）。"""
        return [c for c in self.bz_tops(p) if "creature" in self.chars_ro(c)["types"]]

    def _reveal_options(self, p: int) -> list[dict]:
        """ビビッドロー: このターンにドローして、まだ攻撃していないなら表向きにできる。"""
        s = self.s
        if s.turn_counters.get("attacked"):
            return []
        out = []
        for c in self.zlist("hand", p):
            card = s.cards[c]
            if card.vivid or card.drawn_turn != s.turn:
                continue
            if self.cdef(c).vividraw or any(f.vividraw for f in self.cdef(c).faces):
                out.append({"key": f"reveal:{card.defn}", "cid": c, "reveal": True})
        return out

    def _hyper_options(self, p: int) -> list[dict]:
        """ハイパー化: ハイパーモードでない自分のクリーチャーで、タップできる他の自分のクリーチャーがいるもの。
        OVERハイパー化（over_hyper）は他の自分のクリーチャー2体が必要（第764弾）。"""
        s = self.s
        out = []
        allies = [c for c in self.bz_tops(p) if not s.cards[c].tapped]
        for c in self.bz_tops(p):
            if self.is_hyper(c) or not (self.fdef(c).hyper or self.fdef(c).over_hyper):
                continue
            need = 2 if self.fdef(c).over_hyper else 1
            if sum(1 for a in allies if a != c) >= need:
                out.append({"key": f"hyper:{s.cards[c].defn}", "cid": c, "hyper_act": True})
        return out

    def _play_action(self, d, cid) -> str:
        """この面を手札などから出す時の動詞: 召喚 summon・実行 generate・唱える cast。
        タマシード/クリーチャーは召喚でも実行でも出せるので、実行が許されていれば実行、そうでなければ召喚で数える
        （どちらも許されない時は summon を返し、呼び出し側の permits が偽になる）。"""
        if d.is_tamaseed_creature():
            return "generate" if self.permits(cid, "generate") else "summon"
        return "summon" if d.is_creature() else "generate" if d.is_permanent() or d.is_castle() else "cast"

    def _can_play_face(self, cid, p, face) -> bool:
        d = self.cdef(cid).face(face)
        gtr = max([e["amount"] for e in self._grant_tap_reduce_avail(cid, face)] or [0])   # 第904弾: 付与されたハイパーエナジーの見積もり（may のため最大値）
        action = self._play_action(d, cid)
        if not self.permits(cid, action) or (d.is_creature() and not self.permits(cid, "enter_bz")):
            return False
        if action == "cast" and d.cast_if is not None and not self.eval_cond(d.cast_if, {"you": p, "self": self.s.ref(cid), "vars": {}}):
            return False   # 第689弾: cast_if（条件を満たす間だけ唱えられる。free_if と同形の門番）
        if d.additional_cost is not None and not self.candidates(d.additional_cost["select"], {"you": p, "self": self.s.ref(cid), "vars": {}}):
            return False   # 第848弾: 必須追加コストを支払えない時は実行候補に出さない
        if "evolution" in d.types and not d.s_max:   # S-MAX進化は進化元を必要としない（通常召喚として扱う）
            if d.deck_evolution:   # デッキ進化（第173弾）: 山札が空でなければ、めくりの結果にかかわらず召喚を試みられる
                if d.deck_evolution.get("stack_all"):   # デッキ進化GV（第293弾）: 上から count 枚すべてを重ねるので、山札が count 枚未満では出せない
                    if len(self.zlist("deck", p)) < d.deck_evolution.get("count", 1):
                        return False
                    n = d.deck_evolution.get("count", 1)
                elif not self.zlist("deck", p):
                    return False
                else:
                    n = 1
                cost = max(1, d.cost - n * d.cost_reduce_per_evo) if d.cost_reduce_per_evo else None   # 「コストは0以下にはならない」= 最低1
                return bool(self._mana_choices(cid, p, face, cost=self._opt_reduced(cid, face, d, self._sac_reduced(d, self._tap_reduced(d, p, cost, None, gtr), self._sac_pool(d, p, cid), cid)), limit=1))
            if isinstance(d.evolve_from, list):   # 進化V: フィルタごとに進化元が要る
                if not self._evo_v_ready(cid, p, face):
                    return False
                srcs = self._evo_sources(cid, p, face)
            else:
                srcs = self._evo_sources(cid, p, face)
                if len(srcs) < d.evolve_count:
                    return False
            if d.evolve_civs:   # 文明条件（第218弾）: 候補全体の文明で揃えられなければ出せない
                have = set()
                for c in srcs:
                    have |= set(self.chars_ro(c)["civs"])
                if not set(d.evolve_civs) <= have:
                    return False
            if d.evolve_total_cost_ge:   # コスト合計条件（第236弾）: 候補全体の合計が届かなければ出せない
                if sum(self.chars_ro(c)["cost"] for c in srcs) < d.evolve_total_cost_ge:
                    return False
            n = (min(len(srcs), d.evolve_max) if d.evolve_max else len(srcs)) if d.evolve_any else d.evolve_count           # 最も安い組合せで払えるか（112.2b）
            if d.soul_shift:   # ソウルシフト（第218弾∞／第274弾クラシック）: 実際に重ねる進化元の合計で判定
                if d.evolve_any:   # ∞: 候補全体を重ねられるので、その合計が最大軽減
                    red = sum(self.chars_ro(c)["cost"] for c in srcs)
                else:   # クラシック: 重ねる数（通常1体）ぶんを大きい順に見積もる。全候補の合計で見積もると単体進化で払えない額を提示してしまう
                    n_evo = len(d.evolve_from) if isinstance(d.evolve_from, list) else d.evolve_count
                    red = sum(sorted((self.chars_ro(c)["cost"] for c in srcs), reverse=True)[:max(1, n_evo)])
                cost = max(d.soul_shift["floor"], d.cost - red)
            else:
                cost = max(1, d.cost - n * d.cost_reduce_per_evo) if d.cost_reduce_per_evo else None   # 「コストは0以下にはならない」= 最低1
            return bool(self._mana_choices(cid, p, face, cost=self._opt_reduced(cid, face, d, self._evo_base_reduced(cid, face, d, self._sac_reduced(d, self._tap_reduced(d, p, cost, None, gtr), self._sac_pool(d, p, cid), cid), p)), limit=1))
        return bool(self._mana_choices(cid, p, face, cost=self._opt_reduced(cid, face, d, self._sac_reduced(d, self._tap_reduced(d, p, None, None, gtr), self._sac_pool(d, p, cid), cid)), limit=1))

    def _declared_cost(self, p, kind, cost):
        """第849弾: 自分のバトルゾーンの declared_cost_reduce（kind 一致）を宣言コストに適用する。"""
        amt = 0
        floor = 0
        for c in self.bz_tops(p):
            for dcr in self.chars_ro(c).get("declared_cost_reduce") or []:
                if dcr.get("kind") == kind:
                    amt += dcr["amount"]
                    floor = max(floor, dcr.get("min", 0))
        return max(floor, cost - amt) if amt else cost

    def _cost_reduction_negated(self, p) -> bool:
        return any(self.chars_ro(c).get("negate_cost_reduction") for c in self.bz_tops(1 - p))

    def _opt_reduced(self, cid, face, d, cost):
        """任意の軽減（opt_reduce / cost_may）をすべて使った場合の最安コスト（実行可能かの判定用）。"""
        base = d.cost if cost is None else cost
        if self._cost_reduction_negated(self.s.cards[cid].controller):
            return base   # 第865弾: 相手のコスト軽減無効
        o = self.chars_ro(cid, face)["opt_reduce"]
        if o:
            if o["amount"] == {"fuel_cost": True}:   # 第852弾: 燃料候補の最大コストで見積もる
                env = {"you": self.s.cards[cid].controller, "self": self.s.ref(cid)}
                do = o.get("do") or {}
                cands = [c for c in self.candidates(do["select"], env) if c != cid] if "select" in do else []
                base = max(o.get("floor", 0), base - max([self.chars_ro(c)["cost"] for c in cands], default=0))
            elif isinstance(o["amount"], dict):   # 第518弾: 軽減額が式（履歴連動）の場合は式の値そのものが軽減額
                env = {"you": self.s.cards[cid].controller, "self": self.s.ref(cid), "vars": {}}
                base = max(o.get("floor", 0), base - self.eval_expr(o["amount"], env))
            else:
                n = 1
                if o.get("do") and o.get("per"):   # 支払い時の行動1件につき軽減: 選べる最大数で見積もる
                    env = {"you": self.s.cards[cid].controller, "self": self.s.ref(cid)}
                    do = o["do"]
                    if "selects" in do:   # 第189弾: 複数の選択肢の合計で見積もる
                        n = sum(min(e.get("max", 99), len([c for c in self.candidates(e["select"], env) if c != cid]))
                                for e in do["selects"])
                    else:
                        n = min(do.get("max", 99), len([c for c in self.candidates(do["select"], env) if c != cid]))
                base = max(o.get("floor", 0), base - o["amount"] * n)
        cm = self._cost_may_avail(cid, face)
        if cm:
            base = max(max(e.get("min", 0) for e in cm), base - sum(e["amount"] for e in cm))
        return base if (o or cm) else cost

    def _opt_amount(self, o, fuel, env=None) -> int:
        """実際に得る軽減量: per なら支払い時の行動の件数 × amount。
        amount が式（第518弾）の場合は式の値そのもの。"""
        if o["amount"] == {"fuel_cost": True}:   # 第852弾: 捨てた燃料のコスト合計
            return sum(self.chars_ro(c)["cost"] for c in fuel)
        if isinstance(o["amount"], dict):
            return self.eval_expr(o["amount"], env or {})
        return o["amount"] * (len(fuel) if o.get("per") else 1)

    @read_only
    def _cost_may_avail(self, cid, face=None, via=None) -> list[dict]:
        """今使える任意のコスト軽減（mod cost_may）。once のものは発生源ごとにターン中1回まで。
        via 付き（第900弾）はその via での実行にだけ効く。via 無しは従来どおり印刷コストに効く。"""
        out = []
        if self._cost_reduction_negated(self.s.cards[cid].controller):
            return out
        for e in self.chars_ro(cid, face)["cost_may"]:
            if e.get("via") != via:
                continue
            if e.get("once") and self.s.turn_counters.get(f"cost_may:{e['src']}"):
                continue
            out.append(e)
        return out

    @read_only
    def _grant_tap_reduce_avail(self, cid, face=None) -> list[dict]:
        """今使えるハイパーエナジー付与（mod grant_tap_reduce）。once のものは発生源ごとにターン中1回まで（第904弾）。"""
        out = []
        if self._cost_reduction_negated(self.s.cards[cid].controller):
            return out
        for e in self.chars_ro(cid, face).get("grant_tap_reduce", []):
            if e.get("once") and self.s.turn_counters.get(f"grant_tap_reduce:{e['src']}"):
                continue
            out.append(e)
        return out

    def _sac_applicable(self, c, d, cid) -> int:
        """生贄 c が召喚先の面 d に対して与える軽減量。

        int 形（ササゲール、第201弾）はディスペクター召喚専用。dict 形
        {amount, for}（第292弾）は、召喚先の印刷特性が for フィルタに合う
        時だけ効く（for は召喚先の印刷特性に対して照合する。手札のカードの
        種族等は印刷どおりのため）。chars の sac_reduce は両形の合計で、
        dict 形の内訳は sac_gated に [amount, for] で入る。"""
        ch = self.chars_ro(c)
        gated = sum(a for a, _ in ch["sac_gated"])
        amt = 0
        if any("ディスペクター" in r for r in d.races):
            amt += ch["sac_reduce"] - gated   # int 形ぶん（従来のササゲール）
        if cid is not None and ch["sac_gated"]:
            printed = {"power": d.power, "cost": d.cost, "civs": d.civs, "types": d.types,
                       "races": d.races, "keywords": set(d.keywords), "name": d.name,
                       "names": [d.name]}
            for a, f in ch["sac_gated"]:
                if self.filter_match(cid, f, lki={"chars": printed}):
                    amt += a
        return amt

    def _sac_pool(self, d, p, cid=None) -> list[int]:
        """破壊してコストを減らせる自分のクリーチャー（ササゲール＋第292弾の対象フィルタ形）。"""
        return [c for c in self.bz_tops(p) if self._sac_applicable(c, d, cid) > 0]

    def _sac_reduced(self, d, cost, sacs, cid=None):
        if not sacs:
            return cost
        return max(0, (d.cost if cost is None else cost) - sum(self._sac_applicable(c, d, cid) for c in sacs))

    def _tap_pool(self, p) -> list[int]:
        return [c for c in self.bz_tops(p) if "creature" in self.chars_ro(c)["types"] and not self.s.cards[c].tapped]

    def _tap_reduced(self, d, p, cost, tapped, extra=0):
        """ハイパーエナジー: タップしたクリーチャー1体につきコストを減らす（床は0）。tapped=None は最大限タップした場合。
        extra（第904弾）: 付与されたハイパーエナジーの量。ハイパーエナジーはキーワード1つのため
        印刷 tap_reduce とは合算せず、大きい方を取る。"""
        tr = max(d.tap_reduce, extra)
        if tr <= 0:
            return cost
        n = len({self.chars_ro(c)["cost"] for c in self._tap_pool(p)}) if tapped is None else len(tapped)
        return max(0, (d.cost if cost is None else cost) - n * tr)

    def _evo_base_reduced(self, cid, face, d, cost, p, chosen=None):
        """第234弾: 進化元依存のコスト軽減。(a) 出すカード自身の宣言 evo_base_reduce:
        進化元が filter に合えば amount 軽減。(b) 進化元側の付与 mod evo_reduce:
        進化元の chars の合計ぶん軽減（床は付与側 min の最大）。
        chosen=None は候補全体からの見積り（進化元の必要数ぶん、大きい順に数える）。
        どちらも無ければ cost をそのまま返す（None の意味を保つ）。"""
        srcs = chosen if chosen is not None else self._evo_sources(cid, p, face)
        if not srcs:
            return cost
        out = d.cost if cost is None else cost
        applied = False
        eb = d.evo_base_reduce
        if eb and eb.get("per") == "base_cards":   # 第672弾: 進化元に含まれるカード1枚につき amount 軽減（進化元自身＋下のカードを数える）
            counts = []
            for c in srcs:
                if eb.get("filter") and not self.filter_match(c, eb["filter"],
                        env={"you": p, "self": self.s.ref(cid), "vars": {}}):
                    continue
                counts.append(1 + len(self.s.cards[c].under))
            if counts:
                if chosen is None:   # 見積り: 進化元の必要数ぶん、多い順に数える（evo_reduce と同型）
                    n = (min(len(srcs), d.evolve_max) if d.evolve_max else len(srcs)) if d.evolve_any else max(1, d.evolve_count)
                    counts = sorted(counts, reverse=True)[:n]
                out = max(eb.get("min", 0), out - eb["amount"] * sum(counts))
                applied = True
        elif eb and any(self.filter_match(c, eb.get("filter") or {},
                                        env={"you": p, "self": self.s.ref(cid), "vars": {}}) for c in srcs):
            out = max(eb.get("min", 0), out - eb["amount"])
            applied = True
        reds = sorted((self.chars_ro(c)["evo_reduce"] for c in srcs), reverse=True)
        mins = [self.chars_ro(c)["evo_reduce_min"] for c in srcs if self.chars_ro(c)["evo_reduce"]]
        if chosen is None:
            n = (min(len(srcs), d.evolve_max) if d.evolve_max else len(srcs)) if d.evolve_any else max(1, d.evolve_count)
            reds = reds[:n]
        red = sum(reds)
        if red:
            out = max(max(mins) if mins else 0, out - red)
            applied = True
        # 第505弾: 条件つきの付与（evo_gated）。進化する側のカードが filter に合う時だけ、その進化元の分を軽減する
        gated = []
        for c in srcs:
            for amount, gf, gmin in self.chars_ro(c).get("evo_gated", []):
                if self.filter_match(cid, gf, env={"you": p, "self": self.s.ref(cid), "vars": {}}):
                    gated.append((amount, gmin))
        if gated:
            amounts = sorted((a for a, _ in gated), reverse=True)
            if chosen is None:
                n = (min(len(srcs), d.evolve_max) if d.evolve_max else len(srcs)) if d.evolve_any else max(1, d.evolve_count)
                amounts = amounts[:n]
            gmin = max(g for _, g in gated)
            out = max(gmin, out - sum(amounts))
            applied = True
        return out if applied else cost

    def _evo_match(self, c, ef, evo=None) -> bool:
        """進化元フィルタへの一致。第232弾: 種族指定のあるフィルタには、evolve_base_any の
        許可を持つ進化元も一致する（「どんな種族の進化クリーチャーを置いてもよい」）。
        文明など種族以外の指定は許可では肩代わりしない。
        第273弾: 種族指定が race_has 形（{civs, race_has} の複合を含む）や any_of の枝に
        ある場合も肩代わりする。種族指定を取り除いた残りは通常どおり照合する。
        第304弾: 文明指定のあるフィルタには、evolve_civ_any の許可を持つ進化元も
        一致する（対の形。種族など文明以外の指定は肩代わりしない）。
        第903弾: evo（進化するカード）がある時は permits へ other として渡す。
        other 付きの許可（例: {races: [フェニックス]} にだけ効く進化許可）は、その
        other に合う進化にだけ効く。evo 無しは従来どおり（other 無しの許可は無条件に
        効き、other 付きの許可は絞り込み無しで効く＝後方互換）。"""
        # 第913弾: 参照つきフィルタ（souls_share_ref {ref: self} 等）には進化する
        # カード自身を env の self として渡す。evo 無しは従来どおり env 無し。
        env = {"self": self.s.ref(evo)} if evo is not None else None
        if self.filter_match(c, ef, env=env):
            return True
        if self.permits(c, "evolve_base_any", other=evo) and self._evo_race_waived(c, ef, env):
            return True
        return self.permits(c, "evolve_civ_any", other=evo) and self._evo_civ_waived(c, ef, env)

    def _evo_race_waived(self, c, ef, env=None) -> bool:
        """第273弾: ef の種族指定（races / race_has）を取り除いて c が一致するか。
        any_of は枝ごとに判定し、枝の外にあるキーも各枝へ合わせて見る。"""
        if "any_of" in ef:
            rest = {k: v for k, v in ef.items() if k != "any_of"}
            return any(isinstance(b, dict) and self._evo_race_waived(c, {**rest, **b}, env)
                       for b in ef["any_of"])
        if "races" not in ef and "race_has" not in ef:
            return False
        rest = {k: v for k, v in ef.items() if k not in ("races", "race_has")}
        return self.filter_match(c, rest, env=env)

    def _evo_civ_waived(self, c, ef, env=None) -> bool:
        """第304弾: ef の文明指定（civs / civs_all）を取り除いて c が一致するか。
        _evo_race_waived と対の形（レオパルド・グローリーソードの
        「このクロスギアに、好きな文明の進化クロスギアを置いてもよい」）。
        any_of は枝ごとに判定し、枝の外にあるキーも各枝へ合わせて見る。"""
        if "any_of" in ef:
            rest = {k: v for k, v in ef.items() if k != "any_of"}
            return any(isinstance(b, dict) and self._evo_civ_waived(c, {**rest, **b}, env)
                       for b in ef["any_of"])
        if "civs" not in ef and "civs_all" not in ef:
            return False
        rest = {k: v for k, v in ef.items() if k not in ("civs", "civs_all")}
        return self.filter_match(c, rest, env=env)

    @read_only
    def _evo_sources(self, cid, p, face=None) -> list[int]:
        """適正な進化元（801.1a）。evolve_zone（既定は自分のバトルゾーン）のクリーチャーで
        evolve_from を満たすもの（超無限墓地進化は自分の墓地から選ぶ）。"""
        f = self.cdef(cid).face(face)
        if isinstance(f.evolve_from, list):   # 進化V: どのフィルタか1つでも満たせば候補（選択は h_play がフィルタごとに進める）
            out = []
            for ef in f.evolve_from:
                pool = self._evo_filter_pool(cid, p, face, ef)
                for c in pool:
                    if c not in out and self._evo_match(c, {k: v for k, v in ef.items() if k != "zone"}, evo=cid):
                        out.append(c)
            return out
        ef = {k: v for k, v in (f.evolve_from or {}).items() if k != "zone"} or {}
        pool = self._evo_pool(cid, p, face)
        return [c for c in pool if self._evo_match(c, ef, evo=cid)]

    def _evo_for_gear(self, cid, face=None) -> bool:
        """第304弾: 進化する面がクロスギアか（進化クロスギア）。進化元は
        クリーチャーではなくクロスギアでなければならない。"""
        return "cross_gear" in self.cdef(cid).face(face).types

    def _evo_pool_zone(self, p, zone, exclude=None, for_gear=False) -> list[int]:
        """1ゾーンぶんの進化元プール（クリーチャーとして存在できるカードだけ）。
        シールドは束の下のカードを選べないので束のトップだけ（第293弾）。
        シールド進化の進化元は「カード」であってクリーチャーに限らないため、
        シールドだけはクリーチャー絞り込みをせず evolve_from フィルタに委ねる。
        第304弾: for_gear（進化クロスギア）の時はクロスギアだけが進化元になる
        （クリーチャーはギアの進化元にならない。クロス済みでなくてもよい）。"""
        if zone == "bz":
            pool = self.bz_tops(p)
        elif zone == "shield":
            out = [c for c in self.zlist("shield", p) if self.s.cards[c].top_of < 0 and c != exclude]
            if for_gear:
                out = [c for c in out if "cross_gear" in self.chars_ro(c)["types"]]
            return out
        else:
            pool = [c for c in self.zlist(zone, p) if c != exclude]   # 手札進化: 自分自身は進化元にしない
        if for_gear:
            return [c for c in pool if "cross_gear" in self.chars_ro(c)["types"]]
        return [c for c in pool if ("creature" in self.chars_ro(c)["types"] or self.permits(c, "evolve_base"))]

    def _evo_pool(self, cid, p, face=None) -> list[int]:
        f = self.cdef(cid).face(face)
        fg = self._evo_for_gear(cid, face)
        if f.evolve_zones:   # 超無限進化Ω（第218弾）: 複数ゾーンから進化元を探す
            pool = []
            for z in f.evolve_zones:
                pool += self._evo_pool_zone(p, z, exclude=cid, for_gear=fg)
            return list(dict.fromkeys(pool))
        return self._evo_pool_zone(p, f.evolve_zone, exclude=cid, for_gear=fg)

    def _evo_filter_pool(self, cid, p, face, ef) -> list[int]:
        """進化V のフィルタ1件ぶんのプール。第293弾: フィルタに zone があれば
        そのゾーンだけから探す（進化GV・Ω: 墓地・マナ・バトルゾーンから1体ずつ）。
        無ければ面の evolve_zone / evolve_zones のプール全体。"""
        z = ef.get("zone")
        if z:
            return self._evo_pool_zone(p, z, exclude=cid, for_gear=self._evo_for_gear(cid, face))
        return self._evo_pool(cid, p, face)

    def _evo_v_ready(self, cid, p, face=None) -> bool:
        """進化V: フィルタごとに別々の進化元が確保できるか（貪欲に照合）。"""
        f = self.cdef(cid).face(face)
        used = set()
        for ef in f.evolve_from:
            pool = self._evo_filter_pool(cid, p, face, ef)
            ef = {k: v for k, v in ef.items() if k != "zone"}
            hit = next((c for c in pool if c not in used and self._evo_match(c, ef, evo=cid)), None)
            if hit is None:
                return False
            used.add(hit)
        return True

    def _board_sig(self):
        """盤面の指紋（Phase 8 のキャッシュ鍵）。ゾーンの顔ぶれ・bz カードの状態・
        継続的効果の顔ぶれ・ターン/手番が変われば変わる。"""
        s = self.s
        zones = tuple(tuple(s.zones[z][p]) for z in ("bz", "mana", "graveyard", "hand", "shield", "deck")
                      for p in (0, 1))
        bz = tuple((c.defn, c.face, c.tapped, c.controller, c.top_of, len(c.under), bool(c.seals))
                   for c in (s.cards[i] for i in s.zones["bz"][0] + s.zones["bz"][1]))
        cont = tuple((ce.get("id"), bool((ce.get("mod") or {}).get("gain") or ce.get("add_from")))
                     for ce in s.continuous)
        return (zones, bz, cont, s.turn, s.active)

    def _mana_boost_sources(self, p):
        """_mana_choices の下準備（第212弾・第260弾）: 支払う側の bz にある常在型
        mana_boost（scope 適用前）と mana_all_civs の bz 発生源を集める。
        出すカードには依存しない（scope は呼び出し側で適用）ため盤面指紋で
        キャッシュし、check モードでは毎回フレッシュ計算と照合する。"""
        # _mb_defns / _mac_defns はルールだけに依存する集合で、_mana_choices が
        # 「用意済み」前提で参照する。キャッシュヒットで早期 return すると
        # このインスタンス（複製等）に用意されないままになるため、先に用意する。
        rc = self.rules.__dict__.get("_defn_sets")
        if rc is None:   # ルールだけに依存するので rules 側に1回だけ作る（複製のたびの全カード走査が律速だった）
            rc = {
                "mb": {dn for dn, cd in self.rules.cards.items()
                       if any(ab.get("mana_boost") for f in (cd.faces or [cd])
                              for ab in f.abilities if ab.get("kind") == "static")},
                "mac": {dn for dn, cd in self.rules.cards.items()
                        if any(ab.get("mana_all_civs") for f in (cd.faces or [cd])
                               for ab in f.abilities if ab.get("kind") == "static")}}
            try:
                self.rules._defn_sets = rc
            except AttributeError:
                pass
        mb_defns = self._mb_defns = rc["mb"]
        mac_defns = self._mac_defns = rc["mac"]
        key = ("mb_src", self._gtoken, p, self._board_sig())
        hit = self._xcache.get(key)
        if hit is not None and not self.check:
            return hit
        statics = []
        for src in self.s.zones["bz"][0]:
            sc = self.s.cards[src]
            if sc.controller != p or sc.top_of >= 0 or sc.defn not in mb_defns:
                continue
            for _, ab in self.abilities(src, "static"):
                mb = ab.get("mana_boost")
                if not mb:
                    continue
                if "if" in mb and not self.eval_cond(mb["if"], {"you": p, "self": self.s.ref(src)}):
                    continue
                statics.append(mb)
        mac_bz = []
        for src in self.s.zones["bz"][0]:
            sc = self.s.cards[src]
            if sc.controller != p or sc.top_of >= 0 or sc.defn not in mac_defns:
                continue
            for _, ab in self.abilities(src, "static"):
                if ab.get("mana_all_civs") is not None:
                    mac_bz.append((src, ab["mana_all_civs"]))
        out = (statics, mac_bz)
        if hit is not None:
            assert hit == out, "mb_src cache stale"
        if len(self._xcache) > 8192:
            self._xcache.clear()
        self._xcache[key] = out
        return out

    @read_only
    def _mana_choices(self, cid, p, face=None, cost: int | None = None, limit: int = 32, civs=None, raw_cost: bool = False, exclude=None) -> list[list[int]]:
        """支払いに使うマナの組（112.2a）。文明は1文明につき別々の1枚で満たし、マナの数値の合計がコストに一致。
        cost: 実行時に確定したコスト（進化元数の軽減など）。指定なければカード定義のコスト。
        civs: 必要な文明の上書き（代替コスト用）。
        raw_cost（第217弾）: カードを出すための支払いではない（逆転撃の後払い等）時に使う。
        コストの増減・水晶ソウル・出すカードの面ブースト・場の常在型ブーストは適用せず、
        金額と文明をそのまま数える。マナの数字そのものを変える mod mana_number は通常どおり効く。
        cid は支払いプールから外れるので、発生源はマナゾーンの外にある前提でアンカーに使う。

        マナの数字（第212弾）: 基本値は定義の mana（裏向きは水晶ソウルで置換）。常在型の mod mana_number が
        「Nにする」を置換し、出すカードの面 mana_boost（必須形）は置換、任意形とバトルゾーンの常在型
        mana_boost は「その値でもよい」の選択肢を足す。任意形があるカードは値の組ごとに分けて数える。"""
        d = self.cdef(cid).face(face)
        eff = d.cost if cost is None else cost
        ch = self.chars(cid, face)
        if not raw_cost:
            eff = max(0, eff + ch["pay_cost"] - d.cost)           # 継続的効果によるコストの増減（mod cost）
        if eff == 0 and (d.cost == 0 or not (civs if civs is not None else d.civs)):   # 呼び出し側が軽減済みの cost を渡すので、「元から0」は印刷コストで見る
            # 元からコスト0の札は支払い自体が無い（第292弾。koba 決定 2026-11-28）。
            # コスト軽減で0になった札は支払いなしにならず、文明の支払いが必要（112.2b）。文明なしの札は従来どおり支払いなし。
            return [[]]
        cs = 0 if raw_cost else ch.get("crystal_soul", 0)   # 水晶ソウル（第154弾）: このカードの支払いでは裏向きマナの数字が cs になる（置換。文明は得ない）
        untapped = [c for c in self.zlist("mana", p) if c != cid and c not in (exclude or ()) and not self.s.cards[c].tapped]
        untapped += [c for c in self.bz_tops(p) if c != cid and c not in (exclude or ()) and not self.s.cards[c].tapped and self.chars_ro(c).get("mana_producer")]   # 第877弾
        if not raw_cost and getattr(d, "pay_mana_filter", None):   # 第863弾: 支払いマナ限定
            untapped = [c for c in untapped if self.filter_match(c, d.pay_mana_filter, env={"you": p, "self": self.s.ref(cid)})]   # 実行するカード自身は支払いに使えない（第191弾: マナゾーンから出す時、自分をタップして払えてしまっていた）。exclude は進化元に確定したマナ等（第218弾Ω）
        # --- 第212弾: ブーストの発生源を集める ---
        fb = None if raw_cost else getattr(d, "mana_boost", None)   # 出すカード自身の宣言（この支払いだけ）
        if raw_cost:
            statics, mac_bz = [], []
        else:
            raw_statics, mac_bz = self._mana_boost_sources(p)   # Phase 8: 盤面指紋でキャッシュ
            statics = [mb for mb in raw_statics   # scope は出すカードで決まるのでここで適用
                       if not (mb.get("scope") == "spell" and "spell" not in d.types)]

        _chro: dict = {}   # Phase 8: この呼び出しの中では特性は変わらないので chars_ro を使い回す

        def chro(c):
            ch = _chro.get(c)
            if ch is None:
                ch = _chro[c] = self.chars_ro(c)
            return ch

        def values_of(c):
            """この支払いでのマナカード c の（基本値, 任意で選べる追加の値）。"""
            card = self.s.cards[c]
            v = cs if (cs and card.face_down) else self.rules.cards[card.defn].mana
            mn = chro(c).get("mana_number")
            if mn is not None:
                v = mn
            opts = set()
            if fb is not None and (not fb.get("filter") or self.filter_match(c, fb["filter"])):
                if fb.get("optional"):
                    opts.add(fb["value"])
                elif fb["value"] > v:
                    v = fb["value"]
            for mb in statics:
                if not mb.get("filter") or self.filter_match(c, mb["filter"]):
                    opts.update(mb.get("values") or [mb["value"]])
            opts.discard(v)
            return v, tuple(sorted(opts))

        # --- 第260弾: マナの全文明扱い（「すべての文明を持つかのようにタップしてもよい」）---
        mac_grants = list(mac_bz)   # (発生源 cid, mana_all_civs 辞書)。バトルゾーンの発生源は全マナに、マナ自身の発生源はそのカードだけに効く
        if not raw_cost:
            mac_defns = self._mac_defns   # _mana_boost_sources が用意済み
            for c in untapped:
                if self.s.cards[c].defn not in mac_defns:
                    continue
                fd = self.cdef(c).face(self.s.cards[c].face)   # マナゾーンのカード自身の常在は定義から直接読む（abilities() はマナ帯を対象にしない）
                for ab in fd.abilities:
                    if ab.get("kind") == "static" and ab.get("mana_all_civs") is not None:
                        mac_grants.append((c, ab["mana_all_civs"]))

        def all_civs_for(c):
            """この支払いでマナカード c が全文明扱いになるか（出したカードが for に合う発生源がある時）。"""
            for src, mac in mac_grants:
                if src != c and self.s.cards[src].zone != "bz":
                    continue
                if "for" in mac and not self.filter_match(cid, mac["for"]):
                    continue
                return True
            return False

        vals = {c: values_of(c) for c in untapped}
        if len(untapped) < len(civs if civs is not None else d.civs) or sum(max([v] + list(o)) for v, o in vals.values()) < eff:
            return []
        pools: list[dict] = []   # 同じ（定義・裏表・文明・値の組）のマナカードの山。値の選択肢ごとにクラスを分ける
        pindex: dict = {}
        for c in untapped:   # 裏向きマナは無色として別グループに分ける（水晶武装）。文明は特性（chars）で見る: 「マナゾーンにあるカードをすべての文明として扱う」等が効く（第123弾）
            civkey = () if self.s.cards[c].face_down else tuple(sorted(chro(c)["civs"]))
            if civkey and all_civs_for(c):   # 第260弾: 支払い時だけ全文明として扱う（任意形は選択肢が増えるだけなので常に有効化してよい）
                civkey = ("darkness", "fire", "light", "nature", "water")
            v, opts = vals[c]
            key = (self.s.cards[c].defn, self.s.cards[c].face_down, civkey, v, opts)
            pi = pindex.get(key)
            if pi is None:
                pi = pindex[key] = len(pools)
                pools.append({"cards": [], "civset": set(civkey), "values": (v,) + opts})
            pools[pi]["cards"].append(c)
        need = list(civs) if civs is not None else list(d.civs)
        classes = [(pi, v) for pi, pool in enumerate(pools) for v in pool["values"]]
        out: list[list[int]] = []

        def civ_ok(used):
            civsets = [pools[pi]["civset"] for pi, k in enumerate(used) for _ in range(k)]
            return any(all(need[j] in civsets[perm[j]] for j in range(len(need)))
                       for perm in itertools.permutations(range(len(civsets)), len(need)))

        def build(used):
            return [c for pi, k in enumerate(used) for c in pools[pi]["cards"][:k]]

        def dfs(i, used, total, zeros):
            if len(out) >= limit:
                return
            if i == len(classes):
                if total == eff and civ_ok(used):
                    out.append(build(used))
                return
            pi, val = classes[i]
            room = len(pools[pi]["cards"]) - used[pi]
            cap = min(room, len(need) - zeros) if val == 0 else min(room, (eff - total) // val)
            for k in range(cap, -1, -1):
                used[pi] += k
                dfs(i + 1, used, total + k * val, zeros + (k if val == 0 else 0))
                used[pi] -= k

        def floor_dfs(i, used, left):
            """112.2b: コストが文明の数を下回ったら文明の支払いを優先する（マナの数値の合計は問わない）。"""
            if len(out) >= limit:
                return
            if i == len(pools):
                if left == 0 and civ_ok(used):
                    out.append(build(used))
                return
            for k in range(min(len(pools[i]["cards"]), left), -1, -1):
                used[i] += k
                floor_dfs(i + 1, used, left - k)
                used[i] -= k

        if eff < len(need):
            floor_dfs(0, [0] * len(pools), len(need))
        else:
            dfs(0, [0] * len(pools), 0, 0)
        return out

    def play_task(self, cid, p, free, face=None, st=False) -> dict:
        t = {"t": "play", "cid": cid, "player": p, "free": free, "phase": "start", "gen": self.s.cards[cid].gen}
        if face is not None:
            t["face"] = face
        if st:
            t["st"] = True
        return t


@task("turn", TurnTask)
def h_turn(eng, t):
    s = eng.s
    if s.skip_rest:          # 「ターンの残りをとばす」: 残りのステップを行わずに次のターンへ（ターン終了時の誘発もなし）
        s.skip_rest = False
        t["i"] = len(t["steps"])
        eng._expire("end_of_turn")
        eng._expire_turn_end()
        return None          # 状況起因処理と待機中の効果を、このターンのうちに済ませる
    if t["i"] < len(t["steps"]):
        name = t["steps"][t["i"]]
        s.step = name
        return STEPS[name](eng, t)
    # 512 次のターンへ
    for c in list(s.hold):                              # 512.1 保留状態のカードは墓地へ（誘発なし）
        eng._raw_move(c, "graveyard")
    was_extra = bool(s.extra_turns)
    s.active = s.extra_turns.pop(0) if was_extra else 1 - s.active   # 500.5
    while s.active in s.skip_turns:   # 第917弾: 次のターンをとばす（op skip_turn が積んだ分をここで消費する）
        s.skip_turns.remove(s.active)
        was_extra = bool(s.extra_turns)
        s.active = s.extra_turns.pop(0) if was_extra else 1 - s.active
    s.extra_turn = was_extra   # 第263弾: このターンが追加ターンか（cond {extra_turn} の読み先）
    s.turn += 1
    if s.turn > eng.turn_limit:
        s.result = {"winner": None, "reason": "turn_limit", "turn": s.turn}
    t.update(steps=eng._build_steps(s.active), i=0, sub=0)
    return None


@step("start")
def st_start(eng, t):                                   # 501
    s = eng.s
    for c in eng.zlist("bz", s.active):                 # ハイパーモードは次の自分のターンのはじめまで（文字通り。bz は共有ゾーンなので、そのターンのプレイヤーがコントロールするカードだけを戻す。相手ターンに解放されても自分のターンのはじめに戻る）
        if s.cards[c].controller == s.active:
            s.mut_card(c).hyper = False
    a = s.active
    s.steps_this_turn = 0
    s.prev_counters = dict(s.turn_counters)   # 前のターンの履歴を退避する（{prev_shield_added} の読み先。バンドB U18）
    s.turn_counters = {}
    n = len(s.continuous)
    s.continuous = [c for c in s.continuous if c["duration"] != f"until_turn_start:{a}"]
    s.delayed = [d for d in s.delayed if d["duration"] != f"until_turn_start:{a}"]
    s.action_limits = [e for e in s.action_limits if not (   # 攻撃/ブロック制限の期限（第254弾）
        (e["until"] == "caster_next_turn_start" and e["caster"] == a and s.turn > e["created"])
        or (e["until"] == "opp_next_turn" and s.turn > e["created"] + 1))]
    s.enter_limits = [e for e in s.enter_limits if not (   # 出場制限の保留の期限（第453弾）
        e["until"] == "opp_next_turn" and s.turn > e["applies_turn"])]
    cands = [c for c in eng.bz_tops(a) if s.cards[c].tapped and eng.permits(c, "untap_at_start") and eng.abilities(c, "silent")]
    skill = []
    if cands:                          # 501.1a サイレントスキル: アンタップしないことを選び、かわりに能力を使ってもよい
        ans, d = eng.ask(t, a, "choose_cards", [eng._card_option(c) for c in cands], 0, len(cands))
        if d:
            return d
        skill = [cands[i] for i in ans]
    frozen = [c for c in eng.bz_tops(a) + eng.zlist("mana", a) if s.cards[c].no_untap_next]
    for c in frozen:                       # フリーズ等: 印を消費してこの回のアンタップをしない
        s.mut_card(c).no_untap_next = False
    bz_c = [c for c in eng.bz_tops(a)
            if s.cards[c].tapped and eng.permits(c, "untap_at_start") and c not in skill and c not in frozen]
    mana_c = [c for c in eng.zlist("mana", a)
              if s.cards[c].tapped and eng.permits(c, "untap_at_start") and c not in skill and c not in frozen]
    caps = eng._untap_caps(a)   # アンタップ制限（第227弾）: サイレントスキルの諮問を過ぎてから消費する
    eng._step_done(t)
    # ターン起因処理（同時にアンタップ, 702.3a）→ サイレントスキルの解決（他のカードのアンタップの後, 501.1a）→「ターンのはじめに」の誘発（501.2）
    effects = [eng._child(ab["effect"], {"you": a, "self": s.ref(c), "vars": {}}) for c in skill for _, ab in eng.abilities(c, "silent")]
    if any(z in caps and len(lst) > caps[z] for z, lst in (("bz", bz_c), ("mana", mana_c))):
        # 上限が候補数より小さいゾーンがある: アンタップするカードの選択を専用タスクに委ねる
        eng._push({"t": "untap_limit", "player": a, "caps": caps, "bz": bz_c, "mana": mana_c},
                  *effects, eng.ev_task({"ev": "turn_start", "player": a}))
    else:
        untap = [{"ev": "untap", "subject": s.ref(c)} for c in bz_c + mana_c]
        eng._push(*([eng.ev_task(untap)] if untap else []), *effects, eng.ev_task({"ev": "turn_start", "player": a}))
    if len(s.continuous) != n:
        eng._sba()           # 期限切れでパワー0以下になったものを先に破壊（703.1）


@step("draw")
def st_draw(eng, t):                                    # 502
    s = eng.s
    eng._step_done(t)
    if not (s.turn == 1 and s.active == s.first_player):   # 500.6
        eng._push(eng.ev_task({"ev": "draw", "player": s.active, "turn_draw": True}))


@step("charge")
def st_charge(eng, t):                                  # 503
    s = eng.s
    a = s.active
    # 第785弾: マナチャージ禁止（手札のカードが mana_charge を deny されていれば置けない）
    _hand = eng.zlist("hand", a)
    opts = (eng._distinct_hand_options(a, "charge")
            if not _hand or any(eng.permits(c, "mana_charge") for c in _hand) else []) + [{"key": "pass"}]
    ans, d = eng.ask(t, a, "charge", opts)
    if d:
        return d
    eng._step_done(t)
    o = opts[ans[0]]
    if o["key"] != "pass":
        eng._push(eng.ev_task({"ev": "move", "subject": s.ref(o["cid"]), "to": "mana", "reason": "charge"}))


@step("main")
def st_main(eng, t):                                    # 504
    a = eng.s.active
    with eng.chars_scope():   # 選択肢の列挙は読み取りだけなので、同じ状態での chars() の重複計算を省く
        opts = eng._play_options(a) + eng._cross_options(a) + eng._hyper_options(a) + eng._reveal_options(a) + [{"key": "pass"}]
    ans, d = eng.ask(t, a, "main", opts)
    if d:
        return d
    o = opts[ans[0]]
    if o["key"] == "pass":
        eng._step_done(t)
    elif o.get("reveal"):   # ビビッドロー: 表向きにする（ステップは終わらない）
        eng.s.mut_card(o["cid"]).vivid = True
    elif o.get("hyper_act"):
        eng._push({"t": "hyper", "cid": o["cid"], "player": a})
    elif o["key"].startswith("cross:"):
        eng._push({"t": "cross", "gear": eng.s.ref(o["cid"]), "target": o["target"], "player": a,
                   **({"free": True} if o.get("free") else {})})
    else:
        task = eng.play_task(o["cid"], a, o.get("free", False), o.get("face"))
        if o.get("rush"):
            task["rush"] = True
            if o.get("abyss"):
                task["abyss"] = True
        if o.get("once_src") is not None:
            task["once_src"] = o["once_src"]
        if o.get("gshield"):
            fd = eng.cdef(o["cid"]).face(o.get("face"))
            task["to_shield"] = True
            task["cost_override"] = fd.galaxy_shield["cost"]
            task["cost_civs"] = fd.galaxy_shield["civs"]
        if o.get("pandora"):
            fd = eng.cdef(o["cid"]).face(o.get("face"))
            task["to_hyper"] = True
            task["cost_override"] = fd.pandora_shift["cost"]
            task["cost_civs"] = fd.pandora_shift["civs"]
        if o.get("climb"):
            fd = eng.cdef(o["cid"]).face(o.get("face"))
            mc = fd.mugen_climb or eng.chars_ro(o["cid"]).get("mugen_climb")   # 第914弾: 付与形
            task["climb"] = True
            task["cost_override"] = mc["cost"]
            task["cost_civs"] = mc["civs"]
        if o.get("alt"):
            fd = eng.cdef(o["cid"]).face(o.get("face"))
            task["alt"] = True
            if fd.alt_cost and "cost" in fd.alt_cost:
                task["cost_override"] = fd.alt_cost["cost"]
                task["cost_civs"] = fd.alt_cost.get("civs", fd.civs)
        if o.get("recycle"):   # リサイクル（第172弾）: 墓地から代替コストで唱える（alt_cost と同じ支払い規約）
            fd = eng.cdef(o["cid"]).face(o.get("face"))
            task["recycle"] = True
            task["cost_override"] = fd.recycle["cost"]
            task["cost_civs"] = fd.recycle.get("civs", fd.civs)
        if o.get("grave_cast"):   # 墓地から通常コストで唱える（第226弾）: コストは通常どおり計算する
            task["grave_cast"] = True
            if o.get("grave_resolve_to"):
                task["grave_resolve_to"] = o["grave_resolve_to"]   # 第789弾
        if o.get("mana_cast"):   # 自分のマナゾーンから通常コストで唱える（第470弾）: コストは通常どおり計算する
            task["mana_cast"] = True
        if o.get("rinne"):   # 輪廻∞（第267弾）: 呪文側をバトルゾーンに置いたまま唱える
            task["rinne"] = True
        if o.get("bakutan"):   # マナ爆誕（第191弾）: マナゾーンから固定コストで召喚する（支払い規約は recycle と同じ）
            fd = eng.cdef(o["cid"]).face(o.get("face"))
            task["bakutan"] = True
            task["cost_override"] = fd.mana_bakutan
            task["cost_civs"] = fd.civs if fd.mana_bakutan > 0 else []
        if o.get("vivid"):
            fd = eng.cdef(o["cid"]).face(o.get("face"))
            task["vivid"] = True   # 第54弾: 唱えた/召喚した経路をイベントと解決 env へ伝える
            task["cost_override"] = eng._declared_cost(a, "vividraw", fd.vividraw["cost"])
            task["cost_civs"] = fd.vividraw["civs"]
        if o.get("fushigi"):
            task["fushigi"] = True
        if o.get("neo") or o.get("grave_evo"):
            task["evo_mode"] = True
        eng._push(task)


@task("untap_limit", UntapLimitTask)
def h_untap_limit(eng, t):
    """アンタップ制限（第227弾）: 上限のあるゾーンごとに、上限枚数ぶんのアンタップする
    カードをそのプレイヤーに選ばせ、残りはタップしたままにする。選択はゾーン順に1回ずつ
    諮問し、最後にアンタップのイベント束を積む。"""
    s = eng.s
    os_ = t.setdefault("os", {})
    zones = [z for z in ("bz", "mana") if z in t["caps"] and len(t[z]) > t["caps"][z]]
    stage = os_.get("stage", 0)
    while stage < len(zones):
        z = zones[stage]
        cands = t[z]
        ans, d = eng.ask(t, t["player"], "choose_cards",
                         [eng._card_option(c) for c in cands], t["caps"][z], t["caps"][z])
        if d:
            return d
        os_["chosen_" + z] = [cands[i] for i in ans]
        stage += 1
        os_["stage"] = stage
    untap = []
    for z, lst in (("bz", t["bz"]), ("mana", t["mana"])):
        chosen = os_.get("chosen_" + z, lst)
        untap += [{"ev": "untap", "subject": s.ref(c)} for c in lst if c in chosen]
    eng._pop(t)
    if untap:
        eng._push(eng.ev_task(untap))
    return None


@task("hyper", HyperTask)
def h_hyper(eng, t):
    """ハイパーモードの解放: 自分の他のクリーチャーを1体タップし、このクリーチャーをハイパーモードにする。
    OVERハイパー化（over_hyper）は2体タップする（第764弾）。"""
    s = eng.s
    cid, p = t["cid"], t["player"]
    c = s.mut_card(cid)
    if c.zone != "bz" or eng.is_hyper(cid):
        eng._pop(t)
        return None
    need = 2 if eng.fdef(cid).over_hyper else 1
    cands = [x for x in eng.bz_tops(p) if x != cid and not s.cards[x].tapped]
    if len(cands) < need:
        eng._pop(t)
        return None
    ans, d = eng.ask(t, p, "choose_cards", [eng._card_option(x) for x in cands], need, need)
    if d:
        return d
    targets = [cands[i] for i in ans]
    c.hyper = True
    eng._pop(t)
    eng._push(eng.ev_task([{"ev": "tap", "subject": s.ref(x)} for x in targets]))
    return None


@task("activate", ActivateTask)
def h_activate(eng, t):
    """起動型能力の複合コスト（DM24系）: 自分のマナゾーンのタップされていないカードを tap_mana 枚タップし、効果を解決する。
    クリーチャー自身のタップは st_attack 側で支払い済み。"""
    s = eng.s
    cid, p = t["cid"], t["player"]
    if s.cards[cid].zone != "bz":
        eng._pop(t)
        return None
    ab = dict(eng.abilities(cid, "activate"))[t["ab"]]
    n = ab["cost"].get("tap_mana", 0)
    untapped = [m for m in eng.zlist("mana", p) if not s.cards[m].tapped]
    if len(untapped) < n:
        eng._pop(t)
        return None
    ans, d = eng.ask(t, p, "choose_cards", [eng._card_option(m) for m in untapped], n, n)
    if d:
        return d
    eng._pop(t)
    # コストのマナタップもイベント化する（第436弾。効果より先に適用する）
    evs = [{"ev": "tap", "subject": s.ref(untapped[i])} for i in ans]
    eng._push(*([eng.ev_task(evs)] if evs else []),
              eng._child(ab["effect"], {"you": p, "self": s.ref(cid), "vars": {}}))
    return None


@step("attack")
def st_attack(eng, t):                                  # 505
    s = eng.s
    a = s.active
    if s.turn_counters.get("atc_cid") is not None:
        # 第891弾 phase 2: 防御側が攻撃先を選ぶ。phase 1 で攻撃者が選んだ
        # クリーチャーについて _attack_options から対象だけを出し直す。
        # phase 1 と phase 2 の間にゲーム行動は入らないので同一の選択肢になる。
        # 状態は turn_counters に置く（ターンタスクは形検査があるため置けない。
        # turn_counters はターン開始時にリセットされる）
        cid = s.turn_counters["atc_cid"]
        tgt = [o for o in eng._attack_options(a) if o["cid"] == cid]
        ans, d = eng.ask(t, 1 - a, "attack_target", tgt)
        if d:
            return d
        s.turn_counters.pop("atc_cid")
        o = tgt[ans[0]]
        s.turn_counters["attacked"] = True   # ビビッドロー: 「攻撃の前に」の判定
        eng._push({"t": "attack", "attacker": s.ref(cid), "target": o["target"], "phase": 0, "cp": True})
        return None
    with eng.chars_scope():   # 選択肢の列挙は読み取りだけ: 同じ状態での特性の計算を使い回す
        atk = eng._attack_options(a)
        forced = {o["cid"] for o in atk if "attack" in eng.chars_ro(o["cid"])["require"]}   # 506.1b 攻撃を強制されたクリーチャーは攻撃させなくてはいけない
        act = [o for o in eng._activate_options(a, atk) if o.get("tap") not in forced]       # タップ能力で攻撃を免れることはできない（タップしない under 形は免れないので可）
    if eng._attack_target_chooser(a) is not None:
        # 第891弾 phase 1: 攻撃者は攻撃するクリーチャーだけを選ぶ。対象は
        # phase 2 で防御側が選ぶ。起動型能力と pass は通常どおり扱う
        seen = set()
        pick = []
        for o in atk:
            if o["cid"] in seen:
                continue
            seen.add(o["cid"])
            pick.append({"key": f"attack:{s.cards[o['cid']].defn}:target", "cid": o["cid"]})
        opts = pick + act + ([] if forced else [{"key": "pass"}])
        ans, d = eng.ask(t, a, "attack", opts)
        if d:
            return d
        o = opts[ans[0]]
        if o["key"] == "pass":
            eng._step_done(t)
        elif o["key"].startswith("activate:"):                  # 602 起動型能力: コストを払い、効果は待機状態になる
            if o.get("tap") is not None:
                s.mut_card(o["tap"]).tapped = True
            if o.get("tap_mana"):   # 複合コスト（マナもタップする）は activate タスクで残りを払ってから効果へ
                eng._push({"t": "activate", "cid": o["cid"], "player": a, "ab": o["ab"]})
            else:
                ab = dict(eng.abilities(o["cid"], "activate"))[o["ab"]]
                ops = list(ab["effect"])
                if o.get("under_cost"):   # コスト: 下のカードを墓地に置く（効果より先に処理する。第53弾）
                    ops = [{"op": "move", "select": {"under_of": "self", "count": o["under_cost"]},
                            "to": "graveyard", "reason": "put"}] + ops
                eng._push(eng._child(ops, {"you": a, "self": s.ref(o["cid"]), "vars": {}}))
        else:
            s.turn_counters["atc_cid"] = o["cid"]
        return None
    opts = atk + act + ([] if forced else [{"key": "pass"}])
    ans, d = eng.ask(t, a, "attack", opts)
    if d:
        return d
    o = opts[ans[0]]
    if o["key"] == "pass":
        eng._step_done(t)
    elif o["key"].startswith("activate:"):                  # 602 起動型能力: コストを払い、効果は待機状態になる
        if o.get("tap") is not None:
            s.mut_card(o["tap"]).tapped = True
        if o.get("tap_mana"):   # 複合コスト（マナもタップする）は activate タスクで残りを払ってから効果へ
            eng._push({"t": "activate", "cid": o["cid"], "player": a, "ab": o["ab"]})
        else:
            ab = dict(eng.abilities(o["cid"], "activate"))[o["ab"]]
            ops = list(ab["effect"])
            if o.get("under_cost"):   # コスト: 下のカードを墓地に置く（効果より先に処理する。第53弾）
                ops = [{"op": "move", "select": {"under_of": "self", "count": o["under_cost"]},
                        "to": "graveyard", "reason": "put"}] + ops
            eng._push(eng._child(ops, {"you": a, "self": s.ref(o["cid"]), "vars": {}}))
    else:
        s.turn_counters["attacked"] = True   # ビビッドロー: 「攻撃の前に」の判定
        eng._push({"t": "attack", "attacker": s.ref(o["cid"]), "target": o["target"], "phase": 0, "cp": True})


@step("end")
def st_end(eng, t):                                     # 511
    if t["sub"] == 0:
        t["sub"] = 1
        eng._push(eng.ev_task({"ev": "turn_end", "player": eng.s.active}))
        return None
    eng._expire("end_of_turn")                          # 511.2
    eng._expire_turn_end()                              # 第276弾: 次の自分の／相手のターンの終わりまで
    eng._step_done(t)


@task("cross", CrossTask)
def h_cross(eng, t):
    """クロスする（303.3, 701.17）。マナコストをもう一度支払い、クロスギアをクリーチャーに付ける。"""
    s = eng.s
    g, tg, p = t["gear"], t["target"], t["player"]
    if not (s.alive(g) and s.alive(tg)) or s.cards[g[0]].zone != "bz" or s.cards[tg[0]].zone != "bz":
        eng._pop(t)
        return None
    if t.get("free"):   # cross_free 許可によるクロス（第195弾）: 支払いは無い
        s.mut_card(g[0]).crossed = list(tg)
        eng._pop(t)
        eng._push(eng.ev_task([{"ev": "cross", "subject": s.ref(g[0]), "target": list(tg), "controller": p}]))   # 第770弾
        return None
    seen, choices = set(), []
    for cp in eng._cross_costs(g[0], tg[0]):
        for ch in eng._mana_choices(g[0], p, cost=cp):
            if tuple(ch) not in seen:
                seen.add(tuple(ch))
                choices.append(ch)
    if not choices:
        eng._pop(t)
        return None
    opts = [{"key": "mana:" + ",".join(sorted(s.cards[c].defn for c in ch)), "cids": ch} for ch in choices]
    ans, dd = eng.ask(t, p, "pay_mana", opts)
    if dd:
        return dd
    s.mut_card(g[0]).crossed = list(tg)
    eng._pop(t)
    evs = [{"ev": "cross", "subject": s.ref(g[0]), "target": list(tg), "controller": p}]   # 第770弾
    if opts[ans[0]]["cids"]:   # 支払いのマナタップをイベント化する（第436弾）
        evs += [{"ev": "tap", "subject": s.ref(c)} for c in opts[ans[0]]["cids"]]
    eng._push(eng.ev_task(evs))
    return None


@task("play", PlayTask)
def h_play(eng, t):
    """カードの実行（601）。free=True はコストを支払わずに実行（S・トリガー等）。それでも召喚・詠唱したことになる（112.3g）。
    ツインパクトは face で実行する面を選ぶ（810.3）。進化は進化元を選んでその上に重ねる（801）。"""
    s = eng.s
    cid, p = t["cid"], t["player"]
    face = t.get("face")
    if s.cards[cid].gen != t["gen"] or (s.cards[cid].zone in ("bz", "hold") and not t.get("rinne")):
        eng._pop(t)
        return None
    # 第892弾: 実行が置換された（instead の解決後に再入）。実行しない。
    # PlayTask の形検査があるため印は turn_counters に置く（第891弾の
    # atc_cid と同じ作法。gen 付きでこの実行だけを指す）。
    if s.turn_counters.get(f"exec_replaced:{cid}:{t['gen']}"):
        eng._pop(t)
        return None
    d = eng.cdef(cid).face(face)
    action = eng._play_action(d, cid)
    with eng.chars_scope():   # 読み取りだけの判定
        denied = not eng.permits(cid, action) or (d.is_creature() and not eng.permits(cid, "enter_bz"))
    if denied:
        eng._pop(t)
        return None
    if "aura" in d.types and "aura_host" not in t:
        # オーラの実行: 付け先の自分のクリーチャー1体を選ぶ。付け先が無ければ実行できない
        # （S・トリガー・効果での無料実行でも同じ。カードは元のゾーンに残る）
        hosts = eng._aura_hosts(p)
        if not hosts:
            eng._pop(t)
            return None
        ans, dd = eng.ask(t, p, "choose_cards", [eng._card_option(c) for c in hosts], 1, 1)
        if dd:
            return dd
        t["aura_host"] = s.ref(hosts[ans[0]])
    # スーパー・S・トリガー: シールドが1つもない時に使ったら追加能力を得る（印は移動後に付ける）
    sst_bonus = bool(t.get("st") and "super_s_trigger" in eng.chars_ro(cid, face)["keywords"]
                     and not eng.zlist("shield", p))
    # S・トリガー・プラス: 相手のターンで、そのターンに自分のシールドが2つ以上ブレイクされていれば追加能力を得る
    stp_bonus = bool(t.get("st") and "s_trigger_plus" in eng.chars_ro(cid, face)["keywords"]
                     and s.active != p and s.turn_counters.get(f"broken:{p}", 0) >= 2)
    if t.get("fushigi") and not t.get("fushigi_done"):   # フシギバース: 自分のクリーチャー1体をタップしてマナに置き、差額を払う
        fg = d.fushigi
        cands = [c for c in eng.bz_tops(p) if not s.cards[c].tapped]
        if not cands:
            eng._pop(t)
            return None
        ans, dd = eng.ask(t, p, "choose_cards", [eng._card_option(c) for c in cands], 1, 1)
        if dd:
            return dd
        base = cands[ans[0]]
        override = max(fg.get("min", 1), fg["cost"] - eng.chars_ro(base)["cost"])
        if not eng._mana_choices(cid, p, face, cost=override, limit=1, civs=fg["civs"]):
            eng._pop(t)   # 差額が払えない組み合わせでは始められない
            return None
        t["cost_override"] = override
        t["cost_civs"] = fg["civs"]
        t["fushigi_done"] = True
        eng._push(eng.ev_task([{"ev": "move", "subject": s.ref(base), "to": "mana", "reason": "charge",
                                "tapped": True}]))
        return None
    ac = d.alt_cost
    if t.get("alt") and ac and "do" in ac and not t.get("alt_done"):   # 代替コスト（行動形式）: 段階ごとに選んで支払う
        step_i = t.get("alt_step", 0)
        if step_i < len(ac["do"]):
            st = ac["do"][step_i]
            picked = t.get("alt_pick")
            if picked is None:
                cands = eng._alt_step_cands(st, p, cid)   # 第292弾: owner を honor（共有 bz で相手のカードを払えない）
                if len(cands) < st["count"]:
                    eng._pop(t)
                    return None
                ans, dd = eng.ask(t, p, "choose_cards", [eng._card_option(c) for c in cands], st["count"], st["count"])
                if dd:
                    return dd
                picked = [cands[i] for i in ans]
                # 第894弾: 山札の一番下へ置く時は「好きな順序で」並べる。
                # ask は候補数＝選択数だと選択肢を出さず候補順で返すため、
                # 順序は order_cards 諮問で改めて決める（move op と同形）。
                # shuffle 付きは順序をランダム化する文言のため対象外。
                if (st.get("position") == "bottom" and not st.get("shuffle")
                        and len(picked) > 1
                        and len({eng.s.cards[c].defn for c in picked}) > 1):
                    t["alt_pick"] = picked
            if "alt_pick" in t:
                # 第894弾: 順序の諮問（再入時もここから。選んだ札は alt_pick にある）。
                oa, od = eng.ask(t, p, "order_cards",
                                 [eng._card_option(c, True) for c in picked],
                                 len(picked), len(picked))
                if od:
                    return od
                picked = [picked[i] for i in oa]
                del t["alt_pick"]
            if st.get("tap"):
                # タップで支払う（第57弾）
                evs = [{"ev": "tap", "subject": s.ref(c)} for c in picked]
            else:
                # 第894弾: do ステップの position（top/bottom）を ev move に
                # 渡す。従来は渡しておらず、登録済み3枚（dm25ex2-cho014 /
                # dmex09-004 / dm26rp3-tr009）の position: bottom が無視され
                # 山札の上に置かれていた。ev 側は既定 top（events.py:558）。
                evs = [{"ev": "move", "subject": s.ref(c), "to": st["to"],
                        "reason": st.get("reason", "pay"),
                        "position": st.get("position", "top")}
                       for c in picked]
            t["alt_step"] = step_i + 1
            if evs:
                eng._push(eng.ev_task(evs))
            return None
        t["alt_done"] = True
        if "cost" not in ac:   # 第258弾: cost と do の混合形では、行動の後に cost_override で通常支払いする
            t["free"] = True        # コストは行動で払い切った
            t["as_paid"] = True
    if ("evolution" in d.types or t.get("evo_mode")) and "evo" not in t and not eng.cdef(cid).face(face).s_max:
        face_def = eng.cdef(cid).face(face)
        if face_def.deck_evolution:   # デッキ進化（第173弾）: 山札の上からめくって重ねる。支払いの前に行う
            de = face_def.deck_evolution
            if de.get("shuffle_first"):
                eng._shuffle(p)
            revealed = list(eng.zlist("deck", p)[: de.get("count", 1)])
            if de.get("stack_all"):   # デッキ進化GV（第293弾）: 上から count 枚を裏向きのまま全部重ねる（選択も公開もなし）
                if len(revealed) < de.get("count", 1):
                    eng._pop(t)
                    return None
                t["evo"] = [s.ref(c) for c in revealed]
            elif de.get("blind"):   # OMGデッキ進化: 裏向きのまま、種類を問わず一番上に重ねる
                if not revealed:
                    eng._pop(t)
                    return None
                t["evo"] = [s.ref(revealed[0])]
            else:
                for c in revealed:
                    eng.note_public("reveal", c)
                efs = face_def.evolve_from if isinstance(face_def.evolve_from, list) else [face_def.evolve_from or {}]
                cands = [c for c in revealed
                         if any(eng.filter_match(c, {k: v for k, v in ef.items() if k != "zone"}) for ef in efs)]
                if not cands:   # クリーチャーがなければ手札に戻る（この時点では未払い。カードは手札に残る）
                    eng._pop(t)   # 先に pop してから残りの移動を積む（_push 後に _pop すると assert が壊れる）
                    if revealed and de.get("rest_to"):
                        eng._push(eng.ev_task([{"ev": "move", "subject": s.ref(c), "to": de["rest_to"],
                                                "reason": "put"} for c in revealed]))
                    return None
                if len(cands) == 1:   # 1候補だけなら選択は出ない
                    t["evo"] = [s.ref(cands[0])]
                else:
                    ans, dd = eng.ask(t, p, "choose_cards", [eng._card_option(c) for c in cands], 1, 1)
                    if dd:
                        return dd
                    t["evo"] = [s.ref(cands[ans[0]])]
                rest = [c for c in revealed if c != t["evo"][0][0]]
                if rest and de.get("rest_to"):   # Mデッキ進化: 選ばなかった分は墓地へ（支払いの前に済ませる）
                    eng._push(eng.ev_task([{"ev": "move", "subject": s.ref(c), "to": de["rest_to"],
                                            "reason": "put"} for c in rest]))
                    return None
        elif isinstance(face_def.evolve_from, list):   # 進化V: フィルタごとに1体ずつ選ぶ
            chosen = t.setdefault("evo_v", [])
            if len(chosen) < len(face_def.evolve_from):
                ef_raw = face_def.evolve_from[len(chosen)]
                ef = {k: v for k, v in ef_raw.items() if k != "zone"}
                used = {r[0] for r in chosen}
                cands = [c for c in eng._evo_filter_pool(cid, p, face, ef_raw) if c not in used and eng._evo_match(c, ef, evo=cid)]
                if not cands:
                    eng._pop(t)
                    return None
                ans, dd = eng.ask(t, p, "choose_evo_source", [eng._card_option(c) for c in cands], 1, 1)
                if dd:
                    return dd
                chosen.append(s.ref(cands[ans[0]]))
                if len(chosen) == len(face_def.evolve_from):
                    t["evo"] = list(chosen)
                return None
        elif face_def.evolve_civs:   # 超無限進化の文明条件（第218弾）: 揃うまで1体ずつ選び、揃った後も追加してよい
            srcs = eng._evo_sources(cid, p, face)
            chosen = t.setdefault("evo_civs_sel", [])
            covered = set()
            for r in chosen:
                covered |= set(eng.chars_ro(r[0])["civs"])
            rest = [c for c in srcs if c not in {r[0] for r in chosen}]
            ok = len(chosen) >= 1 and set(face_def.evolve_civs) <= covered
            if ok and not rest:
                t["evo"] = list(chosen)
            elif ok:
                ans, dd = eng.ask(t, p, "choose_evo_source", [eng._card_option(c) for c in rest], 0, 1)
                if dd:
                    return dd
                if not ans:
                    t["evo"] = list(chosen)
                else:
                    chosen.append(s.ref(rest[ans[0]]))
                    return None
            else:
                if not rest:
                    eng._pop(t)
                    return None
                ans, dd = eng.ask(t, p, "choose_evo_source", [eng._card_option(c) for c in rest], 1, 1)
                if dd:
                    return dd
                chosen.append(s.ref(rest[ans[0]]))
                return None
        elif face_def.evolve_total_cost_ge:   # 超無限進化のコスト合計条件（第236弾）: 合計が届くまで1体ずつ選び、届いた後も追加してよい
            srcs = eng._evo_sources(cid, p, face)
            chosen = t.setdefault("evo_cost_sel", [])
            total = sum(eng.chars_ro(r[0])["cost"] for r in chosen)
            rest = [c for c in srcs if c not in {r[0] for r in chosen}]
            ok = len(chosen) >= 1 and total >= face_def.evolve_total_cost_ge
            if ok and not rest:
                t["evo"] = list(chosen)
            elif ok:
                ans, dd = eng.ask(t, p, "choose_evo_source", [eng._card_option(c) for c in rest], 0, 1)
                if dd:
                    return dd
                if not ans:
                    t["evo"] = list(chosen)
                else:
                    chosen.append(s.ref(rest[ans[0]]))
                    return None
            else:
                if not rest:
                    eng._pop(t)
                    return None
                ans, dd = eng.ask(t, p, "choose_evo_source", [eng._card_option(c) for c in rest], 1, 1)
                if dd:
                    return dd
                chosen.append(s.ref(rest[ans[0]]))
                return None
        else:   # 通常の進化: バトルゾーン（evolve_zone）の進化元を選ぶ
            srcs = eng._evo_sources(cid, p, face)
            if len(srcs) < d.evolve_count:
                eng._pop(t)
                return None
            opts = [eng._card_option(c) for c in srcs]
            if d.evolve_any:
                mn, mx = 1, min(len(srcs), d.evolve_max) if d.evolve_max else len(srcs)   # 「N体まで」形は evolve_max が上限（第293弾）
            else:
                mn, mx = d.evolve_count, d.evolve_count
            ans, dd = eng.ask(t, p, "choose_evo_source", opts, mn, mx)
            if dd:
                return dd
            t["evo"] = [s.ref(srcs[i]) for i in ans]
    if d.additional_cost is not None and not t.get("additional_done"):   # 第848弾: 必須追加コスト（無料実行でも支払う）
        ac2 = d.additional_cost
        cands = eng.candidates(ac2["select"], {"you": p, "self": s.ref(cid), "vars": {}})
        if not cands:
            eng._pop(t)
            return None
        ans, dd = eng.ask(t, p, "choose_cards", [eng._card_option(c) for c in cands], 1, 1)
        if dd:
            return dd
        t["additional_done"] = True
        eng._push(eng.ev_task([{"ev": "move", "subject": s.ref(cands[ans[0]]),
                                "to": ac2.get("to", "graveyard"), "reason": ac2.get("reason", "destroy")}]))
        return None
    if not t["free"] and not d.tap_reduce and not t.get("tap_grant_done"):   # 第904弾: ハイパーエナジーの付与（支払い経路での諮問）
        # avail をタスクにキャッシュする: 再入時に再計算すると accepted の once 項が消えて index がずれるため
        if "tap_grant_avail" not in t:
            t["tap_grant_avail"] = eng._grant_tap_reduce_avail(cid, face)
        avail = t["tap_grant_avail"]
        i = t.get("tap_grant_i", 0)
        while i < len(avail):
            e = avail[i]
            if e.get("must"):   # 強制の付与: 確認せずに適用する
                t["tap_reduce_grant"] = e["amount"]
                if e.get("once"):
                    s.turn_counters[f"grant_tap_reduce:{e['src']}"] = 1
                i += 1
                continue
            ans, dd = eng.ask(t, p, "choose_cards", [{"key": "grant"}, {"key": "normal"}], 1, 1)
            if dd:
                t["tap_grant_i"] = i
                return dd
            if ans and ans[0] == 0:
                t["tap_reduce_grant"] = e["amount"]
                if e.get("once"):
                    s.turn_counters[f"grant_tap_reduce:{e['src']}"] = 1
            i += 1
        t["tap_grant_done"] = True
    if (d.tap_reduce or t.get("tap_reduce_grant")) and not t["free"] and not t.get("tap_done"):     # ハイパーエナジー: コストが異なるクリーチャーを好きな数タップ
        chosen = t.setdefault("tap", [])
        used = {eng.chars_ro(c)["cost"] for c in chosen}
        cands = [c for c in eng._tap_pool(p) if c not in chosen and eng.chars_ro(c)["cost"] not in used]
        if cands:
            ans, dd = eng.ask(t, p, "choose_cards", [eng._card_option(c) for c in cands], 0, 1)
            if dd:
                return dd
            if ans:
                chosen.append(cands[ans[0]])
                return None
        t["tap_done"] = True
    if not t["free"] and not t.get("sac_done"):                      # ササゲール: 破壊するクリーチャーを任意に選ぶ
        chosen = t.setdefault("sac", [])
        cands = [c for c in eng._sac_pool(d, p, cid) if c not in chosen]
        if cands:
            ans, dd = eng.ask(t, p, "choose_cards", [eng._card_option(c) for c in cands], 0, 1)
            if dd:
                return dd
            if ans:
                chosen.append(cands[ans[0]])
                return None
        t["sac_done"] = True
    if d.launcher and not t.get("launcher_done"):   # ランチャーE（第233弾）: 唱える時に自分の条件クリーチャーを好きな数タップする（無料で唱える時も可）
        pool = [c for c in eng.bz_tops(p) if not s.cards[c].tapped
                and eng.filter_match(c, d.launcher.get("filter") or {},
                                     env={"you": p, "self": s.ref(cid), "vars": {}})]
        if pool:
            ans, dd = eng.ask(t, p, "choose_cards", [eng._card_option(c) for c in pool], 0, len(pool))
            if dd:
                return dd
            for i in ans:
                s.cards[pool[i]].tapped = True
            t["launcher"] = [s.ref(pool[i]) for i in ans]
        t["launcher_done"] = True
    if t.get("climb") and not t.get("climb_done"):   # ムゲンクライム: 自分のクリーチャーを指定数タップする
        mc = d.mugen_climb or eng.chars_ro(cid).get("mugen_climb")   # 第914弾: 付与形
        pool = [c for c in eng.bz_tops(p) if not s.cards[c].tapped and "creature" in eng.chars_ro(c)["types"]]
        if len(pool) < mc["tap"]:
            eng._pop(t)
            return None
        ans, dd = eng.ask(t, p, "choose_cards", [eng._card_option(c) for c in pool], mc["tap"], mc["tap"])
        if dd:
            return dd
        t["climb_done"] = True
        # 第768弾: ムゲンクライムの支払いタップをイベント化する（via: mugen_climb）。
        # 「ムゲンクライム能力を使ってこのクリーチャーをタップした時」の誘発を受けるため。
        # タップの適用と誘発の収集を済ませてから後段へ進む（第436弾のマナタップと同じ作法）
        eng._push(eng.ev_task([{"ev": "tap", "subject": s.ref(pool[i]), "via": "mugen_climb"} for i in ans]))
        return None
    ch0 = eng.chars(cid, face)
    flag = f"last_play_creature:{p}"
    cyc = False
    if "cyclone" in ch0["keywords"]:   # サイクロン: 唱える直前に召喚していたか（直前の実行が召喚）。支払いのタップのイベント化（第436弾）で再入するので、判定はこの実行につき1回（サイクロンの札だけ状態に残す）
        ckey = f"cyc_play:{p}:{cid}:{t.get('gen', 0)}"
        if ckey not in s.turn_counters:
            s.turn_counters[ckey] = int(bool(s.turn_counters.get(flag)))
        cyc = bool(s.turn_counters[ckey])
    s.turn_counters[flag] = int(d.is_creature())
    if ch0["opt_reduce"] and not t["free"] and not t.get("reduce_done") and not eng._cost_reduction_negated(p):    # B・A・D / J・O・E: 減らして実行するか選ぶ
        if ch0["opt_reduce"].get("must"):   # 第853弾: 必須の選択＋軽減（「選ぶ。〜少なくする」）
            t["reduced"] = True
        else:
            ans, dd = eng.ask(t, p, "choose_cards", [{"key": "reduce"}, {"key": "normal"}], 1, 1)
            if dd:
                return dd
            t["reduced"] = ans[0] == 0
        t["reduce_done"] = True
    if t.get("reduced") and ch0["opt_reduce"].get("do") and not t.get("fuel_done"):
        # 支払い時の行動（手札を見せる・捨てる、シールドを手札に加える、墓地の呪文を山札に戻す等）を先に行う
        # 第189弾: selects なら複数の選択肢（手札・クリーチャー・タマシード・シールドを最大1つずつ等）を
        # 順に選ぶ。ask は再入ごとに先頭の1回だけ保存された回答を消費するため、項目ごとの進捗を
        # t["fuel_idx"] / t["fuel"] / t["fuel_asked"] に刻んで再入時にそこから再開する。
        spec = ch0["opt_reduce"]["do"]
        env = {"you": p, "self": s.ref(cid)}
        entries = spec["selects"] if "selects" in spec else [spec]
        idx = t.get("fuel_idx", 0)
        fuel = list(t.get("fuel", []))
        asked = t.get("fuel_asked", False)
        failed = False
        while idx < len(entries):
            entry = entries[idx]
            cands = [c for c in eng.candidates(entry["select"], env) if c != cid and c not in fuel]   # 実行中のカード自身は対象にしない
            mx = min(entry.get("max", len(cands)), len(cands))
            if mx <= 0:
                if entry.get("min", 0) > 0:
                    failed = True          # 必須の燃料が選べないなら軽減も得られない
                idx += 1
                continue
            ans, dd = eng.ask(t, p, "choose_cards", [eng._card_option(c) for c in cands],
                              min(entry.get("min", 0), mx), mx)
            if dd:
                t["fuel_idx"] = idx
                t["fuel"] = fuel
                t["fuel_asked"] = True
                return dd
            asked = True
            fuel.extend(cands[i] for i in ans)
            idx += 1
        t["fuel_idx"] = idx
        t["fuel"] = fuel
        t["fuel_asked"] = asked
        if failed or (len(entries) == 1 and not asked):
            t["reduced"] = False          # 行動できないなら軽減も得られない
            t["fuel_done"] = True
        else:
            t["fuel_done"] = True
            if spec.get("tap"):   # 燃料としてタップする（コストの支払い。ゾーンは動かない）
                for c in t["fuel"]:
                    s.mut_card(c).tapped = True
            if spec.get("move_to") and (fuel or asked):
                reason = {"graveyard": "discard", "hand": "return", "deck": "put"}.get(spec["move_to"], "put")
                moves = [{"ev": "move", "subject": s.ref(c), "to": spec["move_to"], "reason": reason}
                         for c in t["fuel"]]
                if spec.get("strigger_off") and spec["move_to"] == "hand":   # 第189弾: 手札に加わる燃料の S・トリガーは使えない
                    for m in moves:
                        m["strigger"] = "off"
                seq = [eng.ev_task(moves)]
                if spec.get("shuffle"):
                    seq.append(eng._child([{"op": "shuffle"}], {"you": p, "self": s.ref(cid), "vars": {}}))
                eng._push(*seq)
                return None               # 行動の適用を終えてから支払いに進む
    if not t["free"] and not t.get("cost_may_done"):    # 任意のコスト軽減（cost_may）: 発生源ごとに使うか選ぶ
        avail = eng._cost_may_avail(cid, face, via=t.get("via"))   # 第900弾: via 限定はその via での実行にだけ効く
        i = t.get("cost_may_i", 0)
        while i < len(avail):
            e = avail[i]
            if e.get("must"):   # 強制の軽減（「〜のコストを少なくする」）: 確認せずに適用する
                t["cost_may_total"] = t.get("cost_may_total", 0) + e["amount"]
                t["cost_may_min"] = max(t.get("cost_may_min", 0), e.get("min", 0))
                if e.get("once"):
                    s.turn_counters[f"cost_may:{e['src']}"] = 1
                i += 1
                continue
            ans, dd = eng.ask(t, p, "choose_cards", [{"key": "reduce"}, {"key": "normal"}], 1, 1)
            if dd:
                t["cost_may_i"] = i
                return dd
            if ans[0] == 0:
                t["cost_may_total"] = t.get("cost_may_total", 0) + e["amount"]
                t["cost_may_min"] = max(t.get("cost_may_min", 0), e.get("min", 0))
                if e.get("once"):
                    s.turn_counters[f"cost_may:{e['src']}"] = 1
            i += 1
        t["cost_may_done"] = True
    if not t["free"] and not t.get("paid_done"):
        n = len(t.get("evo", []))
        if d.soul_shift:   # ソウルシフト∞（第218弾）: 実際に重ねた進化元の合計コストぶん軽減
            cost = max(d.soul_shift["floor"], d.cost - sum(eng.chars_ro(r[0])["cost"] for r in t.get("evo", [])))
        else:
            cost = max(1, d.cost - n * d.cost_reduce_per_evo) if d.cost_reduce_per_evo else None   # 「コストは0以下にはならない」= 最低1
        cost = eng._sac_reduced(d, eng._tap_reduced(d, p, cost, t.get("tap", []), t.get("tap_reduce_grant", 0)), t.get("sac", []), cid)
        cost = eng._evo_base_reduced(cid, face, d, cost, p, chosen=[r[0] for r in t.get("evo", [])])   # 第234弾: 進化元依存の軽減
        if t.get("reduced"):
            o = ch0["opt_reduce"]
            cost = max(o.get("floor", 0), (d.cost if cost is None else cost) - eng._opt_amount(o, t.get("fuel", []), {"you": p, "self": s.ref(cid), "vars": {}}))
        if t.get("cost_may_total") and t.get("cost_override") is not None and t.get("via") is not None:
            # 第900弾: via 限定の cost_may は代替コスト（キリフダッシュ等）にも効く
            cost = max(t.get("cost_may_min", 0), t["cost_override"] - t["cost_may_total"])
        else:
            if t.get("cost_may_total"):
                cost = max(t.get("cost_may_min", 0), (d.cost if cost is None else cost) - t["cost_may_total"])
            if t.get("cost_override") is not None:   # 代替コスト（キリフダッシュ等）は他の軽減より優先して総額を置き換える
                cost = t["cost_override"]
        choices = eng._mana_choices(cid, p, face, cost=cost, civs=t.get("cost_civs"),
                                    exclude={r[0] for r in t.get("evo", [])})   # 進化元に確定したカードは支払いに使えない（第218弾Ω: マナゾーンの進化元）
        if not choices:
            eng._pop(t)
            return None
        opts = [{"key": "mana:" + ",".join(sorted(s.cards[c].defn for c in ch)), "cids": ch} for ch in choices]
        ans, dd = eng.ask(t, p, "pay_mana", opts)
        if dd:
            return dd
        for c in t.get("tap", []):
            s.mut_card(c).tapped = True
        # フォートE（第168弾）: 召喚コストとしてタップしたマナを記録する。
        # t["tap"] はハイパーエナジーでタップしたバトルゾーンのクリーチャー（マナではない）なので含めない
        t["summon_paid"] = list(opts[ans[0]]["cids"])
        t["paid_done"] = True   # 後段（バズレンダ等）の決定で再入しても二重に支払わない
        if t["summon_paid"]:
            # 支払いのマナタップをイベント化する（第436弾。mana_tap_trigger）。
            # タップの適用と誘発の収集を済ませてから後段（バズレンダ等）へ進む。
            # 誘発そのものの解決は通常の待機・解決窓（プレイ完了後）に回る
            eng._push(eng.ev_task([{"ev": "tap", "subject": s.ref(c)} for c in t["summon_paid"]]))
            return None
    if d.bazurenda and not t["free"]:   # バズレンダ: 追加でこのコストを好きな回数支払ってもよい
        while not t.get("bz_done"):
            cnt = t.get("bz_count", 0)
            if t.get("bz_yn_for") != cnt:
                ans, dd = eng.ask(t, p, "yes_no", [{"key": "yes"}, {"key": "no"}], prompt="バズレンダ: 追加で支払う")
                if dd:
                    return dd
                t["bz_yn_for"] = cnt
                t["bz_pay"] = ans[0] == 0
            if not t["bz_pay"]:
                t["bz_done"] = True
                break
            if t.get("bz_paid_for") != cnt:
                choices = eng._mana_choices(cid, p, face, cost=d.bazurenda["cost"],
                                            civs=d.bazurenda.get("civs") or None)
                if not choices:
                    t["bz_done"] = True
                    break
                opts = [{"key": "mana:" + ",".join(sorted(s.cards[c].defn for c in ch)), "cids": ch} for ch in choices]
                ans, dd = eng.ask(t, p, "pay_mana", opts)
                if dd:
                    return dd
                t.setdefault("summon_paid", []).extend(opts[ans[0]]["cids"])   # バズレンダの追加支払いも召喚のためのタップ
                t["bz_paid_for"] = cnt
                if opts[ans[0]]["cids"]:
                    # 追加支払いのマナタップもイベント化する（第436弾）。進捗を刻んで再入する
                    t["bz_count"] = cnt
                    eng._push(eng.ev_task([{"ev": "tap", "subject": s.ref(c)} for c in opts[ans[0]]["cids"]]))
                    return None
            t["bz_count"] = cnt + 1
    if getattr(d, "kicker", None) and not t["free"] and not t.get("kicker_done"):   # 第868弾: キッカー任意追加支払い
        if t.get("kicker_yn") is None:
            ans, dd = eng.ask(t, p, "yes_no", [{"key": "yes"}, {"key": "no"}], prompt="キッカー: 追加で支払う")
            if dd:
                return dd
            t["kicker_yn"] = ans[0] == 0
        if t["kicker_yn"] and not t.get("kicker_paid"):
            choices = eng._mana_choices(cid, p, face, cost=d.kicker["cost"], civs=d.kicker.get("civs") or None)
            if not choices:
                t["kicker_yn"] = False
            else:
                opts = [{"key": "mana:" + ",".join(sorted(s.cards[c].defn for c in ch)), "cids": ch} for ch in choices]
                ans, dd = eng.ask(t, p, "pay_mana", opts)
                if dd:
                    return dd
                t.setdefault("summon_paid", []).extend(opts[ans[0]]["cids"])
                t["kicker_paid"] = True
                if opts[ans[0]]["cids"]:
                    eng._push(eng.ev_task([{"ev": "tap", "subject": s.ref(c)} for c in opts[ans[0]]["cids"]]))
                    return None
        t["kicker_done"] = True
    if d.tap_entry and d.is_creature() and not t.get("to_shield") and "tap_entry_yn" not in t:   # d は解決済みの面（第259弾の d.face(face) はツインパクトで壊れるため修正）
        # タップして出してもよい（第259弾）: 召喚時にタップ状態で出すか選ぶ
        ans, dd = eng.ask(t, p, "yes_no", [{"key": "yes"}, {"key": "no"}], prompt="タップして出す")
        if dd:
            return dd
        t["tap_entry_yn"] = True
        t["enter_tapped"] = ans[0] == 0
    if d.o_drive and not t["free"] and not t.get("od_done"):   # O・ドライブ: 追加で指定文明のマナをタップしてもよい
        od = d.o_drive
        if "civs" in od:
            steps = [[(cv, n)] for cv, n in od["civs"].items()] if od.get("each") else [list(od["civs"].items())]
        else:
            steps = [[(od["civ"], od["count"])]]
        tapped_civs = t.setdefault("od_civs_done", [])
        idx = t.get("od_idx", 0)
        while idx < len(steps):
            step = steps[idx]   # [(文明, 枚数), ...]（まとめて形は全文明が1ステップ、文明別形は1文明ずつ）
            def _feasible(st, used):
                if not st:
                    return True
                (cv, n), rest = st[0], st[1:]
                pool = [c for c in eng.zlist("mana", p) if not s.cards[c].tapped and c not in used
                        and cv in eng.chars_ro(c)["civs"]]
                from itertools import combinations
                return any(_feasible(rest, used | set(comb)) for comb in combinations(pool, min(n, len(pool))) if len(pool) >= n)
            if t.get("od_yn") is None:
                if not _feasible(step, set()):
                    t["od_yn"] = False
                else:
                    ans, dd = eng.ask(t, p, "yes_no", [{"key": "yes"}, {"key": "no"}], prompt="O・ドライブ: 追加でタップする")
                    if dd:
                        t["od_idx"] = idx
                        return dd
                    t["od_yn"] = ans[0] == 0
            if t["od_yn"]:
                sub = t.get("od_sub", 0)
                while sub < len(step):
                    cv, n = step[sub]
                    pool = [c for c in eng.zlist("mana", p) if not s.cards[c].tapped
                            and cv in eng.chars_ro(c)["civs"]]
                    ans, dd = eng.ask(t, p, "choose_cards", [eng._card_option(c) for c in pool], n, n)
                    if dd:
                        t["od_idx"], t["od_sub"] = idx, sub
                        return dd
                    chosen = [pool[i] for i in ans]
                    t.setdefault("summon_paid", []).extend(chosen)   # O・ドライブの追加タップも召喚のためのタップ
                    tapped_civs.append(cv)
                    if chosen:
                        # 追加タップもイベント化する（第436弾）。進捗を刻んで再入する
                        t["od_idx"], t["od_sub"] = idx, sub + 1
                        eng._push(eng.ev_task([{"ev": "tap", "subject": s.ref(c)} for c in chosen]))
                        return None
                    sub += 1
                t["od_sub"] = 0
            t["od_yn"] = None
            idx += 1
        t["odrive"] = bool(tapped_civs)
        t["odrive_civs"] = list(tapped_civs)
        t["od_done"] = True
    # 第892弾: 実行の置換（execute_replacement_to_mana）。
    # 支払い済みの実行について、相手（両プレイヤー）の replace 能力
    # {event: execute} を諮る。置換されたら instead が積まれ、ここで
    # 実行せずに抜ける（コストは支払い済みのまま。pop は instead の
    # 解決後に再入した先頭で行う）。決定待ちなら Decision を返し、
    # 再入時に同じゲートからやり直す（exec_gate 印は最終決定の後に
    # だけ立てる）。印は PlayTask の形検査を避けて turn_counters に置く。
    gate_key = f"exec_gate:{cid}:{t['gen']}"
    if not s.turn_counters.get(gate_key):
        r = eng._execute_replacement(t, cid, p)
        if isinstance(r, dict):
            return r
        s.turn_counters[gate_key] = 1
        if r:
            s.turn_counters[f"exec_replaced:{cid}:{t['gen']}"] = 1
            return None
    if "aura" in d.types:
        host = t.get("aura_host")
        if not (host and s.alive(host) and s.cards[host[0]].zone == "bz"
                and "creature" in eng.chars_ro(host[0])["types"]):
            # 支払いの間に付け先が離れた: 選び直す。付け先が無ければ実行は不成立
            hosts = eng._aura_hosts(p)
            if not hosts:
                eng._pop(t)
                return None
            ans, dd = eng.ask(t, p, "choose_cards", [eng._card_option(c) for c in hosts], 1, 1)
            if dd:
                return dd
            t["aura_host"] = s.ref(hosts[ans[0]])
    eng._pop(t)
    from_zone = s.cards[cid].zone
    if not t.get("rinne"):   # 輪廻∞（第267弾）: カードはバトルゾーンに残るので保留へ移さない
        eng._to_hold(cid)
    if sst_bonus:
        s.mut_card(cid).sst = True
    if stp_bonus:
        s.mut_card(cid).stp = True
    if t.get("odrive"):
        s.mut_card(cid).odrive = True
        s.mut_card(cid).odrive_civs = list(t.get("odrive_civs", []))
    # フォートE（第168弾）: 召喚時にタップしたマナを種族のスナップショットつきで刻む
    paid_snapshot = [{"ref": s.ref(c), "races": list(eng.chars_ro(c)["races"])}
                     for c in t.get("summon_paid", [])]
    if paid_snapshot:
        s.mut_card(cid).summon_tapped = [dict(e, ref=list(e["ref"])) for e in paid_snapshot]
    # 第189弾: 召喚時の支払い行動で選んだカードを刻む（出た時の誘発が ref: fuel で参照する）
    fuel_snapshot = [list(s.ref(c)) for c in t.get("fuel", [])]
    if fuel_snapshot:
        s.mut_card(cid).summon_fuel = [list(r) for r in fuel_snapshot]
    if d.bazurenda:
        s.mut_card(cid).bazurenda = t.get("bz_count", 0)
    if face is not None and not t.get("rinne"):   # 輪廻∞（第267弾）: クリーチャー側のまま残る
        s.mut_card(cid).face = face
    ref = s.ref(cid)
    if t.get("to_hyper"):   # パンドラ・シフト: 代替コストを払って超次元ゾーンに置く（召喚ではない）
        eng._push(eng.ev_task({"ev": "move", "subject": ref, "from": from_zone, "to": "hyper", "reason": "put",
                               "controller": p}))
        return None
    if t.get("to_shield") or d.is_castle():   # ギャラクシールド / G城: 代替コストを払って、または通常の実行で表向きにシールド化する（召喚ではない）
        eng._push(eng.ev_task({"ev": "move", "subject": ref, "from": from_zone, "to": "shield", "reason": "put",
                               "controller": p, "face_up": True}))
        return None
    if d.is_creature() and action != "generate":
        ev = {"ev": "move", "subject": ref, "from": from_zone, "to": "bz", "reason": "summon", "controller": p,
              "unpaid": bool(t["free"]) and not t.get("as_paid")}
        if t.get("enter_tapped"):   # タップして出す（第259弾）
            ev["tapped"] = True
        if sst_bonus:
            ev["sst"] = True
        if stp_bonus:
            ev["stp"] = True
        if t.get("odrive"):
            ev["odrive"] = True
            ev["odrive_civs"] = list(t.get("odrive_civs", []))
        if paid_snapshot:   # フォートE: 移動で印が消えるためイベントに載せて出し直す（odrive と同じ作法）
            ev["summon_tapped"] = [dict(e, ref=list(e["ref"])) for e in paid_snapshot]
        if fuel_snapshot:   # 第189弾: 同上
            ev["summon_fuel"] = [list(r) for r in fuel_snapshot]
        if t.get("alt"):
            ev["alt"] = True
        if t.get("vivid"):
            ev["vivid"] = True
        if t.get("via"):
            ev["via"] = t["via"]   # 出し方の印（第149弾。D・D・D で出した時は via: d_d_d）
        if d.bazurenda:
            ev["bazurenda"] = t.get("bz_count", 0)
        if t.get("evo"):
            ev["stack_on"] = t["evo"][0]
            ev["evolution"] = True   # 進化として重ねた印（第150弾: evolve_base レコードは進化の時だけ出す。無月の門の summon_on には付けない）
            if len(t["evo"]) > 1:
                ev["stack_more"] = t["evo"][1:]
        eng._push(eng.ev_task(ev))
    elif d.is_permanent() or d.is_tamaseed_creature():      # タマシード（タマシード/クリーチャーを含む）・フィールド・クロスギア: 実行（展開・ジェネレート）したらバトルゾーンに出る（315.2, 308.2, 303.2）
        ev = {"ev": "move", "subject": ref, "from": from_zone, "to": "bz", "reason": "put",
              "controller": p, "via": t.get("via") or "generate", "unpaid": bool(t["free"])}
        if "aura" in d.types and t.get("aura_host"):
            ev["cross_host"] = list(t["aura_host"])   # 出た上で付け先に付け、cross イベントを発表する
        # 出し方の印（第149弾）: play_self の via があればそちらを優先し、無ければ従来どおり generate
        if sst_bonus:
            ev["sst"] = True
        if fuel_snapshot:   # 第189弾: 移動で消える召喚時燃料の記録を出し直す
            ev["summon_fuel"] = [list(r) for r in fuel_snapshot]
        if d.bazurenda:
            ev["bazurenda"] = t.get("bz_count", 0)
        if t.get("evo"):   # 進化クロスギア（第304弾）: クリーチャー形と同じく進化元の上に重ねる
            ev["stack_on"] = t["evo"][0]
            ev["evolution"] = True   # 進化として重ねた印（クリーチャー形と同じ）
            if len(t["evo"]) > 1:
                ev["stack_more"] = t["evo"][1:]
        eng._push(eng.ev_task(ev))
    else:   # 呪文: 唱えた → 書かれた順に解決 → 最終段階として墓地へ（605.2f）
        if t.get("recycle"):   # リサイクル（第172弾）: 唱えた後は墓地に置くかわりに山札の一番下へ
            t["resolve_to"] = "deck"
            t["resolve_position"] = "bottom"
        if t.get("grave_cast"):   # 墓地から唱えた呪文（第226弾）: 唱えた後は墓地に置くかわりに山札の一番下へ
            t["resolve_to"] = "deck"
            t["resolve_position"] = "bottom"
            if t.get("once_src") is not None:   # 許可の回数制限（ターン1回）を使い切る
                s.turn_counters[f"cast_once:{t['once_src']}"] = True
        if t.get("mana_cast") and d.mana_cast_bottom:   # マナゾーンから唱えた呪文（第470弾）: 唱えた後は墓地に置くかわりに山札の一番下へ（面の宣言がある時だけ）
            t["resolve_to"] = "deck"
            t["resolve_position"] = "bottom"
        env = {"you": p, "self": ref, "vars": {}}
        if t.get("launcher"):
            env["vars"]["launcher"] = [list(r) for r in t["launcher"]]   # ランチャーEでタップしたクリーチャー（第233弾）
        if t.get("st"):
            env["in_st"] = True
        if t.get("alt"):
            env["alt_paid"] = True
        if t.get("vivid"):
            env["vivid_paid"] = True
        if t.get("recycle"):
            env["recycle_paid"] = True
        if t.get("via") == "d_d_d":
            env["ddd_paid"] = True   # D・D・D で唱えた（第149弾。「この呪文を『D・D・D』で唱えたなら」）
        if t.get("via_card"):   # 第902弾: 特定カードの能力で唱えた（cast_via_named の照合用。op_play_free が刻む）
            env["cast_via"] = t["via_card"]
            env["cast_from"] = from_zone
        spell_ops = list(d.spell) + (list(d.sst_spell) if s.cards[cid].sst else []) \
            + (list(d.stp_spell) if s.cards[cid].stp else []) \
            + (list(d.odrive_spell) if s.cards[cid].odrive else []) \
            + (list(d.kicker["then"]) if getattr(d, "kicker", None) and t.get("kicker_paid") else [])
        reps = 1 + (s.cards[cid].bazurenda if d.bazurenda else 0)   # バズレンダ呪文は能力を1+追加回数使う
        cev = {"ev": "cast", "player": p, "subject": ref, "unpaid": bool(t["free"]),
               "from": from_zone}   # 唱えた元のゾーン（第226弾: 「手札から唱えた時」の照合用）
        s.turn_counters[f"casts:{p}"] = s.turn_counters.get(f"casts:{p}", 0) + 1   # 第261弾: このターン唱えた呪文の数（cast_limit の照合用）
        if t.get("vivid"):
            cev["vivid"] = True
        if t.get("recycle"):
            cev["recycle"] = True
        if t.get("via"):
            cev["via"] = t["via"]   # 出し方の印（第149弾。when: {event: cast, via: d_d_d} の照合用）
        if t.get("st"):
            cev["via"] = "s_trigger"   # 第858弾: S・トリガーで唱えた印
        if t.get("rinne"):
            cev["via"] = "rinne"   # 輪廻∞（第267弾）: バトルゾーンから唱えた印（マナ・チャージ誘発の照合用）
        # 第898弾: バズレンダの繰り返しは子タスクを都度生成する。
        # [child] * reps は同一 dict の繰り返しで、1回目の実行で pc が
        # 進んだ同じオブジェクトが2回目以降も積まれ、即 pop されて
        # 実行されない（実測: 追加2回支払ってもドローは1回）。第26弾の
        # T078 はクリーチャー（誘発の繰り返しは events.py の別経路）の
        # ため未検出だった既存の不具合で、登録済みバズレンダ呪文にも
        # 同じ影響がある。vars も回ごとに新しくする（op_repeat_spell
        # と同形）。spell_after は繰り返しの外で1回だけ実行する。
        tasks = [eng.ev_task(cev), *[eng._child(spell_ops, dict(env, vars={})) for _ in range(reps)]]
        if d.spell_after:   # 第898弾: バズレンダで繰り返されない後区画（解決中の1回限り。解決後の移動より前）
            tasks.append(eng._child(d.spell_after, env))
        if not t.get("rinne"):   # 輪廻∞（第267弾）: カードはバトルゾーンに残るので解決後の移動は無い
            tasks.append(eng.ev_task({"ev": "move", "subject": ref, "from": from_zone, "to": t.get("resolve_to", "hand" if cyc else d.resolve_to),
                                      "reason": "resolve", "position": t.get("resolve_position", d.resolve_position or "top"),
                                      **({"via": "s_trigger"} if t.get("st") else {}),   # 第858弾: 解決後移動にも経路印（replace when via 照合用）
                                      **({"face_down": True} if d.resolve_face_down else {})}))   # 水晶チャージャー（第228弾）: 裏向きで置く
        if d.after_resolve:
            tasks.append(eng._child(d.after_resolve, env))
        eng._push(*tasks)
    if t.get("reduced") and ch0["opt_reduce"].get("then"):   # 減らして実行したら、そのターンの終わりに処理する。実行の解決より後に積む＝先に処理する
        then = ch0["opt_reduce"]["then"]
        if then == "entry_destroy":   # 第310弾: 減らして実行したら、このターン、このクリーチャーがバトルゾーンに出た時に自分のクリーチャーを1体破壊する。遅延誘発の登録は移動イベントより先に処理される（後に積んだ子タスクが先に動く）ため、出た時の照合に間に合う
            eng._push(eng._child([{"op": "delayed_trigger", "when": {"event": "move", "to": "bz", "subject": "self"},
                                   "effect": [{"op": "move", "select": {"zone": "bz", "owner": "you",
                                                                        "filter": {"types": ["creature"]}, "count": 1},
                                               "to": "graveyard", "reason": "destroy"}]}],
                                 {"you": p, "self": ref, "vars": {}}))
        elif then in ("entry_break_own_shield", "enters_tapped", "opp_may_shield_add"):   # 第844弾: 減らして実行したら、出た時に自分のシールドを1つブレイク／タップして出る
            eff = [{"op": "break", "player": "you", "count": 1}] if then == "entry_break_own_shield" else \
                  [{"op": "may", "player": "opp", "body": [{"op": "move", "select": {"zone": "deck", "owner": "opp", "from_top": 1, "count": 1}, "to": "shield", "reason": "put"}]}] if then == "opp_may_shield_add" else \
                  [{"op": "tap", "select": {"ref": "self_entered"}}]
            eng._push(eng._child([{"op": "delayed_trigger", "when": {"event": "move", "to": "bz", "subject": "self"},
                                   "effect": eff}], {"you": p, "self": ref, "vars": {}}))
        elif then == "destroy_own":   # 第518弾: 減らして実行したら、このターンの終わりに自分のクリーチャーを1体選んで破壊する（マスターB・A・D。entry_destroy のターン終わり版）
            eng._push(eng._child([{"op": "delayed_trigger", "when": {"event": "turn_end"},
                                   "effect": [{"op": "move", "select": {"zone": "bz", "owner": "you",
                                                                        "filter": {"types": ["creature"]}, "count": 1},
                                               "to": "graveyard", "reason": "destroy"}]}],
                                 {"you": p, "self": ref, "vars": {}}))
        elif then == "attack_destroy":   # 第545弾: 減らして実行したら、このターン、このクリーチャーが攻撃する時、その攻撃の後でこのクリーチャーを破壊する（ブランド＜ガイアール・ゼロ.Star＞型。第319弾の形A＝attack_end の delayed_trigger。effect は実行時に組み立てるためマクロ destroy でなく move 形で書く＝destroy の then と同じ）
            eng._push(eng._child([{"op": "delayed_trigger", "when": {"event": "attack_end", "subject": "self"},
                                   "effect": [{"op": "move", "select": {"ref": "self_entered"},
                                               "to": "graveyard", "reason": "destroy"}]}],
                                 {"you": p, "self": ref, "vars": {}}))
        elif then == "attack_destroy_require":   # 第726弾: 減らして実行したら、このターンこのクリーチャーは可能なら攻撃し、その攻撃の後で破壊する（我我我ガイアール・ブランド型）。attack_destroy に「可能なら攻撃する」を重ねた形: require [attack] は出場時に付ける必要があるため、move to bz の delayed_trigger で modify を登録する（entry_destroy と同じ登録方式）
            eng._push(eng._child([{"op": "delayed_trigger", "when": {"event": "attack_end", "subject": "self"},
                                   "effect": [{"op": "move", "select": {"ref": "self_entered"},
                                               "to": "graveyard", "reason": "destroy"}]},
                                  {"op": "delayed_trigger", "when": {"event": "move", "to": "bz", "subject": "self"},
                                   "effect": [{"op": "modify", "select": {"ref": "self_entered"},
                                               "mod": {"require": ["attack"]}, "duration": "end_of_turn"}]}],
                                 {"you": p, "self": ref, "vars": {}}))
        else:
            end = [{"op": "move", "select": {"ref": "self_entered"}, "to": "graveyard", "reason": "destroy"}] if then == "destroy" else \
                  [{"op": "move", "select": {"ref": "self_entered"}, "to": "hand", "reason": "return"}] if then == "return_hand" else \
                  [{"op": "move", "select": {"ref": "self_entered"}, "to": "deck", "reason": "put", "position": "bottom"},
                   {"op": "draw", "count": 1}]
            eng._push(eng._child([{"op": "delayed_trigger", "when": {"event": "turn_end"}, "effect": end}],
                                 {"you": p, "self": ref, "vars": {}}))
    if t.get("once_src") is not None and from_zone in ("graveyard", "mana", "deck", "hand", "hyper"):   # 回数制限つき許可（ターン1回）を使った（第334弾: 山札の上からも消費する。第510弾: 手札からの無料召喚も消費する）
        s.turn_counters[f"summon_once:{t['once_src']}"] = True
    if t.get("rush") and from_zone == "graveyard" and d.is_creature() and ("abyss_rush" in d.keywords or t.get("abyss")):   # アビスラッシュの付随処理（素の墓地召喚には付けない）
        s.turn_counters[f"rush:{cid}"] = s.turn      # このターン、召喚酔いでもプレイヤーを攻撃できる
        eng._push(eng._child([{"op": "delayed_trigger", "when": {"event": "turn_end"},
                               "effect": [{"op": "move", "select": {"ref": "self_entered"},
                                           "to": "deck", "reason": "put", "position": "bottom"}]}],
                             {"you": p, "self": ref, "vars": {}}))   # ターンの終わりに山札の下へ
    if t.get("sac"):       # ササゲール: 軽減したら破壊する（支払いの一部。実行の解決より先に行う）
        # 第847弾: sac_reduce_used（subject: 軽減先、src: ササゲール持ち）を破壊より先に発表する
        eng._push(eng.ev_task([{"ev": "move", "subject": s.ref(c), "to": "graveyard", "reason": "destroy"}
                               for c in t["sac"]]))
        eng._push(eng._child([{"op": "delayed_trigger", "when": {"event": "move", "to": "bz", "subject": "self"},
                               "effect": [{"op": "emit_sac_reduce_used"}]}],
                             {"you": p, "self": ref, "vars": {"sac_srcs": [s.ref(c) for c in t["sac"]]}}))
    return None
