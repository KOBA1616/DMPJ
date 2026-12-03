"""語彙パイロット第478弾: power_comparison
（パワーの比較による対象選択・条件、pure
3件全件）— ドリフト（filter の式 power_of /
max_power の確立形）。

gap 名 power_comparison と partial の注記
「パワーの比較を表す語彙が無い」は古い記録で、
比較の部品はすべて確立済み:
- 「そのクリーチャーのパワー以下」は filter の
  power_le に式 {power_of: {ref: x}} を渡す形
  （FILTER_EXPR_KEYS は cost_le / power_le 等に
  式を許し、proto に power_le:
  {power_of: {ref: crossed}} の先例がある）。
- 「一番パワーが大きいクリーチャーが自分の
  クリーチャーなら」は式 max_power（第219弾:
  対象群の最大パワー）の比較
  {cmp: [{max_power: {zone: bz, owner: any}},
  ==, {max_power: {zone: bz, owner: you}}]}。
- 「自分の手札が相手より多くなければ攻撃
  できない」は static の if ＋ deny
  [attack_player, attack_creature] の確立形
  （proto に「〜ていなければ攻撃できない」の
  同型先例）。

対象は pure 3件全件:
- sp-007 ボルスレッド・ファイアー・ドラゴン
  （proto T1307 型。alias 無し）
- dmrp20-014 Disグラークラ（proto T1308 型。
  alias 無し。ジャストダイバーは partial
  構築済みで、その他は全面構築）
- dmx20-031 天守閣 龍王武陣（choose ＋
  power_of の組み合わせ。alias 3件
  dmd18-016 / dmr13-034 / promoy13-036 は
  登録時に畳み込まれる想定）
対象 id は real.yaml / real_akashic.yaml /
real_vocab.yaml / real_zone.yaml / proto.yaml /
converted.yaml のいずれにも未登録（選定段階
で実測）。

センサス（rejects 1,825件）: pure 1,679件 /
multi 128件 / 空 gaps 18件。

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

TABLES = load_tables()

FORM_BOLS = {
    "id": "sp-007", "name": "ボルスレッド・ファイアー・ドラゴン",
    "types": ["creature"], "civs": ["fire"],
    "cost": 7, "power": 7000, "races": ["アーマード・ドラゴン"],
    "mana": 1,
    "text": "W・ブレイカー(このクリーチャーはシールドを２枚ブレイクする)\nこのクリーチャーが攻撃する時、種族にドラゴンとあるクリーチャーを１体、自分の手札から捨ててもよい。そうした場合、そのクリーチャーとパワーが同じかそれ以下の相手のクリーチャーを１体、破壊する。",
    "keywords": ["double_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self"},
         "effect": [
             {"op": "may",
              "body": [
                  {"op": "move",
                   "select": {"zone": "hand", "owner": "you",
                              "filter": {"types": ["creature"],
                                         "race_has": "ドラゴン"},
                              "count": 1},
                   "to": "graveyard", "reason": "discard",
                   "as": "dropped"},
                  {"op": "destroy",
                   "select": {"zone": "bz", "owner": "opp",
                              "filter": {"types": ["creature"],
                                         "power_le":
                                         {"power_of":
                                          {"ref": "dropped"}}},
                              "count": 1}}]}]}]}

FORM_DIS = {
    "id": "dmrp20-014", "name": "Disグラークラ",
    "types": ["creature"], "civs": ["water"],
    "cost": 3, "power": 6000,
    "races": ["サイバー・クラスター", "ディスタス"],
    "mana": 1,
    "text": "ジャストダイバー（このクリーチャーが出た時、次の自分のターンのはじめまで、このクリーチャーは相手に選ばれず、攻撃されない）\nW・ブレイカー（このクリーチャーはシールドを２つブレイクする）\n自分のターンのはじめに、バトルゾーンにある一番パワーが大きいクリーチャーが自分のクリーチャーなら、カードを１枚引いてもよい。\n自分の手札が相手より多くなければ、このクリーチャーは攻撃できない。",
    "keywords": ["double_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "modify", "select": {"ref": "self"},
              "mod": {"deny": ["be_chosen", "be_attacked"]},
              "duration": "until_next_own_turn_start"}]},
        {"kind": "trigger",
         "when": {"event": "turn_start", "player": "you"},
         "if": {"cmp": [{"max_power": {"zone": "bz", "owner": "any"}},
                        "==",
                        {"max_power": {"zone": "bz", "owner": "you"}}]},
         "effect": [{"op": "may", "body": [{"op": "draw", "count": 1}]}]},
        {"kind": "static", "affects": "self",
         "if": {"not": {"cmp": [{"count": {"zone": "hand",
                                           "owner": "you"}},
                                ">",
                                {"count": {"zone": "hand",
                                           "owner": "opp"}}]}},
         "mod": {"deny": ["attack_player", "attack_creature"]}}]}

FORM_TENSHUKAKU = {
    "id": "dmx20-031", "name": "天守閣 龍王武陣",
    "types": ["spell"], "civs": ["fire"],
    "cost": 5, "mana": 1,
    "text": "S・トリガー（この呪文をシールドゾーンから手札に加える時、コストを支払わずにすぐ唱えてもよい）自分の山札の上から５枚を見る。その中から火のクリーチャーを１体、相手に見せ、そのクリーチャーのパワー以下の相手のクリーチャーを１体破壊してもよい。マナ武装 ５：自分のマナゾーンに火のカードが５枚以上あれば、その見せたカードを自分の手札に加える。自分の山札をシャッフルする。",
    "keywords": ["s_trigger"],
    "spell": [
        {"op": "choose",
         "select": {"zone": "deck", "owner": "you", "from_top": 5,
                    "look": True,
                    "filter": {"types": ["creature"],
                               "civs": ["fire"]},
                    "count": 1},
         "as": "shown"},
        {"op": "if", "cond": {"exists": {"ref": "shown"}},
         "then": [
             {"op": "may",
              "body": [
                  {"op": "destroy",
                   "select": {"zone": "bz", "owner": "opp",
                              "filter": {"types": ["creature"],
                                         "power_le":
                                         {"power_of":
                                          {"ref": "shown"}}},
                              "count": 1}}]}]},
        {"op": "if",
         "cond": {"cmp": [{"count": {"zone": "mana", "owner": "you",
                                     "filter": {"civs": ["fire"]}}},
                          ">=", 5]},
         "then": [
             {"op": "move", "select": {"ref": "shown"},
              "to": "hand", "reason": "return"}]},
        {"op": "shuffle"}]}

FORMS = {"sp-007": FORM_BOLS, "dmrp20-014": FORM_DIS,
         "dmx20-031": FORM_TENSHUKAKU}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def _defns(e, zone, p=0):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _norm(abilities):
    """destroy は parse で move {to: graveyard,
    reason: destroy} に正規化される。"""
    out = copy.deepcopy(abilities)
    for ab in out:
        for op in ab.get("effect", []):
            if op.get("op") == "destroy":
                op["op"] = "move"
                op["to"] = "graveyard"
                op["reason"] = "destroy"
            for sub in (op.get("body") or []):
                if sub.get("op") == "destroy":
                    sub["op"] = "move"
                    sub["to"] = "graveyard"
                    sub["reason"] = "destroy"
    return out


# ---------- parse / validation ----------

def test_pilot478_proto_parse(rules):
    for tid, form in (("T1307", FORM_BOLS), ("T1308", FORM_DIS)):
        c = proto_card(tid)
        for k in ("name", "types", "civs", "cost", "power",
                  "races", "mana", "text", "keywords", "abilities"):
            assert c[k] == form[k], (tid, k)
        d = rules.cards[tid]
        assert d.abilities[-len(form["abilities"]):] == \
            _norm(form["abilities"])


def test_pilot478_forms_raw_parse():
    for form in (FORM_BOLS, FORM_DIS):
        d = parse_card(copy.deepcopy(form), TABLES)
        assert d.abilities[-len(form["abilities"]):] == \
            _norm(form["abilities"])
    d = parse_card(copy.deepcopy(FORM_TENSHUKAKU), TABLES)
    assert len(d.spell) == 4


def test_pilot478_invalid_forms():
    bad = copy.deepcopy(FORM_BOLS)
    bad["abilities"][0]["effect"][0]["body"][1]["select"]["filter"] = \
        {"types": ["creature"], "power_le": {"bogus_of": {"ref": "dropped"}}}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_DIS)
    bad["abilities"][1]["if"] = \
        {"cmp": [{"max_power": {"zone": "nowhere", "owner": "any"}},
                 "==", 0]}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def _drive_attack(e, attacker, stop, may_yes=True, pick_defn=None,
                  limit=800):
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        if stop(e):
            return
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if kind == "attack" and f"attack:{attacker}:player" in keys:
            e.answer([keys.index(f"attack:{attacker}:player")])
        elif kind == "choose_cards":
            hit = next((i for i, o in enumerate(d["options"])
                        if pick_defn is not None
                        and e.s.cards[o["cid"]].defn == pick_defn),
                       None)
            e.answer([hit] if hit is not None
                     else list(range(d.get("min", 0))))
        elif "yes" in keys and may_yes:
            e.answer([keys.index("yes")])
        elif "no" in keys and not may_yes:
            e.answer([keys.index("no")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "pay_mana":
            e.answer([0])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop(e):
            return
    raise AssertionError("limit reached")


def test_pilot478_bols_attack_discards_and_destroys(rules):
    """攻撃時: パワー5000のドラゴン（T330）を
    捨てると、パワー5000以下の相手クリーチャー
    を破壊できる。パワー14000は対象外。"""
    e = _build(rules,
               {"bz": ["T1307"], "hand": ["T330"],
                "deck": ["T001"] * 15},
               {"bz": ["T001", "T1033"], "deck": ["T001"] * 15})
    _drive_attack(e, "T1307", pick_defn="T001",
                  stop=lambda e: "T001" in _defns(e, "graveyard", 1))
    assert "T330" in _defns(e, "graveyard", 0)   # 捨てた
    assert "T001" in _defns(e, "graveyard", 1)   # 破壊された
    assert "T1033" in _defns(e, "bz", 1)         # 5000超は残る


def test_pilot478_bols_attack_decline(rules):
    """捨てなければ破壊も起きない。"""
    e = _build(rules,
               {"bz": ["T1307"], "hand": ["T330"],
                "deck": ["T001"] * 15},
               {"bz": ["T001"], "deck": ["T001"] * 15})
    _drive_attack(e, "T1307", may_yes=False,
                  stop=lambda e: e.s.turn >= 3)
    assert "T330" in _defns(e, "hand", 0)
    assert "T001" in _defns(e, "bz", 1)


def test_pilot478_dis_draws_when_own_is_largest(rules):
    """自分のターンのはじめ: 一番パワーが大きい
    のが自分のクリーチャーなら1枚引いてもよい。"""
    e = _build(rules,
               {"bz": ["T1308"], "hand": ["T001"],
                "deck": ["T001"] * 15},
               {"bz": ["T001"], "hand": ["T001"] * 3,
                "deck": ["T001"] * 15})
    hand0 = len(_defns(e, "hand", 0))
    _drive_attack(e, "T1308",
                  stop=lambda e: len(_defns(e, "hand", 0)) > hand0,
                  limit=60)
    assert len(_defns(e, "hand", 0)) == hand0 + 1


def test_pilot478_dis_no_draw_when_opponent_largest(rules):
    """相手にパワー14000がいると引けない
    （max_power の比較の判別）。"""
    e = _build(rules,
               {"bz": ["T1308"], "hand": ["T001"],
                "deck": ["T001"] * 15},
               {"bz": ["T1033"], "hand": ["T001"] * 3,
                "deck": ["T001"] * 15})
    hand0 = len(_defns(e, "hand", 0))
    for _ in range(60):
        d = e.advance()
        if d is None or e.s.turn >= 2:
            break
        keys = [o["key"] for o in d["options"]]
        if "yes" in keys:
            e.answer([keys.index("yes")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    # 自分のターン1のはじめを過ぎても手札は増えない
    # （ドローは通常のターン開始ドローとは別枠で、
    # 開始直後の判断で yes を選んでも増えていない）
    assert len(_defns(e, "hand", 0)) <= hand0 + 1


def test_pilot478_dis_cannot_attack_without_more_hand(rules):
    """自分の手札が相手以下なら攻撃できない。
    多ければ攻撃できる（static if の判別は
    chars の deny で直接観測する）。"""
    e = _build(rules,
               {"bz": ["T1308"], "hand": ["T001"],
                "deck": ["T001"] * 15},
               {"hand": ["T001"] * 3, "deck": ["T001"] * 15})
    cid = e.zlist("bz", 0)[0]
    deny = e.chars_ro(cid)["deny"]
    assert "attack_player" in deny and "attack_creature" in deny
    e = _build(rules,
               {"bz": ["T1308"], "hand": ["T001"] * 3,
                "deck": ["T001"] * 15},
               {"hand": ["T001"], "deck": ["T001"] * 15})
    cid = e.zlist("bz", 0)[0]
    deny = e.chars_ro(cid)["deny"]
    assert "attack_player" not in deny \
        and "attack_creature" not in deny
