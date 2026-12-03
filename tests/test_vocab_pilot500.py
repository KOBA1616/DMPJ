"""語彙パイロット第500弾:
break_pre_event（このターン、その
クリーチャーの各ブレイクの前に、相手の
クリーチャーを1体破壊する、pure 2件）
— ドリフト（break_before 誘発〔第239弾〕
＋delayed_trigger の subject {ref:} 束縛）。

gap 名 break_pre_event と partial の注記
「ブレイクの直前を照合する語彙が無い」は
古い記録で、第239弾で新イベント
break_before（ブレイクタスクが選ばれた
シールドを割る直前に、シールド1枚につき
1回、subject = ブレイクするクリーチャーで
発火）が確立済み:

- 「選んだクリーチャーの各ブレイクの前に」
  は choose {as: c} → delayed_trigger
  {when: {event: break_before, subject:
  {ref: c}}, once: false, duration:
  end_of_turn}（シンカパワーの進化時付与と
  同形。subject の {ref: 変数} は生成時に
  参照列へ変換される＝op_delayed_trigger）。
- 「相手のクリーチャーを1体破壊する」は
  destroy {select: {zone: bz, owner: opp,
  count: 1}} の確立形。

対象は pure 2件のうち dmex02-010 のみ:
- dmex02-010 ジョニー＆ジョラゴン
  〜Ｊの意志〜（ゼロ / コスト10 /
  パワー12000、proto T1360 型、alias 無し）
- dmex06-003 ブラッキング・ザ・ジョニーは
  差し戻し: マスター・ブレイカー条項自体は
  break_before 誘発＋entered_this_turn
  条件で書け、「出たターン、相手プレイヤー
  を攻撃できる」も dm26sd1-n009 の先例形
  があるが、第3条項「山札の上から3枚を
  表向きにし、無色クリーチャーの数だけ
  パワー+5000／ブレイク+1し、表向きにした
  カードをすべて好きな順序で山札の一番上
  または下に置く」の着地（各カードごとに
  上／下を選ぶ束の再配置）に確立形が無く、
  カード全体としては登録できない。
対象 id は real.yaml / real_akashic.yaml /
real_vocab.yaml / real_zone.yaml /
proto.yaml / converted.yaml のいずれにも
未登録（選定段階で実測。canon は両件とも
自身と一致することも確認済み）。

本弾で個別に評価して見送った候補:
tamaseed_from_mana（第499弾で検証記録済み。
タマシードのマナゾーン実行許可が無い）、
conditional_require_attack（dmr05-042 の
「そのターンまだ一度も攻撃していなければ」
がクリーチャー単位か全体かの読みが確定
せず、常在型 if の対象単位の裏付けも弱い）、
g_link_five_god_chain（partial 自身の注記
どおり5体チェーンは現行の位置モデルで
表せない）、d_d_d_alt_cost（play_self は
マナコスト専用で、捨てる／シャッフル等の
行動コストに確立形が無い）、
dual_zone_cost_reduction（ジョリー・ザ・
ジョニーの文明選択＋唱え禁止条項が残る）、
dynamic_power_reference（片行が text 空で
評価不能）。

センサス（rejects 1,775件）: pure
1,629件 / multi 128件 / 空 gaps 18件。

注意: conftest を import すると
DMSIM_SKIP_CONVERTED が復活するので
scenario.build を直接使う（第319弾以降の
作法）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_rules, load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import proto_card  # noqa: E402

TABLES = load_tables()

FORM_JOHNNY = {
    "id": "dmex02-010", "name": "ジョニー＆ジョラゴン 〜Ｊの意志〜",
    "types": ["creature"], "civs": ["zero"],
    "cost": 10, "power": 12000,
    "races": ["マスター・ドラゴン", "ジョーカーズ"],
    "mana": 1,
    "text": ("スピードアタッカー（このクリーチャーは召喚酔いしない）\n"
             "T・ブレイカー（このクリーチャーはシールドを３つブレイクする）\n"
             "このクリーチャーがバトルゾーンに出た時、自分のクリーチャーを"
             "１体選ぶ。このターン、そのクリーチャーの各ブレイクの前に、"
             "相手のクリーチャーを１体破壊する。"),
    "keywords": ["speed_attacker", "triple_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "choose",
              "select": {"zone": "bz", "owner": "you",
                         "filter": {"types": ["creature"]},
                         "count": 1},
              "as": "c"},
             {"op": "delayed_trigger",
              "when": {"event": "break_before",
                       "subject": {"ref": "c"}},
              "once": False, "duration": "end_of_turn",
              "effect": [
                  {"op": "destroy",
                   "select": {"zone": "bz", "owner": "opp",
                              "filter": {"types": ["creature"]},
                              "count": 1}}]}]}]}

FORMS = {"dmex02-010": FORM_JOHNNY}
PROTO_OF = {"dmex02-010": "T1360"}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def _defn(e, cid):
    return e.s.cards[cid].defn


def _drive(e, play=None, choose_pref=None, attack=None,
           stop=None, limit=2500):
    """play でカードを出し、choose_pref の順に
    対象を選び、attack（defn）がプレイヤーを
    攻撃するまで進める汎用ドライバ。"""
    state = {}
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        if stop and stop(e):
            return state
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if play and not state.get("played") and kind == "main" \
                and f"play:{play}" in keys:
            e.answer([keys.index(f"play:{play}")])
            state["played"] = True
        elif kind in ("choose_cards", "order"):
            idxs = list(range(len(keys)))
            if choose_pref:
                rank = {n: i for i, n in enumerate(choose_pref)}
                idxs.sort(key=lambda i: rank.get(
                    _defn(e, d["options"][i]["cid"]), 99))
            n = d.get("max", d.get("min", 0))
            e.answer(sorted(idxs[:n]))
        elif attack and not state.get("attacked") \
                and kind == "attack" \
                and f"attack:{attack}:player" in keys:
            e.answer([keys.index(f"attack:{attack}:player")])
            state["attacked"] = True
        elif "yes" in keys:
            e.answer([keys.index("yes")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "declare_strigger":
            e.answer([])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop and stop(e):
            return state
    raise AssertionError("limit reached")


def _opp_creatures(e):
    return len(e.bz_tops(1))


def _shields(e, player):
    return len(e.zlist("shield", player))


# ---------- parse / validation ----------

def _expand_destroy(obj):
    """destroy op は parse で move {to: graveyard,
    reason: destroy} に正規化される（第497弾の
    照合側展開と同じ）。"""
    if isinstance(obj, dict):
        if obj.get("op") == "destroy":
            out = {"op": "move", "select": obj["select"],
                   "to": "graveyard", "reason": "destroy"}
            return out
        return {k: _expand_destroy(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_expand_destroy(v) for v in obj]
    return obj


def test_pilot500_proto_parse(rules):
    for tid, form in FORMS.items():
        c = proto_card(PROTO_OF[tid])
        for k in ("name", "types", "civs", "cost", "power",
                  "races", "mana", "text", "keywords",
                  "abilities"):
            if k in form:
                assert c[k] == form[k], (PROTO_OF[tid], k)
        d = rules.cards[PROTO_OF[tid]]
        assert d.abilities[-len(form["abilities"]):] == \
            _expand_destroy(form["abilities"])


def test_pilot500_forms_raw_parse():
    for form in FORMS.values():
        d = parse_card(copy.deepcopy(form), TABLES)
        assert d.abilities[-len(form["abilities"]):] == \
            _expand_destroy(form["abilities"])


def test_pilot500_invalid_forms():
    bad = copy.deepcopy(FORM_JOHNNY)
    bad["abilities"][0]["effect"][1]["duration"] = "bogus"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_JOHNNY)
    bad["abilities"][0]["effect"][1]["effect"][0]["bogus"] = 1
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def test_pilot500_self_chosen_destroys_before_each_break(rules):
    """ジョニー型: 自身を選ぶと、T・ブレイカーの
    3ブレイクそれぞれの前に相手クリーチャーを
    1体ずつ破壊する（相手3体がすべて墓地へ、
    シールドは3つ減る）。"""
    e = _build(rules,
               {"hand": ["T1360"], "mana": ["T423"] * 10,
                "deck": ["T001"] * 15},
               {"bz": ["T001", "T004", "T008"],
                "deck": ["T001"] * 15})
    before = _shields(e, 1)
    st = _drive(e, play="T1360", choose_pref=["T1360"],
                attack="T1360",
                stop=lambda e: e.s.active == 1)
    assert st.get("played") and st.get("attacked")
    assert _opp_creatures(e) == 0
    assert _shields(e, 1) == before - 3


def test_pilot500_other_chosen_destroys_once_per_break(rules):
    """ジョニー型: 他のクリーチャー（ブレイカー
    でない T010）を選ぶと、その1ブレイクの前に
    相手クリーチャーを1体だけ破壊する。"""
    e = _build(rules,
               {"hand": ["T1360"], "mana": ["T423"] * 10,
                "bz": ["T010"], "deck": ["T001"] * 15},
               {"bz": ["T001", "T004"], "deck": ["T001"] * 15})
    before = _shields(e, 1)
    st = _drive(e, play="T1360", choose_pref=["T010"],
                attack="T010",
                stop=lambda e: e.s.active == 1)
    assert st.get("played") and st.get("attacked")
    assert _opp_creatures(e) == 1
    assert _shields(e, 1) == before - 1


def test_pilot500_effect_ends_at_turn_end(rules):
    """ジョニー型: 効果はそのターンだけ。
    次の自分のターンに選んだクリーチャーが
    攻撃しても、ブレイク前の破壊は起きない。"""
    e = _build(rules,
               {"hand": ["T1360"], "mana": ["T423"] * 10,
                "deck": ["T001"] * 15},
               {"bz": ["T001", "T004", "T008", "T010"],
                "deck": ["T001"] * 15})
    st = _drive(e, play="T1360", choose_pref=["T1360"],
                attack="T1360",
                stop=lambda e: e.s.active == 1)
    assert st.get("attacked")
    assert _opp_creatures(e) == 1  # 3ブレイクで3体破壊、1体残る
    # 相手ターンをやり過ごし、次の自分のターンに再び攻撃
    st2 = _drive(e, attack="T1360",
                 stop=lambda e: _shields(e, 1) < 2)
    assert st2.get("attacked")
    assert _opp_creatures(e) == 1  # もう破壊されない
