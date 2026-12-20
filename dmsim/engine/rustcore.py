"""Rust 製エンジンコア（rust/dmcore）との橋渡し（試作）。

dmcore が入っていない環境でも、このモジュールの import は失敗しない（available() が False を返す）。
境界は「状態そのもの」: Rust 側の State を Python から clone / digest / to_json する。ルール・カード定義の読み込みと検証は
Python に残し、準備に必要な最小の情報（new_game_spec）だけを JSON で渡す。
"""
from __future__ import annotations

import json
import os

try:
    import dmcore  # maturin develop / pip install rust/dmcore/target/wheels/*.whl
except ImportError:  # pragma: no cover - dmcore が無い環境
    dmcore = None


def available() -> bool:
    return dmcore is not None


def new_game_spec(rules, decks: list[list[str]], seed: int, first_player: int) -> dict:
    z = rules.zones
    return {"decks": decks, "zones": list(z),
            "public": {k: v["public"] for k, v in z.items()},
            "ordered": {k: v["ordered"] for k, v in z.items()},
            "shared": {k: v["shared"] for k, v in z.items()},
            "multi_civ": {k: len(c.civs) > 1 for k, c in rules.cards.items()},
            "steps": list(rules.steps), "seed": seed, "first_player": first_player}


def new_game(rules, decks: list[list[str]], seed: int, first_player: int = 0):
    """Engine.new_game と同じ準備を Rust で行い、State を返す。"""
    return dmcore.State.new_game(json.dumps(new_game_spec(rules, decks, seed, first_player)))


# ---- 段階1: エンジン本体（Rust）----
_OK_ALLOW = {"block", "attack_summoning_sick", "slayer", "guardman"}
_OK_DENY = {"attack_player", "attack_creature", "be_blocked", "be_attacked", "untap_at_start", "be_chosen", "block", "cast", "summon"}
_OK_KW = {"escape", "shield_go", "blocker", "cannot_attack_player", "cannot_attack", "double_breaker", "speed_attacker", "slayer", "unblockable",
          "triple_breaker", "cannot_be_attacked", "guardman", "world_breaker", "quad_breaker", "null_breaker",
          "s_trigger", "s_trigger_plus", "super_s_trigger", "ex_life", "g_strike", "last_burst", "mega_last_burst"}   # ラスト・バーストは能力（誘発）で書かれ、キーワードは印だけ


_FILTER_LISTS = ("types", "not_types", "civs", "not_civs", "races")
_FILTER_INTS = ("cost_le", "cost_ge", "power_le", "power_ge")
_FILTER_BOOLS = ("tapped", "multicolor", "colorless", "evolution", "cost_odd", "hyper", "entered_this_turn")


def _simple_filter(f, expr=False) -> bool:
    """Rust の filter_ok が Python の filter_match と同じ結果になるキー（値が式でないもの）だけ。"""
    if not isinstance(f, dict):
        return False
    for k, v in f.items():
        if k in _FILTER_LISTS:
            if not (isinstance(v, list) and all(isinstance(x, str) for x in v)) and not (k in ("civs", "not_civs") and isinstance(v, str)):
                return False
        elif k in _FILTER_INTS:
            if isinstance(v, dict) and set(v) == {"cost_of"} and k in ("cost_le", "cost_ge") \
                    and (isinstance(v["cost_of"], str) or (isinstance(v["cost_of"], dict) and set(v["cost_of"]) == {"ref"})) \
                    and (v["cost_of"] if isinstance(v["cost_of"], str) else v["cost_of"]["ref"]) not in ("crossed",) \
                    and not str(v["cost_of"] if isinstance(v["cost_of"], str) else v["cost_of"]["ref"]).startswith("event."):
                continue   # 参照カードのコスト（解決時に数へ置き換える）
            if k in ("cost_le", "cost_ge") and isinstance(v, dict) and set(v) == {"sum"} and isinstance(v["sum"], list) and v["sum"] \
                    and all((isinstance(x, int) and not isinstance(x, bool)) or _simple_filter({k: x}) for x in v["sum"]):
                continue   # 参照カードのコスト±定数（「選んだクリーチャーよりコストが1小さい」）。解決時に bake_filter が数へ置き換える
            if expr and k in ("cost_le", "cost_ge") and isinstance(v, dict) and set(v) == {"count"} and _simple_cands(v["count"]):
                continue   # 数えた枚数をコストの上限・下限にする（セレクタの解決時に Rust の bake_filter が数へ置き換える）
            if not isinstance(v, int) or isinstance(v, bool):
                return False
        elif k in _FILTER_BOOLS:
            if not isinstance(v, bool):
                return False
        elif k in ("name", "name_has", "name_not_has"):
            if not (isinstance(v, str) or (isinstance(v, list) and v and all(isinstance(x, str) for x in v))):
                return False   # 名前（主名＋追加名）。式（{names_of: ...} 等）は未対応
        elif k == "not_name":
            if not isinstance(v, str):
                return False
        elif k in ("race_has", "keyword", "entered_from"):
            if not isinstance(v, str):
                return False
        elif k == "any_of":
            if not (isinstance(v, list) and all(_simple_filter(x) for x in v)):
                return False
        else:
            return False
    return True


def _simple_selector(sel) -> bool:
    """段階2-d: Rust の select が扱えるセレクタ（自身／ゾーン・持ち主・枚数・上から・選ぶ人・types 絞り込み）。"""
    if not isinstance(sel, dict):
        return False
    if sel == {"ref": "self"} or sel == {"ref": "self", "count": 1}:
        return True
    if "exlife_of" in sel:   # EXライフ: 紐付いたシールド1枚（複数なら Rust が Unsupported にして Python へ戻る）
        return sel["exlife_of"] == "self" and set(sel) <= {"exlife_of", "count"} and sel.get("count", 1) == 1
    if "under_of" in sel:   # メテオバーン: 自分の下のカード
        return sel["under_of"] == "self" and set(sel) <= {"under_of", "count"} and isinstance(sel.get("count", 1), int) \
            and not isinstance(sel.get("count", 1), bool)
    if not set(sel) <= {"zone", "owner", "count", "from_top", "filter", "chooser", "look", "ref", "up_to", "other", "exclude"}:
        return False
    if "exclude" in sel:   # 「〜以外の」: 自身か、変数・ゾーンの簡単なセレクタ（の列）
        ex = sel["exclude"]
        if not all(x == {"ref": "self"} or (isinstance(x, dict) and "count" not in x and _simple_selector(x)) for x in (ex if isinstance(ex, list) else [ex])):
            return False
    if "look" in sel and not isinstance(sel["look"], bool):
        return False
    if "ref" in sel:   # 変数（choose の as）を指す形。特殊な参照名は未対応
        r = sel["ref"]
        if not isinstance(r, str) or r in ("self", "self_moved", "self_entered", "crossed") or (r in ("subject", "event.subject") and not _SUBJECT_REF_OK) or (r.startswith("event.") and r != "event.subject") \
                or {"zone", "owner", "from_top"} & set(sel):
            return False
    elif not (sel.get("zone") in ("hand", "deck", "graveyard", "mana", "bz", "shield")
              or (isinstance(sel.get("zone"), list) and len(sel["zone"]) >= 2 and len(set(sel["zone"])) == len(sel["zone"])
                  and all(z in ("hand", "deck", "graveyard", "mana", "bz", "shield") for z in sel["zone"]))) \
            or sel.get("owner", "you") not in ("you", "opp", "any"):
        return False   # 複数ゾーン（「手札または山札の上から」）はプレイヤーごとにゾーンを順に並べる（from_top は山札だけ）
    if sel.get("chooser", "you") not in ("you", "opp", "random"):
        return False
    if sel.get("chooser") == "random" and (sel.get("up_to") or sel.get("look") or "total_cost_le" in sel):
        return False
    c = sel.get("count", 1)
    if not (c in ("all", "any") or (isinstance(c, int) and not isinstance(c, bool))):
        return False
    if c == "any" and (sel.get("up_to") or sel.get("chooser") == "random"):
        return False
    ft = sel.get("from_top", 0)
    if not (isinstance(ft, int) and not isinstance(ft, bool)):
        return False
    if not _simple_filter(sel.get("filter", {}), expr=True):
        return False
    up = sel.get("up_to", False)
    if not isinstance(up, bool) or (up and c == "all") or (up and "count" not in sel):
        return False
    if "other" in sel and (not isinstance(sel["other"], bool) or "ref" in sel):
        return False
    return True


def _simple_cands(sel) -> bool:
    """数えるだけのセレクタ（Rust の candidates_ro）。"""
    if isinstance(sel, dict) and "exlife_of" in sel:   # 「EXライフ」シールド（紐付け先は自分自身のみ）
        return sel["exlife_of"] == "self" and set(sel) <= {"exlife_of", "count"}
    if not isinstance(sel, dict) or not set(sel) <= {"zone", "owner", "from_top", "filter", "ref", "other"}:
        return False
    if "ref" in sel:
        return isinstance(sel["ref"], str) and not sel["ref"].startswith("event.") and sel["ref"] not in ("self_moved", "self_entered", "crossed", "subject") \
            and set(sel) <= {"ref", "filter"} and ("filter" not in sel or _simple_filter(sel["filter"]))
    return sel.get("zone") in ("hand", "deck", "graveyard", "mana", "bz", "shield") and sel.get("owner", "you") in ("you", "opp", "any") \
        and isinstance(sel.get("from_top", 0), int) and ("filter" not in sel or _simple_filter(sel["filter"])) and isinstance(sel.get("other", False), bool)


def _simple_expr(x) -> bool:
    if isinstance(x, dict) and set(x) == {"turn_count"}:   # このターンに〜した回数（履歴カウンタ）
        t = x["turn_count"]
        return isinstance(t, dict) and set(t) <= {"kind", "owner"} and t.get("kind") in ("broken", "shield_put", "shield_left", "battle_win") \
            and t.get("owner", "you") in ("you", "opp", "any")
    return (isinstance(x, int) and not isinstance(x, bool)) or (isinstance(x, dict) and set(x) == {"count"} and _simple_cands(x["count"]))


def _simple_cond(c) -> bool:
    if not isinstance(c, dict) or len(c) != 1:
        return False
    k, v = next(iter(c.items()))
    if k == "exists":
        return _simple_cands(v)
    if k == "cmp":
        return isinstance(v, list) and len(v) == 3 and _simple_expr(v[0]) and _simple_expr(v[2]) and v[1] in ("<", "<=", "==", ">=", ">")
    if k == "not":
        return _simple_cond(v)
    if k in ("all", "any"):
        return isinstance(v, list) and all(_simple_cond(x) for x in v)
    if k == "is_turn":
        return v in ("you", "opp")
    if k in ("hyper", "flipped"):
        return isinstance(v, bool)
    if k == "marked":
        return isinstance(v, dict) and set(v) <= {"name", "scope"} and isinstance(v.get("name"), str) and v.get("scope", "turn") in ("turn", "game")
    if k == "tapped":
        return isinstance(v, bool)
    return False


_MOD_DURATIONS = ("end_of_turn", "during_attack", "until_next_own_turn_start")


def _ok_modify_mod(m) -> bool:
    """modify の mod で Rust の継続的効果が扱う形: パワー（整数）・ブレイカー付与・許可・禁止（名前の一覧）。"""
    if not isinstance(m, dict) or not m or not set(m) <= {"power", "grant", "deny", "allow", "breaks"}:
        return False
    if "breaks" in m and not (isinstance(m["breaks"], int) and not isinstance(m["breaks"], bool) and m["breaks"] >= 1):
        return False   # ブレイカー能力ごとのブレイク数（整数だけ。式の形は Python だけ）
    if "power" in m and not (isinstance(m["power"], int) and not isinstance(m["power"], bool)) \
            and not (isinstance(m["power"], dict) and set(m["power"]) == {"amount", "count"} and isinstance(m["power"]["amount"], int)
                     and isinstance(m["power"]["count"], dict) and set(m["power"]["count"]) <= {"zone", "owner", "filter"}
                     and m["power"]["count"].get("zone") in ("bz", "graveyard", "mana", "hand", "shield")
                     and m["power"]["count"].get("owner", "you") in ("you", "opp", "any") and _simple_filter(m["power"]["count"].get("filter", {}))):
        return False   # {amount, count}: 「〜ひとつにつき +N」（数は特性を計算するたびに、影響を受ける札のコントローラーから見て数える）
    for key, ok in (("grant", _GRANT_KW_OK), ("deny", _OK_DENY), ("allow", _OK_ALLOW)):
        if key in m and key == "allow" and isinstance(m[key], list) and m[key] and all(_mach_allow(x) or (isinstance(x, str) and x in ok) for x in m[key]):
            continue
        if key in m and not (isinstance(m[key], list) and m[key] and all(isinstance(x, str) and x in ok for x in m[key])):
            return False
    return True


def _mach_allow(x) -> bool:
    """「タップされていないクリーチャーを攻撃できる」（マッハファイター）の辞書形の許可。"""
    return x == {"action": "attack_creature", "other": {"tapped": False}}


def _simple_effect(ops, top=True) -> bool:
    for o in ops:
        k = o["op"]
        if k == "if" and set(o) <= {"op", "cond", "then", "else"} and _simple_cond(o.get("cond")) \
                and _simple_effect(o.get("then", []), False) and _simple_effect(o.get("else", []), False):
            continue
        if k == "draw" and set(o) <= {"op", "count", "player"} and o.get("player", "you") in ("you", "opp", "each") and isinstance(o.get("count", 1), int):
            continue
        if k == "shuffle" and set(o) <= {"op", "player"} and o.get("player", "you") in ("you", "opp"):
            continue
        if k == "modify" and set(o) <= {"op", "select", "mod", "duration"} and o.get("duration", "end_of_turn") in _MOD_DURATIONS \
                and _ok_modify_mod(o.get("mod")) and isinstance(o.get("select"), dict) \
                and ((set(o["select"]) <= {"ref", "count"} and "ref" in o["select"] and isinstance(o["select"]["ref"], str) and o["select"]["ref"] not in ("self_moved", "self_entered", "crossed", "subject")
                      and (not o["select"]["ref"].startswith("event.") or o["select"]["ref"] == "event.subject")
                      and o["select"].get("count", "all") in ("all", 1))
                     or (not o["select"].get("ref") and _simple_selector(o["select"]))):
            continue   # 継続的効果（パワー・ブレイカー付与・許可・禁止）。変数や自身、またはセレクタで選んだ対象。対象は解決時に固定
        if k == "modify" and o.get("dynamic") is True and set(o) <= {"op", "select", "mod", "dynamic", "duration"} \
                and o.get("duration", "end_of_turn") in _MOD_DURATIONS and isinstance(o.get("mod"), dict) and set(o["mod"]) == {"deny"} \
                and isinstance(o["mod"]["deny"], list) and all(isinstance(x, str) for x in o["mod"]["deny"]) \
                and isinstance(o.get("select"), dict) and set(o["select"]) <= {"zone", "owner", "filter", "count"} \
                and o["select"].get("zone", "bz") == "bz" and o["select"].get("owner", "you") in ("you", "opp", "any") \
                and o["select"].get("count", "all") == "all" and _simple_filter(o["select"].get("filter", {})):
            continue   # このターンの間の「〜できない」（後から出たクリーチャーにも及ぶ）
        if k == "choose" and set(o) <= {"op", "select", "as"} and isinstance(o.get("as"), str) and _simple_selector(o.get("select")):
            continue   # 子の効果での束縛は、Rust が同じ env を持つタスクすべてに書く（Python の env 共有と同じ結果）
        if k == "swap" and set(o) == {"op", "out", "in"} and o["out"] == {"ref": "event.subject"} and o["in"] == {"ref": "self"}:
            continue   # 革命チェンジ（出る側は出来事の主体＝攻撃クリーチャー、入る側は自身。手札へ戻す）
        if k == "break" and set(o) <= {"op", "player", "count", "st_first", "chooser"} and o.get("player", "opp") in ("you", "opp") \
                and o.get("chooser", "you") in ("you", "opp") and isinstance(o.get("st_first", False), bool) and _simple_expr(o.get("count", 1)):
            continue   # 効果でのブレイク（S・トリガーは効果の後に解決。st_first なら先に）
        if k == "force_battle" and set(o) <= {"op", "a", "b"} and _simple_selector(o.get("a")) and (o.get("b") is None or _simple_selector(o["b"])):
            continue   # 強制バトル（a が攻撃側）
        if k == "invade" and set(o) == {"op", "onto"} and o["onto"] == {"ref": "event.subject"}:
            continue   # 侵略（攻撃中のクリーチャーの上に重ねて出す）
        if k == "delayed_trigger" and set(o) <= {"op", "when", "effect"} and o.get("when") == {"event": "turn_end"} and _simple_effect(o.get("effect", []), False):
            continue   # 遅延誘発型能力（ターン終了時）。作られた後に起きたイベントだけを見る
        if k == "play_free" and set(o) <= {"op", "select", "face"} and o.get("face") in ("spell", "creature") and o.get("select") == {"ref": "self_moved"}:
            continue   # ラスト・バースト（離れた自身の、指定した面を唱える／出す）
        if k == "play_free" and set(o) <= {"op", "select", "as"} and isinstance(o.get("as", ""), str) and _simple_selector(o.get("select")) and (o["select"].get("zone") in ("hand", "graveyard", "mana") or o["select"] == {"ref": "self"} or "ref" in o["select"]):
            continue
        if k == "modal" and set(o) <= {"op", "modes", "count", "repeat"} and isinstance(o.get("count", 1), int) \
                and isinstance(o.get("repeat", False), bool) and isinstance(o.get("modes"), list) \
                and (1 <= o.get("count", 1) <= len(o["modes"]) or (o.get("repeat") and o.get("count", 1) >= 1)) \
                and all(isinstance(m, list) and _simple_effect(m, False) for m in o["modes"]):
            continue
        if k == "use_cip" and set(o) <= {"op", "select", "optional"} and isinstance(o.get("optional", False), bool) \
                and ((isinstance(o.get("select"), dict) and set(o["select"]) == {"ref"} and isinstance(o["select"]["ref"], str)
                      and not o["select"]["ref"].startswith("event.") and o["select"]["ref"] not in ("self", "self_moved", "self_entered", "crossed", "subject"))
                     or (isinstance(o.get("select"), dict) and "ref" not in o["select"] and _simple_selector(o["select"]))):
            continue   # 選んだカード（バトルゾーン以外）の「出た時」能力を使う
        if k == "mark" and set(o) <= {"op", "name", "scope"} and isinstance(o.get("name"), str) and o.get("scope", "turn") in ("turn", "game"):
            continue
        if k == "flip" and set(o) <= {"op", "to"} and isinstance(o.get("to", True), bool):
            continue   # このカード自身の裏返し／表に戻す（select 無しだけ。旗を立てるだけでイベントは作らない）
        if k == "end_turn" and set(o) == {"op"}:
            continue
        if k == "win" and set(o) <= {"op", "player"} and o.get("player", "you") in ("you", "opp"):
            continue
        if k == "repeat" and set(o) <= {"op", "times", "body"} and _simple_expr(o.get("times")) and _simple_effect(o["body"], False):
            continue
        if k == "may" and set(o) <= {"op", "body"} and _simple_effect(o["body"], False):
            continue
        if k in ("tap", "untap") and set(o) <= {"op", "select"} and _simple_selector(o.get("select")):
            continue
        if k == "tap" and set(o) == {"op", "select", "no_untap_next"} and isinstance(o["no_untap_next"], bool) and _simple_selector(o.get("select")):
            continue   # フリーズ: 次の持ち主のターンのはじめにアンタップしない印を付けてタップする
        if k == "flip_down" and set(o) <= {"op", "select"} and _simple_selector(o.get("select")) and o["select"].get("zone") in ("mana", "shield"):
            continue   # 裏向きにする（マナは無色として払う）。イベントは作らない
        if k == "modify" and set(o) <= {"op", "select", "mod", "duration"} and o.get("duration", "end_of_turn") == "end_of_turn" \
                and o.get("select") == {"ref": "self"} and isinstance(o.get("mod"), dict) and set(o["mod"]) == {"power", "grant"} \
                and isinstance(o["mod"]["power"], int) and not isinstance(o["mod"]["power"], bool) \
                and isinstance(o["mod"]["grant"], list) and o["mod"]["grant"] and set(o["mod"]["grant"]) <= set(_GRANT_BREAKS):
            continue   # このクリーチャーにこのターンの間パワーとブレイカーを与える（龍装者"JET"レミング）
        if k == "move" and "order" in o and not ((o["order"] == "choose" and o.get("to") == "deck" and isinstance(o.get("select"), dict)
                                                   and set(o["select"]) <= {"ref", "count"} and "ref" in o["select"] and o["select"].get("count", "all") == "all") or o["order"] == "shuffle"):
            return False   # 並べ替えは、選ばせない参照（変数の全部）を山札へ置く時だけ
        if k == "move" and set(o) <= {"op", "select", "to", "reason", "position", "tapped", "order", "as", "strigger", "face_up"} \
                and o.get("face_up", True) is True and ("face_up" not in o or o.get("to") == "shield") and isinstance(o.get("tapped", False), bool) \
                and o.get("strigger", "off") == "off" and ("strigger" not in o or o.get("to") == "hand") and o.get("to") in ("hand", "graveyard", "mana", "deck", "shield", "bz") \
                and isinstance(o.get("reason"), str) and o.get("position", "top") in ("top", "bottom") and _simple_selector(o.get("select")) and isinstance(o.get("as", ""), str):
            continue
        return False
    return True


_GRANT_KW_OK = {"double_breaker", "triple_breaker", "speed_attacker", "blocker", "slayer", "unblockable"}   # modify の grant に書いてよいキーワード
_GRANT_BREAKS = {"double_breaker": 2, "triple_breaker": 3}   # 継続的効果で与えてよいキーワード（ブレイク数の常在型だけ）


_OK_WHEN = ({"event": "move", "to": "bz", "subject": "self"}, {"event": "attack", "subject": "self"})


_OK_EVENTS = {"move", "attack", "battle_win", "turn_start", "turn_end", "cast", "break", "block", "tap"}
_OK_ZONES = {"hand", "deck", "graveyard", "mana", "bz", "shield"}


def _simple_when(w, replace=False) -> bool:
    """Rust の when_match が Python の _match_when と同じ結果になる誘発条件（段階3-b）。"""
    if not isinstance(w, dict) or not set(w) <= {"event", "from", "to", "reason", "player", "subject", "unpaid", "target"}:
        return False
    if "target" in w and w["target"] not in ("player", "creature"):
        return False
    if "unpaid" in w and not isinstance(w["unpaid"], bool):
        return False
    subj = w.get("subject", "self")
    if subj != "self":
        ev = w.get("event")
        fz = w.get("from")
        if ev == "break":   # ブレイクしたクリーチャーが filter に合う（持ち主は問わない）
            if not (isinstance(subj, dict) and set(subj) <= {"owner", "filter"} and subj.get("owner", "any") in ("you", "opp", "any")
                    and _simple_filter(subj.get("filter", {}))) or subj.get("owner") in ("you", "opp"):
                return False
        elif not (isinstance(subj, dict) and set(subj) <= {"owner", "filter", "other", "zone"} and subj.get("owner") in ("you", "opp", "any")
                  and isinstance(subj.get("other", False), bool)
                  and ("zone" not in subj or (subj["zone"] == "bz" and ((ev == "move" and w.get("to") == "bz" and "from" not in w) or ev == "attack")))
                  and _simple_filter(subj.get("filter", {}))):
            return False
        # 持ち主・filter の観測型: バトルゾーン以外から動いたカード、バトルゾーンに出たカード、攻撃したクリーチャー（lki を使わない）
        if not ((ev == "move" and isinstance(fz, str) and fz in _OK_ZONES - ({"bz"} if not replace else set()))
                or (ev == "move" and w.get("to") == "bz" and "from" not in w) or ev in ("attack", "break", "block")
                or (replace and ev == "move" and "from" not in w and w.get("to") == "graveyard")
                # バトルゾーン以外に置かれた時（どこからでも）: 持ち主は lki、filter は場所で変わらない印刷の特性だけ
                # バトルゾーンから動いた時（破壊された時等）: 持ち主と filter は動く前の姿（lki）で見る。filter は lki の chars にある種類・文明・種族だけ
                or (not replace and ev == "move" and fz == "bz" and w.get("to") != "bz" and "zone" not in subj
                    and set(subj.get("filter", {})) <= {"types", "not_types", "civs", "races", "race_has", "multicolor"})
                or (not replace and ev == "move" and "from" not in w and isinstance(w.get("to"), str) and w["to"] in _OK_ZONES - {"bz"}
                    and "zone" not in subj and set(subj.get("filter", {})) <= {"civs", "multicolor", "races", "race_has"})):
            return False
    if w.get("event") not in _OK_EVENTS or w.get("player", "you") not in ("you", "opp"):
        return False
    for k in ("from", "to"):
        v = w.get(k)
        if v is not None and not ((isinstance(v, str) and v in _OK_ZONES) or (isinstance(v, list) and all(isinstance(x, str) and x in _OK_ZONES for x in v))):
            return False
    return "reason" not in w or isinstance(w["reason"], (str, list))


_SUBJECT_REF_OK = False   # 効果の中で ref: subject（出来事の主体）を使ってよいか。ブレイクの誘発だけ（置換の instead では移動中のカードを指すので Rust は扱わない）


def _simple_trigger(ab) -> bool:
    global _SUBJECT_REF_OK
    if ab.get("kind") == "trigger" and isinstance(ab.get("when"), dict) and ab["when"].get("event") in ("break", "move", "attack", "block", "battle_win", "battle_lose", "tap", "untap"):
        _SUBJECT_REF_OK = True   # 誘発の効果では ref: subject は出来事の主体（Rust の select が event.subject として引く）
        try:
            return _simple_trigger_body(ab)
        finally:
            _SUBJECT_REF_OK = False
    return _simple_trigger_body(ab)


def _simple_trigger_body(ab) -> bool:
    """段階3-b: 単純な誘発条件（_simple_when）で、条件 if も単純、効果が単純（_simple_effect）なもの。バトルゾーンか墓地で働く。"""
    return ab["kind"] == "trigger" and set(ab) <= {"kind", "when", "effect", "if", "zone", "first_time", "keyword"} and isinstance(ab.get("first_time", False), bool) and _simple_when(ab["when"]) \
        and ab.get("zone", "bz") in ("bz", "graveyard", "hand") and ("if" not in ab or _simple_cond(ab["if"])) \
        and _simple_effect(ab["effect"])


def _simple_declare(ab) -> bool:
    """使用宣言できる能力（手札から、攻撃・ブロックの時に宣言。group なし）。解決は誘発型と同じ（pending → effect）。"""
    return ab.get("kind") == "declare" and set(ab) <= {"kind", "when", "effect", "if", "zone", "keyword"} and ab.get("zone", "hand") == "hand" \
        and isinstance(ab.get("when"), dict) and ab["when"].get("event") in ("attack", "block") and _simple_when(ab["when"]) \
        and ("if" not in ab or _simple_cond(ab["if"])) and _simple_effect(ab["effect"])


def _simple_replace(ab) -> bool:
    """段階3-d: 移動の置換。「破壊される時」「バトルゾーンを離れる時」は移動中のカードがまだバトルゾーンにあるので、
    instead の中で ref: subject（移動中のカード）を動かしてよい（出る時の置換は移動中のカードが保留中なので不可）。"""
    global _SUBJECT_REF_OK
    w = ab.get("when")
    if ab.get("kind") == "replace" and isinstance(w, dict) and w.get("event") == "move" and (w.get("from") == "bz" or w.get("reason") == "destroy"):
        _SUBJECT_REF_OK = True
        try:
            return _simple_replace_body(ab)
        finally:
            _SUBJECT_REF_OK = False
    return _simple_replace_body(ab)


def _simple_replace_body(ab) -> bool:
    """段階3-d: 移動の置換（「〜する時、かわりに」）。発生源はバトルゾーン（Rust の replacement が Python の _replacement と同じ候補を出す範囲）。"""
    w = ab.get("when")
    if ab["kind"] == "replace" and isinstance(w, dict) and w.get("event") == "draw":   # 引く時の置換（シャコガイル）
        return set(ab) <= {"kind", "when", "instead", "if", "optional"} and isinstance(ab.get("optional", False), bool) and set(w) <= {"event", "player"} and w.get("player", "you") in ("you", "opp") \
            and ("if" not in ab or _simple_cond(ab["if"])) and _simple_effect(ab["instead"], False)
    return ab["kind"] == "replace" and set(ab) <= {"kind", "when", "instead", "if", "optional", "keyword"} and isinstance(ab.get("optional", False), bool) and _simple_when(ab["when"], replace=True) \
        and ab["when"].get("event") in ("move", "draw") and ("if" not in ab or _simple_cond(ab["if"])) and _simple_effect(ab["instead"], False)


_OUT_GRANT = {"double_breaker", "triple_breaker", "abyss_rush"}


def _out_mod(ab) -> bool:
    """常在型の mod のうち Rust の out_mods が扱う形: 条件つきの自分への付与、他の札（手札・墓地・バトルゾーン）に及ぶ
    player_rush（出たターンにプレイヤーを攻撃できる）・付与（ブレイカー・アビスラッシュ）・コスト増減（cost / cost_min）。"""
    if ab.get("kind") != "static" or not set(ab) <= {"kind", "affects", "mod", "if"} or not isinstance(ab.get("mod"), dict):
        return False
    if "if" in ab and not _simple_cond(ab["if"]):
        return False
    m, aff = ab["mod"], ab.get("affects")
    if aff == "self":
        shape = "if" in ab and set(m) == {"grant"}
    elif isinstance(aff, dict) and set(aff) <= {"owner", "zone", "filter"} and aff.get("owner", "any") in ("you", "opp", "any") \
            and aff.get("zone", "bz") in ("hand", "graveyard", "bz") and _simple_filter(aff.get("filter", {})):
        shape = set(m) in ({"player_rush"}, {"grant"}, {"deny"}, {"allow"}) or (set(m) <= {"cost", "cost_min"} and "cost" in m)
    else:
        return False
    if not shape:
        return False
    if "player_rush" in m:
        return m["player_rush"] is True
    if "grant" in m:
        return isinstance(m["grant"], list) and bool(m["grant"]) and set(m["grant"]) <= (_OUT_GRANT | _GRANT_KW_OK)
    for key, ok in (("deny", _OK_DENY), ("allow", _OK_ALLOW)):
        if key in m:
            return isinstance(m[key], list) and bool(m[key]) and all(isinstance(x, str) and x in ok for x in m[key])
    return all(isinstance(v, int) and not isinstance(v, bool) for v in m.values())


def _self_mods(d):
    """段階2-c: 自分自身にだけ及ぶ単純な常在型（許可・禁止・ブレイク数）だけの札の (allow, deny, breaks)。他は None。
    段階2-d: 単純な誘発（_simple_trigger）は許す（誘発の中身は Rust 側の effect インタプリタが動かす）。"""
    allow, deny, breaks, shield_allow = [], [], [], []
    allow_x = []
    deny_x = []
    cond_seen = False
    if any(ab.get("choukon") for ab in d.abilities):
        return None   # 超魂X: 能力は下にある時に一番上のクリーチャーが得るもので、その札自身の能力ではない（Rust は扱わない）
    for ab in d.abilities:
        if _simple_trigger(ab) or _simple_declare(ab) or _simple_replace(ab) or _out_mod(ab):
            continue
        if ab["kind"] == "static" and ab.get("zone") == "shield" and ab.get("affects") == "self" and "if" not in ab \
                and ab.get("mod") == {"allow": ["s_trigger"]}:
            shield_allow.append("s_trigger")   # S・トリガー（シールドゾーンにある間だけ働く許可）
            continue
        if ab["kind"] == "static" and isinstance(ab.get("affects"), dict) and set(ab.get("mod", {})) == {"gain"} and "if" not in ab \
                and all(isinstance(g, dict) and g.get("kind") == "trigger" and _simple_trigger(g) for g in ab["mod"]["gain"]):
            continue   # 他のカードに能力を与える常在型（ダーク・ティアラγ）。Python のエンジンは常在型の gain を扱わず効果が無いので、同じく何もしない
        if ab["kind"] == "static" and ab.get("affects") == "self" and "if" in ab and ab.get("zone", "bz") == "bz" \
                and _simple_cond(ab["if"]) and set(ab.get("mod", {})) == {"deny"} and set(ab) <= {"kind", "affects", "if", "mod", "zone"} \
                and all(isinstance(x, str) and x in _OK_DENY for x in ab["mod"]["deny"]):
            cond_seen = True   # 条件つきの自分への禁止（ギガゾウル）。Rust は deny_if として局面ごとに条件を見る
            continue
        if ab["kind"] == "static" and ab.get("affects") == "self" and "if" in ab and ab.get("zone", "bz") == "bz" \
                and _simple_cond(ab["if"]) and set(ab.get("mod", {})) == {"power"} and isinstance(ab["mod"]["power"], int) and set(ab) <= {"kind", "affects", "if", "mod", "zone"} \
                and not isinstance(ab["mod"]["power"], bool):
            continue   # 条件つきのパワー修整（ル・パーレ）。Rust は power_if として局面ごとに条件を見る
        if ab["kind"] != "static" or ab.get("affects") != "self" or "if" in ab or ab.get("zone", "bz") != "bz":
            return None
        if cond_seen:
            return None   # 特性の deny の並びを Python と揃えるため、条件つきの禁止は無条件の常在型より後ろに書かれた札だけ
        for k, v in ab.get("mod", {}).items():
            if k == "allow" and all(isinstance(x, str) and x in _OK_ALLOW for x in v):
                allow += v
            elif k == "allow" and all(isinstance(x, dict) and set(x) <= {"action", "other"} and x.get("action") in _OK_DENY
                                      and "tapped" not in x.get("other", {}) and x["action"] in deny + list(ab["mod"].get("deny", []))
                                      for x in v) and not any(isinstance(y, str) for y in allow):
                # 同じ行動の無条件の禁止がある「〜なら〜できる」（戦男）。禁止が勝つ（101.2）ので効かないが、特性の allow には並ぶ
                allow_x.extend(v)
            elif k == "deny" and all(isinstance(x, str) and x in _OK_DENY for x in v):
                deny += v
            elif k == "deny" and all(isinstance(x, dict) and set(x) == {"action", "other"} and x["action"] in ("be_blocked", "be_attacked")
                                     and _simple_filter(x["other"]) for x in v):
                deny_x.extend(v)   # 相手側のカードで決まる禁止（パワー3000以下にブロックされない等）
            elif k == "breaks" and isinstance(v, int) and not isinstance(v, bool):
                breaks.append(v)
            elif k == "power_when" and _ok_power_when(v):
                pass
            elif k == "battle_power" and _ok_battle_power(v):
                pass
            elif k == "battle_indestructible" and (v is True or (isinstance(v, dict) and set(v) == {"opponent_filter"}
                                                                 and _simple_filter(v["opponent_filter"]))
                                                                 or (isinstance(v, dict) and set(v) == {"when"}
                                                                 and v["when"] == "blocking")):
                pass
            elif k in _FLAG_MODS and v is True:
                pass   # 攻撃側の特性（可能ならブロックされる／クリーチャー攻撃時ブロックされない）。_self_flags が Rust へ渡す
            else:
                return None
    if allow_x and allow:
        return None
    if deny_x and (deny or cond_seen):
        return None   # 特性の deny の並び（辞書の後に文字列）を Python と揃えられる札だけ   # 特性の allow の並び（文字列の後に辞書）を Python と揃えられる札だけ
    return allow, deny, breaks, shield_allow


def _ok_amount(v, keys, extra) -> bool:
    return (isinstance(v, dict) and not (set(v) - keys) and isinstance(v.get("amount"), int) and not isinstance(v["amount"], bool)
            and extra(v) and ("opponent_filter" not in v or _simple_filter(v["opponent_filter"])))


def _ok_power_when(v) -> bool:
    """自身への attacking / blocking / not_attacking / attacked の修整（count 無し）。opponent_filter つきも可。"""
    return _ok_amount(v, {"amount", "when", "opponent_filter"}, lambda x: x.get("when") in ("attacking", "blocking", "not_attacking", "attacked"))


def _ok_battle_power(v) -> bool:
    return _ok_amount(v, {"amount", "only", "opponent_filter"}, lambda x: x.get("only", "attacking") == "attacking")


def _self_battle(d) -> dict:
    """_self_mods が許した、自身のバトル中の修整（power_when / battle_power / battle_indestructible）を Rust へ渡す形にする。"""
    out = {"power_when": [], "battle_power": [], "battle_ind": False, "battle_ind_blocking": False, "battle_ind_filters": []}
    for ab in d.abilities:
        if ab["kind"] != "static" or ab.get("affects") != "self" or "if" in ab:
            continue
        m = ab.get("mod", {})
        if "power_when" in m:
            out["power_when"].append(m["power_when"])
        if "battle_power" in m:
            out["battle_power"].append(m["battle_power"])
        bi = m.get("battle_indestructible")
        if bi is True:
            out["battle_ind"] = True
        elif isinstance(bi, dict):
            if bi.get("when") == "blocking":
                out["battle_ind_blocking"] = True
            else:
                out["battle_ind_filters"].append(bi["opponent_filter"])
    return out


_FLAG_MODS = ("must_be_blocked", "unblockable_vs_creatures")


def _self_flags(d) -> list:
    """_self_mods が許した自身への真偽の特性（must_be_blocked / unblockable_vs_creatures）。"""
    return sorted({k for ab in d.abilities if ab["kind"] == "static" and ab.get("affects") == "self" and "if" not in ab
                   for k in _FLAG_MODS if ab.get("mod", {}).get(k) is True})


def _self_deny_x(d) -> list:
    return [x for ab in d.abilities if ab["kind"] == "static" and ab.get("affects") == "self" and "if" not in ab
            for x in ab.get("mod", {}).get("deny", []) if isinstance(x, dict)]


def _self_allow_x(d) -> list:
    """_self_mods が許した辞書形の allow（戦男）。特性の allow にそのまま並べる。"""
    return [x for ab in d.abilities if ab["kind"] == "static" and ab.get("affects") == "self" and "if" not in ab
            for x in ab.get("mod", {}).get("allow", []) if isinstance(x, dict)]


def _is_shield_grant_if(ab) -> bool:
    """シールドゾーンで、条件を満たす間だけ S・トリガーを得る自身への常在型（邪侵入）。"""
    return ab["kind"] == "static" and ab.get("zone") == "shield" and ab.get("affects") == "self" and "if" in ab \
        and set(ab) <= {"kind", "zone", "affects", "if", "mod"} and _simple_cond(ab["if"]) and ab.get("mod") == {"grant": ["s_trigger"]}


def _is_plain_spell(d) -> bool:
    """Rust が動かせる呪文（段階3-a）: 効果が単純（_simple_effect）で、S・トリガー以外のキーワード・常在型・特別な唱え方を持たない。"""
    import dataclasses
    from ..cards.defs import CardDef
    if d.types != ["spell"] or not d.spell or d.spell_after or not _simple_effect(d.spell):
        return False
    if not set(d.keywords) <= {"s_trigger", "charger"}:
        return False
    if d.resolve_to not in ("graveyard", "mana", "shield") or ("charger" in d.keywords) != (d.resolve_to == "mana"):
        return False
    for ab in d.abilities:
        if not (ab["kind"] == "static" and ab.get("zone") == "shield" and ab.get("affects") == "self" and "if" not in ab
                and ab.get("mod") == {"allow": ["s_trigger"]}) and not _is_shield_grant_if(ab) and not _simple_declare(ab):
            return False
    skip = {"id", "name", "types", "civs", "cost", "power", "mana", "races", "text", "abilities", "keywords", "source", "spell", "resolve_to"}
    for f in dataclasses.fields(type(d)):
        if f.name in skip:
            continue
        dv = f.default if f.default is not dataclasses.MISSING else f.default_factory()
        if getattr(d, f.name) != dv:
            return False
    return True


TWINPACTS = True   # 段階3-c: クリーチャー面と呪文面がどちらも plain なツインパクト


def _is_plain_twin(d) -> bool:
    import dataclasses
    from ..cards.defs import CardDef
    if len(d.faces) != 2 or d.abilities or sorted(d.types) != ["creature", "spell"]:
        return False
    if d.faces[0].types != ["creature"] or not _is_plain_creature(d.faces[0]) or not _is_plain_spell(d.faces[1]):
        return False
    skip = {"id", "name", "types", "civs", "cost", "power", "mana", "races", "text", "abilities", "keywords", "source", "faces", "resolve_to"}
    for f in dataclasses.fields(CardDef):
        if f.name in skip:
            continue
        dv = f.default if f.default is not dataclasses.MISSING else f.default_factory()
        if getattr(d, f.name) != dv:
            return False
    return True


SPELLS = True   # 段階3-a の呪文を plain に含めるか（False で従来どおりクリーチャーだけ）


def _is_plain_tamaseed(d) -> bool:
    """純粋なタマシード（クリーチャーでない永続物）: 実行（ジェネレート）してバトルゾーンに出る。常在型・誘発・置換は他の札と同じ範囲。"""
    import dataclasses
    from ..cards.defs import CardDef
    if d.types not in (["tamaseed"], ["field"]) or d.evolve_from:
        return False
    if not set(d.keywords) <= _OK_KW or _self_mods(d) is None:
        return False
    skip = {"id", "name", "types", "civs", "cost", "power", "mana", "races", "text", "abilities", "keywords", "source", "ace"}
    for f in dataclasses.fields(type(d)):
        if f.name in skip:
            continue
        dv = f.default if f.default is not dataclasses.MISSING else f.default_factory()
        if getattr(d, f.name) != dv:
            return False
    return True


def _is_plain(d) -> bool:
    if d.types in (["tamaseed"], ["field"]) and not getattr(d, "faces", None):
        return TAMASEEDS and _is_plain_tamaseed(d)
    if getattr(d, "faces", None):
        return TWINPACTS and _is_plain_twin(d)
    if EVOLUTION and d.types == ["creature", "evolution"]:
        return _is_plain_evo(d)
    if SPELLS and d.types == ["spell"]:
        return _is_plain_spell(d)
    return _is_plain_creature(d)


TAMASEEDS = True   # 段階4-g: 純粋なタマシード（ジェネレートで出る）を plain に含めるか


EVOLUTION = True   # 段階3-e: 通常の進化（バトルゾーン）と超無限墓地進化（墓地の好きな数、1体ごとにコスト軽減）


def _is_plain_evo(d) -> bool:
    import dataclasses
    if d.types != ["creature", "evolution"] or d.power <= 0:
        return False
    ef = d.evolve_from
    if not isinstance(ef, dict) or not _simple_filter({k: v for k, v in ef.items() if k != "zone"}):
        return False
    if d.evolve_zone not in ("bz", "graveyard") or ef.get("zone", d.evolve_zone) != d.evolve_zone:
        return False
    if not set(d.keywords) <= _OK_KW or _self_mods(d) is None:
        return False
    skip = {"id", "name", "types", "civs", "cost", "power", "mana", "races", "text", "abilities", "keywords", "source",
            "evolve_from", "evolve_zone", "evolve_count", "evolve_any", "cost_reduce_per_evo"}
    for f in dataclasses.fields(type(d)):
        if f.name in skip:
            continue
        dv = f.default if f.default is not dataclasses.MISSING else f.default_factory()
        if getattr(d, f.name) != dv:
            return False
    return True


def _is_plain_creature(d) -> bool:
    """Rust が動かせる札（段階2-c）: 常在型は自分自身への単純な許可・禁止・ブレイク数だけ（誘発・置換・起動・特別な出し方は無い）のクリーチャー。"""
    import dataclasses
    from ..cards.defs import CardDef
    if d.types != ["creature"] or d.power <= 0:
        return False
    if not set(d.keywords) <= _OK_KW or _self_mods(d) is None:
        return False
    skip = {"id", "name", "types", "civs", "cost", "power", "mana", "races", "text", "abilities", "keywords", "source", "hyper", "over_hyper"}
    for f in dataclasses.fields(type(d)):
        if f.name in skip:
            continue
        dv = f.default if f.default is not dataclasses.MISSING else f.default_factory()
        if getattr(d, f.name) != dv:
            return False
    return True


def rules_bundle(rules) -> dict:
    return {"actions": {k: bool(v["default"]) for k, v in rules.actions.items()},
            "zones": [[k, {"public": v["public"], "ordered": v["ordered"], "shared": v["shared"]}]
                      for k, v in rules.zones.items()],
            "steps": list(rules.steps),
            "zt_zones": sorted({z for v in rules.zone_trigger_defs.values() for z in v}),
            "cards": _with_aliases(rules, {i: _card_bundle(d, i in rules.zone_trigger_defs) for i, d in rules.cards.items()})}


def _with_aliases(rules, cards: dict) -> dict:
    """旧 ID（再録・改名の別名）でも引けるようにする。Python の AliasDict と同じく、局面の defn が旧 ID のままでも動く。"""
    for a, c in getattr(rules.cards, "aliases", {}).items():
        if c in cards and a not in cards:
            cards[a] = cards[c]
    return cards


def _card_bundle(d, zt=False, mana=None) -> dict:
    plain = _is_plain(d) if mana is None else True
    out = {"name": d.name, "civs": list(d.civs), "cost": d.cost, "power": d.power,
           "mana": d.mana if mana is None else mana, "ace": bool(getattr(d, "ace", False)), "hyper": bool(getattr(d, "hyper", False)), "over_hyper": bool(getattr(d, "over_hyper", False)), "plain": plain, "types": list(d.types), "races": list(d.races),
           "keywords": list(d.keywords), "abil": d.abilities if plain else [],
           "spell": list(d.spell) if plain and d.types == ["spell"] else [],
           "resolve_to": d.resolve_to, "zt": zt,
           **dict(zip(("allow", "deny", "breaks", "shield_allow"), (_self_mods(d) or ([], [], [], [])))),
           "mods_out": [{k: ab[k] for k in ("affects", "if", "mod") if k in ab} for ab in d.abilities if plain and _out_mod(ab)],
           "shield_allow_if": [ab["if"] for ab in d.abilities if plain and _is_shield_grant_if(ab)],
           "allow_x": _self_allow_x(d) if plain else [],
           "deny_x": _self_deny_x(d) if plain else [],
           "flags": _self_flags(d) if plain else [],
           **(_self_battle(d) if plain else {}),
           "deny_if": [[ab["if"], list(ab["mod"]["deny"])] for ab in d.abilities
                       if plain and ab["kind"] == "static" and ab.get("affects") == "self" and "if" in ab and "deny" in ab["mod"]],
           "power_if": [[ab["if"], ab["mod"]["power"]] for ab in d.abilities
                        if plain and ab["kind"] == "static" and ab.get("affects") == "self" and "if" in ab and "power" in ab["mod"]]}
    if plain and "evolution" in d.types:
        out.update(evolve_from={k: v for k, v in d.evolve_from.items() if k != "zone"}, evolve_zone=d.evolve_zone,
                   evolve_count=d.evolve_count, evolve_any=d.evolve_any, cost_reduce_per_evo=d.cost_reduce_per_evo)
    if plain and getattr(d, "faces", None):
        out["faces"] = [_card_bundle(f, mana=d.mana) for f in d.faces]
    return out


class RustSession:
    """engine_api.Session と同じ操作（decision / apply / fork / digest / observe）を Rust エンジンで満たす。
    未移植の語彙に当たったら dmcore.Unsupported を送出する。"""

    def __init__(self, eng, n: int = 0):
        self.eng, self._n = eng, n

    @classmethod
    def open(cls, rules, spec: dict, bundle: dict | None = None) -> "RustSession":
        if spec.get("kind", "new_game") != "new_game":
            raise dmcore.Unsupported("scenario")
        st = new_game(rules, spec["decks"], spec.get("seed", 1), spec.get("first_player", 0))
        return cls(_open_core(st.to_json(), _bundle_str(bundle) if bundle is not None else _bundle_json(rules)))

    def decision(self):
        t = self.eng.advance()
        return None if t is None else {**json.loads(t), "id": self._n}

    def result(self):
        r = self.eng.result()
        return None if r is None else json.loads(r)

    def digest(self) -> str:
        return self.eng.digest()

    def observe(self, view: str = "full") -> dict:
        if view != "full":
            raise dmcore.Unsupported("observe " + view)
        return json.loads(self.eng.to_json())

    def apply(self, answer, digest: bool = False) -> dict:
        d = self.decision()
        if d is None:
            raise RuntimeError("no decision pending")
        if isinstance(answer, dict):
            keys = [o["key"] for o in d["options"]]
            answer = [keys.index(k) for k in answer["keys"]]
        self.eng.answer(list(answer))
        self._n += 1
        out = {"applied": json.loads(self.eng.log())[-1], "decision": self.decision(), "result": self.result()}
        if digest:
            out["digest"] = self.digest()
        return out

    def fork(self) -> "RustSession":
        return RustSession(self.eng.fork(), self._n)


# ---- 段階4: 対局・探索への接続（扱えない札を含む局は Python のまま／途中で当たったら Python に戻す） ----

def state_from_json(js: str):
    """Rust の to_json（Python の GameState.to_json と同じ形）から GameState を作る。"""
    from .state import Card, GameState
    d = json.loads(js)
    d["cards"] = [Card(**c) for c in d["cards"]]
    return GameState(**d)


_BUNDLES: dict = {}


_BUNDLE_STR: dict = {}


def _bundle_str(bundle: dict) -> str:
    """渡された bundle の JSON 文字列（対局ごとに作り直すと1局あたり約80msかかるので、同じ辞書は使い回す）。"""
    k = id(bundle)
    h = _BUNDLE_STR.get(k)
    if h is None or h[0] is not bundle:
        h = _BUNDLE_STR[k] = (bundle, json.dumps(bundle))
    return h[1]


def _bundle_json(rules) -> str:
    k = id(rules)
    b = _BUNDLES.get(k)
    if b is None or b[0] is not rules:
        b = _BUNDLES[k] = (rules, json.dumps(rules_bundle(rules)))
    return b[1]


_TEMPLATES: dict = {}


def _open_core(state_json: str, bundle_json: str):
    """dmcore.Engine を開く。ルール一式（11MB 級の JSON）のパースが局ごとの支配的コストなので、
    同じバンドルではテンプレートを1つだけ開いて with_state（状態だけ差し替え・ルールは共有）で使い回す。"""
    import hashlib
    k = hashlib.sha1(bundle_json.encode()).hexdigest()
    t = _TEMPLATES.get(k)
    if t is None:
        c = dmcore.Engine.open(state_json, bundle_json)
        _TEMPLATES[k] = c
        return c
    return t.with_state(state_json)


def enabled() -> bool:
    """対局・探索のエンジンを Rust にするか。既定は有効（dmcore があり、全札が Rust で動く局だけ）。
    DMSIM_RUST=0 で無効（従来どおり Python だけ）。この1か所で切り替える。"""
    import os
    return available() and os.environ.get("DMSIM_RUST", "1") != "0" and _fresh_build() and _verified()


# Rust が一致を確かめた Python エンジンの版（rust/dmcore/verified_engine.txt）。Python のエンジンのファイルが変わると
# 一致の保証が無くなるので、確かめ直す（tools/rust_stamp.py）まで Rust を使わない。Rust の無い環境で Python だけ直した変更が
# 黙って Rust とずれるのを防ぐ。
ENGINE_FILES = ("combat.py", "core.py", "events.py", "interpreter.py", "ops.py", "selectors.py", "state.py", "turn.py", "rustcore.py")
STAMP = os.path.join(os.path.dirname(__file__), "..", "..", "rust", "dmcore", "verified_engine.txt")
_VERIFIED: bool | None = None


def engine_hash() -> str:
    import hashlib
    h = hashlib.sha256()
    for f in ENGINE_FILES:
        with open(os.path.join(os.path.dirname(__file__), f), "rb") as fh:
            h.update(f.encode() + b"\0" + fh.read().replace(b"\r\n", b"\n") + b"\0")
    return h.hexdigest()[:16]


def _verified() -> bool:
    global _VERIFIED
    if _VERIFIED is None:
        import warnings
        try:
            with open(STAMP, encoding="utf-8") as fh:
                want = fh.read().split()[0]
        except (OSError, IndexError):
            want = ""
        _VERIFIED = want == engine_hash()
        if not _VERIFIED:
            warnings.warn("Python のエンジンが Rust で一致を確かめた版から変わっているので Rust を使わない"
                          "（tests/test_rust_*.py を通してから python tools/rust_stamp.py で記録し直す）")
    return _VERIFIED


_FRESH: bool | None = None


def _fresh_build() -> bool:
    """組み込まれた dmcore が rust/dmcore/src より新しいか（古いビルドで Python とずれた結果を出さないための安全弁）。
    ソースが無い環境（配布物）では真。古ければ1度だけ警告して Rust を使わない（maturin develop で作り直す）。"""
    global _FRESH
    if _FRESH is None:
        import os
        import warnings
        src = os.path.join(os.path.dirname(__file__), "..", "..", "rust", "dmcore", "src")
        try:
            newest = max(os.path.getmtime(os.path.join(src, f)) for f in os.listdir(src))
            built = os.path.getmtime(dmcore.__file__) if getattr(dmcore, "__file__", None) else newest
            _FRESH = built >= newest
        except OSError:
            _FRESH = True
        if not _FRESH:
            warnings.warn("dmcore のビルドが rust/dmcore/src より古いので Rust を使わない（maturin develop で作り直す）")
    return _FRESH


def run_batch(rules, states, policy: str = "random", seed: int = 1) -> list[dict]:
    """複数局を Rust 内部で一括実行する（Phase 3）。states は初期 GameState の並び。
    policy: "random"（一様乱択）| "first"（最小数を先頭から）。戻りは局ごとの
    {winner, turn, decisions} または {error} のリスト。決定ごとの Python 往復が無い。"""
    if dmcore is None:
        raise RuntimeError("dmcore が無い")
    states_json = json.dumps([s.to_json() for s in states])
    out = dmcore.run_batch(_bundle_json(rules), states_json, policy, seed)
    return json.loads(out)


def _decode_batch_bytes(raw) -> list[dict]:
    """run_batch_model / run_batch2 共通の戻りデコード。
    [u32 メタJSON長][メタJSON][軌跡バイナリ] の軌跡を numpy 配列に復元する。"""
    import numpy as np
    mlen = int.from_bytes(raw[:4], "little")
    results = json.loads(raw[4:4 + mlen])
    buf = raw[4 + mlen:]
    i32 = np.frombuffer(buf, dtype="<i4")
    f32 = np.frombuffer(buf, dtype="<f4")
    off = 0  # バイト単位のオフセットではなく要素単位で数える（両ビュー共通）

    def take_i(n):
        nonlocal off
        out = i32[off // 4: off // 4 + n].copy()
        off += 4 * n
        return out

    def take_f(n):
        nonlocal off
        out = f32[off // 4: off // 4 + n].copy()
        off += 4 * n
        return out

    for r in results:
        traj = []
        for m in r.get("traj", []):
            t, o, k = m["t"], m["o"], m["k"]
            traj.append({
                "st": {"tok_defn": take_i(t),
                       "tok_num": take_f(t * 8).reshape(t, 8),
                       "tok_zone": take_i(t),
                       "glob": take_f(12)},
                "op": {"opt_defn": take_i(o),
                       "opt_num": take_f(o * 6).reshape(o, 6),
                       "min": m["min"], "max": m["max"], "kind": "?"},
                "choice": take_i(k).tolist(),
                "player": m["player"],
            })
        r["traj"] = traj
    return results


def rust_weights(model) -> dict:
    """Rust 埋め込み方策に渡す重み dict（tolist 済み）を作る。

    Rust の model.rs は ID 埋め込み＋旧形状（Wc=ゾーン平均+GLOB、Wv1=H_CTX 入力）を
    前提とする。Python 側で広がった部分は次のように扱い、形状が合わなければ
    黙って誤った値を返さずに ValueError にする。
    - AttrModel（emb なし）: emb = attr @ Wattr.T + battr を実体化（厳密に同値）。
    - Wc のトラッカー列: Rust のエンコードに track は無く Python 側もゼロ埋めなので捨てる。
    - Wv1 の特権列: 対戦時は特権入力が無い（ゼロ）ので捨てる。
    """
    import numpy as np
    p = dict(model.p)
    if "emb" not in p:
        if "Wattr" in p and hasattr(model, "attr"):
            p["emb"] = model.attr @ p["Wattr"].T + p["battr"]
        else:
            raise ValueError("Rust 方策: emb が無い（未対応のモデル形状）")
    from dmsim.ai.model import D_EMB, H_CTX, H_MID, H_TOK
    from dmsim.ai.encode import GLOB, OPT_NUM, TOK_NUM, ZONES
    need_wc = len(ZONES) * H_TOK + GLOB
    wc, wv1 = np.asarray(p["Wc"]), np.asarray(p["Wv1"])
    if wc.ndim != 2 or wc.shape[0] != H_CTX or wc.shape[1] < need_wc:
        raise ValueError(f"Rust 方策: Wc の形状 {wc.shape} が不正（必要 ({H_CTX}, >={need_wc})）")
    if wv1.ndim != 2 or wv1.shape[0] != H_MID or wv1.shape[1] < H_CTX:
        raise ValueError(f"Rust 方策: Wv1 の形状 {wv1.shape} が不正（必要 ({H_MID}, >={H_CTX})）")
    p["Wc"], p["Wv1"] = wc[:, :need_wc], wv1[:, :H_CTX]
    expect = {"emb": (None, D_EMB), "W1": (H_TOK, D_EMB + TOK_NUM),
              "Wo1": (H_MID, H_CTX + D_EMB + OPT_NUM)}
    for k, (r, c) in expect.items():
        sh = np.asarray(p[k]).shape
        if len(sh) != 2 or sh[1] != c or (r is not None and sh[0] != r):
            raise ValueError(f"Rust 方策: {k} の形状 {sh} が不正")
    return {k: np.asarray(v).tolist() for k, v in p.items()}


def run_batch_model(rules, states, model, vocab_ids, seed: int = 1) -> list[dict]:
    """Phase 7: モデル方策を Rust に埋め込んで複数局を一括実行し、軌跡まで返す。
    model は dmsim.ai.model.Model（プーリング版）。戻りは局ごとの
    {winner, turn, decisions, traj} または {error, traj}。traj の各要素は
    {st, op, choice, player} で、st/op は numpy 配列に復元済み。
    軌跡は Rust からバイナリで受け取る（JSON だと文字列化が律速になる）。"""
    if dmcore is None:
        raise RuntimeError("dmcore が無い")
    weights = rust_weights(model)
    states_json = json.dumps([s.to_json() for s in states])
    raw = dmcore.run_batch_model(
        _bundle_json(rules), states_json, json.dumps(weights),
        json.dumps(list(vocab_ids)), seed)
    return _decode_batch_bytes(raw)


# ---- Phase 25: 局面開始・座席別方策・観測ダイジェスト ----

def _state_json(x) -> str:
    """GameState / Python Engine / dmcore State / JSON 文字列を状態 JSON に揃える。"""
    if isinstance(x, str):
        return x
    return getattr(x, "s", x).to_json()


def state_from_scenario(rules, spec: dict, **kw) -> str:
    """dmsim.engine.scenario.build で作ったシナリオ局面を、バッチ実行の
    開始状態 JSON（GameState.to_json と同じ形）に変換する。"""
    from .scenario import build
    return build(rules, spec, **kw).s.to_json()


def run_batch2(rules, states, seats, vocab_ids=(), seed: int = 1,
               observe: bool = False) -> list[dict]:
    """Phase 25: 座席ごとの方策で複数局を一括実行する。

    states: 開始状態の並び。各要素は GameState / Python Engine / dmcore State /
    状態 JSON 文字列のどれでもよい（新規対戦でもシナリオ局面でもよい）。
    seats: 局ごとの [座席0, 座席1]。各座席は "first" | "random" | モデル
    （.p に numpy パラメータ dict を持つオブジェクト。numpy 版 Model でも
    torch 版 TorchModel でもよい）。モデル座席の決定だけ軌跡に記録される。
    observe=True なら、各決定への回答直後の状態ダイジェストを obs に付ける。
    obs[step][player][zone] = そのゾーンにあるカードの defn 添字
    （vocab_ids の 0 始まり、未知は -1）の列。zone の並びは rules.zones のキー順。
    戻りは局ごとの {winner, turn, decisions, traj[, obs]} または {error, traj}。
    """
    if dmcore is None:
        raise RuntimeError("dmcore が無い")
    if observe and not vocab_ids:
        raise ValueError("observe=True には vocab_ids が必要")
    models: list = []
    index: dict[int, int] = {}
    seats_json = []
    for game in seats:
        if len(game) != 2:
            raise ValueError("seats は局ごとに2座席分が必要")
        row = []
        for spec in game:
            if isinstance(spec, str):
                if spec not in ("first", "random"):
                    raise ValueError(f"未知の座席指定: {spec}")
                row.append({"kind": spec})
            else:
                k = id(spec)
                if k not in index:
                    index[k] = len(models)
                    models.append(spec)
                row.append({"kind": "model", "model": index[k]})
        seats_json.append(row)
    models_json = [json.dumps(rust_weights(m))
                   for m in models]
    raw = dmcore.run_batch2(
        _bundle_json(rules),
        json.dumps([_state_json(s) for s in states]),
        json.dumps(seats_json), json.dumps(models_json),
        json.dumps(list(vocab_ids)), json.dumps(list(rules.zones)),
        seed, observe)
    return _decode_batch_bytes(raw)


def condition_counts_from_digest(entry, rules, vocab_ids, player: int,
                                 conditions) -> list[int]:
    """観測ダイジェストの1ステップ分から、入口条件ごとの充足数を数える。
    conditions は tools/loop_stages.py の MINIMAL と同じ形
    （{"zones": [...], "zone": z, "match": {"name"|"types"|"civs": ...}}）。
    loop_stages.condition_counts（実盤面版）と一致することがテストで担保される。"""
    zone_names = list(rules.zones)
    out = []
    for cond in conditions:
        zones = cond["zones"] if cond["zones"] else [cond["zone"]]
        match = cond["match"]
        cnt = 0
        for z in zones:
            for di in entry[player][zone_names.index(z)]:
                if di < 0:
                    continue
                defn = vocab_ids[di]
                cdef = rules.cards[defn]
                if "name" in match and defn != match["name"]:
                    continue
                if "types" in match and not set(match["types"]) & set(cdef.types):
                    continue
                if "civs" in match and not set(match["civs"]) & set(cdef.civs):
                    continue
                cnt += 1
        out.append(cnt)
    return out


def supports(rules, state) -> bool:
    """この局の札がすべて Rust で動くか（_is_plain）。未対応の札が1枚でもあれば False。"""
    cards = rules.cards
    return all(_is_plain(cards[c.defn]) for c in state.cards)


def maybe_rust(eng):
    """eng（Python の Engine）を、Rust が扱える局なら RustEngine に包み直す。扱えなければ eng をそのまま返す。"""
    if not enabled() or isinstance(eng, RustEngine) or eng.s.trace is not None or not supports(eng.rules, eng.s):
        return eng
    try:
        return RustEngine(eng.rules, eng.s.clone(), list(eng.log), eng.step_limit, eng.turn_limit)
    except Exception:   # dmcore.Unsupported（局面の途中状態など）: Python のまま
        return eng


class _LazyState:
    """RustEngine.s の軽い代役: よく読む小さな値（active / turn / first_player / step / result）は Rust から直接読み、
    それ以外に触れた時だけ状態全体を Python の GameState に変換する。result への代入は Rust に書く。"""
    __slots__ = ("_e",)

    def __init__(self, e):
        object.__setattr__(self, "_e", e)

    def __getattr__(self, name):
        e = self._e
        if e._fb is None and e._py is None and e._c is not None:
            if name in ("active", "turn", "first_player", "step"):
                q = e._c.quick()
                return q[("active", "turn", "first_player", "step").index(name)]
            if name == "result":
                r = e._c.result()
                return None if r is None else json.loads(r)
        return getattr(e._view().s, name)

    def __setattr__(self, name, value):
        e = self._e
        if name == "result" and e._fb is None and e._c is not None and value is not None:
            e._c.set_result(json.dumps(value))
            e._py = None
            return
        setattr(e._view().s, name, value)


class RustEngine:
    """Engine（dmsim.engine.core）と同じ使い方で、進行（advance / answer / clone）を Rust で行う。
    読むだけの操作（s・zlist・chars_ro など）は、その時点の状態から作った Python の Engine に任せる（書き込みは反映しない）。
    Rust が扱えない語彙に当たったら、起点の状態から決定を Python で再生して、以後は Python の Engine として振る舞う。"""

    def __init__(self, rules, state, log, step_limit=20000, turn_limit=80, _core=None):
        self.rules, self.step_limit, self.turn_limit = rules, step_limit, turn_limit
        self._base, self._base_n = state, len(log)      # 起点（Python に戻す時の再生用）
        self._log = log
        self._py = None                                 # 読み取り用の Python Engine（状態が動いたら作り直す）
        self._raw = None                                # skel_raw の写し（状態が動いたら捨てる）
        self._fb = None                                 # Python に戻した後の Engine（__init__ の最初で None にしておく: log が読む）
        self._c = _core if _core is not None else _open_core(state.to_json(), _bundle_json(rules))

    @property
    def log(self):
        return self._fb.log if self._fb is not None else self._log

    @log.setter
    def log(self, v):
        if self._fb is not None:
            self._fb.log = v
        else:
            self._log = v

    # -- Python に戻す --
    def _fallback(self):
        if self._fb is None:
            from .core import Engine
            e = Engine(self.rules, self._base.clone(), step_limit=self.step_limit, turn_limit=self.turn_limit)
            e.log = list(self.log[:self._base_n])
            for ent in self.log[self._base_n:]:
                e.advance()
                e.answer(ent["choice"])
            self._fb, self._c, self._py = e, None, None
        return self._fb

    def _view(self):
        if self._fb is not None:
            return self._fb
        if self._py is None:
            from .core import Engine
            self._py = Engine(self.rules, state_from_json(self._c.to_json()), step_limit=self.step_limit,
                              turn_limit=self.turn_limit)
            self._py.log = self.log
        return self._py

    @property
    def s(self):
        if self._fb is not None:
            return self._fb.s
        if self._py is not None:
            return self._py.s
        return _LazyState(self)

    @s.setter
    def s(self, state):   # 状態の差し替え（決定化の注入）。新しい起点にする
        if self._fb is not None:
            self._fb.s = state
            return
        try:
            self._c = self._c.with_state(state.to_json())
            self._base, self._base_n, self._py, self._raw = state, len(self.log), None, None
        except Exception:
            from .core import Engine
            e = Engine(self.rules, state, step_limit=self.step_limit, turn_limit=self.turn_limit)
            e.log = self.log
            self._fb, self._c, self._py = e, None, None

    _MUTATORS = ("_raw_", "_push", "_defer", "_pop", "_expire", "_sba", "_move", "_put", "_set")

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        if name.startswith(self._MUTATORS):
            # 局面を直接書き換える内部の操作（準備用の移動など）は、読み取り用の写しに書いても Rust に届かないので、
            # Python に戻してからそちらで行う（結果は Python と同じ。遅くなるだけ）
            return getattr(self._fallback(), name)
        return getattr(self._view(), name)

    # -- 探索が局面ごとに読む欄（状態を作り直さずに Rust から直接引く。Python に戻した後は None） --
    def skel_raw(self):
        if self._fb is not None:
            return None
        if self._raw is None:
            self._raw = json.loads(self._c.skel_raw())
        return self._raw

    def zone_ids(self, z, owner):
        """区域の札の id の並び（Python に戻した後は None）。"""
        return None if self._fb is not None else self._c.zone_ids(z, owner)

    def card_sig(self, cid):
        """(定義名, 下にある札の定義名の並べ替え済みタプル)。Python に戻した後は None。"""
        if self._fb is not None:
            return None
        d, u = self._c.card_sig(cid)
        return d, tuple(u)

    def waiting_fast(self):
        r = self.skel_raw()
        return None if r is None else (r["waiting"], True)

    def zone_names(self, z, owner, top=False):
        """区域の札の定義名の並び（Python に戻した後は None）。"""
        if self._fb is not None:
            return None
        return self._c.zone_names(z, owner, bool(top))

    def tkey_extra(self):
        """探索の局面の鍵の残り（search.turn の mana_left・sizes と同じ値）。Python に戻した後は None。"""
        r = self.skel_raw()
        if r is None:
            return None
        z = r["zones"]
        return (tuple(sorted((d, t) for d, t in r["mana"])),
                tuple(len(z[k][p]) if k != "bz" else r["bz_n"][p] for p in (0, 1) for k in ("hand", "shield", "graveyard", "bz")))

    def eval_feats(self, me):
        if self._fb is not None:
            return None
        r = self._c.result()
        return (None if r is None else json.loads(r)), self._c.eval_feats(me)

    # -- 進行 --
    def clone(self):
        if self._fb is not None:
            return self._fb.clone()
        return RustEngine(self.rules, self._base, list(self.log), self.step_limit, self.turn_limit, _core=self._c.fork()) \
            ._with_base_n(self._base_n)

    def _with_base_n(self, n):
        self._base_n = n
        return self

    def advance(self):
        if self._fb is not None:
            return self._fb.advance()
        try:
            t = self._c.advance()
        except dmcore.Unsupported:
            return self._fallback().advance()
        self._py = self._raw = None
        return None if t is None else json.loads(t)

    def answer(self, choice):
        if self._fb is not None:
            return self._fb.answer(choice)
        if isinstance(choice, int):
            choice = [choice]
        self._c.answer(list(choice))
        self.log.append(json.loads(self._c.last_log()))
        self._py = self._raw = None

    def answer_by_keys(self, keys):
        if self._fb is not None:
            return self._fb.answer_by_keys(keys)
        d = self.advance()
        if self._fb is not None:
            return self._fb.answer_by_keys(keys)
        opts = [o["key"] for o in d["options"]]
        choice, used = [], set()
        for k in keys:
            for i, ok in enumerate(opts):
                if ok == k and i not in used:
                    choice.append(i)
                    used.add(i)
                    break
            else:
                from .core import IllegalAnswer
                raise IllegalAnswer(f"key {k} not available in {opts}")
        self.answer(choice)
