"""語彙パイロット第461弾: cast_limit_once_per_turn +
opponent_creature_entry_limit_once_per_turn の複合2行
（一音の妖精）— ドリフト＋最小エンジン修正
（_enter_limit の if 評価）。

センサス（rejects 1,859件を取り直し）: pure 1,711件
（962家族）/ multi 130件 / 空 gaps 18件。在範囲の
pure 家族はすべて4件以下のロングテール。3件以上の
家族はすべて第450〜458弾で評価済み、第450〜460弾で
個別評価して見送った候補と残置群（dm27-051 の
発生源紐づけ、dmr09-v01 の複合、
broken_shields_no_s_trigger＝発生源紐づけ系）は
覆す根拠が無く再提案しない。本弾で個別に評価して
見送った候補: continuous_untap_lock（pure 2。
dm23rp2x-030 は partial に abilities が無く骨格
完備でない＋「選んだ1体をこのクリーチャーがいる間
アンタップさせない」は対象への継続紐付けが未確立、
dm23ex3-014 は D2フィールド＋Dスイッチの複合で
同型でない）、deck_leave_protection（pure 2。両件
とも partial が text 断片のみで骨格完備でない）、
shield_leave_protection（pure 2。dm25bd2-001 は
G-NEO＋唱え制限＋シールド化の複合、dmex16-069 は
鬼タイム複合で同型でない）、untap_restriction
（pure 2。dm26rp1-td004 は「出たターン攻撃できない」
も未解決で本 gap に収まらず、dmx15-011 はマナゾーン
の呪文のアンタップ禁止で同型でない）、
during_attack_restriction（pure 2。攻撃中の出場制限
は enter_limit の時間窓とは別機構。dmex19-m6 は
コスト条件つきで同型でもない）、delayed_return /
battle_substitute_grant / lose_protection /
s_back_grant / category_selection（いずれも別機構・
複合）、opponent_creature_entry_limit_two_per_turn
（第455弾の次点。本弾で再評価したが、両行とも
partial が無い未試行 raw 行で全面構築が要る点は
変わらず、骨格完備な本対象を優先した）。

選定: gaps が [cast_limit_once_per_turn,
opponent_creature_entry_limit_once_per_turn] の
multi 2行（同名カードの別刷）:
- dm26ex4-cho031 一音の妖精(DM26EX4 超31/超50)
  （canon）
- dm26ex2-pr006 一音の妖精（canon の alias で
  独自行を持つ。第453弾キャンベロと同じ型）
両行とも partial が骨格完備（text 公式全文・
keywords [g_strike]・neo / evolve_from 完備）で、
未解決はこの2条項だけ。pure ではないが、2つの
gap はどちらも語彙化済みで、cast_limit_once_per_turn
の残りはこの複合2行だけ（pure には現れない）。

形と読み:
- 条項1「相手は各ターン１回までしか呪文を
  唱えられない」= static {cast_limit: {count: 1}}。
  第261弾の確立形そのもので、同文面の登録済み
  dm26ex4-cho005（ジョギラゴン＆ジョニー）が
  この形を使う。gap 名 cast_limit_once_per_turn は
  第261弾以前の古い名前（第455〜457弾と同じ
  「注記が古いドリフト」の型）。
- 条項2「これが進化クリーチャーなら、相手は
  各ターン１体までしかクリーチャーを出せない」
  = static {if: {exists: {ref: self, filter:
  {types: [evolution]}}}, enter_limit: {count: 1}}。
  enter_limit は第452弾の確立キー。条件の
  filter {types: [evolution]} は特性で照合され、
  NEO進化は下にカードがある時だけ特性の types に
  evolution が入る（core.py の NEO/墓地進化の
  扱い）＝「進化クリーチャーなら」が状態で読める。
  なお filter の専用キー evolution は定義タイプ
  照合（fdef）なので NEO には使えない（types 経由
  が正）。執行範囲（制限される側自身のターンの
  プレイ選択肢のみ・効果による出場は数えるが
  止めない）は第452弾の enter_limit の確立範囲
  に従う。

エンジン修正（最小）: turn.py の _enter_limit は
static の if を評価していなかった（そのままだと
条件つき enter_limit が無条件に効いてしまう）。
_untap_caps（第227弾 untap_limit）が発生源側で
ab["if"] を eval_cond する先例どおり、_enter_limit
でも if を評価するようにした。判別は
test_not_evolved_no_enter_limit（未進化では制限が
効かない。修正前は落ちる）。_cast_limit も if を
評価しないが、条件つき cast_limit の需要は現行
無く本弾では触らない（同型の修正で対応可能）。
新規の状態フィールドは無いため Rust state.rs
ミラーは不要。rust_stamp は第445弾起因で stale の
まま据え置き＝Python のみ動作（再スタンプ時に
Rust 側も _enter_limit の if 評価が要る）。

補完: 両行とも **abilities のみ**（static 2件。
text・keywords・neo・evolve_from は partial の
時点で完備）。提出は canon dm26ex4-cho031 のみで、
dm26ex2-pr006 は alias 畳み込み（第453弾の型）。

identity 実測: canon は dm26ex4-cho031。
aliases_for = [dm25ex3-001, dm25rp2-012,
dm26ex2-pr006, dm26ex2-pr006cho, promoy25-011]
（pr006 の partial の source.aliases は canon と
自刷を除く4件を記録。他の alias に rejects の
独自行は無い）。
rule_convert.split は両行とも（['g_strike'],
残り文, []）＝定型所有はキーワードのみで
ツール側ブロッカーなし。対象・alias とも
real.yaml / real_akashic.yaml / real_vocab.yaml /
real_zone.yaml / proto.yaml / converted.yaml の
いずれにも未登録（選定段階で照合済み。第456弾の
教訓。converted のヒットは dm25ex2-006 の
source.notes 内の言及のみ）。

proto: T1279（dm26ex4-cho031 型）。判別役は既存
proto を流用: T703（cast_limit 先例）/ T705
（安い呪文）/ T001（コスト2素体。召喚役・進化元・
マナ役）/ T010（マナ役）。

注意: conftest を import すると DMSIM_SKIP_CONVERTED が
復活するので scenario.build を直接使う（第319弾以降の作法）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card
from dmsim.base.workspace import load_rules
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import proto_card  # noqa: E402

TABLES = load_tables()

NAME = "一音の妖精(DM26EX4 超31/超50)"
TEXT = ("{GS} G・ストライク\n"
        "NEO進化：光、水、または自然のクリーチャー１体の上に"
        "置いてもよい。\n"
        "相手は各ターン１回までしか呪文を唱えられない。\n"
        "これが進化クリーチャーなら、相手は各ターン１体までしか"
        "クリーチャーを出せない。")
CAST_STATIC = {"kind": "static", "cast_limit": {"count": 1}}
ENTER_STATIC = {
    "kind": "static",
    "if": {"exists": {"ref": "self",
                      "filter": {"types": ["evolution"]}}},
    "enter_limit": {"count": 1}}
FORM = {"name": NAME, "types": ["creature"],
        "civs": ["light"], "cost": 2, "power": 2500,
        "races": ["ジャイアント・スノーフェアリー"],
        "mana": 1, "neo": True,
        "evolve_from": {"civs": ["light", "water", "nature"]},
        "text": TEXT, "keywords": ["g_strike"],
        "abilities": [CAST_STATIC, ENTER_STATIC]}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T002", "seed": 1,
                                  "deck_size": 20})


def _drive(e, on_main, stop_turn, limit=3000):
    """第452弾の汎用ドライバ。"""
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


def _summoner(defn, player=0):
    seen = []

    def on_main(e, d, keys):
        if d.get("player") != player:
            return None
        seen.append((e.s.turn,
                     [k for k in keys if k.startswith("play:")]))
        hit = [i for i, k in enumerate(keys)
               if k.startswith(f"play:{defn}")]
        return [hit[0]] if hit else None

    return on_main, seen


def _bz_count(e, p, defn):
    return sum(1 for c in e.bz_tops(p) if e.cdef(c).id == defn)


def _stack_on_base(e, p, top_defn, base_defn):
    """top_defn を base_defn の上に重ねた状態にする
    （NEO進化の実状態。test_vocab_from_under の作法）。"""
    top = next(c for c in e.bz_tops(p) if e.cdef(c).id == top_defn)
    base = next(c for c in e.bz_tops(p)
                if e.cdef(c).id == base_defn and c != top)
    e.s.cards[top].under = [base]
    e.s.cards[base].top_of = top
    return top


# ---------- parse / validation ----------

def test_pilot461_proto_parse(rules):
    c = proto_card("T1279")
    for k in ("name", "types", "civs", "cost", "power",
              "races", "mana", "neo", "evolve_from", "text",
              "keywords", "abilities"):
        assert c[k] == FORM[k], k
    parse_card(copy.deepcopy(c), TABLES)


def test_pilot461_form_parse():
    d = parse_card(copy.deepcopy({"id": "dm26ex4-cho031",
                                  **FORM}), TABLES)
    statics = [ab for ab in d.abilities if ab["kind"] == "static"]
    assert CAST_STATIC in statics
    assert ENTER_STATIC in statics
    # 条件つき enter_limit static は parse 後も if を
    # 保持したまま1件ちょうど
    ent = [ab for ab in statics if "enter_limit" in ab]
    assert len(ent) == 1
    assert ent[0]["if"] == {"exists": {
        "ref": "self", "filter": {"types": ["evolution"]}}}
    assert d.keywords == ["g_strike"]
    assert d.neo is True


def test_pilot461_def_errors():
    def bad(mutate):
        form = {"id": "dmx-x", **copy.deepcopy(FORM)}
        mutate(form)
        return form

    cases = [
        # enter_limit は static 専用（trigger に付けられない）
        bad(lambda f: f["abilities"][1].update(
            {"kind": "trigger",
             "when": {"event": "move", "to": "bz",
                      "subject": "self"}, "effect": []})),
        # enter_limit の count は int >= 0
        bad(lambda f: f["abilities"][1]["enter_limit"]
            .update({"count": -1})),
        bad(lambda f: f["abilities"][1]["enter_limit"]
            .update({"count": "1"})),
        # cast_limit は {count} だけ
        bad(lambda f: f["abilities"][0]["cast_limit"]
            .update({"zone": "bz"})),
        # if の未知の条件キー
        bad(lambda f: f["abilities"][1].update(
            {"if": {"existss": {"ref": "self"}}})),
        # if の filter の未知キー
        bad(lambda f: f["abilities"][1]["if"]["exists"]
            ["filter"].update({"typesx": ["evolution"]})),
    ]
    for form in cases:
        with pytest.raises(DefError):
            parse_card(form, TABLES)


# ---------- 制限の読み取り（単体） ----------

def test_limit_reads_and_evolution_gate(rules):
    """読み取りの判別: cast_limit は常時1、
    enter_limit は進化している時だけ1（修正前は
    未進化でも1が返り、このテストが落ちる）。"""
    e = _build(rules, {"deck": ["T001"] * 15},
               {"bz": ["T001", "T1279"], "deck": ["T001"] * 15})
    assert e.s.active == 0
    assert e._cast_limit(0) == 1
    assert e._enter_limit(0) is None  # 未進化＝制限なし
    _stack_on_base(e, 1, "T1279", "T001")
    assert e._enter_limit(0) == 1     # 進化したら制限1
    assert e._cast_limit(0) == 1      # 条項1は不変


# ---------- 実挙動: 条項1（cast_limit） ----------

def test_cast_limit_one_per_turn(rules):
    """第261弾 T703 と同じ実挙動を T1279 で確認:
    相手の場に T1279 がいると呪文は1ターンに1回まで
    （2枚目は同じターンに二度と提示されない）。"""
    e = _build(rules,
               {"hand": ["T705", "T705"], "mana": ["T010"] * 3,
                "deck": ["T001"] * 10},
               {"bz": ["T1279"], "deck": ["T001"] * 10})
    cast_turn = {"t": None}
    offered_after = {"v": False}
    for _ in range(200):
        d = e.advance()
        assert d is not None, "game ended"
        keys = [o["key"] for o in d["options"]]
        if cast_turn["t"] is not None and e.s.turn > cast_turn["t"]:
            break
        if d["kind"] == "main" and cast_turn["t"] is not None \
                and any(k.startswith("play:T705") for k in keys):
            offered_after["v"] = True
        if any(k.startswith("play:T705") for k in keys) \
                and cast_turn["t"] is None:
            cast_turn["t"] = e.s.turn
            e.answer([next(i for i, k in enumerate(keys)
                           if k.startswith("play:T705"))])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    gy = sum(1 for c in e.zlist("graveyard", 0)
             if e.s.cards[c].defn == "T705")
    assert cast_turn["t"] is not None and gy == 1 \
        and not offered_after["v"]


# ---------- 実挙動: 条項2（条件つき enter_limit） ----------

def test_not_evolved_no_enter_limit(rules):
    """判別（本弾のエンジン修正の対象）: T1279 が
    進化していない（下にカードが無い）時は、相手は
    制限を受けず手札の3体すべてを同じターンに出せる。
    修正前は _enter_limit が if を無視して1を返し、
    2体目が提示されず落ちる。"""
    e = _build(rules,
               {"hand": ["T001"] * 3, "mana": ["T001"] * 8,
                "deck": ["T001"] * 15},
               {"bz": ["T1279"], "deck": ["T001"] * 15})
    on_main, seen = _summoner("T001")
    _drive(e, on_main, stop_turn=1)
    turn1 = [play for t, play in seen if t == 1]
    assert len(turn1) == 3   # 制限が無ければ手札の3体すべて出せる
    assert _bz_count(e, 0, "T001") == 3


def test_evolved_limits_to_one(rules):
    """本ケース: T1279 が進化している時は、相手は
    自分のターンに1体まで。1体出したらクリーチャーは
    提示されなくなるが、呪文（唱え制限の上限未達）は
    提示され続ける。次の自分のターンには再び1体
    出せる（回復）。"""
    e = _build(rules,
               {"hand": ["T001", "T001", "T001", "T705"],
                "mana": ["T001"] * 8 + ["T010"] * 3,
                "deck": ["T001"] * 15},
               {"bz": ["T001", "T1279"], "deck": ["T001"] * 15})
    _stack_on_base(e, 1, "T1279", "T001")
    on_main, seen = _summoner("T001")
    _drive(e, on_main, stop_turn=3)
    turn1 = [play for t, play in seen if t == 1]
    assert turn1 and "play:T001" in turn1[0]
    # 1体出した後の main ではクリーチャーは出ず、
    # 呪文だけが提示される
    assert any("play:T001" not in play and "play:T705" in play
               for play in turn1[1:])
    turn3 = [play for t, play in seen if t == 3]
    assert turn3 and "play:T001" in turn3[0]  # 次のターンで回復
    assert _bz_count(e, 0, "T001") == 2       # 1体/ターン × 2ターン


def test_source_owner_not_limited(rules):
    """発生源の持ち主自身は制限されない: 進化した
    T1279 を持つ側は自分のターンに2体出せる。"""
    e = _build(rules, {"deck": ["T001"] * 15},
               {"bz": ["T001", "T1279"], "hand": ["T001", "T001"],
                "mana": ["T001"] * 4, "deck": ["T001"] * 15})
    _stack_on_base(e, 1, "T1279", "T001")

    def on_main(e, d, keys):
        if d.get("player") != 1 or e.s.turn != 2:
            return None
        hit = [i for i, k in enumerate(keys)
               if k.startswith("play:T001")]
        return [hit[0]] if hit else None

    _drive(e, on_main, stop_turn=2)
    assert _bz_count(e, 1, "T001") == 2
