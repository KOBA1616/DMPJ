"""効果DSLのコア語彙。新しい op はここ（または別モジュール）で @op("名前", 引数=型) を付けて登録する。
引数の型は defs.py の検証と schema.py の JSON Schema 生成に使われる。"""
from __future__ import annotations

import copy

from ..base.types import GachaTask, JankenTask
from ..cards.defs import FILTER_EXPR_KEYS
from .registry import op, task


@op("unlink", select="selector", **{"as": "str?"})
def op_unlink(eng, t, op, env):
    """リンクを外す（第764弾）: 選んだゴッドの G・リンクを外す（eng.unlink の効果 op 化。
    中央G・リンクの宣言手順にある unlink とは別に、効果で「ゴッド1体のリンクを外す／
    すべてのゴッドのリンクを外す」ために使う。残りが1枚だけになればそのリンクも解消する
    （eng.unlink の既定）。リンクしていない対象には何もしない。
    as を付けると、外したカードの参照を変数に入れる（「そうした場合」の分岐用）。"""
    cids, d = eng.select(t, op["select"], env)
    if d:
        return d
    for cid in cids:
        eng.unlink(cid)
    if op.get("as"):
        env.setdefault("vars", {})[op["as"]] = [eng.s.ref(c) for c in cids]
    return None

@op("uncross", select="selector")
def op_uncross(eng, t, op, env):
    """クロスを外す（第170弾）: 選んだクロスギアの crossed を外す。ギアはバトルゾーンに残る（303.5）。
    「クリーチャーにクロスしてあるクロスギアをすべて、クリーチャーから外す」（dm17-012 型）。"""
    cids, d = eng.select(t, op["select"], env)
    if d:
        return d
    for cid in cids:
        eng.s.mut_card(cid).crossed = None
    return None

@op("cross_free", gear="selector", to="selector")
def op_cross_free(eng, t, op, env):
    """コストを支払わずにクロスする（第195弾）: gear セレクタで選んだクロスギア
    すべてを、to セレクタで選んだクリーチャー1体にクロスする。効果によるクロスで、
    メインステップの通常クロス（cross_free 許可）とは別系統。支払いは無い。"""
    # 参照系セレクタ（ref / crossed_to 等）は決定を出さないので candidates で引く
    # （op_swap と同じ作法。select を2回呼ぶと os の chosen が衝突する）
    ref_like = ("ref", "crossed_to", "host_of", "under_of", "bundle_of")
    if any(k in op["gear"] for k in ref_like):
        gears = eng.candidates(op["gear"], env)
    else:
        gears, d = eng.select(t, op["gear"], env, no_ignore=True)   # 第916弾: ギア自体は効果の対象ではない
        if d:
            return d
    if any(k in op["to"] for k in ref_like):
        targets = eng.candidates(op["to"], env)
    else:
        targets, d = eng.select(t, op["to"], env, no_ignore=True)   # 第916弾: クロス先は効果の対象ではない
        if d:
            return d
    if not gears or not targets:
        return None
    tg = eng.s.ref(targets[0])
    for cid in gears:
        eng.s.mut_card(cid).crossed = list(tg)
    # 第770弾: クロスしたことをイベントとして発表する（when: {event: cross, subject: ギア, target: クリーチャー}）
    eng._defer(t, [eng.ev_task([{"ev": "cross", "subject": eng.s.ref(cid), "target": list(tg),
                                 "controller": eng.s.cards[cid].controller} for cid in gears], env)])
    return None


@op("move", select="selector", to="zone", reason="reason", position="position?", card_only="bool?",
    order="str?", order_by="player?", tapped="bool?", untapped="bool?", face_up="bool?", face_down="bool?", seal="int?", stack_on="selector?",
    stack_evo="bool?", evo_source="selector?", strigger="str?", no_trigger="bool?", **{"as": "str?"})
def op_move(eng, t, op, env):
    """ゾーン移動。as を付けると、移動した後のカード（新しいオブジェクト）を変数に入れる（「その〜」で使う）。
    card_only: カードとして動かす（109.2a）。進化クリーチャーの一番上だけが離れ、下は再構築される（801.4）。
    order: choose なら、2枚以上を山札に置く時の並びをプレイヤーが決める（「好きな順序で」）。
    答えの先頭が、置いたカードの中で一番上になる。
    order: shuffle なら、動かす集合だけをシャッフルしてから置く（「残りをシャッフルし、山札の下に置く」）。
    tapped: タップして置く（置かれた時点でタップ状態）。
    face_down: 裏向きのまま置く（マナゾーンのみ意味を持つ。水晶武装の裏向きマナになる）。
    strigger: off/on = 手札に加わるカードへの S・トリガーの印（off はその S・トリガーを使えない＝
    エメラル／エスケープ型。宣言の諮問でも抑えられ、移動後のカードに印が残る。バンドC2 U68）。
    stack_on: シールドの上に重ねて置く（第148弾。to: shield の時だけ）。対象の束は効果の使用者が選ぶ
    （セレクタの owner は候補の絞り込み。相手のシールドに重ねる時は owner: opp と書く）。
    重ねる先のシールドが無い場合は置けないので、移動自体を行わない。"""
    target_ref = None
    evo_source_ref = None
    evo_source_done = False
    if "stack_on" in op:
        os_ = t.setdefault("os", {})
        if "move_cids" not in os_:
            cids, d = eng.select(t, op["select"], env)
            if d:
                return d
            os_["move_cids"] = list(cids)
            os_.pop("chosen", None)   # 2段目の選択（重ねる先）を新たに聞けるようにする（put_under と同じ型）
        cids = os_["move_cids"]
        if cids:
            tgt, d = eng.select(t, op["stack_on"], env, no_ignore=True)   # 第916弾: 重ね先シールドは効果の対象ではない
            if d:
                return d
            if tgt:
                target_ref = eng.s.ref(tgt[0])
            else:
                cids = []   # 重ねる先のシールドが無い: 置けないので移動しない
    elif op.get("stack_evo") and "evo_source" in op:
        # 重ね先を固定する（第173弾）: 「このクリーチャーの上に置く」等。選択を2段に分け、
        # 1段目の答えを残す（stack_on と同じ型）。重ね先が無ければ置けないので移動しない
        os_ = t.setdefault("os", {})
        if "move_cids" not in os_:
            cids, d = eng.select(t, op["select"], env)
            if d:
                return d
            os_["move_cids"] = list(cids)
            os_.pop("chosen", None)
        cids = os_["move_cids"]
        if "evo_source_ref" not in os_:
            srcs, d = eng.select(t, op["evo_source"], env, no_ignore=True)   # 第916弾: 進化元は効果の対象ではない
            if d:
                return d
            os_["evo_source_ref"] = eng.s.ref(srcs[0]) if srcs else None
        evo_source_ref = os_["evo_source_ref"]
        evo_source_done = True
    else:
        cids, d = eng.select(t, op["select"], env)
        if d:
            return d
    if op.get("order") == "shuffle" and len(cids) > 1:
        from .state import rng_below
        for i in range(len(cids) - 1, 0, -1):   # ヨビニオンの残り処理と同じ Fisher-Yates
            j = rng_below(eng.s, i + 1)
            cids[i], cids[j] = cids[j], cids[i]
    if op.get("stack_evo"):
        # 重ね出し（put_evolution_stacking）: 選んだカードを1体ずつ順に出し、進化クリーチャーは
        # その都度選んだ進化元に重ねる（put_stacked タスクへ引き渡す）
        task = {"t": "put_stacked", "cids": list(cids), "all_cids": list(cids), "player": env["you"],
                "env": env, "reason": op["reason"], "tapped": bool(op.get("tapped")),
                "face_up": bool(op.get("face_up"))}
        if op.get("evo_source"):   # 重ね先を固定する（第173弾）: 解決時に進化元の適格性も照合する
            if not evo_source_done or evo_source_ref is None:
                return None   # 重ね先が無い: 置けないので移動しない
            task["evo_source"] = evo_source_ref
        if op.get("seal"):
            task["seal"] = op["seal"]
        if "as" in op:
            task["bind"] = op["as"]
        eng._defer(t, [task])
        return None
    if op.get("order") == "choose" and op["to"] == "deck" and len({eng.s.cards[c].defn for c in cids}) > 1:
        # 第917弾: order_by で並びを決めるプレイヤーを変える（既定 you。「相手はそれらを好きな順序で山札の下に置く」）。
        a, d = eng.ask(t, eng._rel(op.get("order_by", "you"), env), "order_cards", [eng._card_option(c, True) for c in cids], len(cids), len(cids))
        if d:
            return d
        cids = [cids[i] for i in a]
        if op.get("position", "top") == "top":
            cids = cids[::-1]        # 1枚ずつ一番上に置かれるので、最後に置いたものが一番上になる
    shield_out = []     # 効果でシールドを手札に加える時は、S・トリガー等の使用宣言ができる（113.6）
    if op["to"] == "hand":
        shield_out = [c for c in cids if eng.s.cards[c].zone == "shield"]
    by_owner = {}
    for c in shield_out:
        by_owner.setdefault(eng.s.cards[c].controller, []).append(c)
    out_tasks = [{"t": "break", "victim": p, "by": env["you"], "count": len(cs), "phase": 1, "chosen": cs,
                  "in_effect": bool(env.get("in_st")), "reason": op["reason"], "fire_break": False,
                  **({"strigger": op["strigger"]} if op.get("strigger") else {})}
                 for p, cs in sorted(by_owner.items(), key=lambda kv: kv[0] != eng.s.active)]   # ターン・プレイヤー側が先（111.1）
    evs = [{"ev": "move", "subject": eng.s.ref(c), "to": op["to"], "reason": op["reason"],
            "position": op.get("position", "top")} for c in cids if c not in shield_out]
    if op.get("card_only"):
        for e in evs:
            e["card_only"] = True
    if op.get("tapped"):
        for e in evs:
            e["tapped"] = True
    if op.get("untapped"):
        for e in evs:
            e["untapped"] = True   # 「かわりにアンタップして置く」: 移動に焼き付いたタップ（多色マナ等）を置かれた時点で外す
    if op.get("face_up"):
        for e in evs:
            e["face_up"] = True
    if op.get("face_down"):
        for e in evs:
            e["face_down"] = True
    if op.get("seal"):
        for e in evs:
            e["seal"] = op["seal"]   # バトルゾーンに出る時、封印を付けた状態で出る（出た時能力は無視される）
    if op.get("strigger"):
        for e in evs:
            e["strigger"] = op["strigger"]   # 手札に加わるカードへの S・トリガーの印（off=使えない／on=得る。バンドC2 U68）
    if op.get("no_trigger"):
        for e in evs:
            e["no_trigger"] = True   # この移動でバトルゾーンに出たカード自身の出た時能力は誘発しない（第213弾）
    if target_ref is not None:
        for e in evs:
            e["shield_stack"] = target_ref   # シールドの束の上に重ねる（第148弾。イベントのキーは進化の stack_on と分ける: あちらは _record_for が stacked として照合する）
    bind = [{"t": "bind", "env": env, "name": op["as"], "cids": cids, "zone": op["to"]}] if "as" in op else []
    if not evs and not out_tasks:
        if bind:
            env.setdefault("vars", {})[op["as"]] = []
        return None
    if op["to"] == "bz":   # バトルゾーンへ複数枚は1枚ずつ（409.1e）
        eng._defer(t, [eng.ev_task(e, env) for e in evs] + bind)
    else:                  # それ以外は同時（400.7）
        eng._defer(t, ([eng.ev_task(evs, env)] if evs else []) + out_tasks + bind)
    return None


@op("shield_deck_swap", player="player?")
def op_shield_deck_swap(eng, t, op, env):
    """シールドと山札を入れ替える（第901弾: オールサンライズ）:
    自分のシールドをすべてまとめてシャッフルし、裏向きにして1つのシールドにする。
    その後、そのシールドの束と自分の山札を入れ替える（山札は1つのシールドになる）。
    手順: (1) シールドのトップを山札の下へ（束の下のカードは _apply_one が一緒に動かす）。
    山札の先頭1枚をシールドへ。この順序なら山札を一度も空にしないため
    deck_emptied（104.2b）の誤記録を避けられる。(2) 残りの山札を move + stack_on で
    束のトップへ重ねる（bind で新しい参照を取り直す）。(3) 山札をシャッフルする
    （シャッフルされた旧シールドが山札になる）。空のシールド／空の山札は無操作。"""
    p = eng._rel(op.get("player", "you"), env)
    shields = list(eng.s.zones["shield"][p])
    deck = list(eng.s.zones["deck"][p])
    if not shields and not deck:
        return None
    evs = [{"ev": "move", "subject": eng.s.ref(c), "to": "deck",
            "reason": "put", "position": "bottom"} for c in shields]
    if deck:
        evs.append({"ev": "move", "subject": eng.s.ref(deck[0]), "to": "shield",
                    "reason": "put", "position": "top"})
    tasks = [eng.ev_task(evs, env)]
    rest = deck[1:]
    if deck and rest:
        env["vars"]["swap_rest"] = [eng.s.ref(c) for c in rest]
        tasks.append({"t": "bind", "env": env, "name": "swap_top",
                      "cids": [deck[0]], "zone": "shield"})
        tasks.append(eng._child([{"op": "move", "select": {"ref": "swap_rest"},
                                  "to": "shield", "reason": "put",
                                  "stack_on": {"ref": "swap_top"}}], env))
    if shields:
        tasks.append(eng._child([{"op": "shuffle", "player": "you", "zone": "deck"}], env))
    eng._defer(t, tasks)
    return None


@op("together", body="ops")
def op_together(eng, t, op, env):
    """body の move をすべて同時に行う（「Aを〜に戻し、同時に、Bを〜に置く」。400.7 同時の移動）。
    対象は移動の前にすべて決める。1つのイベントの束で動くので、途中の状態を誘発や置換が見ることはない。
    body は move だけで、対象は count: all か ref（プレイヤーの選択を挟まないもの）に限る。"""
    evs, binds = [], []
    for sub in op["body"]:
        if sub.get("op") != "move" or sub.get("position") or sub.get("card_only") or sub.get("order"):
            raise ValueError("together: body must be plain move ops")
        sel = sub["select"]
        if "ref" not in sel and sel.get("count") != "all":
            raise ValueError("together: move targets must be count: all or ref")
        cids = [c for c in eng.candidates(sel, env)
                if not eng._ignores_effect_from(c, env.get("self"))]   # 第916弾: 無視するカードは動かさない
        evs += [{"ev": "move", "subject": eng.s.ref(c), "to": sub["to"], "reason": sub["reason"],
                 "position": "top", **({"tapped": True} if sub.get("tapped") else {}),
                 **({"face_down": True} if sub.get("face_down") else {})} for c in cids]
        if "as" in sub:
            binds.append({"t": "bind", "env": env, "name": sub["as"], "cids": cids, "zone": sub["to"]})
    if evs:
        eng._defer(t, [eng.ev_task(evs, env)] + binds)
    return None


@op("draw", player="players?", count="expr?")
def op_draw(eng, t, op, env):
    """カードを引く。1枚ずつ（114.2）。player: each（各プレイヤー）はターン・プレイヤーが指定枚数を引いてから
    非ターン・プレイヤーが引く（114.2a）。"""
    who = op.get("player", "you")
    ps = [eng.s.active, 1 - eng.s.active] if who == "each" else [eng._rel(who, env)]
    n = eng.eval_expr(op.get("count", 1), env)
    eng._defer(t, [eng.ev_task({"ev": "draw", "player": p}, env) for p in ps for _ in range(n)])


@op("tap", select="selector", no_untap_next="bool?")
def op_tap(eng, t, op, env, kind="tap"):
    """no_untap_next: フリーズ等。そのクリーチャーは、次の持ち主のターンのはじめにアンタップしない。"""
    cids, d = eng.select(t, op["select"], env)
    if d:
        return d
    if kind == "tap":   # 第769弾: 「相手はこのクリーチャーをタップできない」（be_tapped の deny）は効果のタップを止める
        cids = [c for c in cids if eng.permits(c, "be_tapped", by_player=env["you"])]
    if kind == "untap":   # 第833弾: 「ターンのはじめ以外、アンタップしない」（be_untapped の deny）は効果のアンタップを止める
        cids = [c for c in cids if eng.permits(c, "be_untapped", by_player=env["you"])]
    if kind == "tap" and op.get("no_untap_next"):
        for c in cids:
            eng.s.mut_card(c).no_untap_next = True
    if cids:
        eng._defer(t, [eng.ev_task([{"ev": kind, "subject": eng.s.ref(c)} for c in cids], env)])
    return None


@op("untap", select="selector")
def op_untap(eng, t, op, env):
    return op_tap(eng, t, op, env, "untap")


@op("hyper_release", select="selector")
def op_hyper_release(eng, t, op, env):
    """ハイパーモードの解放（効果による）: 選んだクリーチャーの旗を立てる。
    ハイパー化（メインステップの hyper_act: 自分の他のクリーチャー1体をタップする手順）とは
    別物で、コストは伴わない。タップ・イベント・タスクは発行しない（Zラッシュの直接付与と同じ）。
    期限は書かない: 「次の自分のターンのはじめまで」は st_start の無条件解除（turn.py）と一致する。
    ハイパー面を持たない対象には旗を立てない（選択自体は文面どおり行い、効果だけが空振りする）。
    候補が0体なら select が決定を出さず、そのまま不発する。"""
    cids, d = eng.select(t, op["select"], env)
    if d:
        return d
    for c in cids:
        if eng.fdef(c).hyper or eng.fdef(c).over_hyper:
            eng.s.mut_card(c).hyper = True
    return None


@op("flip_down", select="selector")
def op_flip_down(eng, t, op, env):
    """水晶武装: マナゾーンのカードを裏向きにする。裏向きのマナは無色として扱う（支払いの文明に数えない）。
    シールドゾーンの表向きのカードを裏向きに戻すのにも使う（第148弾）。どちらもイベントは作らない。"""
    cids, d = eng.select(t, op["select"], env)
    if d:
        return d
    for c in cids:
        card = eng.s.mut_card(c)
        if card.zone == "mana":
            card.face_down = True
        elif card.zone == "shield":
            card.face_up = False
    return None


@op("flip_face", select="selector")
def op_flip_face(eng, t, op, env):
    """面裏返し（WDフィールド等）: バトルゾーンの flip カードの面を切り替える。
    同じオブジェクトのまま（gen・タップ状態・継続的効果・付着は維持）。flip でない対象・
    バトルゾーン外は空振り。flip イベントを発行する。"""
    cids, d = eng.select(t, op["select"], env)
    if d:
        return d
    evs = []
    for c in cids:
        card = eng.s.cards[c]
        if card.zone != "bz" or not eng.cdef(c).flip:
            continue
        eng.s.mut_card(c).face = 1 - max(card.face, 0)
        evs.append({"ev": "flip", "subject": eng.s.ref(c), "controller": card.controller})
    if evs:
        eng._defer(t, [eng.ev_task(evs, env)])
    return None


@op("freeze", select="selector")
def op_freeze(eng, t, op, env):
    """タップさせずに「次の持ち主のターンのはじめにアンタップしない」印を付ける（第539弾）。
    tap の no_untap_next と同じ印（Card.no_untap_next）を、タップのイベントなしで付ける
    （hyper_release／flip_down と同じ旗立て型）。対象がタップしているかどうかは問わない。
    印は持ち主のターン開始のアンタップステップで消費される（turn.py）。
    「相手のクリーチャーは次の相手のターンのはじめにアンタップしない」のような、
    タップを伴わない全体・選択の凍結に使う。"""
    cids, d = eng.select(t, op["select"], env)
    if d:
        return d
    for c in cids:
        eng.s.mut_card(c).no_untap_next = True
    return None


@op("flip_up", select="selector")
def op_flip_up(eng, t, op, env):
    """カードを表向きにする（第148弾）: シールドゾーンのカードは表向きにし（公開を記録する）、
    マナゾーンの裏向きカードは表向きに戻す（エターナル・Κ 等）。イベントは作らないので
    「表向きで置かれた時」は誘発しない（向きを変えただけ。ギャラクシールドのターン開始時召喚は
    状態条件で拾う）。両方向の選択は modal で書く。束の中のカードは bundle_of で指す。"""
    cids, d = eng.select(t, op["select"], env)
    if d:
        return d
    for c in cids:
        if not eng.permits(c, "flip_up"):   # 第831弾
            continue
        card = eng.s.mut_card(c)
        if card.zone == "shield":
            if not card.face_up:
                card.face_up = True
                eng.note_public("face_up", c)
        elif card.zone == "mana":
            card.face_down = False
    return None


@op("flip_face_down", select="selector")
def op_flip_face_down(eng, t, op, env):
    """第871弾: 表向きシールドを裏向きにする。"""
    cids, d = eng.select(t, op["select"], env)
    if d:
        return d
    for c in cids:
        card = eng.s.mut_card(c)
        if card.zone == "shield":
            card.face_up = False
    return None


@op("make_sideways", select="selector")
def op_make_sideways(eng, t, op, env):
    """第881弾: 山札内のカードを横向きにする（5.S.D.）。"""
    cids, d = eng.select(t, op["select"], env)
    if d:
        return d
    for c in cids:
        eng.s.mut_card(c).sideways = True
    return None


@op("dswitch")
def op_dswitch(eng, t, op, env):
    """Dスイッチ（第151弾）: 発生源の D2フィールドを上下逆さまにする（使用済みの旗 dswitched を立てる）。
    イベントは作らない（flip_up／flip_down と同じ直操作）。「ゲーム中で一度」はこの旗で数え、
    ゾーン移動でリセットされる（新しいオブジェクトとして出直したら再び使える）。
    能力の出し分け（使用済み・deny: [d_switch] の間は能力自体が出ない）は abilities() 側で行う。"""
    cid = env["self"][0]
    if eng.s.alive(env["self"]):
        eng.s.mut_card(cid).dswitched = True
    return None


@op("may", body="ops", label="str?", player="str?", **{"else": "ops?"})
def op_may(eng, t, op, env):
    decider = eng._rel(op.get("player", "you"), env)
    a, d = eng.ask(t, decider, "yes_no", [{"key": "yes"}, {"key": "no"}], prompt=op.get("label", ""))
    if d:
        return d
    if a[0] == 0:
        eng._defer(t, [eng._child(op["body"], env)])
    elif op.get("else"):   # 「そうしなければ」（アバレチェーンなど）
        eng._defer(t, [eng._child(op["else"], env)])
    return None


@op("modal", modes="oplists", count="int?", repeat="bool?", player="players?", unchosen_only="bool?")
def op_modal(eng, t, op, env):
    """「次のうちいずれか1つを選ぶ」「次の中から2回選ぶ（同じものを選んでもよい）」。選ぶのは効果の使用者。
    repeat なしは count 個の異なるモードを選び、書かれた順に解決する。repeat ありは1つずつ count 回選び、選んだ順に解決する。
    player（第338弾）: 選ぶプレイヤーを変える。「相手はそれを山札の上または下に置く」のように
    持ち主が選ぶ形では player: {owner_of: 変数名}（束縛したカードの持ち主）、相手固定なら "opp"。"""
    who = env["you"]
    if "player" in op:
        pl = op["player"]
        if isinstance(pl, dict) and "owner_of" in pl:
            refs = env.get("vars", {}).get(pl["owner_of"], [])
            if refs:
                who = eng.s.cards[refs[0][0]].controller
        else:
            who = eng._rel(pl, env)
    n = op.get("count", 1)
    used_key = None
    avail = list(range(len(op["modes"])))
    if op.get("unchosen_only"):   # 第854弾: このゲーム中まだ選んでいないものだけ
        used_key = f"modal_used:{env['self'][0]}:{env['self'][1]}"
        used = eng.s.game_counters.get(used_key, [])
        avail = [i for i in avail if i not in used]
        if not avail:
            return
    opts = [{"key": f"mode:{i}"} for i in avail]
    picked = t["os"].setdefault("picked", [])
    if op.get("repeat"):
        while len(picked) < n:
            a, d = eng.ask(t, who, "choose_mode", opts)
            if d:
                return d
            picked.append(avail[a[0]])
        order = picked
    else:
        a, d = eng.ask(t, who, "choose_mode", opts, n, n)
        if d:
            return d
        order = sorted(avail[i] for i in a)
    if used_key:
        eng.s.game_counters[used_key] = sorted(set(eng.s.game_counters.get(used_key, [])) | set(order))
    eng._defer(t, [eng._child(op["modes"][i], env) for i in order])


@op("if", cond="cond", then="ops?", **{"else": "ops?"})
def op_if(eng, t, op, env):
    branch = op.get("then", []) if eng.eval_cond(op["cond"], env) else op.get("else", [])
    eng._defer(t, [eng._child(branch, env)])


@op("repeat", times="expr?", body="ops", over="str?", **{"as": "str?"})
def op_repeat(eng, t, op, env):
    if "over" in op:   # 第233弾: 変数のカード1枚ずつに body を適用する（要素は as の変数に束ねる）
        refs = env.get("vars", {}).get(op["over"], [])
        name = op.get("as", "it")
        kids = []
        for r in refs:
            e2 = {**env, "vars": {**env.get("vars", {}), name: [list(r)]}}
            kids.append(eng._child(op["body"], e2))
        eng._defer(t, kids)
        return
    n = eng.eval_expr(op["times"], env)
    eng._defer(t, [eng._child(op["body"], env) for _ in range(n)])


@op("break", player="player?", count="expr?", st_first="bool?", chooser="player?")
def op_break(eng, t, op, env):
    """効果でブレイクする。出た S・トリガーは、この効果の処理が終わってから解決する（101.4d）。
    ただし S・トリガーの解決中のブレイクなら、すでに待機している効果より先にその場で解決する（101.4g）。
    st_first: 「ブレイクしてもよい。その後、…」のように、後続の文が S・トリガーの解決を待つ効果（エメラルーダ。koba 確認 2026-10-28）。
    宣言された S・トリガーをその場で先に解決してから、続きを処理する。"""
    eng._defer(t, [{"t": "break", "victim": eng._rel(op.get("player", "opp"), env),
                     "by": eng._rel(op["chooser"], env) if op.get("chooser") else env["you"],
                     "count": eng.eval_expr(op.get("count", 1), env), "phase": 0,
                     "in_effect": bool(env.get("in_st")) or bool(op.get("st_first")), **eng._breaker(env)}])


def _bake_refs(obj, eng, env):
    """生成時ベイク（バンドC2 基盤B4）: {declared: 名前} と {var: 名前} の式を、生成時点の値へ
    リテラルに固定する。宣言・変数は解決の後段（特性計算や dynamic の範囲照合）では env から
    読めないため、継続的効果へ持ち込む時はここで固定する。
    参照カードの特性式 {cost_of / power_of / name_of / races_of / civs_of: 名前} も同じ理由で焼く
    （第263弾: dynamic の範囲フィルタに「表向きにしたカードのコスト以下」を書くため）。
    {count: ...} 等の集合式そのものは焼かない（中に入れ子になった参照特性式だけ焼く）。"""
    if isinstance(obj, dict):
        if len(obj) == 1 and next(iter(obj)) in ("declared", "var", "cost_of", "power_of", "name_of", "races_of", "civs_of"):
            return eng.eval_expr(obj, env)
        return {k: _bake_refs(v, eng, env) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_bake_refs(v, eng, env) for v in obj]
    return obj


def _bake_only(mod, eng, env):
    """allow/deny 項目の only {var: 名前} を、生成時点の束縛参照の列へ固定する（第275弾）。
    _bake_refs の {var:} は「束縛した枚数」を返す数式なので、参照そのものが要る only は
    ベイクの前にここで焼く（焼いた後は int の列なので _bake_refs は素通しする）。"""
    if not isinstance(mod, dict):
        return mod
    mod = dict(mod)
    for k in ("allow", "deny"):
        entries = mod.get(k)
        if not isinstance(entries, list):
            continue
        out = []
        for e in entries:
            if isinstance(e, dict) and isinstance(e.get("only"), dict) and set(e["only"]) == {"var"}:
                e = dict(e)
                e["only"] = [list(r) for r in env.get("vars", {}).get(e["only"]["var"], [])]
            out.append(e)
        mod[k] = out
    return mod


@op("modify", select="selector", mod="mod", duration="duration?", dynamic="bool?", after_move="bool?", **{"if": "cond?"})
def op_modify(eng, t, op, env):
    """継続的効果を生成する。既定では解決時の範囲に固定（110.2e）。
    dynamic: true は「相手のクリーチャーは〜できない」のように、後から入ったカードにも及ぶ範囲指定。"""
    s = eng.s
    s.seq += 1
    mod = op["mod"]
    # only {var:...} は参照そのものを焼く（第275弾）。{var:} の数式ベイクより先に行う
    mod = _bake_only(mod, eng, env)
    # {declared:...} / {var:...} は生成時にベイクする（基盤B4。add_races は下の専用処理、gain は能力そのものなので対象外）
    mod = {k: (v if k in ("add_races", "gain") else _bake_refs(v, eng, env)) for k, v in mod.items()}
    if any(isinstance(r, dict) for r in mod.get("add_races", [])):
        # 式の種族（{race: 変数名} = choose_race で選んだ種族）は生成時の env で名前へ展開して固定する（第136弾）
        mod = dict(mod)
        mod["add_races"] = [name for r in mod["add_races"]
                            for name in (eng.eval_expr(r, env) if isinstance(r, dict) else [r])]
    ce = {"id": s.seq, "mod": mod, "duration": eng._duration(op.get("duration", "end_of_turn"), env),
          "controller": env["you"], "src": env["self"][0] if env.get("self") else None}
    if "if" in op:
        ce["cond"] = op["if"]   # 第862弾: 継続条件（評価のたびに照合）
    if "add_of" in op["mod"]:      # ダイナモ: このクリーチャー（効果の発生源）のパワーと能力を対象に加える
        ce["add_from"] = env["self"]
    if op.get("dynamic"):
        sel = op["select"]
        ce["affected"] = None
        # dynamic の範囲フィルタは特性計算のたびに env なしで照合されるため、宣言・変数の参照は生成時にベイクする（基盤B4）
        _f = _bake_refs(sel.get("filter", {}), eng, env)
        # 第523弾: 算術式の値（{sum: [{power_of: self}, -1]} 等）は _bake_refs では参照だけが
        # 焼かれて辞書のまま残り、env なしの filter_match が数値と比較できずに落ちる。
        # 式の値は生成時点の env で畳んでから格納する（参照式のベイクと同じ「生成時固定」の意味論）
        for _k in list(_f):
            _v = _f[_k]
            if _k in FILTER_EXPR_KEYS and isinstance(_v, dict) and _v \
                    and (any(k in _v for k in eng._LEGACY_EXPR_KEYS)
                         or (len(_v) == 1 and next(iter(_v)) in eng._EXPR_KEYS)):
                try:
                    _f[_k] = eng.eval_expr(_v, env)
                except Exception:
                    pass
        ce["filter"] = {"zone": sel.get("zone", "bz"), "owner": eng._rel(sel["owner"], env)
                        if sel.get("owner", "you") != "any" else "any",
                        "filter": _f}
    else:
        cids, d = eng.select(t, op["select"], env)
        if d:
            s.seq -= 1
            return d
        # after_move: 置換の中で移動する前の対象へ、移動後（gen+1）の姿に効く継続的効果。
        # 既にバトルゾーンにいる対象（移動が起きなかった／起きない場合）は現在の姿に
        # 付ける。無条件に gen+1 にすると、後日の無関係な移動で誤発動する。
        ce["affected"] = [[c, s.cards[c].gen + 1] if op.get("after_move") and s.cards[c].zone != "bz"
                          else s.ref(c) for c in cids]
    if mod.get("double_power"):      # 「パワーを2倍にする」: 生成時点のパワーを対象ごとに控え、加算として適用する（第141弾。範囲固定の効果のみ）
        ce["double_power"] = {r[0]: eng.chars_ro(r[0])["power"] for r in ce.get("affected") or []}
    if "add_of" in op["mod"]:   # 第322弾: ダイナモの使用を記録する。add_of はダイナモのキーワード能力だけが使う（keywords.yaml の2経路とも op_modify 経由）。
        # タップはコスト／トリガー効果として先に済んでおり、ここ（パワーと能力の付与）が使用の完了点。同じクリーチャーの2回目の使用は数えない
        # （「タップした自分のダイナモ１体につき」＝体数）。記録はターン開始で消える turn_counters（entered: と同じリスト型）。
        src = env.get("self")
        if src:
            key = f"dynamo_tap:{env['you']}"
            lst = s.turn_counters.setdefault(key, [])
            if src[0] not in lst:
                lst.append(src[0])
    s.continuous.append(ce)
    sba = eng._sba_tasks()
    if sba:   # パワー0以下になったら、この効果の続きより先に破壊する（703.4c, 111.2d）
        eng._defer(t, sba)
    return None


@op("rush", select="selector")
def op_rush(eng, t, op, env):
    """このターン、対象のクリーチャーは召喚酔いでもプレイヤーを攻撃できる（第243弾）。
    combat の _attack_options が読む rush:<cid> フラグを立てる。アビスラッシュの
    付随処理と同じ印だが、ターン終了時の山札送り等の付随処理は付けない。"""
    for cid in eng.candidates(op["select"], env):
        if eng._ignores_effect_from(cid, env.get("self")):   # 第916弾: 無視するカードにはラッシュを与えない
            continue
        eng.s.turn_counters[f"rush:{cid}"] = eng.s.turn
    return None


@op("cancel_attack")
def op_cancel_attack(eng, t, op, env):
    """進行中の攻撃を中止する（第251弾）。タスクスタック上の attack タスクに印を付け、
    h_attack が再開時にバトルもブレイクも行わず攻撃を終わらせる。攻撃が無ければ何もしない。"""
    for task in reversed(eng.s.tasks):
        if task.get("t") == "attack":
            task["cancelled"] = True
            break
    return None


@op("flip", select="selector?", to="bool?")
def op_flip(eng, t, op, env):
    """裏返す／表に戻す（両面フィールドの面の切り替え）。select 省略時はこのカード自身。to: false で表に戻す（既定 true）。
    イベントは作らない（hyper_release と同じ旗立て型）。バトルゾーンにあるカードだけが対象で、ゾーンを移ると表に戻る。"""
    if "select" in op:
        cids, d = eng.select(t, op["select"], env)
        if d:
            return d
    else:
        cids = [env["self"][0]] if env.get("self") and eng.s.alive(env["self"]) else []
    for c in cids:
        if eng.s.cards[c].zone == "bz":
            eng.s.mut_card(c).flipped = bool(op.get("to", True))
    return None


@op("mark", name="str", of_self="bool?", scope="str?")
def op_mark(eng, t, op, env):
    """印を付ける（cond の marked で読む）。「各ターン1度」「他のファイナル革命を使っていなければ」用。
    scope（バンドB 基盤 mark-scope）: 既定は turn（ターンが変わると消える）。
    attack はその攻撃の中だけ、game はゲーム中ずっと（game_counters。ターン開始で消えない。
    「ゲーム中に一度だけ」や極限ファイナル革命の使用履歴用）。
    of_self: このカード自身の印にする（cond の self_marked で読む。ターボラッシュ）。"""
    scope = op.get("scope", "turn")
    if scope not in ("turn", "attack", "game"):
        raise ValueError(f"mark scope must be turn/attack/game, got {scope!r}")
    store = eng.s.game_counters if scope == "game" else eng.s.turn_counters
    key = eng._mark_key(op["name"], scope, env) + \
        (f":{env['self'][0]}:{env['self'][1]}" if op.get("of_self") else "")
    store[key] = store.get(key, 0) + 1


@op("oni_time", player="player?")
def op_oni_time(eng, t, op, env):
    """このターン、そのプレイヤーの鬼タイム能力を、シールド合計6つ以下であるかのように使う（第909弾）。
    turn_counters に oni_time:<player> を立てる。eval_cond の鬼タイム形 cmp が読む。
    turn_counters は各ターン開始時にリセットされるため「このターン」の期限と一致する。"""
    eng.s.turn_counters[f"oni_time:{eng._rel(op.get('player', 'you'), env)}"] = 1
    return None


@op("shuffle", player="player?", player_from="str?", zone="zone?")
def op_shuffle(eng, t, op, env):
    """player_from: その変数の最初のカードの持ち主の山札をシャッフルする（「その持ち主は山札をシャッフルする」）。
    zone: シャッフルするゾーン（省略時は deck。第662弾: 冥界の手のシールドシャッフル用）。"""
    if "player_from" in op:
        refs = env.get("vars", {}).get(op["player_from"], [])
        if refs:
            eng._shuffle(eng.s.cards[refs[0][0]].controller, op.get("zone", "deck"))
        return
    eng._shuffle(eng._rel(op.get("player", "you"), env), op.get("zone", "deck"))


@op("win", player="player?")
def op_win(eng, t, op, env):
    winner = eng._rel(op.get("player", "you"), env)
    if eng._lose_immune(1 - winner, "effect"):   # 第188弾: 「相手はゲームに勝てない」は勝利効果も防ぐ
        return None
    eng.s.result = {"winner": winner, "reason": "effect", "turn": eng.s.turn}


@op("lose", player="player?")
def op_lose(eng, t, op, env):
    p = eng._rel(op.get("player", "you"), env)
    tasks = eng.game_lose(p, "effect")   # 敗北の置換（S-MAX進化など）を諮ってから確定する
    if tasks:
        eng._defer(t, tasks)


@op("pay_or_lose", cost="int", civs="any?")
def op_pay_or_lose(eng, t, op, env):
    """指定コストを自分のマナで支払う。支払えなければゲームに負ける（第217弾: 逆転撃の後払い）。
    支払いはカードを出す行為ではないので _mana_choices は raw_cost で数える
    （コスト増減・ブーストなし。マナの数字そのものを変える置換だけが効く）。
    払える場合は支払いは任意ではない（組の選択だけがプレイヤーの決定）。
    発生源（env の self）は支払いプールから外れるため、マナゾーンの外にある前提。"""
    s = eng.s
    p = env["you"]
    anchor = env["self"][0] if env.get("self") else next(iter(s.cards))
    choices = eng._mana_choices(anchor, p, None, cost=op["cost"], civs=op.get("civs"), raw_cost=True)
    if not choices:
        tasks = eng.game_lose(p, "effect")   # 敗北の置換を諮ってから確定する（op lose と同じ口）
        if tasks:
            eng._defer(t, tasks)
        return None
    opts = [{"key": "mana:" + ",".join(sorted(s.cards[c].defn for c in ch)), "cids": ch} for ch in choices]
    ans, dd = eng.ask(t, p, "pay_mana", opts)
    if dd:
        return dd
    if opts[ans[0]]["cids"]:
        # 支払いのマナタップをイベント化する（第436弾）。次の op の前に適用する
        eng._defer(t, [eng.ev_task([{"ev": "tap", "subject": s.ref(c)} for c in opts[ans[0]]["cids"]])])
    return None


@op("may_pay_mana", cost="int", **{"else": "ops?"})
def op_may_pay_mana(eng, t, op, env):
    """マナを支払ってもよい。支払わなければ else を実行する（第792弾）。
    「[1]を支払ってもよい。そうしなければ、このクリーチャーを破壊する」用。
    支払えない場合は else が確定する。"""
    s = eng.s
    p = env["you"]
    anchor = env["self"][0] if env.get("self") else next(iter(s.cards))
    choices = eng._mana_choices(anchor, p, None, cost=op["cost"], civs=[], raw_cost=True)
    if not choices:
        if op.get("else"):
            eng._defer(t, [eng._child(op["else"], env)])
        return None
    if not t.get("os", {}).get("may_pay_asked"):
        ans, dd = eng.ask(t, p, "yes_no", [{"key": "yes"}, {"key": "no"}],
                          prompt=f"マナ{op['cost']}を支払う")
        if dd:
            return dd
        t.setdefault("os", {})["may_pay_asked"] = True
        if ans[0] == 1:
            if op.get("else"):
                eng._defer(t, [eng._child(op["else"], env)])
            return None
    opts = [{"key": "mana:" + ",".join(sorted(s.cards[c].defn for c in ch)), "cids": ch} for ch in choices]
    ans, dd = eng.ask(t, p, "pay_mana", opts)
    if dd:
        return dd
    if opts[ans[0]]["cids"]:
        eng._defer(t, [eng.ev_task([{"ev": "tap", "subject": s.ref(c)} for c in opts[ans[0]]["cids"]])])
    return None


@op("play_paid", select="selector", player="player?")
def op_play_paid(eng, t, op, env):
    """コストを支払って召喚する／唱える（第793弾）。
    「山札の上から1枚目を見る。それがクリーチャーなら召喚してもよい。
    それが呪文なら唱えてもよい（コストは支払う）」用。支払えないカードは実行しない。"""
    cids, d = eng.select(t, op["select"], env)
    if d:
        return d
    who = eng._rel(op.get("player", "you"), env)
    tasks = []
    for c in cids:
        d_ = eng.cdef(c)
        faces = d_.faces or [d_]
        for fi, f in (enumerate(faces) if not d_.flip else [(0, faces[0])]):
            if eng._mana_choices(c, who, fi if d_.faces else None, limit=1):
                tasks.append(eng.play_task(c, who, False, fi if d_.faces else None))
                break
    if tasks:
        eng._defer(t, tasks)
    return None


@op("become", select="selector", duration="duration?")
def op_become(eng, t, op, env):
    """選んだクリーチャーになる（第896弾）: 解決時にモデルの印刷特性をスナップ
    ショットし、duration の間、このクリーチャー（env の self）の特性と能力を
    その写しに置き換える。継続的効果として s.continuous に載せ、期限切れは
    既存の仕組みに任せる。写すのは印刷値のみ（モデルの継続的効果は写さない。
    生成時固定は _bake_refs と同じ作法）。対象が無ければ何もしない。
    読み取りは core._copy_of（chars の基本テンプレート＋abilities の基本列）。"""
    if not env.get("self"):
        return None
    cids, d = eng.select(t, op["select"], env, no_ignore=True)   # 第916弾: モデルは効果の対象ではない
    if d:
        return d
    if not cids:
        return None
    model = eng.fdef(cids[0])
    snapshot = {
        "name": model.name, "power": model.power, "cost": model.cost,
        "civs": list(model.civs), "types": list(model.types),
        "races": list(model.races), "keywords": list(model.keywords),
        "abilities": copy.deepcopy(model.abilities),
        "crystal_soul": model.crystal_soul,
    }
    s = eng.s
    s.seq += 1
    # 第897弾: 置換の諮問中に become すると、対象はまだバトルゾーンにいない
    # （召喚では保留 hold、呪文の呼出では墓地など起点ゾーン）。元の出来事
    # が適用されると gen が1進む (400.5) ので、入場後の参照 [cid, gen+1]
    # を affected に載せる (selectors.py:1010 と同じ作法)。bz にある通常
    # の become では gen は変わらない。
    ref = list(env["self"])
    if s.cards[ref[0]].zone != "bz":
        ref[1] += 1
    s.continuous.append({"id": s.seq, "mod": {},
                         "duration": eng._duration(op.get("duration", "end_of_turn"), env),
                         "controller": env["you"], "src": env["self"][0],
                         "affected": [ref], "copy": snapshot})
    return None


@op("copy_abilities", select="selector", duration="duration?")
def op_copy_abilities(eng, t, op, env):
    """選んだカードの能力をすべて得る（第915弾）: 解決時にモデルの印刷能力を
    スナップショットし、duration の間、このカード（env の self）に継続的効果
    の mod.gain で与える。特性（パワー・名前・種族・文明など）は写さない
    （第896弾の op become との違い。become は特性ごと置き換える）。
    choukon 印の能力は除く（超魂Xは下のカードのもので、得る側自身の能力では
    ない。第903弾の become 側と同じ扱い）。対象が無ければ何もしない。
    読み取りは abilities() の ce mod.gain 分岐（負の添字 -1, -2, ...）。
    付与された誘発の種別は _active_grant_kinds が ce の gain から拾うため、
    収集される。"""
    if not env.get("self"):
        return None
    cids, d = eng.select(t, op["select"], env, no_ignore=True)   # 第916弾: モデルは効果の対象ではない
    if d:
        return d
    if not cids:
        return None
    model = eng.fdef(cids[0])
    snapshot = [copy.deepcopy(ab) for ab in model.abilities
                if not ab.get("choukon")]
    if not snapshot:
        return None
    s = eng.s
    s.seq += 1
    # 第897弾と同じ作法: 置換の諮問中など、対象がまだバトルゾーンにいない
    # 時に become すると gen が1進む。得る側も同じく、入場後の参照
    # [cid, gen+1] を affected に載せる。bz にある通常の付与では変わらない。
    ref = list(env["self"])
    if s.cards[ref[0]].zone != "bz":
        ref[1] += 1
    s.continuous.append({"id": s.seq, "mod": {"gain": snapshot},
                         "duration": eng._duration(op.get("duration", "end_of_turn"), env),
                         "controller": env["you"], "src": env["self"][0],
                         "affected": [ref]})
    return None


@op("no_lose", player="players?", duration="duration?", once="bool?", deck_out_only="bool?", non_attack_only="bool?")
def op_no_lose(eng, t, op, env):
    """敗北の防止（第188弾）: player は duration の間ゲームに負けない（＝相手はゲームに勝てない）。
    once: 一度だけ（敗北を防いだら消費する。「このターン中に一度、自分がゲームに負ける時、かわりに負けない」）。
    deck_out_only: 山札切れによる敗北だけを防ぐ（「自分の山札にカードがなくても、自分はゲームに負けない」）。
    non_attack_only: クリーチャーの攻撃による敗北（direct_attack）だけは防がない（第533弾）。
    継続的効果として s.continuous に載せ、duration の期限切れ（end_of_turn / until_next_own_turn_start /
    permanent）は既存の仕組みに任せる。mod は空で affected は空集合（特性には影響しない）。"""
    s = eng.s
    s.seq += 1
    who = op.get("player", "you")
    targets = (env["you"], 1 - env["you"]) if who == "each" else (eng._rel(who, env),)
    for p in targets:
        s.continuous.append({"id": s.seq, "mod": {}, "duration": eng._duration(op.get("duration", "end_of_turn"), env),
                             "controller": env["you"], "src": env["self"][0] if env.get("self") else None,
                             "affected": [],
                             "no_lose": {"player": p, "once": bool(op.get("once", False)),
                                         "deck_out_only": bool(op.get("deck_out_only", False)),
                                         "non_attack_only": bool(op.get("non_attack_only", False))}})
    return None


@op("action_limit", player="player?", attack="int?", block="int?", until="str")
def op_action_limit(eng, t, op, env):
    """攻撃/ブロック回数の制限（第254弾）: player は各ターン、クリーチャーで attack 回までしか
    攻撃できず、block 回までしかブロックできない。保留として s.action_limits に積み、
    期限（until: caster_next_turn_start = 唱えた側の次のターンのはじめまで /
    opp_next_turn = 次の相手のターン中だけ）は st_start で落とす。"""
    p = eng._rel(op.get("player", "opp"), env)
    eng.s.action_limits.append({"player": p, "attack": op.get("attack"), "block": op.get("block"),
                                "caster": env["you"], "created": eng.s.turn, "until": op["until"]})
    return None


@op("enter_limit", player="player?", count="int", until="str")
def op_enter_limit(eng, t, op, env):
    """クリーチャー出場体数の制限の保留（第453弾）: player は次の自分のターンに
    count 体までしかクリーチャーをバトルゾーンに出せない。保留として
    s.enter_limits に積み、期限（until: opp_next_turn = 次の相手のターン）は
    st_start で落とす。読み取りと執行は第452弾の常在型 enter_limit と同じ
    turn.py の _enter_limit / _play_options（効果による出場は止めず、出た分は
    entered:{p} で数える）。
    効くターンは applies_turn に固定する: 解決したのが制限される側のターン中
    なら、そのターンは「次の」ではないので次の次の相手のターンに効く。"""
    p = eng._rel(op.get("player", "opp"), env)
    created = eng.s.turn
    applies = created + 1 if eng.s.active != p else created + 2
    eng.s.enter_limits.append({"player": p, "count": op["count"],
                               "caster": env["you"], "created": created,
                               "applies_turn": applies, "until": op["until"]})
    return None


@op("untap_limit", player="player?", zone="str", count="int")
def op_untap_limit(eng, t, op, env):
    """アンタップ制限（第227弾）: player の次のターン開始時に、そのゾーンのカードは
    count 枚までしかアンタップできない。保留として s.untap_caps に積み、そのプレイヤーの
    st_start で消費する（常在型の同名キーと最小値を取る）。"""
    p = eng._rel(op.get("player", "opp"), env)
    eng.s.untap_caps.append({"player": p, "zone": op["zone"], "count": op["count"]})
    return None


@op("set_var", name="str", value="any?")
def op_set_var(eng, t, op, env):
    # 第322弾: 値が式（{count: ...} 等）の時はここで評価する。従来は辞書のまま束縛され、{var:} の読みが len(辞書)＝1 になっていた
    # （プローブで確認: 手札3枚で set_var した {count: {zone: hand}} が draw 1枚になっていた。dmx12b-044 / dmrp09-020 等の既存6件も同じ誤り）。
    # リスト・数値・真偽値・文字列はそのまま束縛する（mill の as: で束縛したカード列など）。
    v = op.get("value", [])
    if isinstance(v, dict) and len(v) == 1 and next(iter(v)) in eng._EXPR_KEYS:
        v = eng.eval_expr(v, env)
    env.setdefault("vars", {})[op["name"]] = v


@op("extra_turn", player="player?")
def op_extra_turn(eng, t, op, env):
    """追加ターン（500.5）。現在のターンの直後に1つずつ積む。
    第766弾: 常在型 no_extra_turn があれば追加できない（積まない）。"""
    player = eng._rel(op.get("player", "you"), env)
    if eng._extra_turn_blocked(player):
        return
    eng.s.extra_turns.insert(0, player)


@op("skip_turn", player="player?")
def op_skip_turn(eng, t, op, env):
    """次のターンをとばす（第917弾。「次の自身のターンをとばす」）。
    extra_turns と同形の待ち行列 skip_turns に積み、h_turn が次のターン開始時に消費する。
    追加ターンと違い、とばすのは「次にそのプレイヤーが行うはずのターン」1つ。"""
    player = eng._rel(op.get("player", "you"), env)
    eng.s.skip_turns.append(player)


@op("step_mod", player="player", step="step", mode="str", turns="int?")
def op_step_mod(eng, t, op, env):
    """ターン構造の変更。mode: skip（そのステップを飛ばす）/ extra（もう一度行う）。
    例: 「次の相手のターンのドローステップを飛ばす」= {player: opp, step: draw, mode: skip}"""
    if op["mode"] not in ("skip", "extra"):
        raise ValueError(op["mode"])
    eng.s.step_mods.append({"player": eng._rel(op["player"], env), "step": op["step"], "mode": op["mode"],
                            "turns": op.get("turns", 1)})


@op("delayed_trigger", when="any", effect="ops", duration="duration?", once="bool?")
def op_delayed_trigger(eng, t, op, env):
    """遅延誘発型能力を作る（603.6）。作られた後に起きたイベントだけを見る。
    when は誘発型能力と同じ形。subject: {ref: 変数名} で「その〜」を指せる。"""
    s = eng.s
    s.seq += 1
    when = dict(op["when"])
    if isinstance(when.get("subject"), dict) and "ref" in when["subject"]:
        refs = eng.candidates(when["subject"], env)
        when["subject"] = {"refs": [s.ref(c) for c in refs]}
    s.delayed.append({"id": s.seq, "controller": env["you"], "when": when, "effect": op["effect"],
                      "env": {"you": env["you"], "self": env.get("self"), "vars": dict(env.get("vars", {}))},
                      "duration": eng._duration(op.get("duration", "end_of_turn"), env),
                      "once": op.get("once", True)})


def _free_face(eng, cid, want):
    """ツインパクトをコストを支払わず出す／唱える時の面。選択条件の types に呪文だけが指定されていれば呪文面、
    それ以外はクリーチャー面（なければ先頭の面）。"""
    faces = eng.cdef(cid).faces
    if not faces:
        return None
    if want and "spell" in want and "creature" not in want:
        for i, f in enumerate(faces):
            if "spell" in f.types:
                return i
    return 0


@op("play_free", select="selector", resolve_to="zone?", resolve_position="position?", face="str?", player="player?", sst_as_if_no_shield="bool?", **{"as": "str?"})
def op_play_free(eng, t, op, env):
    """コストを支払わずに召喚する／唱える（112.3g: 召喚・詠唱したことになる）。ツインパクトはクリーチャー側。
    resolve_to: 唱えた呪文を解決後に墓地ではなくそのゾーンに置く（「唱えた後、墓地に置くかわりに手札に加える」）。
    player: 実行するプレイヤー（既定は効果の使用者）。「相手はそれをバトルゾーンに出してもよい」の
    ように相手自身が出す形では player: opp とし、選択も select の chooser: opp で相手に委ねる（第287弾）。"""
    cids, d = eng.select(t, op["select"], env)
    if d:
        return d
    want = (op["select"].get("filter") or {}).get("types") if isinstance(op["select"], dict) else None
    if op.get("face") in ("spell", "creature"):   # ツインパクトの面を明示（ラスト・バーストの「呪文側」）
        want = [op["face"]]
    who = eng._rel(op.get("player", "you"), env)
    tasks = [eng.play_task(c, who, True, _free_face(eng, c, want)) for c in cids]
    if env.get("self"):   # 第902弾: 無料で唱えた経路を PlayTask に刻む（cast_via_named の照合用。能力の主＝この効果の発生源カード）
        for x in tasks:
            x["via_card"] = list(env["self"])
    if op.get("sst_as_if_no_shield"):   # シールドが無いものとしてスーパー・S・トリガーの追加能力を使える
        for x in tasks:
            x["sst_force"] = True
    if "resolve_to" in op:
        for x in tasks:
            x["resolve_to"] = op["resolve_to"]
            if "resolve_position" in op:
                x["resolve_position"] = op["resolve_position"]
    if "as" in op:
        tasks.append({"t": "bind", "env": env, "name": op["as"], "cids": cids, "zone": "bz"})
    eng._defer(t, tasks)
    return None


@op("mekurade", filter="filter?", cost_le="int?", look="int?", count="int?")
def op_mekurade(eng, t, op, env):
    """メクレイド: 自分の山札の上からN枚（既定3）を見て、条件に合うカードを count 枚まで
    （既定1）コストを支払わずに使ってもよい。残りは好きな順序で山札の下に置く。
    条件は filter と cost_le（「コストN以下」）。W・メクレイドは look: 6, count: 2（第536弾）。
    2枚目の諮問にまたがるため、進行は t の os に持つ（shield_plus と同じ作法）。
    選んだ順に実行する（play_task を選んだ順に積む）。
    look_replacement が効く時は looked が上1枚になり、その1枚を表向きにした記録が残る。"""
    s = eng.s
    p = env["you"]
    os_ = t.setdefault("os", {})
    if "looked" not in os_:
        # look_replacement: 相手側にあれば、見る分は上1枚を表向きにすることに置換される
        # （look: 0 の形は見る行為が無いので対象外。残りの下置きはその1枚に対して続行）
        repl = op.get("look", 3) >= 1 and eng.look_replacement_active(p)
        os_["looked"] = list(s.zones["deck"][p][:1 if repl else op.get("look", 3)])
        for c in os_["looked"]:
            if repl:
                eng.note_public("reveal", c)
            else:
                eng.note_public("look", c, [p])
    looked = os_["looked"]
    f = dict(op.get("filter") or {})
    if "cost_le" in op:
        f["cost_le"] = op["cost_le"]
    picks = os_.setdefault("picks", [])
    while len(picks) < op.get("count", 1):
        cands = [c for c in looked if c not in picks and s.cards[c].zone == "deck"
                 and eng.filter_match(c, f, env=env)]
        if not cands:
            break
        ans, d = eng.ask(t, p, "choose_cards", [eng._card_option(c, True) for c in cands], 0, 1)
        if d:
            return d
        if not ans:
            break
        picks.append(cands[ans[0]])
    rest = [c for c in looked if c not in picks and s.cards[c].zone == "deck"]
    tasks = []
    want = (op.get("filter") or {}).get("types")
    for pick in picks:
        tasks.append(eng.play_task(pick, p, True, _free_face(eng, pick, want)))
    if rest:
        env.setdefault("vars", {})["mek_rest"] = [s.ref(c) for c in rest]
        tasks.append(eng._child([{"op": "move", "select": {"ref": "mek_rest"}, "to": "deck", "reason": "put",
                                  "position": "bottom", "order": "choose"}], env))
    if tasks:
        eng._defer(t, tasks)
    return None


_JANKEN_HANDS = ("rock", "scissors", "paper")   # 0=グー, 1=チョキ, 2=パー
_JANKEN_OPTS = [{"key": "rock", "name": "グー"}, {"key": "scissors", "name": "チョキ"},
                {"key": "paper", "name": "パー"}]
_JANKEN_BEATS = {("rock", "scissors"), ("scissors", "paper"), ("paper", "rock")}


@op("janken", win="ops?", lose="ops?")
def op_janken(eng, t, op, env):
    """ジャンケン: 両プレイヤーが グー/チョキ/パー を選ぶ。勝敗で分岐する。
    第271弾で専用タスク化した。第31弾の op 内二段 ask は、1人目の答えが返った時点で
    h_effect が pc を進めて os を消してしまい、相手の手を尋ねる前に終わって分岐が
    一度も走らない不発だった（第31弾のテストはターンのドローと区別できず見逃していた）。
    DM のジャンケンは「勝敗が決まるまでやって一回」で、あいこは勝敗が決まるまで
    やり直す。あいこの投も含め各投の手は公開情報で、janken イベントとして発表する
    ので「相手がジャンケンで「X」を出した時」の誘発（when: {event: janken, opp_hand: X}）
    が投ごとに誘発する。勝敗の分岐は勝った側の効果が先に解決され、その後で溜まった
    手の誘発が解決される（誘発は能力解決中は待機する、603.3）。"""
    eng._defer(t, [{"t": "janken", "controller": env["you"], "env": env,
                    "win": op.get("win") or [], "lose": op.get("lose") or []}])
    return None


@task("janken", JankenTask)
def h_janken(eng, t):
    """ジャンケンの1回分（第271弾）: 両者の手を尋ね、決まれば勝敗分岐の子タスクを積む。
    あいこならその投のイベントだけ発表して、もう一度手を尋ねる。"""
    s = eng.s
    if t.get("done"):
        eng._pop(t)
        return None
    me = t["controller"]
    if "mine" not in t:
        a, d = eng.ask(t, me, "choose_one", _JANKEN_OPTS)
        if d:
            return d
        t["mine"] = _JANKEN_HANDS[a[0]]
    if "opp" not in t:
        a, d = eng.ask(t, 1 - me, "choose_one", _JANKEN_OPTS)
        if d:
            return d
        t["opp"] = _JANKEN_HANDS[a[0]]
    mine, opp = t.pop("mine"), t.pop("opp")
    hands = ["", ""]
    hands[me], hands[1 - me] = mine, opp
    winner = None if mine == opp else (me if (mine, opp) in _JANKEN_BEATS else 1 - me)
    rec = {"ev": "janken", "controller": me, "hands": hands, "winner": winner}
    if t["env"].get("self"):
        rec["subject"] = t["env"]["self"]
    s.pub.append({"n": len(s.pub), "turn": s.turn, "kind": "janken",
                  "viewers": [0, 1], "player": me, "hands": list(hands), "winner": winner})
    tasks = [eng.ev_task(rec)]
    if winner is None:
        eng._push(*tasks)   # あいこ: この投のイベントだけ発表して、もう一度手を尋ねる
        return None
    branch = t["win"] if winner == me else t["lose"]
    if branch:
        tasks.append(eng._child(branch, t["env"]))
    t["done"] = True
    eng._push(*tasks)
    return None


@op("move_under_to_event")
def op_move_under_to_event(eng, t, op, env):
    """G-NEO進化の離脱置換の代わり: 発生源の下のカードすべてを、置換されたイベントの行き先へ移動する。"""
    ev = env.get("event") or {}
    to = ev.get("to")
    if not to or to == "bz":
        return None
    cid = env["self"][0]
    unders = list(eng.s.cards[cid].under)
    if not unders:
        return None
    evs = []
    for u in unders:
        e = {"ev": "move", "subject": eng.s.ref(u), "to": to, "reason": ev.get("reason", "put")}
        if ev.get("position"):
            e["position"] = ev["position"]
        evs.append(e)
    eng._defer(t, [eng.ev_task(evs)])
    return None


@op("move_to_event", select="selector")
def op_move_to_event(eng, t, op, env):
    """置換されたイベントの行き先へ、選んだカードをそのまま移動する（第301弾）。
    条件つき置換（「山札の上を見せて／置いて、それが〜であればかわりにとどまる」）で
    条件が外れた側のために、instead の中から元の移動を再適用する手段。
    行き先・理由・位置と効果帰属（by / cause）はイベントレコードから引き継ぎ、
    no_replace の印を付けて再置換されないようにする（move_under_to_event と対:
    あちらは発生源の下のカード専用、こちらは select で選んだカード用）。"""
    ev = env.get("event") or {}
    to = ev.get("to")
    if not to or to == "bz":
        return None
    cids, d = eng.select(t, op["select"], env)
    if d:
        return d
    if not cids:
        return None
    evs = []
    for cid in cids:
        e = {"ev": "move", "subject": eng.s.ref(cid), "to": to,
             "reason": ev.get("reason", "put")}
        if ev.get("position"):
            e["position"] = ev["position"]
        for k in ("by", "cause", "cause_defn", "cause_kind"):
            if ev.get(k) is not None:
                e[k] = ev[k]
        evs.append(e)
    eng._defer(t, [eng.ev_task(evs, {"no_replace": True})])
    return None


def _shield_plus_tuck(eng, p, target):
    """山札の上1枚を target のシールドの束の下に差す（束は1つと数える）。"""
    s = eng.s
    tucked = s.zones["deck"][p][0]
    eng._raw_move(tucked, "shield")
    lst = eng.mut_zlist("shield", p)
    if tucked in lst:
        lst.remove(tucked)   # 束の下のカードはゾーンの並びに入らない（113.2）
    s.mut_card(target).under.append(tucked)
    s.mut_card(tucked).top_of = target


@op("emit_sac_reduce_used")
def op_emit_sac_reduce_used(eng, t, op, env):
    # 第847弾: 召喚先の入場後に sac_reduce_used を発表する（遅延誘発の effect 用）
    subj = (env.get("event") or {}).get("subject") or env.get("self")
    srcs = (env.get("vars") or {}).get("sac_srcs") or []
    eng._defer(t, [eng.ev_task([{"ev": "sac_reduce_used", "subject": subj, "src": list(r), "player": env["you"]} for r in srcs], env)])
    return None


@op("shield_plus", each="bool?", count="int?")
def op_shield_plus(eng, t, op, env):
    """シールド・プラス: 自分の山札の上から1枚を、自分のシールド1つの下に置く（束は1つと数える）。
    each（スーパー・シールド・プラス、第295弾）: 自分の各シールドの下に1枚ずつ置く。
    1枚ずつ置く先のシールドを選びながら進め、山札が足りなければ置ける分だけ置く。
    count（ウルトラシールド・プラス、第295弾）: 選んだ1つのシールドの下に最大 count 枚まで
    置く。2枚目以降は1枚ずつ続けるかどうかを諮問する（「N枚まで」の枚数選択と等価）。
    複数回の諮問にまたがるため、進行は t の os に持つ（gachinko と同じ作法）。"""
    s = eng.s
    p = env["you"]
    if not eng.zlist("shield", p) or not s.zones["deck"][p]:
        return None
    os_ = t.setdefault("os", {})
    if op.get("each"):
        done = os_.setdefault("sp_done", [])
        while s.zones["deck"][p]:
            rest = [c for c in eng.zlist("shield", p) if c not in done]
            if not rest:
                if done and not os_.get("sp_ev"):
                    os_["sp_ev"] = True
                    eng._defer(t, [eng.ev_task([{"ev": "shield_plus_used", "subject": s.ref(c), "player": p} for c in done], env)])
                return None
            a, d = eng.ask(t, p, "choose_cards", [eng._card_option(c) for c in rest], 1, 1)
            if d:
                return d
            target = rest[a[0]]
            _shield_plus_tuck(eng, p, target)
            done.append(target)
        return None
    st = os_.setdefault("sp", {})
    if "target" not in st:
        shields = eng.zlist("shield", p)
        a, d = eng.ask(t, p, "choose_cards", [eng._card_option(c) for c in shields], 1, 1)
        if d:
            return d
        st["target"] = shields[a[0]]
        st["n"] = 0
    limit = int(op.get("count") or 1)
    while st["n"] < limit and s.zones["deck"][p]:
        if st["n"]:
            a, d = eng.ask(t, p, "yes_no", [{"key": "yes"}, {"key": "no"}],
                           prompt="シールドの下にもう1枚置く")
            if d:
                return d
            if a[0] != 0:
                break
        _shield_plus_tuck(eng, p, st["target"])
        st["n"] += 1
    if st.get("n") and not os_.get("sp_ev"):
        os_["sp_ev"] = True
        eng._defer(t, [eng.ev_task([{"ev": "shield_plus_used", "subject": s.ref(st["target"]), "player": p}], env)])
    return None


@op("sforce_link")
def op_sforce_link(eng, t, op, env):
    """シールド・フォース: 自分のシールドを1枚選んでもよい。選んだシールドに自分への
    紐付け（sforce_of）を刻む。そのシールドがシールドゾーンにある間、自分の
    sforce 印つき能力が機能する。選ばなければ何も起きない。"""
    s = eng.s
    p = env["you"]
    shields = eng.zlist("shield", p)
    if not shields:
        return None
    a, d = eng.ask(t, p, "choose_cards", [eng._card_option(c) for c in shields], 0, 1)
    if d:
        return d
    if not a:
        return None
    me = list(env["self"])
    for c in shields:
        if s.cards[c].sforce_of is not None and list(s.cards[c].sforce_of) == me:
            s.mut_card(c).sforce_of = None
    s.mut_card(shields[a[0]]).sforce_of = me
    return None


@op("castle_link")
def op_castle_link(eng, t, op, env):
    """城（第178弾）: 自分のシールドを1枚選び、このカードを付けて要塞化する。
    シールドがなければ何も起きない。選んだシールドへの参照（fortifies）を自分に刻む。
    要塞化されたシールドがシールドゾーンを離れると、城は状況起因処理で墓地に置かれる。"""
    s = eng.s
    p = env["you"]
    shields = eng.zlist("shield", p)
    if not shields:
        return None
    a, d = eng.ask(t, p, "choose_cards", [eng._card_option(c) for c in shields], 1, 1)
    if d:
        return d
    me = list(env["self"])
    s.mut_card(me[0]).fortifies = list(s.ref(shields[a[0]]))
    return None


@op("opp_may", body="ops", label="str?")
def op_opp_may(eng, t, op, env):
    """「相手は〜してもよい」: 相手が yes/no を選び、yes なら body を相手の視点で実行する。"""
    opp = 1 - env["you"]
    a, d = eng.ask(t, opp, "yes_no", [{"key": "yes"}, {"key": "no"}], prompt=op.get("label", ""))
    if d:
        return d
    if a[0] == 0:
        env2 = dict(env)
        env2["you"] = opp
        eng._defer(t, [eng._child(op["body"], env2)])
    return None


@op("yobinion")
def op_yobinion(eng, t, op, env):
    """ヨビニオン: 自分の山札の上から、これ（発生源）よりコストが小さいクリーチャーが出るまで
    表向きにする。そのクリーチャーを出す。残りはシャッフルし、山札の下に置く。"""
    from .state import rng_below
    s = eng.s
    p = env["you"]
    threshold = eng.chars_ro(env["self"][0])["cost"]
    revealed, found = [], None
    # look_replacement: 表向きにする走査は上1枚で打ち切る（残りのシャッフル＋下置きと
    # 見つけた場合の出す処理はその1枚に対して続行）
    scan = list(s.zones["deck"][p])
    if eng.look_replacement_active(p):
        scan = scan[:1]
    for c in scan:
        revealed.append(c)
        eng.note_public("reveal", c)
        ch = eng.chars(c)
        if "creature" in ch["types"] and ch["cost"] < threshold:
            found = c
            break
    rest = [c for c in revealed if c != found]
    if len(rest) > 1:
        eng.note_public("shuffle", player=p, zone="deck")
    for i in range(len(rest) - 1, 0, -1):   # 残りをシャッフル（Fisher-Yates）
        j = rng_below(s, i + 1)
        rest[i], rest[j] = rest[j], rest[i]
    for c in rest:
        eng._raw_move(c, "deck", "bottom")
    if found is not None:
        eng._defer(t, [eng.ev_task({"ev": "move", "subject": s.ref(found), "to": "bz",
                                     "reason": "put", "controller": p}, env)])
    return None


@op("reveal_until", player="player?", player_from="str?", filter="filter?", count="expr?",
    limit="expr?", same_name="expr?", same_cost="expr?", **{"as": "str", "rest_as": "str?"})
def op_reveal_until(eng, t, op, env):
    """「〜が出るまで表向きにする」: 対象プレイヤー（player。既定 you。player_from があれば、その変数の
    最初のカードの持ち主 = 「その持ち主」）の山札を上から1枚ずつ公開し、filter に合うカードが
    count 枚（既定1）出た時点で止める。合ったカード群を as に、出なかった公開カード群を
    rest_as（既定 as + "_rest"）に束縛する。公開したカードは山札に残るので、行き先は後続の
    op（move で出す／墓地に置く／山札の下に置く、shuffle で山札に戻す）が決める。
    count が 0 以下のときは何も公開しない（「破壊した数と同じ数」が 0 の場合）。
    look_replacement が対象プレイヤーに効く時は、count／limit が何であれ上1枚だけを
    表向きにして止める（count・limit が 0 以下の形は表向きにする行為が無いので対象外）。
    limit（第181弾）: 公開する合計枚数の上限。limit 枚公開した時点で、合うカードが
    count 枚に満たなくても止める。「山札の上から1枚目を表向きにし、それが多色なら手札に
    加える」（ロスト・プリズム）は limit: 1, count: 1, filter: {multicolor: true} で書く。
    limit が 0 以下のときも何も公開しない。
    same_name（第686弾）: 「同じ名前のカードがN枚出るまで表向きにする」。
    公開したカードのうち、N枚に達した名前のカード群を as に、それ以外の公開カードを
    rest_as に束縛する。filter があれば、それに合うカードだけを数える。N枚に
    達しなかった（山札切れ・limit 到達）場合は as は空で、公開したカードは
    すべて rest_as に入る。count との併用はしない（same_name が優先される）。
    same_cost（第700弾）: 「コストが同じカードがN枚出るまで表向きにする」。
    same_name と同じ構造で、数えるキーが名前ではなくコスト。same_name との
    併用はしない（same_name が優先される）。count との併用もしない。"""
    s = eng.s
    vars_ = env.setdefault("vars", {})
    rest_name = op.get("rest_as") or (op["as"] + "_rest")
    if "player_from" in op:
        refs = vars_.get(op["player_from"], [])
        if not refs:
            vars_[op["as"]], vars_[rest_name] = [], []
            return None
        p = s.cards[refs[0][0]].controller
    else:
        p = eng._rel(op.get("player", "you"), env)
    same = eng.eval_expr(op["same_name"], env) if "same_name" in op else None
    same_cost = eng.eval_expr(op["same_cost"], env) if "same_cost" in op else None
    if same is not None or same_cost is not None:
        if same is not None:
            want_n, keyfn = same, lambda c: eng.fdef(c).name
        else:
            want_n, keyfn = same_cost, lambda c: eng.fdef(c).cost
        if want_n <= 0:
            vars_[op["as"]], vars_[rest_name] = [], []
            return None
        limit = eng.eval_expr(op["limit"], env) if "limit" in op else None
        if limit is not None and limit <= 0:
            vars_[op["as"]], vars_[rest_name] = [], []
            return None
        if eng.look_replacement_active(p):
            limit = 1   # look_replacement: 表向きにする走査は上1枚で打ち切る（hit/rest 束縛はそのまま）
        f = {k: (eng.eval_expr(v, env) if isinstance(v, dict) else v)
             for k, v in (op.get("filter") or {}).items()}
        shown, rest = [], []
        counts = {}
        stop_key = None
        for c in list(s.zones["deck"][p]):
            if limit is not None and len(shown) + len(rest) >= limit:
                break
            eng.note_public("reveal", c)
            if not eng.filter_match(c, f, env=env):
                rest.append(c)
                continue
            shown.append(c)
            k = keyfn(c)
            counts[k] = counts.get(k, 0) + 1
            if counts[k] >= want_n:
                stop_key = k
                break
        if stop_key is not None:
            hit = [c for c in shown if keyfn(c) == stop_key]
            rest = rest + [c for c in shown if keyfn(c) != stop_key]
        else:
            hit, rest = [], shown + rest
        vars_[op["as"]] = [s.ref(c) for c in hit]
        vars_[rest_name] = [s.ref(c) for c in rest]
        return None
    want = eng.eval_expr(op["count"], env) if "count" in op else 1
    if want <= 0:
        vars_[op["as"]], vars_[rest_name] = [], []
        return None
    limit = eng.eval_expr(op["limit"], env) if "limit" in op else None
    if limit is not None and limit <= 0:
        vars_[op["as"]], vars_[rest_name] = [], []
        return None
    if eng.look_replacement_active(p):
        limit = 1   # look_replacement: 表向きにする走査は上1枚で打ち切る（hit/rest 束縛はそのまま）
    f = {k: (eng.eval_expr(v, env) if isinstance(v, dict) else v)
         for k, v in (op.get("filter") or {}).items()}
    hit, rest = [], []
    for c in list(s.zones["deck"][p]):
        if limit is not None and len(hit) + len(rest) >= limit:
            break
        eng.note_public("reveal", c)
        if eng.filter_match(c, f, env=env):
            hit.append(c)
            if len(hit) >= want:
                break
        else:
            rest.append(c)
    vars_[op["as"]] = [s.ref(c) for c in hit]
    vars_[rest_name] = [s.ref(c) for c in rest]
    return None


def _gachinko_bonus(eng, player: int, cid: int) -> int:
    """ガチンコ・ジャッジ中に player が見せるカード cid へのコスト加算（第454弾）。
    player のバトルゾーンの常在型 mod.gachinko_cost の合計。int 形は見せる
    カードすべてに、dict 形は filter に合うカードだけに効く。特性のコスト
    自体は変えず、ジャッジの比較（op_gachinko）でのみ読む。各プレイヤーの
    加算は、そのプレイヤー自身の常在型からだけ来る（相手の見せるカードには
    効かない）。"""
    s = eng.s
    total = 0
    for src in list(s.zones["bz"][player]):
        if s.cards[src].top_of >= 0:
            continue
        for _, ab in eng.abilities(src, "static"):
            mod = ab.get("mod") or {}
            if "gachinko_cost" not in mod:
                continue
            env = {"you": player, "self": s.ref(src)}
            if "if" in ab and not eng._static_cond(ab["if"], env):
                continue
            gc = mod["gachinko_cost"]
            if isinstance(gc, dict):
                if "filter" in gc and not eng.filter_match(cid, gc["filter"], env=env):
                    continue
                total += gc["amount"]
            else:
                total += gc
    return total


@op("gachinko", times="expr?", until_lose="bool?", stoppable="bool?", by="str?", mine_as="str?", **{"as": "str?"})
def op_gachinko(eng, t, op, env):
    """ガチンコ・ジャッジ: 各プレイヤーは自身の山札の上から1枚を見せ、それを一番下に置く。
    そのカードのコストが相手以上であれば自分の勝ち。times 回（式可）繰り返すか、
    until_lose（自分が負けるまで）/ stoppable（自分が中止するまで）の組み合わせ。
    勝った回数を env の変数（既定 wins）に書き、後続の op が {var: wins} で参照する。
    第223弾: by: "power" でパワー比較になる（パワー・ガチンコ・ジャッジ。
    パワーがないカードは 0 として扱う）。mine_as を付けると、自分の見せた
    カードを一番下に置かずにその参照を変数へ残す（「下に置くかわりに〜」
    の代替先を後続 op が決めるため。複数回繰り返す場合は最後の1枚だけが
    残り、それ以前の分は通常どおり一番下へ置く）。
    look_replacement に対しては恒等: 元々各プレイヤーが自身の山札の上1枚を見せる形
    なので、置換しても見せる札・公開記録・下置きは変わらない（無変更が正しい）。"""
    s = eng.s
    me, opp = env["you"], 1 - env["you"]
    os_ = t.setdefault("os", {})
    st = os_.setdefault("gj", {"done": 0, "wins": 0, "stopped": False, "held": None})
    times = eng.eval_expr(op["times"], env) if "times" in op else None
    key = "power" if op.get("by") == "power" else "cost"
    while not st["stopped"] and (times is None or st["done"] < times):
        if op.get("stoppable") and st.get("stop_for") != st["done"]:
            ans, d = eng.ask(t, me, "yes_no", [{"key": "yes"}, {"key": "no"}], prompt="ガチンコ・ジャッジを続ける")
            if d:
                return d
            st["stop_for"] = st["done"]
            if ans[0] == 1:
                st["stopped"] = True
                break
        if st["held"] is not None:   # 前の回に見せて保留した自分のカードは通常どおり下へ
            eng._raw_move(st["held"], "deck", "bottom")
            st["held"] = None
        mine, theirs = s.zones["deck"][me], s.zones["deck"][opp]
        if not mine or not theirs:
            break
        a, b = mine[0], theirs[0]
        eng.note_public("reveal", a)
        eng.note_public("reveal", b)
        if key == "cost":   # 第454弾: ガチンコ・ジャッジ中のコスト加算（mod.gachinko_cost）はこの比較でのみ効く
            win = (eng.chars_ro(a)[key] or 0) + _gachinko_bonus(eng, me, a) \
                >= (eng.chars_ro(b)[key] or 0) + _gachinko_bonus(eng, opp, b)
        else:
            win = (eng.chars_ro(a)[key] or 0) >= (eng.chars_ro(b)[key] or 0)
        if "mine_as" in op:
            st["held"] = a
        else:
            eng._raw_move(a, "deck", "bottom")
        eng._raw_move(b, "deck", "bottom")
        st["done"] += 1
        # 第780弾: ガチンコ・ジャッジの結果をイベントとして発表する。
        # subject は自分の見せたカード、result は勝敗（見せた側から見た win/lose）。
        # 両プレイヤー分を出す（相手側は result が反転する）。
        st.setdefault("events", []).append(
            {"ev": "gachinko", "subject": s.ref(a), "player": me, "controller": me,
             "result": "win" if win else "lose"})
        st["events"].append(
            {"ev": "gachinko", "subject": s.ref(b), "player": opp, "controller": opp,
             "result": "lose" if win else "win"})
        if win:
            st["wins"] += 1
        elif op.get("until_lose"):
            break
    if st.get("events"):   # 第780弾: 誘発は効果の解決後にまとめて発表する
        eng._defer(t, [eng.ev_task(st.pop("events"), env)])
    env.setdefault("vars", {})[op.get("as", "wins")] = st["wins"]
    if "mine_as" in op:
        env.setdefault("vars", {})[op["mine_as"]] = [s.ref(st["held"])] if st["held"] is not None else []
    return None


_GACHA_KINDS = ("dogiragon", "dokindam")   # ガチャの種類（第268弾・第765弾）
_GACHA_NAMES = {
    "dogiragon": {1: "boost", 2: "replenish", 3: "break", 4: "destroy", 5: "fight", 6: "strike"},
    "dokindam": {1: "grave", 2: "replenish", 3: "recycle", 4: "forget", 5: "weaken", 6: "revive"},
}


def _dogiragon_spin_ops(roll: int) -> list[dict]:
    """ドギラゴン・ガチャ 1 回分の効果（出目 → op 列）。出目は 1..6。
    1 ブースト: 山札の上から1枚をマナゾーンに置く / 2 リプレニッシュ: カードを1枚引く /
    3 ブレイク: 自分のクリーチャー1体がこのターンの終わりまでシールドをさらに1枚ブレイクする /
    4 デストロイ: 相手のコスト7以下のクリーチャー1体を破壊する /
    5 ファイト: 自分のクリーチャー1体と相手のクリーチャー1体をバトルさせる /
    6 ストライク: 自分のマナゾーンから進化ではないクリーチャー1体をバトルゾーンに出す。
    選ぶものが無い出目は、そのまま何も起きない（選べない選択は決定を出さない）。"""
    if roll == 1:
        return [{"op": "move",
                 "select": {"zone": "deck", "owner": "you", "from_top": 1},
                 "to": "mana", "reason": "put"}]
    if roll == 2:
        return [{"op": "draw", "count": 1}]
    if roll == 3:
        return [{"op": "modify",
                 "select": {"zone": "bz", "owner": "you",
                            "filter": {"types": ["creature"]}, "count": 1},
                 "mod": {"breaks_add": 1}, "duration": "end_of_turn"}]
    if roll == 4:
        return [{"op": "move",
                 "select": {"zone": "bz", "owner": "opp",
                            "filter": {"types": ["creature"], "cost_le": 7}, "count": 1},
                 "to": "graveyard", "reason": "destroy"}]
    if roll == 5:
        return [{"op": "choose",
                 "select": {"zone": "bz", "owner": "you",
                            "filter": {"types": ["creature"]}, "count": 1},
                 "as": "gacha_a"},
                {"op": "choose",
                 "select": {"zone": "bz", "owner": "opp",
                            "filter": {"types": ["creature"]}, "count": 1},
                 "as": "gacha_b"},
                {"op": "force_battle", "a": {"ref": "gacha_a"}, "b": {"ref": "gacha_b"}}]
    return [{"op": "move",
             "select": {"zone": "mana", "owner": "you",
                        "filter": {"types": ["creature"], "not_types": ["evolution"]},
                        "count": 1},
             "to": "bz", "reason": "put"}]


def _dokindam_spin_ops(roll: int) -> list[dict]:
    """ドキンダム・ガチャ 1 回分の効果（出目 → op 列）。出目は 1..6。
    1 グレイブ: 山札の上から3枚を墓地に置く / 2 リプレニッシュ: カードを1枚引く /
    3 リサイクル: 自分の墓地からカードを1枚選び、手札に戻す /
    4 フォーゲット: 相手は手札を1枚捨てる（相手が選ぶ）/
    5 ウィークン: 相手のクリーチャー1体を選び、このターンの終わりまでパワーを -9000 する /
    6 リバイブ: 自分の墓地から進化ではないクリーチャー1体をバトルゾーンに出す。
    選ぶものが無い出目は、そのまま何も起きない（選べない選択は決定を出さない）。
    （第765弾。op: mill / op: discard はエンジン未実装のため使わない——
    どちらも converted.yaml には使われているが OPS に登録が無く実行時に
    KeyError になる潜伏債務。ここでは move / draw / modify の既存語彙で書く。）"""
    if roll == 1:
        return [{"op": "move",
                 "select": {"zone": "deck", "owner": "you", "from_top": 3},
                 "to": "graveyard", "reason": "put"}]
    if roll == 2:
        return [{"op": "draw", "count": 1}]
    if roll == 3:
        return [{"op": "move",
                 "select": {"zone": "graveyard", "owner": "you", "count": 1},
                 "to": "hand", "reason": "return"}]
    if roll == 4:
        return [{"op": "move",
                 "select": {"zone": "hand", "owner": "opp", "count": 1,
                            "chooser": "opponent"},
                 "to": "graveyard", "reason": "discard"}]
    if roll == 5:
        return [{"op": "modify",
                 "select": {"zone": "bz", "owner": "opp",
                            "filter": {"types": ["creature"]}, "count": 1},
                 "mod": {"power": -9000}, "duration": "end_of_turn"}]
    return [{"op": "move",
             "select": {"zone": "graveyard", "owner": "you",
                        "filter": {"types": ["creature"], "not_types": ["evolution"]},
                        "count": 1},
             "to": "bz", "reason": "put"}]


def _gacha_spin_ops(kind: str, roll: int) -> list[dict]:
    """ガチャ 1 回分の効果（種類 → 出目 → op 列）。"""
    if kind == "dokindam":
        return _dokindam_spin_ops(roll)
    return _dogiragon_spin_ops(roll)


@op("gacha", kind="str", times="expr?")
def op_gacha(eng, t, op, env):
    """ガチャ（第268弾・第765弾）: 1d6 を times 回（既定1）振り、回すたびにその出目の能力を使う。
    出目はガチャフィギュアの結果と同じく両プレイヤーに見える公開情報で、s.pub に kind: "gacha" で記録する。
    1回分の振りと効果の解決は専用タスク gacha が1回ずつ行う（後の出目は前の効果の解決が終わってから振る）。
    kind はガチャの種類（dogiragon / dokindam）。"""
    if op["kind"] not in _GACHA_KINDS:
        raise ValueError(f"unknown gacha kind '{op['kind']}'")
    n = eng.eval_expr(op.get("times", 1), env)
    eng._defer(t, [{"t": "gacha", "kind": op["kind"], "remaining": max(n, 0),
                    "controller": env["you"], "env": env}])
    return None


@task("gacha", GachaTask)
def h_gacha(eng, t):
    """ガチャの1回分: 出目を振って公開記録し、その効果を子タスクで解決してから次を振る。
    （第268弾・第765弾。_defer した子タスクが終わるとこのタスクが再び頂点に来るので、spin を消して次へ進む）"""
    from .state import rng_below
    s = eng.s
    if "spin" in t:
        del t["spin"]   # 前の出目の効果の子タスクが終わった
    if t["remaining"] <= 0:
        eng._pop(t)
        return None
    roll = rng_below(s, 6) + 1
    t["spin"] = roll
    t["remaining"] -= 1
    s.pub.append({"n": len(s.pub), "turn": s.turn, "kind": "gacha",
                  "viewers": [0, 1], "player": t["controller"],
                  "result": roll, "name": _GACHA_NAMES[t["kind"]][roll]})
    eng._push(eng._child(_gacha_spin_ops(t["kind"], roll), t["env"]))
    return None


@op("cast_face", face="expr?", select="selector?")
def op_cast_face(eng, t, op, env):
    """ツインパクトの呪文面を、カードをバトルゾーンに置いたまま唱える（スマッシュ・バースト）。
    唱えたことにはなる（cast イベント、コストは支払わない）が、カード自体は動かず、
    解決後に墓地へも行かない。face: "spell" なら呪文面を探す（ラスト・バースト）。
    第184弾: select を付けると選んだツインパクト・クリーチャーの呪文面を唱える
    （「バトルゾーンにある自分のツインパクト・クリーチャー1体の呪文側を、バトルゾーンに
    置いたままコストを支払わずに唱えてもよい」）。select が無い時は従来どおり自分自身。
    face の既定は -1（呪文面を探す）。"""
    s = eng.s
    if "select" in op:
        cids, d = eng.select(t, op["select"], env)
        if d:
            return d
        if not cids:
            return None
        ref = s.ref(cids[0])
    else:
        if not s.alive(env["self"]):
            return
        ref = env["self"]
    cid = ref[0]
    d = eng.cdef(cid)
    fi = op.get("face", -1)
    if fi == -1:   # 呪文面を探す（ラスト・バースト）
        fi = next((i for i, f in enumerate(d.faces) if f.spell), None)
        if fi is None:
            return
    if fi >= len(d.faces):
        return
    f = d.faces[fi]
    ref = s.ref(cid)
    tasks = [eng.ev_task({"ev": "cast", "player": env["you"], "subject": ref, "unpaid": True,
                          "from": s.cards[cid].zone}),   # 唱えた元のゾーン（第226弾）
             eng._child(f.spell, {"you": env["you"], "self": ref, "vars": dict(env.get("vars", {}))})]
    if f.after_resolve:
        tasks.append(eng._child(f.after_resolve, {"you": env["you"], "self": ref, "vars": dict(env.get("vars", {}))}))
    if f.spell_after:   # 第898弾: バズレンダで繰り返されない後区画（spell の後で1回）
        tasks.append(eng._child(f.spell_after, {"you": env["you"], "self": ref, "vars": dict(env.get("vars", {}))}))
    eng._defer(t, tasks)


@op("summon_self")
def op_summon_self(eng, t, op, env):
    """このカード自身をコストを支払ったものとして召喚する（ギャラクシールドのターン開始時召喚）。
    支払いはしないが、召喚イベントでは「コストを支払わずに召喚した」扱いにならない。"""
    task = eng.play_task(env["self"][0], env["you"], True)
    task["as_paid"] = True
    eng._defer(t, [task])


@op("play_self", cost="expr", civs="any?", via="any?")
def op_play_self(eng, t, op, env):
    """このカード自身を代替コストで実行する（キリフダッシュ: 攻撃の終わりに [コスト] を支払って召喚する）。
    civs は代替コストで必要な文明（省略時はカード自身の文明）。
    via は出し方の印（第149弾。D・D・D の declare だけが via: d_d_d を付ける。キリフダッシュには付けない）。"""
    task = eng.play_task(env["self"][0], env["you"], False)
    cost = eng.eval_expr(op["cost"], env)   # 式コスト（dm25ex3-rp4dm1: 8−攻撃中クリーチャーのコスト、下限は式側の max で表す）
    task["cost_override"] = eng._declared_cost(env["you"], "ddd", cost) if op.get("via") == "d_d_d" else cost
    if "civs" in op:
        task["cost_civs"] = op["civs"]
    if "via" in op:
        task["via"] = op["via"]
    eng._defer(t, [task])
    return None


@op("swap", out="selector", out_to="zone?", **{"in": "selector"})
def op_swap(eng, t, op, env):
    """入れ替える（701.26）。out をバトルゾーンから out_to（既定は手札）へ、in をバトルゾーンへ。
    入ったクリーチャーは出たクリーチャーのタップ状態と攻撃中の状態を引き継ぐ（701.26a: 革命チェンジ）。
    out が正常に離れなければ入れ替えは行わない（701.26b）。out_to: mana が J・チェンジ。"""
    outs, d = eng.select(t, op["out"], env)
    if d:
        return d
    if "ref" in op["in"]:
        ins = eng.candidates(op["in"], env)
    else:                                   # 入る側も選べる（J・チェンジのマナゾーンから等）
        ins, d = eng.select(t, op["in"], env)
        if d:
            return d
    if not outs or not ins:
        return None
    o, i = outs[0], ins[0]
    if not eng.permits(i, "enter_bz"):   # 「コスト７以下のクリーチャーを出せない」: 入れ替えもできない
        return None
    eng._defer(t, [eng.ev_task({"ev": "move", "subject": eng.s.ref(o), "to": op.get("out_to", "hand"), "reason": "return"}, env),
                   {"t": "swap_in", "out": eng.s.ref(o), "out_gen_next": eng.s.cards[o].gen + 1,
                    "in": eng.s.ref(i), "tapped": eng.s.cards[o].tapped, "env": env}])
    return None


@op("invade", onto="selector")
def op_invade(eng, t, op, env):
    """侵略: 手札にあるこのクリーチャーを、攻撃中のクリーチャーの上に重ねて出す。
    下になったクリーチャーのタップ状態と攻撃中の状態を引き継ぐ。"""
    ontos, d = eng.select(t, op["onto"], env, no_ignore=True)   # 第916弾: 侵略先は効果の対象ではない
    if d:
        return d
    if not ontos:
        return None
    me = env["self"][0]
    if not eng.permits(me, "enter_bz"):
        return None
    a = ontos[0]
    if a == me:   # 第183弾: 自分自身の上には重ねられない（S級侵略の自己攻撃除外の受け皿）
        return None
    eng._defer(t, [eng.ev_task({"ev": "move", "subject": eng.s.ref(me), "to": "bz", "reason": "put", "via": "invasion"}, env),
                   {"t": "invade_fix", "cid": me, "onto": eng.s.ref(a), "tapped": eng.s.cards[a].tapped}])
    return None


@op("summon_on", parts="any", tapped="bool?")
def op_summon_on(eng, t, op, env):
    """無月の門: parts で指定した枚数を自分のゾーンから選び、その上に self をコストを支払わずに召喚する。
    parts: [{zone: <zone>, count: N, filter?: {...}}] の並び（zones: [z1, z2] なら複数ゾーンの合算から選ぶ）。
    選んだカードは進化と同じ仕組みで下に重なるが、召喚酔いとタップ状態は通常の召喚として扱う（summon_on_fix）。
    どこか1パートでも必要枚数を満たせなければ、何もしない。"""
    s = eng.s
    you = env["you"]
    me = env["self"][0]
    if s.cards[me].zone not in ("hand", "graveyard"):
        return None

    def cands(part, picked):
        zones = part.get("zones") or [part["zone"]]
        return [c for z in zones for c in eng.zlist(z, you)
                if c != me and c not in picked and s.cards[c].top_of == -1
                and eng.filter_match(c, part.get("filter", {}), env=env)]

    os_ = t["os"]
    if "picked" not in os_:
        acc = []
        for part in op["parts"]:
            if len(cands(part, acc)) < part["count"]:
                return None   # 実現可能性がない場合は誘発しても何もしない
            acc += cands(part, acc)[:part["count"]]
        os_["picked"] = []
        os_["stage"] = 0
    parts = op["parts"]
    while os_["stage"] < len(parts):
        part = parts[os_["stage"]]
        cs = cands(part, os_["picked"])
        if len(cs) < part["count"]:
            return None
        opts = [{"key": f"card:{s.cards[c].defn}", "cid": c} for c in cs]
        a, d = eng.ask(t, you, "summon_on", opts, part["count"], part["count"])
        if d:
            return d
        os_["picked"] += [cs[i] for i in a]
        os_["stage"] += 1
    picked = os_["picked"]
    if not picked:
        return None
    ev = {"ev": "move", "subject": s.ref(me), "to": "bz", "reason": "summon", "unpaid": True,
          "stack_on": s.ref(picked[0]), "stack_more": [s.ref(c) for c in picked[1:]]}
    used = {"ev": "mugon_used", "subject": s.ref(me), "player": you}   # 「無月の門能力を使った時」の追随用
    eng._defer(t, [eng.ev_task(ev, env), {"t": "summon_on_fix", "cid": me, "tapped": bool(op.get("tapped"))},
                   eng.ev_task(used, env)])
    return None


@op("attach_seal", select="selector", count="int?")
def op_attach_seal(eng, t, op, env):
    """封印を付ける: 選んだカードそれぞれに、その持ち主の山札の上から count 枚（既定1）を裏向きで重ねる。
    封印されたカードは無視される（特性・能力が機能しない）。山札が足りなければあるだけ付ける。
    すでに封印されているカードにも追加で付けられる（選択の間だけ無視を外す）。"""
    eng._seal_ok = getattr(eng, "_seal_ok", 0) + 1
    try:
        cids, d = eng.select(t, op["select"], env)
    finally:
        eng._seal_ok -= 1
    if d:
        return d
    s = eng.s
    n = op.get("count", 1)
    for cid in cids:
        c = s.mut_card(cid)
        if c.zone != "bz" or c.top_of >= 0:
            continue
        deck = s.zones["deck"][c.controller]
        for _ in range(n):
            if not deck:
                break
            top = deck[0]
            eng._raw_move(top, "bz")
            sc = s.mut_card(top)
            sc.top_of = cid
            sc.seal_of = cid
            c.seals.append(top)
    return None


@op("remove_seal", select="selector", count="int?", to="zone?", position="any?")
def op_remove_seal(eng, t, op, env):
    """封印を外す: 選んだカードそれぞれから count 枚（既定1）までの封印を墓地に置く。
    移動イベントとして処理するので、「封印が離れた時」「封印がすべてなくなった時」が誘発する。
    対象は封印されたカードなので、選択の間だけ無視を外す。
    （第673弾: 発生源が seal_release を禁じられている（禁断が出ている間のクリーチャー）時は
    選ぶ前に何もしない。呪文など対象外の発生源は許可が既定 true なので通る）"""
    src = env.get("self")
    if src and not eng.permits(src[0], "seal_release"):
        return None
    eng._seal_ok = getattr(eng, "_seal_ok", 0) + 1
    try:
        cids, d = eng.select(t, op["select"], env)
    finally:
        eng._seal_ok -= 1
    if d:
        return d
    s = eng.s
    n = op.get("count", 1)
    evs = []
    for cid in cids:
        for seal in list(s.cards[cid].seals)[:n]:
            evs.append({"ev": "move", "subject": s.ref(seal), "to": op.get("to", "graveyard"), "reason": "seal", **({"position": op["position"]} if op.get("position") else {})})
    if evs:
        eng._defer(t, [eng.ev_task(evs, env)])
    return None


@op("end_turn")
def op_end_turn(eng, t, op, env):
    """ターンの残りをとばす（次のプレイヤーのターンをすぐに始める）。今の効果の解決は最後まで行う。"""
    eng.s.skip_rest = True


@op("use_partner", of="str?", exclude_self="bool?", pending="bool?", any_number="bool?")
def op_use_partner(eng, t, op, env):
    """キズナ: 自分のクリーチャー1体の[P]能力（kind: partner）を選んで使う。
    効果の self は [P] を持つクリーチャーに移る。[P] を持つクリーチャーがいなければ何もしない。
    of: self = 候補をこのクリーチャー自身の[P]だけに絞る。exclude_self: true = 自分を候補から除く
    （どちらもキズナプラス用。第153弾）。引数なしは従来どおり全候補から1つ選ぶ（キズナ）。
    pending: true = 選んだ[P]をその場で解決せず、待機中の効果として登録する。
    キズナプラスの2つの[P]は支払いの時点でそれぞれ確定した待機効果になり、解決順は使う側が
    好きな順番で選べる（603.3a／605.1）。発生源が解決前に離れても不発にならない（110.5a）。
    any_number: true = キズナコンプ（第235弾）。好きな数だけ使う: 1件使うたびに次を聞き、
    使った能力（cid, gen, 能力index）はこの解決中は候補から外れる。0件で終えてよい。"""
    s = eng.s
    you = env["you"]
    self_cid = env["self"][0] if env.get("self") else None
    used = {tuple(u) for u in t.get("os", {}).get("up_used", [])} if op.get("any_number") else set()
    cands = []
    for c in eng.bz_tops(you):
        if op.get("of") == "self" and c != self_cid:
            continue
        if op.get("exclude_self") and c == self_cid:
            continue
        for i, ab in eng.abilities(c, "partner"):
            if (c, s.cards[c].gen, i) in used:
                continue
            cands.append((c, i, ab))
    if not cands:
        return None
    opts = [{"key": f"partner:{eng.s.cards[c].defn}:{i}", "cid": c, "ab": i} for c, i, _ in cands]
    if op.get("any_number"):
        a, d = eng.ask(t, you, "use_partner", opts, 0, 1)
    else:
        a, d = eng.ask(t, you, "use_partner", opts)
    if d:
        return d
    if not a:
        return None
    c, i, ab = cands[a[0]]
    if op.get("any_number"):
        st = t.setdefault("os", {})
        st.setdefault("up_used", []).append([c, s.cards[c].gen, i])
        again = {"t": "effect", "ops": [op], "pc": 0, "env": env,
                 "os": {"up_used": [list(u) for u in st["up_used"]]}}
        eng._defer(t, [eng._child(ab["effect"], dict(env, self=eng.s.ref(c))), again])
        return None
    if op.get("pending"):
        ref = s.ref(c)
        s.seq += 1
        p = {"pid": s.seq, "kind": "normal", "win": s.windows[-1] if s.windows else 0,
             "controller": you, "src": ref, "defn": s.cards[c].defn, "ab": i,
             "env": {"you": you, "self": ref, "event": env.get("event"), "vars": {}}}
        face = s.cards[c].face
        if face >= 0:
            p["face"] = face
        if i < 0:          # 継続的効果で得た[P]は、能力そのものを持たせる（誘発収集と同じ形）
            p["inline"] = ab
        s.pending.append(p)
        return None
    eng._defer(t, [eng._child(ab["effect"], dict(env, self=eng.s.ref(c)))])
    return None


@op("use_entry_abilities", select="selector", count="int?")
def op_use_entry_abilities(eng, t, op, env):
    """対象カードの「このクリーチャーが出た時」で始まる能力を、使う側の能力として使う（第261弾）。
    効果の self は使う側のクリーチャーのまま（対象は能力の提供だけ）。count があればその数だけ
    （候補が多い時は使う側が選ぶ）。なければすべてを印刷順に使う。"""
    s = eng.s
    you = env["you"]
    cands = []   # (対象 cid, 能力 index, ability)
    for c in eng.candidates(op["select"], env):
        fd = eng.cdef(c).face(s.cards[c].face)
        for i, ab in enumerate(fd.abilities):
            if ab.get("kind") != "trigger":
                continue
            w = ab.get("when") or {}
            if w.get("event") == "move" and w.get("to") == "bz" and w.get("subject") in (None, "self"):
                cands.append((c, i, ab))
    if not cands:
        return None
    count = op.get("count")
    chosen = cands
    if count is not None and len(cands) > count:
        opts = [{"key": f"cip:{s.cards[c].defn}:{i}", "cid": c, "ab": i} for c, i, _ in cands]
        a, d = eng.ask(t, you, "use_entry", opts, count, count)
        if d:
            return d
        chosen = [cands[j] for j in a]
    child_env = dict(env, event={**(env.get("event") or {}), "subject": env.get("self")})
    children = []
    for c, i, ab in chosen:
        if "if" in ab and not eng.eval_cond(ab["if"], child_env):
            continue
        children.append(eng._child(ab["effect"], child_env))
    if children:
        eng._defer(t, children)
    return None


@op("use_triggered_ability")
def op_use_triggered_ability(eng, t, op, env):
    """トリガーした能力を、使う側の能力として使う（第270弾）。
    env.event は trigger レコード（subject=誘発したカード、ability=誘発した能力そのもの）。
    効果の self は使う側のまま、event.subject も使う側に差し替える（第261弾の
    use_entry_abilities と同型）。trigger イベントの外（通常の効果）で呼ばれた時は
    何もしない。"""
    s = eng.s
    ev = env.get("event") or {}
    ab = ev.get("ability")
    if not isinstance(ab, dict) or not ab.get("effect"):
        return None
    child_env = dict(env, event={**(env.get("event") or {}), "subject": env.get("self")})
    if "if" in ab and not eng.eval_cond(ab["if"], child_env):
        return None
    eng._defer(t, [eng._child(ab["effect"], child_env)])
    return None


@op("repeat_spell", select="selector")
def op_repeat_spell(eng, t, op, env):
    """唱えた呪文の能力をもう一度使う（第790弾）。
    select で指したカードの呪文面の spell 列を、効果の使用者の能力として実行する。
    「自分が唱えたナイト呪文の能力を、追加でもう一度使ってもよい」は
    trigger cast ＋ may ＋ repeat_spell {select: {ref: event.subject}} と書く。"""
    cids = eng.candidates(op["select"], env)
    if not cids and isinstance(op["select"].get("ref"), str) and op["select"]["ref"].startswith("event."):
        # 唱えた呪文は解決後に墓地へ移って世代が変わるため、参照の cid で引く
        ref = (env.get("event") or {}).get(op["select"]["ref"].split(".", 1)[1])
        if ref:
            cids = [ref[0]]
    children = []
    for cid in cids:
        d = eng.cdef(cid)
        faces = d.faces or [d]
        for f in faces:
            if "spell" in f.types and f.spell:
                child_env = {"you": env["you"], "self": eng.s.ref(cid), "vars": {}}
                children.append(eng._child(f.spell, child_env))
                break
    if children:
        eng._defer(t, children)
    return None


@op("choose_player", **{"as": "str"})
def op_choose_player(eng, t, op, env):
    """プレイヤーを1人選んで変数に入れる（「プレイヤーを1人選ぶ。そのプレイヤーは〜」第192弾）。
    選ぶのは効果の使用者。変数には相対指定 "you"/"opp" を入れ、player / owner / chooser の
    {var: 名前} が _rel 経由で解決する。「選んでもよい」は may の body に入れて表す。"""
    a, d = eng.ask(t, env["you"], "choose_player",
                   [{"key": "you", "player": env["you"]},
                    {"key": "opp", "player": 1 - env["you"]}], 1, 1)
    if d:
        return d
    env.setdefault("vars", {})[op["as"]] = "you" if a[0] == 0 else "opp"
    return None


@op("choose", select="selector", reveal="bool?", **{"as": "str"})
def op_choose(eng, t, op, env):
    """カードを選んで変数に入れるだけ（「〜を1体選ぶ。このターン、そのクリーチャーが〜」）。
    reveal: true の時は束縛したカードを全プレイヤーに公開する（「表向きにする」。公開集合の保持。バンドC1 U39）。
    look_replacement: reveal: true で山札形の時は select 側で上1枚に切り詰め＋その1枚の
    公開記録まで済むので、束縛札がその上1枚そのものになる（公開記録は二重に残さない）。
    選択自体が山札サーチの形も select 側の扱いに従う。"""
    cids, d = eng.select(t, op["select"], env, no_ignore=True,
                         reveal_deck=bool(op.get("reveal")))   # 第916弾: 選択の記録だけ。効果の適用は後段の op が改めて select する
    if d:
        return d
    env.setdefault("vars", {})[op["as"]] = [eng.s.ref(c) for c in cids]
    if op.get("reveal"):
        noted = (t.get("os") or {}).get("look_repl_noted")
        for c in cids:
            if noted and noted[1] == c:
                continue   # 置換で表向きにした上1枚は公開記録済み
            eng.note_public("reveal", c)
    return None


@op("strigger", select="selector", mode="str")
def op_strigger(eng, t, op, env):
    """S・トリガーの印だけを付ける（移動を伴わない。バンドC2 U68）。
    mode: on = 本来の定義になくても S・トリガーを宣言できる／off = 宣言できない。
    印は手札にある間だけ有効で、手札を離れる移動で消える（core._raw_move）。"""
    cids, d = eng.select(t, op["select"], env)
    if d:
        return d
    if op["mode"] not in ("on", "off"):
        raise ValueError(f"strigger mode must be on/off: {op['mode']}")
    for c in cids:
        if op["mode"] == "off":
            eng.s.mut_card(c).strigger_off = True
        else:
            eng.s.mut_card(c).strigger_on = True
    return None


@op("choose_race", chooser="player?", **{"as": "str", "exclude": "any?"})   # 第841弾: chooser: opp で相手に選ばせる
def op_choose_race(eng, t, op, env):
    """「種族をひとつ選ぶ」: ゲームに出てくるカードの種族名（「/」で区切られた1種族ずつ）から1つ選び、変数に入れる。
    exclude（第716弾: 「メカ・デル・ソル以外の種族」のように選べない種族名の列。文字列1つでも可）で指定した種族は選択肢から外す。
    選んだ種族は GameState.declares にも入れ、後段は式 {declared: 名前} で読む（ペトローバ型: CIP で選んだ種族への常在型パンプは static の race_has {declared:} で読む）。"""
    excl = op.get("exclude") or []
    if isinstance(excl, str):
        excl = [excl]
    names = sorted({r for d in {c.defn for c in eng.s.cards} for r in eng.rules.cards[d].races} - set(excl))
    opts = [{"key": f"race:{r}", "name": r} for r in names]
    a, d = eng.ask(t, eng._rel(op.get("chooser", "you"), env), "choose_race", opts, 1, 1)
    if d:
        return d
    env.setdefault("races", {})[op["as"]] = names[a[0]]
    eng.s.declares[op["as"]] = names[a[0]]
    return None


@op("choose_number", min="int?", max="int?", chooser="player?", **{"as": "str"})
def op_choose_number(eng, t, op, env):
    """「数字を1つ言う」（宣言プリミティブ。バンドC2 U97／バンドB U3）: min〜max の整数から1つ選び、
    GameState.declares に入れる。後段は式 {declared: 名前} で読む。範囲は原文どおり指定する（既定は 0〜10）。
    chooser は効果の解決者（env の you）。相手に選ばせる形は今回の範囲外（統一の未確定事項）。"""
    lo, hi = op.get("min", 0), op.get("max", 10)
    opts = [{"key": f"num:{n}", "name": str(n)} for n in range(lo, hi + 1)]
    a, d = eng.ask(t, eng._rel(op.get("chooser", "you"), env), "choose_one", opts, 1, 1)
    if d:
        return d
    eng.s.declares[op["as"]] = lo + a[0]
    return None


@op("choose_name", chooser="player?", **{"as": "str", "exclude": "any?"})
def op_choose_name(eng, t, op, env):
    """「カードの名前を1つ言う」（宣言プリミティブ）: 対戦中の両デッキ＋各ゾーンに存在するカード名から
    1つ選び、GameState.declares に入れる。後段は式 {declared: 名前} で読む（filter の name 等）。
    exclude（第728弾: 「《あたりポンの助》以外の」のように選べない名前の列。文字列1つでも可）で
    指定した名前は選択肢から外す（choose_race の exclude と同形）。"""
    excl = op.get("exclude") or []
    if isinstance(excl, str):
        excl = [excl]
    names = sorted({eng.rules.cards[c.defn].name for c in eng.s.cards} - set(excl))
    opts = [{"key": f"name:{n}", "name": n} for n in names]
    a, d = eng.ask(t, eng._rel(op.get("chooser", "you"), env), "choose_name", opts, 1, 1)
    if d:
        return d
    eng.s.declares[op["as"]] = names[a[0]]
    return None


@op("choose_civ", chooser="player?", **{"as": "str", "exclude": "any?"})
def op_choose_civ(eng, t, op, env):
    """「文明をひとつ選ぶ」（宣言プリミティブ）: 5文明から1つ選び、GameState.declares に入れる。
    後段は式 {declared: 名前} で読む（filter の civs / not_civs は文字列を単一文明として扱う）。
    exclude（第764弾: 「闇以外の文明をひとつ選ぶ」のように選べない文明の列。文字列1つでも可）で
    指定した文明は選択肢から外す（choose_name の exclude と同形）。"""
    excl = op.get("exclude") or []
    if isinstance(excl, str):
        excl = [excl]
    civs = [cv for cv in ("light", "water", "darkness", "fire", "nature") if cv not in excl]
    opts = [{"key": f"civ:{cv}", "name": cv} for cv in civs]
    a, d = eng.ask(t, eng._rel(op.get("chooser", "you"), env), "choose_civ", opts, 1, 1)
    if d:
        return d
    eng.s.declares[op["as"]] = civs[a[0]]
    return None


@op("put_under", select="selector", onto="selector")
def op_put_under(eng, t, op, env):
    """カードを、クリーチャーの下に重ねる（Evoチャージャーなど）。onto がシールドなら、そのシールドの束にする（113.2, 406.2）。
    select が複数枚なら、同じ重ね先の下に順に重ねる。"""
    os_ = t.setdefault("os", {})
    if "cards" not in os_:
        cids, d = eng.select(t, op["select"], env)
        if d:
            return d
        if not cids:
            return None
        os_["cards"] = list(cids)
        os_.pop("chosen", None)
    onto, d = eng.select(t, op["onto"], env, no_ignore=True)   # 第916弾: 重ね先は効果の対象ではない
    if d:
        return d
    if onto and eng.permits(onto[0], "be_stacked_on"):   # 第802弾: 「カードをこのクリーチャーの上に置くことはできない」
        eng._defer(t, [{"t": "put_under", "cid": c, "gen": eng.s.cards[c].gen, "onto": eng.s.ref(onto[0])}
                       for c in os_["cards"]])
    return None


@op("battle_substitute", tap="bool?", select="selector?")
def op_battle_substitute(eng, t, op, env):
    """バトル相手の置換（when: {event: battle}）の印。実際の入れ替えは combat の _battle_substitute が行う。
    tap: true なら、代わりにバトルするクリーチャーをタップする（スーパーガードマン。第186弾）。"""
    return None


@op("force_battle", a="selector", b="selector?")
def op_force_battle(eng, t, op, env):
    """選んだクリーチャー同士をバトルさせる（「その2体をバトルさせる」）。
    a が攻撃側。b を省略すると a の先頭2体同士。対象は choose で変数に入れてから ref で指すのが基本。
    バトル相手の置換（battle_substitute）は攻撃時のフローでのみ判定しており、ここでは未判定。"""
    aa = [c for c in eng.candidates(op["a"], env)
          if not eng._ignores_effect_from(c, env.get("self"))]   # 第916弾: 無視するカードはバトルさせない
    if op.get("b"):
        bb = [c for c in eng.candidates(op["b"], env)
              if not eng._ignores_effect_from(c, env.get("self"))]   # 第916弾: 同上
        pairs = [(aa[0], bb[0])] if aa and bb else []
    else:
        pairs = [(aa[0], aa[1])] if len(aa) >= 2 else []
    tasks = []
    for x, y in pairs:
        if eng.s.cards[x].zone == "bz" and eng.s.cards[y].zone == "bz" and x != y:
            tasks.extend(eng._battle(eng.s.ref(x), eng.s.ref(y)))
    if tasks:
        eng._defer(t, tasks)
    return None


def _is_cip(ab: dict) -> bool:
    w = ab.get("when") or {}
    return ab.get("kind") == "trigger" and w.get("event") == "move" and w.get("to") == "bz" and w.get("subject") == "self"


def _uses_cip(x) -> bool:
    if isinstance(x, dict):
        return x.get("op") == "use_cip" or any(_uses_cip(v) for v in x.values())
    if isinstance(x, list):
        return any(_uses_cip(v) for v in x)
    return False


@op("use_ability", select="selector", optional="bool?")
def op_use_ability(eng, t, op, env):
    """選んだカードの能力（誘発・起動）を1つ使う（第818弾）。
    効果の self は選んだカードに移る。常在型は対象外。"""
    cids, d = eng.select(t, op["select"], env, no_ignore=True)   # 第916弾: 選ぶのは能力の発生源
    if d:
        return d
    you = env["you"]
    cands = [(c, i, ab) for c in cids for i, ab in eng.abilities(c)
             if ab.get("kind") in ("trigger", "activate") and ab.get("effect")]
    if not cands:
        return None
    opts = [{"key": f"ab:{eng.s.cards[c].defn}:{i}", "cid": c, "ab": i} for c, i, _ in cands]
    if op.get("optional"):
        opts.append({"key": "none"})
    a, d = eng.ask(t, you, "use_ability", opts)
    if d:
        return d
    if a[0] >= len(cands):
        return None
    c, i, ab = cands[a[0]]
    eng._defer(t, [eng._child(ab["effect"], dict(env, self=eng.s.ref(c), event=None, vars={}))])
    return None


@op("use_attack_trigger", select="selector", optional="bool?")
def op_use_attack_trigger(eng, t, op, env):
    """選んだカードの「攻撃する時」にトリガーする能力を1つ使う（第817弾、use_cip の攻撃版）。"""
    cids, d = eng.select(t, op["select"], env, no_ignore=True)   # 第916弾: 選ぶのは能力の発生源
    if d:
        return d
    you = env["you"]
    def _is_atk(ab):
        w = ab.get("when") or {}
        return ab.get("kind") == "trigger" and w.get("event") == "attack" and w.get("subject") == "self"
    cands = [(c, i, ab) for c in cids for i, ab in eng.abilities(c, "trigger") if _is_atk(ab)]
    if not cands:
        return None
    opts = [{"key": f"atk:{eng.s.cards[c].defn}:{i}", "cid": c, "ab": i} for c, i, _ in cands]
    if op.get("optional"):
        opts.append({"key": "none"})
    a, d = eng.ask(t, you, "use_attack_trigger", opts)
    if d:
        return d
    if a[0] >= len(cands):
        return None
    c, i, ab = cands[a[0]]
    eng._defer(t, [eng._child(ab["effect"], dict(env, self=eng.s.ref(c), event=None, vars={}))])
    return None


@op("use_cip", select="selector", optional="bool?")
def op_use_cip(eng, t, op, env):
    """選んだカードの「出た時」にトリガーする能力（when: move to bz subject self）を1つ使う
    （Jビッグ、マーダン=ロウ、Dr.富士山ッピングなど。どのゾーンのカードでもよい）。
    使うのは効果の使用者で、効果の self は選んだカードに移る。トリガー条件の if は見ない
    （能力を「使う」のでトリガーではない）。use_cip を含む能力は候補から除く（Jビッグ以外）。
    optional: true = 使わないこともできる。候補が無ければ何もしない。"""
    cids, d = eng.select(t, op["select"], env, no_ignore=True)   # 第916弾: 選ぶのは能力の発生源
    if d:
        return d
    you = env["you"]
    cands = [(c, i, ab) for c in cids for i, ab in eng.abilities(c, "trigger")
             if _is_cip(ab) and not _uses_cip(ab.get("effect"))]
    if not cands:
        return None
    opts = [{"key": f"cip:{eng.s.cards[c].defn}:{i}", "cid": c, "ab": i} for c, i, _ in cands]
    if op.get("optional"):
        opts.append({"key": "none"})
    a, d = eng.ask(t, you, "use_cip", opts)
    if d:
        return d
    if a[0] >= len(cands):
        return None
    c, i, ab = cands[a[0]]
    eng._defer(t, [eng._child(ab["effect"], dict(env, self=eng.s.ref(c), event=None, vars={}))])
    return None
