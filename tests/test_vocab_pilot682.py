# -*- coding: utf-8 -*-
"""第682弾: second_attack_entry — ２度目の攻撃の後、手札から出る。

対象: dm26sd1-w010 龍装者 バルチュリス（火 / コスト5 / パワー4000、
ドラゴンギルド / ビートジョッキー）。text は公式行に一致（by_product
26sd1.jsonl）。同名別刷り13件（dm23bd2-012・dm23ex2-077・dm24bd1-018・
dm24ex4-072・dm24ex4-pr032・dm24rp4-sp5・dmbd15-017・dmbd19-014・
dmex06-083・dmrp05-049・promoy17-079・promoy19-028・promoy19-031）は
いずれも未登録で、同名・同効果（文言のみエラッタ差: 旧刷りは「その攻撃が
このターン２度目のクリーチャーによる攻撃であれば」等）。source.aliases
に畳み込む。

形: 新語彙なし。確立形の組み合わせのみ。
- 「攻撃の後」は trigger {when: {event: attack_end, subject: {owner: you,
  filter: {types: [creature]}}}}（第595弾の attack_end 確立形）。手札
  ゾーン誘発は zone: hand（第625弾の手札ゾーン攻撃誘発と同型）。
- 「それがこのターン２度目の攻撃であれば」は turn_count {kind: attack}
  == 2（第589弾の確立。hist:attackers は攻撃宣言時に記録されるため、
  attack_end 時点で2になっている）。
- 「このターン自分の《龍装者 バルチュリス》が出ていなければ」は
  entered {owner: you, filter: {name_has: 龍装者 バルチュリス}} == 0
  （第515弾の特性つき entered。name_has は部分一致のためプロト名
  「龍装者 バルチュリス型」にも当たる）。
- 「このクリーチャーを出してもよい」は召喚ではなく move {to: bz,
  reason: put}（原文に召喚なし。lint の動詞判断）。スピードアタッカー
  は partial の keywords: [speed_attacker]。

テスト上の注意:
- 攻撃は別々のクリーチャーで行う（1体は1ターン1回まで）。踏み台は
  T001（自然・2000・バニラ）と T004（光・3000・ブロッカー。攻撃者
  としては無関係）。
- 2度目の攻撃の終わりに may（yes_no）が来る。[0] が yes、[1] が no
  （第679弾の形）。
- 攻撃決定は攻撃するたびに再提示される（第700弾）。ドライバは attacks
  の順に攻撃し、尽きたら pass する。
- 先手のターン1にはドローが無い（500.6）。初期手札は指定分のみ。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_T1624 = {
    "id": "T1624", "name": "龍装者 バルチュリス型",
    "types": ["creature"], "civs": ["fire"],
    "cost": 5, "power": 4000, "mana": 1,
    "races": ["ドラゴンギルド", "ビートジョッキー"],
    "text": ("自分のクリーチャーが攻撃する時、このクリーチャーが自分の手札にあり、"
             "それがこのターン２度目の攻撃であれば、攻撃の後、このターン自分の"
             "《龍装者 バルチュリス》が出ていなければ、このクリーチャーを出してもよい。\n"
             "スピードアタッカー（このクリーチャーは召喚酔いしない）"),
    "keywords": ["speed_attacker"],
    "abilities": [
        {"kind": "trigger", "zone": "hand",
         "when": {"event": "attack_end",
                  "subject": {"owner": "you",
                              "filter": {"types": ["creature"]}}},
         "if": {"all": [
             {"cmp": [{"turn_count": {"kind": "attack"}}, "==", 2]},
             {"cmp": [{"entered": {"owner": "you",
                                   "filter": {"name_has": "龍装者 バルチュリス"}}},
                      "==", 0]},
         ]},
         "effect": [
             {"op": "may",
              "body": [{"op": "move",
                        "select": {"ref": "self", "count": 1},
                        "to": "bz", "reason": "put"}]},
         ]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _in_zone(e, zone, player, defn):
    return any(e.s.cards[c].defn == defn for c in e.zlist(zone, player))


def _drive(e, stop, summons=None, attacks=(), yes_plan=(), limit=800):
    """attacks の順に攻撃する。yes_no は yes_plan の順に答える（既定 yes）。
    main では summons の順に召喚する。charge・main・attack の残りは pass。"""
    summons = list(summons or [])
    attacks = list(attacks)
    yes_i = 0
    attacked = 0
    for _ in range(limit):
        d = e.advance()
        assert d is not None, "game ended"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "main" and d.get("player") == 0 and summons:
            want = f"play:{summons[0]}"
            if want in keys:
                e.answer([keys.index(want)])
                summons.pop(0)
                if stop(e):
                    return
                continue
        if kind == "attack" and e.s.active == 0 and attacked < len(attacks):
            prefix = f"attack:{attacks[attacked]}:"
            hit = next((i for i, k in enumerate(keys)
                        if k.startswith(prefix)), None)
            if hit is not None:
                e.answer([hit])
                attacked += 1
                if stop(e):
                    return
                continue
        if kind == "block":
            if "no_block" in keys:
                e.answer([keys.index("no_block")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif kind == "pay_mana":
            e.answer(list(range(d["min"])))
        elif kind == "yes_no":
            ans = yes_plan[yes_i] if yes_i < len(yes_plan) else True
            yes_i += 1
            e.answer([0] if ans else [1])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop(e):
            return
    raise AssertionError("limit reached")


def test_pilot682_parse():
    d = find(PROTO, "T1624")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1624
    parse_card(d, TABLES)


def test_pilot682_form_matches_json_schema():
    import json
    import pathlib
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (pathlib.Path(__file__).resolve().parent.parent
         / "data/schema/card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_T1624)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot682_invalid_forms():
    bad = copy.deepcopy(FORM_T1624)
    bad["abilities"][0]["if"]["all"][0]["cmp"][1] = ">>"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad2 = copy.deepcopy(FORM_T1624)
    bad2["abilities"][0]["when"]["event"] = "attack_done"
    with pytest.raises(DefError):
        parse_card(bad2, TABLES)


def test_pilot682_second_attack_puts_out(rules):
    """2度目の攻撃の終わりに may に yes と答えると手札から出る。"""
    e = setup(rules, {"bz": ["T001", "T004"], "hand": ["T1624"]},
              {}, filler="T003")
    _drive(e, lambda e: _in_zone(e, "bz", 0, "T1624"),
           attacks=("T001", "T004"))
    assert _in_zone(e, "bz", 0, "T1624")
    assert not _in_zone(e, "hand", 0, "T1624")


def test_pilot682_first_attack_no_trigger(rules):
    """1度目の攻撃の終わりでは誘発せず、手札に残る。"""
    e = setup(rules, {"bz": ["T001", "T004"], "hand": ["T1624"]},
              {}, filler="T003")
    _drive(e, lambda e: e.s.turn >= 2, attacks=("T001",))
    assert _in_zone(e, "hand", 0, "T1624")
    assert not _in_zone(e, "bz", 0, "T1624")


def test_pilot682_decline_stays_in_hand(rules):
    """2度目の攻撃の終わりに may を辞退すると手札に残る。"""
    e = setup(rules, {"bz": ["T001", "T004"], "hand": ["T1624"]},
              {}, filler="T003")
    _drive(e, lambda e: e.s.turn >= 2, attacks=("T001", "T004"),
           yes_plan=(False,))
    assert _in_zone(e, "hand", 0, "T1624")
    assert not _in_zone(e, "bz", 0, "T1624")


def test_pilot682_already_entered_no_trigger(rules):
    """このターンに同名が既に出ていれば、2枚目は誘発しない。"""
    e = setup(rules, {"bz": ["T001", "T004"],
                      "hand": ["T1624", "T1624"],
                      "mana": ["T005"] * 5},
              {}, filler="T003")
    _drive(e, lambda e: e.s.turn >= 2, summons=["T1624"],
           attacks=("T001", "T004"))
    assert sum(1 for c in e.zlist("bz", 0)
               if e.s.cards[c].defn == "T1624") == 1
    assert _in_zone(e, "hand", 0, "T1624")


def test_pilot682_speed_attacker_attacks_after_entry(rules):
    """効果で出たバルチュリスはスピードアタッカーでそのターン攻撃できる。"""
    e = setup(rules, {"bz": ["T001", "T004"], "hand": ["T1624"]},
              {}, filler="T003")
    _drive(e, lambda e: len(e.zlist("shield", 1)) == 2,
           attacks=("T001", "T004", "T1624"))
    assert _in_zone(e, "bz", 0, "T1624")
    assert len(e.zlist("shield", 1)) == 2
