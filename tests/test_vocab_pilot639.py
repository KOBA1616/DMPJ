"""第639弾 battle_lose_replacement（「このクリーチャーがバトルに負ける時、
このクリーチャーを墓地に置くかわりに、そのバトルをしているクリーチャーを
２体とも持ち主のマナゾーンに置く」）の語彙パイロット。

T1564 ガシガシ型（闇/自然・コスト3・パワー2000・デスパペット／
ワイルド・ベジーズ・tap_entry）:
- 「バトルで負けて破壊される移動」は when {event: move, to: graveyard,
  reason: destroy, battle: true} で照合できる（第332弾。_match_when の
  battle 分岐。バトルで破壊された時の誘発の確立形）。
- バトル相手の参照はエンジン変更で新設した（本弾と同セット）: バトルの
  敗者移動レコードに "opponent" を載せ（combat.py _battle）、_record_for
  と収集レコードの両方に伝播させる（events.py。第332弾の battle と同じ
  「〜と対」の形）。置換の instead では select {ref: event.opponent} で
  勝者（バトルのもう1体）を動かす（battle_lose 誘発の確立形では
  event.opponent が勝者を指す。第668弾）。
- 置換は必須（text に「してもよい」が無い）なので choose_replacement の
  諮問は出ず自動適用される。
- 「マナゾーンに置く時、このカードはタップして置く」は tap_entry: true
  の確立形（第293弾）。

試験用カード: T1139（自然・コスト5・パワー6000・能力なし＝1体目のバトル
相手役）、T1023（闇/火・コスト4・パワー4000・能力なし＝2体目のバトル
相手役）。攻撃先にするには相手クリーチャーがタップしている必要がある
ため、相手ターン1・2・3で相手クリーチャーにプレイヤーを攻撃させて
タップさせる（setup にタップ配置は無い）。
- 自ターン1: 攻撃せず pass。相手ターン1: T1139・T1023 がプレイヤーを攻撃。
- 自ターン2: T1564 が T1139 を攻撃して負ける。置換で T1564 は自分の
  マナ、T1139 は相手のマナへ行く（墓地には行かない）。相手ターン2の
  最初の決定時点で照合する。
- 相手ターン2: T1023 がプレイヤーを攻撃。自ターン3: 手札から T1564
  をもう1枚出す（マナの T001×3 で支払う。召喚酔いで攻撃はできない）。
  相手ターン3: T1023 がプレイヤーを攻撃。自ターン4: T1564 が T1023
  を攻撃して負ける。置換で両方ともマナへ行く。
- 既知の制限: 相打ち（両方負ける）の場合、相手の破壊移動は別のイベント
  のため本置換では抑止できず、相手は墓地へ行く。片方が負ける通常の
  バトルでは正しく動く。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = __import__("pathlib").Path(__file__).resolve().parent.parent

TABLES = load_tables()

FORM_1564 = {
    "id": "T1564", "name": "ガシガシ型",
    "types": ["creature"], "civs": ["darkness", "nature"],
    "cost": 3, "power": 2000,
    "races": ["デスパペット", "ワイルド・ベジーズ"], "mana": 1,
    "tap_entry": True,
    "text": ("マナゾーンに置く時、このカードはタップして置く。\n"
             "このクリーチャーがバトルに負ける時、このクリーチャーを墓地に置くかわりに、そのバトルをしているクリーチャーを２体とも持ち主のマナゾーンに置く。"),
    "abilities": [
        {"kind": "replace",
         "when": {"event": "move", "from": "bz", "to": "graveyard",
                  "reason": "destroy", "battle": True, "subject": "self"},
         "instead": [
             {"op": "move", "select": {"ref": "event.subject"},
              "to": "mana", "reason": "put"},
             {"op": "move", "select": {"ref": "event.opponent"},
              "to": "mana", "reason": "put"},
         ]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot639_parse_and_skeleton():
    d = find(PROTO, "T1564")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1564
    parse_card(d, TABLES)


def test_pilot639_form_matches_json_schema():
    import copy
    import json
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads((ROOT / "data" / "schema" / "card.schema.json").read_text())
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_1564)))
    assert not errs, [str(e)[:200] for e in errs]


def _defns(e, zone, p):
    if zone == "bz":
        return [e.s.cards[c].defn for c in e.zlist(zone, p)
                if e.s.cards[c].owner == p]
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def test_pilot639_battle_lose_replacement(rules):
    """T1564 がバトルに負けると、墓地へ行かず自分も相手もマナへ行く。
    2回目（出し直した T1564 の T1023 への攻撃）でも同じく置換される。"""
    e = setup(rules,
              {"bz": ["T1564"], "hand": ["T1564"], "mana": ["T001"] * 3,
               "shield": ["T001"] * 5},
              {"bz": ["T1139", "T1023"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    checked_leg1 = False
    played_second = False
    attacked_t1023 = False
    for _ in range(500):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if e.s.turn == 4 and not checked_leg1:
            assert sorted(_defns(e, "mana", 0)) == ["T001", "T001", "T001", "T1564"], _defns(e, "mana", 0)
            assert "T1139" in _defns(e, "mana", 1), _defns(e, "mana", 1)
            assert "T1564" not in _defns(e, "graveyard", 0)
            assert "T1139" not in _defns(e, "graveyard", 1)
            assert _defns(e, "bz", 1) == ["T1023"], _defns(e, "bz", 1)
            checked_leg1 = True
        if attacked_t1023:
            assert sorted(_defns(e, "mana", 0)).count("T1564") == 2, _defns(e, "mana", 0)
            assert "T1023" in _defns(e, "mana", 1), _defns(e, "mana", 1)
            assert "T1564" not in _defns(e, "graveyard", 0)
            assert "T1023" not in _defns(e, "graveyard", 1)
            assert _defns(e, "bz", 1) == [], _defns(e, "bz", 1)
            return
        if kind == "main" and d["player"] == 0:
            if e.s.turn == 5 and "play:T1564" in keys:
                e.answer([keys.index("play:T1564")])
                played_second = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "attack" and d["player"] == 0:
            if e.s.turn == 3 and "attack:T1564:T1139" in keys:
                e.answer([keys.index("attack:T1564:T1139")])
            elif e.s.turn == 7 and "attack:T1564:T1023" in keys:
                e.answer([keys.index("attack:T1564:T1023")])
                attacked_t1023 = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "attack" and d["player"] == 1:
            if e.s.turn == 2 and "attack:T1139:player" in keys:
                e.answer([keys.index("attack:T1139:player")])
            elif e.s.turn == 2 and "attack:T1023:player" in keys:
                e.answer([keys.index("attack:T1023:player")])
            elif e.s.turn == 4 and "attack:T1023:player" in keys:
                e.answer([keys.index("attack:T1023:player")])
            elif e.s.turn == 6 and "attack:T1023:player" in keys:
                e.answer([keys.index("attack:T1023:player")])
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "choose_replacement":
            e.answer([0])
        elif kind == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif kind == "choose_shields":
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("2回目のバトルの解決を確認できなかった")
