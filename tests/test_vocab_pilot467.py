"""語彙パイロット第467弾: 「各ターン、相手はクリーチャーを
２体までしか出せない」（opponent_creature_entry_limit_
two_per_turn、pure 2件全件）— ドリフト（第452弾の
確立形 static enter_limit {count: 2}）＋全面構築。

センサス（rejects 1,848件を取り直し）: pure 1,701件
（957家族）/ multi 128件 / 空 gaps 18件。範囲外の
内訳: gr_summon 147 / aura 108（範囲外の指定あり）/
hyperdimensional_zone 105 / dragheart 45 /
psychic_filter 45 / hyperdimensional_summon 41 /
out_of_game 23 / duelist_link 20 / outside_game 12 /
pandora_shift 4。在範囲の pure 家族はすべて4件以下の
ロングテール。第450〜466弾で個別評価して見送った
候補群と残置群（dm27-051 の発生源紐づけ、dmr09-v01
の複合、broken_shields_no_s_trigger＝発生源紐づけ系）
は覆す根拠が無く再提案しない。

選定根拠: 本ファミリーは第455弾・第460弾で「次点」
と記録された候補。条項そのものは第452弾 enter_limit
{count: 2} のドリフトで表せるが、両行とも partial の
無い未試行 raw 行で、残りの条項（ジャストダイバーの
誘発形、「各ターンに1度」の種族出場誘発）まで全面
構築が要る点が次点の理由だった。本弾で公式全文を
読み直すと、残りの条項もすべて確立形で揃う:
- ジャストダイバーは定型変換（rule_convert.split）が
  作る確立形そのもので、登録済み dm22rp1-056 等が
  同形を使う（split 実測で両行とも生成済み）。
- 「各ターンに１度、自分のデスパペットが出た時、
  カードを１枚引いてもよい」は登録済み dm23sd2-004
  星姫械 シリエス（「各ターンに一度、自分のメカが
  出た時、カードを１枚引いてもよい」）の確立形で、
  種族がメカ→デスパペットに変わるだけ。
- 制限条項の文面は「各ターン、相手は〜」だが、
  enter_limit の執行は制限される側自身のターンでのみ
  効く（turn.py _enter_limit）ため、「相手のターン中、
  相手は〜」の dm23rp1-027 と意味論は一致する
  （自分のターンに相手が手札から出すことは無く、
  効果による出場はどちらも数えるが止めない）。
よって追加語彙・エンジン・defs・schema 変更なしの
ドリフト＋全面構築として実施する。

対象（両行とも canon は自身。identity 実測:
dm26ex1-n017 の aliases は [dm26ex1-secn017]
〔rejects に独自行なし〕、dm26ex2-019 は aliases
なし。real.yaml / real_akashic.yaml /
real_vocab.yaml / real_zone.yaml / proto.yaml /
converted.yaml のいずれにも未登録）:
- dm26ex1-n017 冥土人形クリン・ラビィ（水 /
  コスト3 / パワー3000 / 種族 デスパペット、
  mana 1、keywords なし）: ジャストダイバー
  trigger ＋ 出場ドロー trigger（once_per_turn）
  ＋ static enter_limit {count: 2}。**補完:
  全面構築（text は公式全文、abilities 3件）**。
- dm26ex2-019 ワダエビノミコト（水 / コスト3 /
  パワー4000 / 種族 ミズガミ, ロスト・クルセイダー、
  mana 1、keywords [g_strike]）: ジャストダイバー
  trigger ＋ static enter_limit {count: 2}。
  **補完: 全面構築（text は公式全文、abilities
  2件、keywords は split 実測の [g_strike]）**。

proto: T1288（dm26ex1-n017 型）/ T1289
（dm26ex2-019 型）。判別役: T001（自然コスト2
素体。3体目の判別・マナ役・種族外の判別）/
T691（闇コスト5デスパペット、CIP 無し。他の
デスパペットの出場と相手側の同種族出場の判別）。

注意: conftest を import すると DMSIM_SKIP_CONVERTED が
復活するので scenario.build を直接使う（第319弾以降の作法）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import (  # noqa: E402
    DefError, load_rules, load_tables, parse_card)
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import proto_card  # noqa: E402

TABLES = load_tables()

JUST_DIVER = {
    "kind": "trigger",
    "when": {"event": "move", "to": "bz", "subject": "self"},
    "effect": [{"op": "modify", "select": {"ref": "self"},
                "mod": {"deny": ["be_chosen", "be_attacked"]},
                "duration": "until_next_own_turn_start"}]}
DRAW_TRIGGER = {
    "kind": "trigger", "once_per_turn": True,
    "when": {"event": "move", "to": "bz",
             "subject": {"owner": "you",
                         "filter": {"types": ["creature"],
                                    "race_has": "デスパペット"}}},
    "effect": [{"op": "may", "body": [{"op": "draw", "count": 1}]}]}
STATIC_LIMIT = {"kind": "static", "enter_limit": {"count": 2}}

NAME_A = "冥土人形クリン・ラビィ"
TEXT_A = ("ジャストダイバー（このクリーチャーが出た時、次の自分の"
          "ターンのはじめまで、このクリーチャーは相手に選ばれず、"
          "攻撃されない）\n"
          "各ターンに１度、自分のデスパペットが出た時、カードを"
          "１枚引いてもよい。\n"
          "各ターン、相手はクリーチャーを２体までしか出せない。")
FORM_A = {"id": "dm26ex1-n017", "name": NAME_A,
          "types": ["creature"], "civs": ["water"], "cost": 3,
          "power": 3000, "races": ["デスパペット"], "mana": 1,
          "text": TEXT_A,
          "abilities": [JUST_DIVER, DRAW_TRIGGER, STATIC_LIMIT]}

NAME_B = "ワダエビノミコト"
TEXT_B = ("{GS} G・ストライク\n"
          "ジャストダイバー（このクリーチャーが出た時、次の自分の"
          "ターンのはじめまで、このクリーチャーは相手に選ばれず、"
          "攻撃されない）\n"
          "各ターン、相手はクリーチャーを２体までしか出せない。")
FORM_B = {"id": "dm26ex2-019", "name": NAME_B,
          "types": ["creature"], "civs": ["water"], "cost": 3,
          "power": 4000, "races": ["ミズガミ", "ロスト・クルセイダー"],
          "mana": 1, "text": TEXT_B, "keywords": ["g_strike"],
          "abilities": [JUST_DIVER, STATIC_LIMIT]}

FORMS = (("T1288", FORM_A), ("T1289", FORM_B))


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T002", "seed": 1,
                                  "deck_size": 20})


def _drive(e, on_main, stop_turn, limit=3000):
    """main 判断で on_main(e, d, keys) が答えを返したら
    それを答え、他は pass / 最小答えで流す汎用ドライバ
    （第452弾と同型）。"""
    for _ in range(limit):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main":
            ans = on_main(e, d, keys)
            if ans is not None:
                e.answer(ans)
                continue
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if e.s.turn > stop_turn:
            break


def _summoner(defn):
    seen = []

    def on_main(e, d, keys):
        if d.get("player") != 0:
            return None
        seen.append((e.s.turn,
                     [k for k in keys if k.startswith("play:")]))
        hit = [i for i, k in enumerate(keys)
               if k.startswith(f"play:{defn}")]
        return [hit[0]] if hit else None

    return on_main, seen


def _bz_count(e, p, defn):
    return sum(1 for c in e.bz_tops(p) if e.cdef(c).id == defn)


# ---------- parse / validation ----------

def test_pilot467_proto_parse(rules):
    for tid, form in FORMS:
        c = proto_card(tid)
        for k in ("name", "types", "civs", "cost", "power",
                  "races", "mana", "text"):
            assert c[k] == form[k], (tid, k)
        assert c.get("keywords") == form.get("keywords"), tid
        assert c["abilities"] == form["abilities"], tid
        d = rules.cards[tid]
        for ab in form["abilities"]:
            assert ab in d.abilities, (tid, ab)
        assert d.keywords == (form.get("keywords") or [])


def test_pilot467_form_raw_parse():
    for _, form in FORMS:
        d = parse_card(copy.deepcopy(form), TABLES)
        for ab in form["abilities"]:
            assert ab in d.abilities, ab
        assert d.keywords == (form.get("keywords") or [])


def test_pilot467_def_errors():
    def with_static(ab):
        f = copy.deepcopy(FORM_B)
        f["abilities"] = [JUST_DIVER, ab]
        return f

    bad_kind = with_static(
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "enter_limit": {"count": 2}, "effect": []})
    bad_no_count = with_static({"kind": "static", "enter_limit": {}})
    bad_str_count = with_static(
        {"kind": "static", "enter_limit": {"count": "2"}})
    bad_extra = with_static(
        {"kind": "static", "enter_limit": {"count": 2, "zone": "bz"}})
    bad_negative = with_static(
        {"kind": "static", "enter_limit": {"count": -1}})
    for bad in (bad_kind, bad_no_count, bad_str_count,
                bad_extra, bad_negative):
        with pytest.raises(DefError):
            parse_card(bad, TABLES)


# ---------- 制限の読み取り（単体） ----------

def test_enter_limit_read_two(rules):
    """_enter_limit は相手の場の T1288 から 2 を返し、
    発生源の持ち主自身には効かない（第452弾の読み取りと
    同型で、発生源が単一面クリーチャーでも読める）。"""
    e = _build(rules, {"deck": ["T001"] * 15},
               {"bz": ["T1288"], "deck": ["T001"] * 15})
    assert e.s.active == 0
    assert e._enter_limit(0) == 2
    assert e._enter_limit(1) is None


# ---------- 実挙動: 出場制限 ----------

def test_limit_two_summons_per_turn_019(rules):
    """dm26ex2-019 型（2体まで）: 自分のターンに3体目は
    提示されず、次の自分のターンには再び出せる。"""
    e = _build(rules,
               {"hand": ["T001"] * 3, "mana": ["T001"] * 8,
                "deck": ["T001"] * 15},
               {"bz": ["T1289"], "deck": ["T001"] * 15})
    on_main, seen = _summoner("T001")
    _drive(e, on_main, stop_turn=3)
    turn1 = [play for t, play in seen if t == 1]
    assert turn1 and all("play:T001" in play for play in turn1)
    assert len(turn1) == 2  # 2体で打ち止め（3体目の main は来ない）
    turn3 = [play for t, play in seen if t == 3]
    assert turn3 and "play:T001" in turn3[0]  # 次のターンで回復
    assert _bz_count(e, 0, "T001") >= 3


def test_limit_controller_not_limited_019(rules):
    """発生源の持ち主自身は制限されない: T1289 を出した
    側は自分のターンに3体とも召喚できる（手札3枚＋
    ターン開始ドロー1枚の4枚が候補だが、マナ6枚で
    払えるのは3体まで。制限が効いていれば1〜2体で
    止まる）。"""
    e = _build(rules, {"deck": ["T001"] * 15},
               {"bz": ["T1289"], "hand": ["T001"] * 3,
                "mana": ["T001"] * 6, "deck": ["T001"] * 15})

    def on_main(e, d, keys):
        if d.get("player") != 1 or e.s.turn != 2:
            return None
        hit = [i for i, k in enumerate(keys)
               if k.startswith("play:T001")]
        return [hit[0]] if hit else None

    _drive(e, on_main, stop_turn=2)
    assert _bz_count(e, 1, "T001") == 3


# ---------- 実挙動: ジャストダイバー ----------

def _summon_1288_and_watch(rules):
    """T1288 を召喚し（ドローは断る）、ターン境界ごとに
    permits の状態を記録する。"""
    e = _build(rules,
               {"hand": ["T1288"], "mana": ["T1288"] * 3,
                "bz": ["T001"], "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    watch = {}
    cid = None
    ctrl = None
    for _ in range(3000):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if cid is None:
            hit = [c for c in e.bz_tops(0)
                   if e.cdef(c).id == "T1288"]
            if hit:
                cid = hit[0]
                ctrl = next(c for c in e.bz_tops(0)
                            if e.cdef(c).id == "T001")
        if cid is not None:
            # そのターンの最後に観測した状態で上書きする
            # （召喚直後の誘発解決前の状態を拾わないため）
            watch[e.s.turn] = (
                e.permits(cid, "be_chosen"),
                e.permits(cid, "be_attacked"),
                e.permits(ctrl, "be_chosen"),
                e.permits(ctrl, "be_attacked"))
        if d["kind"] == "main" and d.get("player") == 0 \
                and e.s.turn == 1:
            hit = [i for i, k in enumerate(keys)
                   if k.startswith("play:T1288")]
            if hit:
                e.answer([hit[0]])
                continue
        if "no" in keys:  # ドロー誘発は断って観察に専念
            e.answer([keys.index("no")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if e.s.turn >= 3 and cid is not None and 3 in watch:
            break
    assert cid is not None
    return watch


def test_just_diver_until_next_own_turn_start(rules):
    """ジャストダイバー: 出たターンは相手に選ばれず
    攻撃されず、相手ターンをまたいで続き、次の自分の
    ターンのはじめに切れる。対照の T001 は常時選べる。"""
    watch = _summon_1288_and_watch(rules)
    # ターン1（出た直後）: 選ばれない・攻撃されない
    assert watch[1][0] is False and watch[1][1] is False
    # ターン2（相手ターン）: 継続
    assert watch[2][0] is False and watch[2][1] is False
    # ターン3（次の自分のターンのはじめ）: 切れる
    assert watch[3][0] is True and watch[3][1] is True
    # 対照: 同じ場の T001 はどのターンも選べる・攻撃できる
    for t in (1, 2, 3):
        assert watch[t][2] is True and watch[t][3] is True


# ---------- 実挙動: 各ターンに1度の出場ドロー ----------

def _draw_run(rules, answer_yes):
    """T1288 と他のデスパペット（T691）を召喚し、
    yes_no 判断の出現ターンと手札枚数を記録する。
    ターン1: T1288（自分が出た時にも誘発）→ T691
    （同じターンの2体目のデスパペットでは誘発しない）。
    ターン3: T691（再び誘発）。なお once_per_turn は
    発生源ごとの制限なので、同名コピーの出場は別の
    実例の誘発になる（公式どおり）。判別には発生源を
    1体に固定し、他のデスパペットの出場で測る。"""
    e = _build(rules,
               {"hand": ["T1288", "T691", "T691"],
                "mana": ["T1288"] * 3 + ["T691"] * 5,
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    prompts = []
    hand_end = {}

    def on_main(e, d, keys):
        if d.get("player") != 0:
            return None
        for want in ("T1288", "T691"):
            hit = [i for i, k in enumerate(keys)
                   if k.startswith(f"play:{want}")]
            if hit:
                return [hit[0]]
        return None

    for _ in range(3000):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main":
            ans = on_main(e, d, keys)
            if ans is not None:
                e.answer(ans)
                continue
        if "yes" in keys and "no" in keys:
            prompts.append(e.s.turn)
            e.answer([keys.index("yes" if answer_yes else "no")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        hand_end[e.s.turn] = len(e.zlist("hand", 0))
        if e.s.turn > 3:
            break
    return prompts, hand_end


def test_draw_trigger_once_per_turn(rules):
    """出場ドロー誘発: 自分が出た時にも誘発し、各ターン
    1度だけ（同じターンの他のデスパペットの出場では
    誘発しない）、次の自分のターンには再び誘発する。
    yes で引くと手札が増え、no では増えない。"""
    prompts_yes, hand_yes = _draw_run(rules, True)
    prompts_no, hand_no = _draw_run(rules, False)
    assert prompts_yes == [1, 3]  # ターン1は1回だけ、ターン3で再び
    assert prompts_no == [1, 3]
    # yes の2回分だけ手札が多い（ドロー2枚）
    assert hand_yes[3] == hand_no[3] + 2


def test_draw_trigger_race_and_owner_filters(rules):
    """判別: 次の自分のターンに、デスパペットでない
    T001 を出しても誘発せず（種族フィルタ＋1度制限を
    消費しない）、その後 T1288 を出すと誘発する。
    相手がデスパペット（T691）を出しても自分の誘発は
    起きない（owner: you）。召喚はターン×カードの
    計画どおりに限定する（同名コピーは別の実例として
    誘発するため、無計画に召喚すると判別にならない）。"""
    e = _build(rules,
               {"hand": ["T1288", "T001", "T1288"],
                "mana": ["T1288"] * 6 + ["T001"] * 3,
                "deck": ["T001"] * 15},
               {"hand": ["T691"], "mana": ["T691"] * 5,
                "deck": ["T001"] * 15})
    prompts = []  # (turn, player, その時点の自分の T1288 数)
    plan = {(1, "T1288"): 1, (2, "T691"): 1,
            (3, "T001"): 1, (3, "T1288"): 1}
    used = {}

    def on_main(e, d, keys):
        for want in ("T001", "T1288", "T691"):
            key = (e.s.turn, want)
            if used.get(key, 0) >= plan.get(key, 0):
                continue
            hit = [i for i, k in enumerate(keys)
                   if k.startswith(f"play:{want}")]
            if hit:
                used[key] = used.get(key, 0) + 1
                return [hit[0]]
        return None

    for _ in range(3000):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main":
            ans = on_main(e, d, keys)
            if ans is not None:
                e.answer(ans)
                continue
        if "yes" in keys and "no" in keys:
            prompts.append((e.s.turn, d.get("player"),
                            _bz_count(e, 0, "T1288")))
            e.answer([keys.index("no")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if e.s.turn > 3:
            break
    # ターン1: 自分の出場で1回（場の T1288 は1体）。
    # ターン2: 相手のデスパペット出場では起きない。
    # ターン3: T001 の出場（場の T1288 は1体のまま）では
    # 起きず、T1288 2体目の出場で2回起きる — 場の1体目の
    # 誘発（他のデスパペットの出場）と、2体目自身の出場
    # 誘発で、発生源ごとに各ターン1度ずつ（公式どおり）。
    assert prompts == [(1, 0, 1), (3, 0, 2), (3, 0, 2)]
    assert _bz_count(e, 0, "T1288") == 2
    assert _bz_count(e, 0, "T001") == 1
    assert _bz_count(e, 1, "T691") == 1
