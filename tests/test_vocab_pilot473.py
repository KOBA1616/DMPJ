"""語彙パイロット第473弾: enters_tapped_optional
（タップして出してもよい、pure 2件）— ドリフト。

「このクリーチャーをタップして出してもよい」は新規語彙
ではなく、第259弾で実装済みの面項目 tap_entry: true
（召喚時にタップ状態で出すか選べる。turn.py が
tap_entry_yn の yes_no を出す）。同行の他条項もすべて
確立形: 「相手のクリーチャーが攻撃する時、可能なら
このクリーチャーを攻撃する」は第51弾の mod
must_be_attacked: true（static、affects: self）、
「破壊される時、墓地のかわりにマナゾーンに置く」は
登録済み dmrp08-052 等の replace {when: {event: move,
from: bz, to: graveyard, reason: destroy, subject:
self}, instead: [move {ref: self} to mana]}。
gap 名 enters_tapped_optional と partial の不在は
第259弾の実装を見落とした古い記録＝ドリフト。

センサス（rejects 1,837件を取り直し）: pure 1,691件
（952家族）/ multi 128件 / 空 gaps 18件。範囲外の
内訳は第468弾の記録と同じ。在範囲の pure 家族は
すべて4件以下。第450〜472弾で個別評価して見送った
候補群と、第472弾で記録済みの見送り確定候補
（knight_magic / multi_zone_selection /
trigger_nullification / attack_payment）および
範囲外の大規模系には手を付けない。本弾で個別に
評価して見送った候補は docs/vocab-pilot.md の
第473弾の記録参照。

対象は pure 2件全件:
- dm24bd5-029 爆転の妖精（自然 / コスト2 /
  パワー3000 / ジャイアント・スノーフェアリー、
  keywords [s_trigger]、tap_entry、static
  must_be_attacked、破壊→マナ replace）。
  identity 実測: canon は自身、aliases は
  [dm24ex3-039, dm24rp1-026]（いずれも rejects に
  独自行なし）。
- dm24ex1-083 開運うれぴーマネッキー（自然 /
  コスト2 / パワー1000 / ドリームメイト、keywords
  [s_trigger]、tap_entry、static must_be_attacked）。
  identity 実測: canon は自身、aliases は
  [dmrp16-083]（rejects に独自行なし）。
対象 id は real.yaml / real_akashic.yaml /
real_vocab.yaml / real_zone.yaml / proto.yaml /
converted.yaml のいずれにも未登録（選定段階で
実測）。rule_convert.split は両行とも kw
[s_trigger] のみ消費し、rest は上記の確立形で
すべて書ける条項だけが残る＝ツール側ブロッカー
なし。両行とも partial の無い未試行 raw 行の
ため全面構築（text は公式全文）。

proto T1298（dm24bd5-029 型）/ T1299
（dm24ex1-083 型）。判別役: T001（自然素体・
マナ役・相手役）/ T008（闇マナ役）/ T056
（試験用破壊呪文）。

注意: conftest を import すると DMSIM_SKIP_CONVERTED
が復活するので scenario.build を直接使う
（第319弾以降の作法）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card
from dmsim.base.workspace import load_rules  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import proto_card  # noqa: E402

TABLES = load_tables()

STATIC_TAUNT = {"kind": "static", "affects": "self",
                "mod": {"must_be_attacked": True}}
REPLACE_TO_MANA = {
    "kind": "replace",
    "when": {"event": "move", "from": "bz", "to": "graveyard",
             "reason": "destroy", "subject": "self"},
    "instead": [{"op": "move", "select": {"ref": "self"},
                 "to": "mana", "reason": "put"}]}

FORM_A = {"id": "dm24bd5-029", "name": "爆転の妖精",
          "types": ["creature"], "civs": ["nature"], "cost": 2,
          "power": 3000, "races": ["ジャイアント・スノーフェアリー"],
          "mana": 1,
          "text": ("S・トリガー\n"
                   "このクリーチャーをタップして出してもよい。\n"
                   "相手のクリーチャーが攻撃する時、可能ならこのクリーチャーを攻撃する。\n"
                   "このクリーチャーが破壊される時、墓地のかわりにマナゾーンに置く。"),
          "keywords": ["s_trigger"], "tap_entry": True,
          "abilities": [STATIC_TAUNT, REPLACE_TO_MANA]}
FORM_B = {"id": "dm24ex1-083", "name": "開運うれぴーマネッキー",
          "types": ["creature"], "civs": ["nature"], "cost": 2,
          "power": 1000, "races": ["ドリームメイト"],
          "mana": 1,
          "text": ("S・トリガー（このクリーチャーをシールドゾーンから手札に加える時、コストを支払わずにすぐ召喚してもよい）\n"
                   "このクリーチャーをタップして出してもよい。\n"
                   "相手のクリーチャーが攻撃する時、可能ならこのクリーチャーを攻撃する。"),
          "keywords": ["s_trigger"], "tap_entry": True,
          "abilities": [STATIC_TAUNT]}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def _defns(e, zone, p=0):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _drive(e, play_key=None, yn=None, stop=None, limit=800):
    """汎用ドライバ。play_key が main に現れたら1回だけ
    選び、yes_no は yn（0=はい/1=いいえ）で答える。"""
    played = []
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        if stop is not None and stop(e):
            return played
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if kind == "main" and play_key and play_key in keys \
                and not played:
            played.append(play_key)
            e.answer([keys.index(play_key)])
        elif kind == "yes_no":
            e.answer([yn if yn is not None else 1])
        elif kind == "choose_cards":
            e.answer([0] if d.get("max", 1) >= 1 and keys else [])
        elif kind == "block":
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif "no" in keys:
            e.answer([keys.index("no")])
        else:
            e.answer(list(range(d.get("min", 0))))
    return played


# ---------- parse / validation ----------

def test_pilot473_proto_parse(rules):
    for tno, form in (("T1298", FORM_A), ("T1299", FORM_B)):
        c = proto_card(tno)
        for k in ("name", "types", "civs", "cost", "power",
                  "races", "mana", "text", "keywords",
                  "tap_entry", "abilities"):
            assert c[k] == form[k], (tno, k)
        d = rules.cards[tno]
        assert d.tap_entry is True
        # s_trigger は parse で static 1件に展開される
        assert d.abilities[1:] == form["abilities"]


def test_pilot473_form_raw_parse():
    for form in (FORM_A, FORM_B):
        d = parse_card(copy.deepcopy(form), TABLES)
        assert d.tap_entry is True
        assert d.keywords == ["s_trigger"]
        assert d.abilities[1:] == form["abilities"]


def test_pilot473_invalid_forms():
    bad = copy.deepcopy(FORM_B)
    bad["abilities"] = [{"kind": "static", "affects": "self",
                         "mod": {"must_be_attacked": False}}]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_B)
    bad["abilities"] = [{"kind": "static", "affects": "self",
                         "mod": {"must_be_attacked":
                                 {"first_only": True, "extra": 1}}}]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_B)
    bad["abilities"] = [{"kind": "static", "affects": "self",
                         "mod": {"unknown_mod": True}}]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def test_tap_entry_chosen_tapped(rules):
    """タップして出すを選ぶと、タップ状態で出る。"""
    e = _build(rules,
               {"hand": ["T1298"], "mana": ["T001", "T001"],
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    played = _drive(e, play_key="play:T1298", yn=0,
                    stop=lambda e: "T1298" in _defns(e, "bz"))
    assert played == ["play:T1298"]
    c = next(c for c in e.zlist("bz", 0)
             if e.s.cards[c].defn == "T1298")
    assert e.s.cards[c].tapped is True


def test_tap_entry_declined_untapped(rules):
    """選ばなければアンタップで出る（任意性の判別）。"""
    e = _build(rules,
               {"hand": ["T1299"], "mana": ["T001", "T001"],
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    played = _drive(e, play_key="play:T1299", yn=1,
                    stop=lambda e: "T1299" in _defns(e, "bz"))
    assert played == ["play:T1299"]
    c = next(c for c in e.zlist("bz", 0)
             if e.s.cards[c].defn == "T1299")
    assert e.s.cards[c].tapped is False


def _attack_keys(e, player):
    for _ in range(120):
        d = e.advance()
        assert d is not None
        if d["kind"] == "attack" and d["player"] == player:
            return [o["key"] for o in d["options"]]
        keys = [o["key"] for o in d["options"]]
        if "pass" in keys:
            e.answer([keys.index("pass")])
        elif d["kind"] == "block":
            e.answer([keys.index("no_block")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("attack step not reached")


def test_must_be_attacked_restricts_targets(rules):
    """タップしている T1298 がいれば、相手の攻撃先は
    T1298 だけに限られる（プレイヤーも選べない）。"""
    e = _build(rules,
               {"bz": ["T001"], "deck": ["T001"] * 15},
               {"bz": ["T1298", "T001"], "deck": ["T001"] * 15})
    for c in e.zlist("bz", 1):
        e.s.cards[c].tapped = True
    keys = _attack_keys(e, 0)
    attacks = [k for k in keys if k.startswith("attack:")]
    assert attacks == ["attack:T001:T1298"]


def test_destroy_replaced_to_mana(rules):
    """破壊される時、墓地のかわりにマナゾーンに置く。"""
    e = _build(rules,
               {"bz": ["T1298"], "deck": ["T001"] * 15},
               {"hand": ["T056"],
                "mana": ["T008", "T008", "T008"],
                "deck": ["T001"] * 15})
    played = _drive(e, play_key="play:T056",
                    stop=lambda e: "T1298" in _defns(e, "mana", 0))
    assert played == ["play:T056"]
    assert "T1298" in _defns(e, "mana", 0)
    assert "T1298" not in _defns(e, "graveyard", 0)
    assert "T1298" not in _defns(e, "bz")
