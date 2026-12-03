"""語彙パイロット第474弾: played_free_trigger
（コストを支払わずに／マナをタップせずに出した時、
pure 2件）— ドリフト（when の unpaid 照合）。

「相手がコストを支払わずにクリーチャーをバトル
ゾーンに出した時」は新規語彙ではなく、move
イベントの when の **unpaid: true** 照合で表せる
（第257弾で、効果で出されたカードも「マナゾーンの
カードをタップせずに出た」として move レコードに
unpaid が載るよう拡張済み）。登録済み dm26ex2-022
邪眼龍神メタル・アポロヌスが同一文面を trigger
{when: {event: move, to: bz, subject: {owner: opp},
unpaid: true}, effect: [destroy {select:
{ref: event.subject}}]} で登録済み。partial の
注記「無料で出されたことを照合する語彙が無い」は
第257弾の拡張を見落とした古い記録＝ドリフト。

センサス（rejects 1,835件を取り直し）: pure
1,689件（951家族）/ multi 128件 / 空 gaps 18件。
範囲外の内訳は第468弾の記録と同じ。在範囲の
pure 家族はすべて4件以下。第450〜473弾で個別
評価して見送った候補群と残置群、第472弾で記録
済みの見送り確定候補および範囲外の大規模系は
覆す根拠が無く再提案しない。

対象は pure 2件全件:
- dmbd01-001 闇鎧亜キング・アルカディアス
  （光/闇 / コスト7 / パワー9000 / エンジェル・
  コマンド, ロスト・クルセイダー、partial は
  骨格＋text 断片のみで全面構築）。残り条項:
  「マナゾーンに置く時、このカードはタップして
  置く」は多色ルールのリマインダで text のみ
  （登録済み383件の先例どおりモデル化しない）、
  進化は evolve_from {types: [creature],
  multicolor: true}、「相手の多色ではない
  クリーチャーを召喚するコストは５多くなる」は
  登録済み dmrp05-s02（天命）の static {affects:
  {owner: opp, zone: hand, filter: {...}},
  mod: {cost: N}} と同形で filter を
  {types: [creature], multicolor: false} に
  替えたもの。
- dmbd21-012 D２V３ 終断のデッドトロン /
  デッドリー・ビッグバン（ツインパクト全面構築。
  partial はクリーチャー面の平坦化骨格＋text
  断片のみで faces が無い）。クリーチャー面:
  墓地の闇または火のカード数による自己軽減は
  確立 static {affects: self, zone: hand,
  mod: {cost: {amount: -1, count: {zone:
  graveyard, owner: you, filter: {civs:
  [darkness, fire]}}}, cost_min: 0}}、無料出場
  誘発は unpaid 照合＋destroy {select: {zone:
  bz, owner: opp, filter: {types: [creature]},
  count: 1, chooser: opp}（登録済み
  dm26rp1-038 と同形）。呪文面: move {from_top:
  1} to graveyard ＋ if {exists: {zone: bz,
  owner: you, filter: {types: [field]}}}
  then [draw 1]（フィールドは全種が types に
  field を持つため types: [field] で足りる）。
identity 実測: canon はいずれも対象自身、
aliases は両件とも無し。対象 id は real.yaml /
real_akashic.yaml / real_vocab.yaml /
real_zone.yaml / proto.yaml / converted.yaml
のいずれにも未登録（選定段階で実測）。
rule_convert.split は両行とも None（ツインパクト
／複合のため定型消費なし）＝ツール側ブロッカー
なし。

proto T1300（dmbd01-001 型）/ T1301
（dmbd21-012 型）。判別役: T001（自然素体）/
T030（多色素体）/ T008（闇素体・墓地役）/
T069（フィールド役）/ T1293（モード2でマナ
ゾーンからコストを支払わずに出す役）。

注意: conftest を import すると DMSIM_SKIP_CONVERTED
が復活するので scenario.build を直接使う
（第319弾以降の作法）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_rules, load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import proto_card  # noqa: E402
from tests.test_vocab_pilot470 import _drive  # noqa: E402

TABLES = load_tables()

TRIGGER_A = {"kind": "trigger",
             "when": {"event": "move", "to": "bz",
                      "subject": {"owner": "opp",
                                  "filter": {"types": ["creature"]}},
                      "unpaid": True},
             "effect": [{"op": "destroy",
                         "select": {"ref": "event.subject"}}]}
STATIC_COST_UP = {"kind": "static",
                  "affects": {"owner": "opp", "zone": "hand",
                              "filter": {"types": ["creature"],
                                         "multicolor": False}},
                  "mod": {"cost": 5}}
FORM_A = {"id": "dmbd01-001", "name": "闇鎧亜キング・アルカディアス",
          "types": ["creature", "evolution"],
          "civs": ["light", "darkness"],
          "cost": 7, "power": 9000,
          "races": ["エンジェル・コマンド", "ロスト・クルセイダー"],
          "mana": 1,
          "text": ("マナゾーンに置く時、このカードはタップして置く。"
                   "進化：自分の多色クリーチャー１体の上に置く。"
                   "W・ブレイカー"
                   "相手がコストを支払わずにクリーチャーをバトルゾーンに出した時、そのクリーチャーを破壊する。"
                   "相手の多色ではないクリーチャーを召喚するコストは５多くなる。"),
          "keywords": ["double_breaker"],
          "evolve_from": {"types": ["creature"], "multicolor": True},
          "abilities": [TRIGGER_A, STATIC_COST_UP]}

STATIC_REDUCE = {"kind": "static", "affects": "self", "zone": "hand",
                 "mod": {"cost": {"amount": -1,
                                  "count": {"zone": "graveyard",
                                            "owner": "you",
                                            "filter": {"civs": ["darkness", "fire"]}}},
                         "cost_min": 0}}
TRIGGER_B = {"kind": "trigger",
             "when": {"event": "move", "to": "bz",
                      "subject": {"owner": "opp",
                                  "filter": {"types": ["creature"]}},
                      "unpaid": True},
             "effect": [{"op": "destroy",
                         "select": {"zone": "bz", "owner": "opp",
                                    "filter": {"types": ["creature"]},
                                    "count": 1, "chooser": "opp"}}]}
FORM_B = {"id": "dmbd21-012",
          "name": "D２V３ 終断のデッドトロン / デッドリー・ビッグバン",
          "faces": [
              {"name": "D２V３ 終断のデッドトロン",
               "types": ["creature"], "civs": ["darkness"],
               "cost": 8, "power": 8000,
               "races": ["ソニック・コマンド", "マスター・イニシャルズX"],
               "keywords": ["double_breaker"],
               "abilities": [STATIC_REDUCE, TRIGGER_B],
               "text": ("W・ブレイカー（このクリーチャーはシールドを２つブレイクする）\n"
                        "自分の墓地にある闇または火のカード１枚につき、このクリーチャーの召喚コストを１少なくする。ただし、コストは０以下にはならない。\n"
                        "相手がマナゾーンのカードをタップせずにクリーチャーを出した時、相手は自身のクリーチャーを１体破壊する。")},
              {"name": "デッドリー・ビッグバン",
               "types": ["spell"], "civs": ["darkness"], "cost": 2,
               "spell": [
                   {"op": "move",
                    "select": {"zone": "deck", "owner": "you",
                               "from_top": 1},
                    "to": "graveyard", "reason": "put"},
                   {"op": "if",
                    "cond": {"exists": {"zone": "bz", "owner": "you",
                                        "filter": {"types": ["field"]}}},
                    "then": [{"op": "draw", "count": 1}]}],
               "text": ("自分の山札の上から１枚目を墓地に置く。\n"
                        "自分のフィールドがあれば、カードを１枚引く。")}]}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def _defns(e, zone, p=0):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _main_keys(e, player, limit=400):
    """指定プレイヤーの main 決定まで進め、その
    選択肢キーの一覧を返す（pass でターンを回す）。"""
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d["player"] == player:
            return keys
        if "pass" in keys:
            e.answer([keys.index("pass")])
        elif d["kind"] == "block":
            e.answer([keys.index("no_block")])
        elif "no" in keys:
            e.answer([keys.index("no")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("main not reached")


def _norm(abilities):
    """destroy op は parse で move {to: graveyard,
    reason: destroy} に正規化される。"""
    out = copy.deepcopy(abilities)
    for ab in out:
        for op in ab.get("effect", []):
            if op.get("op") == "destroy":
                op["op"] = "move"
                op["to"] = "graveyard"
                op["reason"] = "destroy"
    return out


# ---------- parse / validation ----------

def test_pilot474_proto_parse(rules):
    c = proto_card("T1300")
    for k in ("name", "types", "civs", "cost", "power",
              "races", "mana", "text", "keywords",
              "evolve_from", "abilities"):
        assert c[k] == FORM_A[k], k
    d = rules.cards["T1300"]
    assert d.abilities[-2:] == _norm(FORM_A["abilities"])
    c = proto_card("T1301")
    assert c["name"] == FORM_B["name"]
    assert c["faces"] == FORM_B["faces"]
    d = rules.cards["T1301"]
    assert d.faces[0].abilities[1:] == _norm(FORM_B["faces"][0]["abilities"])
    assert d.faces[1].spell == FORM_B["faces"][1]["spell"]


def test_pilot474_form_raw_parse():
    d = parse_card(copy.deepcopy(FORM_A), TABLES)
    assert d.abilities[-2:] == _norm(FORM_A["abilities"])
    assert d.keywords == ["double_breaker"]
    d = parse_card(copy.deepcopy(FORM_B), TABLES)
    # double_breaker は face 側でも static 1件に展開される
    assert d.faces[0].abilities[1:] == _norm(FORM_B["faces"][0]["abilities"])
    assert d.faces[1].spell == FORM_B["faces"][1]["spell"]


def test_pilot474_invalid_forms():
    bad = copy.deepcopy(FORM_A)
    bad["abilities"] = [dict(TRIGGER_A,
                             when={"event": "move", "to": "nowhere",
                                   "subject": {"owner": "opp"},
                                   "unpaid": True})]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_A)
    bad["abilities"] = [dict(TRIGGER_A,
                             when={"event": "explode",
                                   "subject": {"owner": "opp"},
                                   "unpaid": True})]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def _free_entry_setup(rules, watcher):
    """相手（p1）が T1293 のモード2でマナゾーンの
    T001 をコストを支払わずに出す局面を作る。"""
    return _build(rules,
                  {"bz": [watcher], "deck": ["T001"] * 15},
                  {"hand": ["T1293"],
                   "mana": ["T001", "T001", "T001", "T001",
                            "T001", "T001"],
                   "deck": ["T001"] * 15})


def test_unpaid_entry_destroyed(rules):
    """コストを支払わずに出た相手クリーチャーは
    破壊される（event.subject の破壊）。"""
    e = _free_entry_setup(rules, "T1300")
    played = _drive(e, play_key="play:T1293", modes=[1, 0],
                    stop=lambda e: "T001" in _defns(e, "graveyard", 1))
    assert played == ["play:T1293"]
    assert "T001" in _defns(e, "graveyard", 1)
    assert "T001" not in _defns(e, "bz")


def test_paid_entry_not_destroyed(rules):
    """判別: 通常コストで召喚した相手クリーチャーは
    破壊されない（unpaid でない）。"""
    e = _build(rules,
               {"bz": ["T1300"], "deck": ["T001"] * 15},
               {"hand": ["T001"], "mana": ["T001"] * 7,
                "deck": ["T001"] * 15})
    played = _drive(e, play_key="play:T001",
                    stop=lambda e: "T001" in _defns(e, "bz"))
    assert played == ["play:T001"]
    assert "T001" in _defns(e, "bz")
    assert "T001" not in _defns(e, "graveyard", 1)


def test_opponent_cost_up_and_multicolor_discriminator(rules):
    """相手の単色クリーチャーは召喚コスト+5
    （pay_cost 2→7）。多色は対象外（pay_cost 据え置き）。"""
    e = _build(rules,
               {"bz": ["T1300"], "deck": ["T001"] * 15},
               {"hand": ["T001", "T030"], "deck": ["T001"] * 15})
    hand = {e.s.cards[c].defn: c for c in e.zlist("hand", 1)}
    assert e.chars(hand["T001"])["pay_cost"] == 7
    assert e.chars(hand["T030"])["pay_cost"] == 2  # 多色は対象外


def test_unpaid_entry_opponent_self_destroy(rules):
    """T1301: 無料で出た時、相手は自身の
    クリーチャーを1体破壊する（chooser: opp）。"""
    e = _free_entry_setup(rules, "T1301")
    played = _drive(e, play_key="play:T1293", modes=[1, 0],
                    stop=lambda e: "T001" in _defns(e, "graveyard", 1))
    assert played == ["play:T1293"]
    assert "T001" in _defns(e, "graveyard", 1)


def test_self_cost_reduce_by_graveyard(rules):
    """T1301 のクリーチャー面は墓地の闇／火
    2枚で 8→6 に軽減される（墓地が無ければ8）。"""
    e = _build(rules,
               {"hand": ["T1301"], "graveyard": ["T008", "T008"],
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    cid = e.zlist("hand", 0)[0]
    assert e.chars(cid, 0)["pay_cost"] == 6
    e = _build(rules,
               {"hand": ["T1301"], "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    cid = e.zlist("hand", 0)[0]
    assert e.chars(cid, 0)["pay_cost"] == 8


def test_spell_face_mill_and_field_draw(rules):
    """呪文面: 山札上1枚を墓地に置く。自分の
    フィールドがあれば1枚引く（無ければ引かない）。"""
    e = _build(rules,
               {"hand": ["T1301"], "mana": ["T008", "T008"],
                "bz": ["T069"], "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    hand_before = len(_defns(e, "hand", 0))
    played = _drive(e, play_key="play:T1301:1",
                    stop=lambda e: "T1301" in _defns(e, "graveyard", 0))
    assert played == ["play:T1301:1"]
    assert "T001" in _defns(e, "graveyard", 0)  # めくれた1枚
    # 手札: 唱えた1枚が減り、ドローで1枚増える
    assert len(_defns(e, "hand", 0)) == hand_before
    e = _build(rules,
               {"hand": ["T1301"], "mana": ["T008", "T008"],
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    hand_before = len(_defns(e, "hand", 0))
    played = _drive(e, play_key="play:T1301:1",
                    stop=lambda e: "T1301" in _defns(e, "graveyard", 0))
    assert played == ["play:T1301:1"]
    assert len(_defns(e, "hand", 0)) == hand_before - 1  # ドローなし
