"""第638弾 attack_target_condition（「このクリーチャーが水または闇の
クリーチャーを攻撃する時」）の語彙パイロット。

T1563 脈動の化身型（自然・コスト5・パワー4000・ミステリー・トーテム）:
- 攻撃誘発そのものは確立形（dm12-046。when {event: attack, subject: self}）。
  攻撃イベントのレコードは {"ev": "attack", "subject": 攻撃者, "target": 攻撃先,
  "controller": 攻撃者}（combat.py）。when の target には _match_when の
  target 分岐が適用され、辞書形は _ref_match→_subject_match で owner＋filter
  を照合する（events.py）。target が "player" の時は辞書形とは一致しない
  ため、プレイヤーへの攻撃では誘発しない。
- 文明の照合は filter {civs: [water, darkness]}（set の積による OR 判定。
  selectors.py）。多色（光/水など）も水を含むため一致する。
- パワー＋3000 は modify {power: 3000} duration: end_of_turn の確立形。
- 「ターンの終わりにアンタップされる」は op: delayed_trigger
  {when: {event: turn_end}, effect: [op: untap {select: {ref: self}}]}。
  delayed_trigger の既定は once＋end_of_turn（ops.py）。

試験用カード: T1023（闇/火・コスト4・パワー4000・能力なし＝闇の攻撃先役。
T1563 の素パワー 4000 と同値のため、+3000 が無いと相討ち、あれば勝つ）、
T1139（自然・コスト5・パワー6000・能力なし＝非対象の攻撃先役。+3000 が
あっても 7000 で勝ってしまうため、対照は T1563 が 4000 で負けて破壊される
ことで取る）。攻撃先にするには相手クリーチャーがタップしている必要が
あるため、相手ターン1・2で相手クリーチャーにプレイヤーを攻撃させて
タップさせる（setup にタップ配置は無い）。
- 自ターン1: 攻撃せず pass。相手ターン1: T1023・T1139 がプレイヤーを攻撃
  （タップされる。シールドが割れるが T001 に S・トリガーは無い）。
- 自ターン2: T1563 が T1023 を攻撃。誘発でパワー 7000 になり T1023 を
  破壊して生き残る。ターン終了時に delayed_trigger でアンタップされる。
  相手ターン2の最初の決定（charge）時点で T1563 がアンタップ済みである
  ことを照合する（通常のアンタップは自ターン開始時のため、相手ターン内
  の決定で止めるのが筋）。
- 相手ターン2: T1139 が再びプレイヤーを攻撃（タップされる）。自ターン3:
  T1563 が T1139 を攻撃。誘発せず 4000 対 6000 で T1563 が破壊される。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = __import__("pathlib").Path(__file__).resolve().parent.parent

TABLES = load_tables()

FORM_1563 = {
    "id": "T1563", "name": "脈動の化身型",
    "types": ["creature"], "civs": ["nature"],
    "cost": 5, "power": 4000,
    "races": ["ミステリー・トーテム"], "mana": 1,
    "text": "このクリーチャーが水または闇のクリーチャーを攻撃する時、このターン、このクリーチャーのパワーは+3000され、ターンの終わりにアンタップされる。",
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self",
                  "target": {"owner": "opp",
                             "filter": {"civs": ["water", "darkness"]}}},
         "effect": [
             {"op": "modify", "select": {"ref": "self"},
              "mod": {"power": 3000}, "duration": "end_of_turn"},
             {"op": "delayed_trigger", "when": {"event": "turn_end"},
              "effect": [{"op": "untap", "select": {"ref": "self"}}]},
         ]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot638_parse_and_skeleton():
    d = find(PROTO, "T1563")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1563
    parse_card(d, TABLES)


def test_pilot638_form_matches_json_schema():
    import copy
    import json
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads((ROOT / "data" / "schema" / "card.schema.json").read_text())
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_1563)))
    assert not errs, [str(e)[:200] for e in errs]


def _cid(e, defn, p):
    for c in e.zlist("bz", p):
        if e.s.cards[c].defn == defn:
            return c
    return None


def _defns(e, zone, p):
    if zone == "bz":
        return [e.s.cards[c].defn for c in e.zlist(zone, p)
                if e.s.cards[c].owner == p]
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def test_pilot638_attack_target_condition(rules):
    """闇の T1023 への攻撃では誘発して勝ち、ターン終了時にアンタップされる。
    自然の T1139 への攻撃では誘発せず負けて破壊される。"""
    e = setup(rules,
              {"bz": ["T1563"], "shield": ["T001"] * 5},
              {"bz": ["T1023", "T1139"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    checked_untap = False
    attacked_t1139 = False
    for _ in range(400):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        # 相手ターン2の最初の決定: 遅延アンタップが済んでいるはず
        if e.s.turn == 4 and not checked_untap:
            cid = _cid(e, "T1563", 0)
            assert cid is not None
            assert not e.s.cards[cid].tapped, "ターン終了時のアンタップが働いていない"
            assert "T1023" in _defns(e, "graveyard", 1), "T1023 が破壊されていない"
            assert _cid(e, "T1563", 0) is not None, "T1563 が生き残っていない"
            checked_untap = True
        if attacked_t1139:
            assert "T1563" in _defns(e, "graveyard", 0), "T1563 が破壊されていない"
            assert "T1139" in _defns(e, "bz", 1), "T1139 が生き残っていない"
            return
        if kind == "attack" and d["player"] == 0:
            if e.s.turn == 3 and "attack:T1563:T1023" in keys:
                e.answer([keys.index("attack:T1563:T1023")])
            elif e.s.turn == 5 and "attack:T1563:T1139" in keys:
                e.answer([keys.index("attack:T1563:T1139")])
                attacked_t1139 = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "attack" and d["player"] == 1:
            # 相手はクリーチャーをプレイヤーへ攻撃させてタップさせる
            atk = [k for k in keys if k.endswith(":player")]
            if e.s.turn == 2 and "attack:T1023:player" in keys:
                e.answer([keys.index("attack:T1023:player")])
            elif e.s.turn == 2 and "attack:T1139:player" in keys:
                e.answer([keys.index("attack:T1139:player")])
            elif e.s.turn == 4 and "attack:T1139:player" in keys:
                e.answer([keys.index("attack:T1139:player")])
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif kind == "choose_shields":
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("T1139 への攻撃の解決を確認できなかった")
