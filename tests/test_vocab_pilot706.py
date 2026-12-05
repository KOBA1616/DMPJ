# -*- coding: utf-8 -*-
"""第706弾: break_replacement_cast — このクリーチャーが相手のシールドを
ブレイクする時、相手はそのシールドを手札に加えるかわりに見せる。その中の
「S・トリガー」を持つ呪文をすべて、自分がコストを支払わずに唱え、その後
持ち主の墓地に置く。それ以外のカードを、持ち主の手札に加える。

対象: dmc66-018 陽炎の守護者ブルー・メルキス（光/水 / コスト6 / パワー8500 /
ガーディアン）。text は公式行に一致（by_product c66.jsonl）。同名別刷り
dm10-s09（未登録、同名・同文）は source.aliases に畳み込む。

新語彙なし。形は既存語彙の組み合わせ:
- ブレイク置換は kind: replace＋when {event: break, subject: self}
  （第146弾の確立形。第678・701・703弾の先例）。
- instead は play_free {select: {ref: shield, filter: {types: [spell],
  keyword: s_trigger}}}（束の変数 shield は置換の env に入る。第146弾。
  play_free は select に合う全員を唱える。_defer の順序により play_free の
  解決が終わってから次の op が走るため、唱えた呪文は move の対象外になる）
  の後、move {select: {ref: shield, zone: shield}, to: hand, reason: break}
  （zone: shield を併記することで、唱えて墓地へ行った呪文は手札へ動かない。
  第169弾の ref＋zone 併記）。
- 「見せる」は情報的な条項で、ガイアール・ベイビー（dmr04-005）の先例と
  同様に op としては表さない。
- 「マナゾーンに置く時、このカードはタップして置く」は多色カードの既定
  （core.py _apply_one: to == mana かつ civs が2色以上ならタップ。405.1）
  で既に満たされるため能力は要らない。テストで charge して確認する。
- W・ブレイカーは partial の keywords: [double_breaker]。

テスト上の注意:
- T960 は S・トリガー光呪文（コスト2。自分のマナゾーンにあるカードを
  すべてアンタップする）。唱えた効果の観測は、自分のマナのタップ状態で取る。
- p0 のマナは setup 直後に直接タップするのではなく、攻撃決定の回答直前に
  タップする（setup 直後のタップはターン1開始のアンタップで消える。
  第680弾の壁タップと違い、こちらは自分のターンの決定後に付ける）。
  ターン開始アンタップを避けるため、攻撃はターン1に行う。
- choose_shields の選択肢はシールドのカード key（"shield:T960:0" 形）。
  部分一致で選ぶ。T960 を含むものと T001 を含むものを1枚ずつ選ぶ。
- choose_replacement は置換の発生源コントローラー（p0）に諮られる。
  key は "replace:T1688:0" 形。
- ブレイクのシールド移動は choose_shields の回答直後には反映されず、
  停止点が次ターンになることがある（第660・678弾）。停止は相手ターン
  （e.s.turn >= 2）の最初の決定で取り、手札にはターン2開始ドロー1枚が
  混ざることを見込む。
- W・ブレイカーでも break_opts が1通りなら choose_breaker は出ない
  （第701弾）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_T1688 = {
    "id": "T1688", "name": "ブルー・メルキス型",
    "types": ["creature"], "civs": ["light", "water"],
    "cost": 6, "mana": 1, "power": 8500,
    "races": ["ガーディアン"],
    "text": ("マナゾーンに置く時、このカードはタップして置く。\n"
             "このクリーチャーが相手のシールドをブレイクする時、相手はそのシールドを手札に加えるかわりに見せる。その中の「S・トリガー」を持つ呪文をすべて、自分がコストを支払わずに唱え、その後持ち主の墓地に置く。それ以外のカードを、持ち主の手札に加える。\n"
             "W・ブレイカー"),
    "keywords": ["double_breaker"],
    "abilities": [
        {"kind": "replace",
         "when": {"event": "break", "subject": "self"},
         "instead": [
             {"op": "play_free",
              "select": {"ref": "shield",
                         "filter": {"types": ["spell"],
                                    "keyword": "s_trigger"}}},
             {"op": "move",
              "select": {"ref": "shield", "zone": "shield"},
              "to": "hand", "reason": "break"},
         ]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot706_parse():
    d = find(PROTO, "T1688")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1688
    parse_card(d, TABLES)


def test_pilot706_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    import json
    import pathlib
    schema = json.loads(
        (pathlib.Path(__file__).resolve().parent.parent
         / "data/schema/card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_T1688)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot706_invalid_forms():
    bad = copy.deepcopy(FORM_T1688)
    bad["abilities"][0]["instead"][0]["select"]["filter"]["keyword"] = "no_such_keyword"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_T1688)
    bad["abilities"][0]["when"]["event"] = "frobnicate"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _defns(e, zone, player=0):
    return [e.s.cards[c].defn for c in e.zlist(zone, player)]


def _tap_mana(e, player=0):
    for c in e.zlist("mana", player):
        e.s.cards[c].tapped = True


def _run_attack(rules, opp_shields, wants=("T960", "T001"), max_steps=400):
    """T1688 で相手プレイヤーを攻撃し、wants のシールド2枚をブレイクする。
    相手ターン開始で返す。"""
    e = setup(rules,
              {"bz": ["T1688"],
               "mana": ["T004", "T004", "T003", "T001", "T001", "T001"],
               "shield": ["T001"] * 5},
              {"shield": opp_shields},
              filler="T001", deck_size=20)
    attacked = False
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        if e.s.turn >= 2:
            return e, attacked
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "attack" and e.s.active == 0:
            hit = next((i for i, k in enumerate(keys)
                        if k.startswith("attack:T1688:player")), None)
            if hit is not None:
                # ターン開始アンタップの後にタップする（setup 直後のタップは
                # ターン1開始のアンタップで消える）。T960 の効果の観測用。
                _tap_mana(e, 0)
                e.answer([hit])
                attacked = True
                continue
        if kind == "block":
            e.answer([keys.index("no_block")] if "no_block" in keys
                      else list(range(d.get("min", 0))))
            continue
        if kind == "choose_shields":
            # シールドの選択肢は裏向きのため key が全て "shield" で区別できない。
            # options の cid から defn を見て選ぶ。
            defns = [e.s.cards[o["cid"]].defn for o in d["options"]]
            picks = []
            for want in wants:
                i = next(i for i, dn in enumerate(defns)
                         if dn == want and i not in picks)
                picks.append(i)
            e.answer(picks)
            continue
        if kind == "choose_replacement":
            hit = next(i for i, k in enumerate(keys)
                       if k.startswith("replace:T1688:"))
            e.answer([hit])
            continue
        if kind == "pay_mana":
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("相手ターン開始に到達しなかった")


def test_pilot706_break_casts_strigger_and_rest_to_hand(rules):
    """置換: T960 は唱えられて持ち主の墓地へ、T001 は持ち主の手札へ。
    T960 の効果で自分のマナはすべてアンタップされる。"""
    e, attacked = _run_attack(rules, ["T960", "T001", "T001", "T001", "T001"])
    assert attacked, "攻撃できなかった"
    assert _defns(e, "shield", 1) == ["T001"] * 3, _defns(e, "shield", 1)
    # 相手の手札: ブレイクの T001 1枚＋ターン2開始ドロー1枚。
    assert sorted(_defns(e, "hand", 1)) == ["T001", "T001"], _defns(e, "hand", 1)
    assert _defns(e, "graveyard", 1) == ["T960"], _defns(e, "graveyard", 1)
    assert _defns(e, "graveyard", 0) == [], _defns(e, "graveyard", 0)
    assert all(not e.s.cards[c].tapped for c in e.zlist("mana", 0)), \
        "T960 の効果で自分のマナがアンタップされていない"


def test_pilot706_break_without_strigger_goes_to_hand(rules):
    """対照: S・トリガー無しのシールド2枚はどちらも持ち主の手札へ。"""
    e, attacked = _run_attack(rules, ["T001"] * 5, wants=("T001", "T001"))
    assert attacked, "攻撃できなかった"
    assert _defns(e, "shield", 1) == ["T001"] * 3, _defns(e, "shield", 1)
    # 相手の手札: ブレイク2枚＋ターン2開始ドロー1枚。
    assert sorted(_defns(e, "hand", 1)) == ["T001"] * 3, _defns(e, "hand", 1)
    assert _defns(e, "graveyard", 1) == [], _defns(e, "graveyard", 1)
    # T960 を唱えていないので自分のマナはタップされたまま。
    assert all(e.s.cards[c].tapped for c in e.zlist("mana", 0)), \
        "S・トリガーを唱えていないのにマナがアンタップされている"


def test_pilot706_multicolor_enters_mana_tapped(rules):
    """多色カードはマナにタップして置かれる（405.1）。単色はアンタップ。
    charge の回答直後は移動が pending のため、相手ターン開始まで進めてから照合する。"""
    e = setup(rules,
              {"hand": ["T1688"], "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    charged = False
    for _ in range(100):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        if e.s.turn >= 2:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "charge" and not charged:
            hit = next((i for i, k in enumerate(keys) if "T1688" in k), None)
            assert hit is not None, keys
            e.answer([hit])
            charged = True
            continue
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert charged, "charge 決定が出なかった"
    mana = [c for c in e.zlist("mana", 0)
            if e.s.cards[c].defn == "T1688"]
    assert len(mana) == 1, _defns(e, "mana", 0)
    assert e.s.cards[mana[0]].tapped, "多色の T1688 がマナでアンタップのまま"


def test_pilot706_single_color_enters_mana_untapped(rules):
    """対照: 単色の T001 はマナにアンタップで置かれる。"""
    e = setup(rules,
              {"hand": ["T001"], "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    charged = False
    for _ in range(100):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        if e.s.turn >= 2:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "charge" and not charged:
            hit = next((i for i, k in enumerate(keys) if "T001" in k), None)
            assert hit is not None, keys
            e.answer([hit])
            charged = True
            continue
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert charged, "charge 決定が出なかった"
    mana = [c for c in e.zlist("mana", 0)
            if e.s.cards[c].defn == "T001"]
    assert len(mana) == 1, _defns(e, "mana", 0)
    assert not e.s.cards[mana[0]].tapped, "単色の T001 がマナでタップされている"
