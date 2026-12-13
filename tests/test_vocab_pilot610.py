"""語彙パイロット第610弾: eternal_omega
（エターナル・Ω＋文明ごとに1体ずつ破壊、pure 1件）。

新規語彙なし。gap ラベルは stale:
- エターナル・Ωは既存キーワード eternal_omega
  （keywords.yaml。このクリーチャーがバトルゾーンを
  離れる時、かわりに手札に戻す強制置換。登録先例
  あり）。
- Q・ブレイカーは既存キーワード quad_breaker。
- 進化（種族）は evolve_from {races: [...]} の
  確立形。
- 「相手の光のクリーチャー、水のクリーチャー、…
  を1体ずつ破壊する」は dmex01-042 の登録形:
  attack 誘発に civs フィルタの destroy を5つ
  並べる。
- T1530 ディアボロス型: dmx15-s01 と同形。
踏み台: T1146（光バニラ）×2 / T1062（水バニラ）/
T1012（闇バニラ）/ T1069（火バニラ）/ T1053
（自然バニラ）/ T710（火・コスト1の破壊呪文）。
候補が1枚だけの破壊選択は決定が出ず自動で決まる。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.base.workspace import load_rules  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1530 = (
    "進化-自分のオラクリオン１体の上に置く。"
    "このクリーチャーが攻撃する時、相手の光のクリーチャー、"
    "水のクリーチャー、闇のクリーチャー、火のクリーチャー、"
    "自然のクリーチャーを１体ずつ破壊する。"
    "Q・ブレイカー（このクリーチャーはシールドを４枚ブレイクする）"
    "エターナル・Ω（このクリーチャーがバトルゾーンを離れる時、"
    "かわりに手札に戻す）")


def _destroy(civ):
    return {"op": "destroy",
            "select": {"zone": "bz", "owner": "opp",
                       "filter": {"types": ["creature"],
                                  "civs": [civ]},
                       "count": 1}}


FORM_1530 = {
    "id": "T1530", "name": "T1530 ディアボロス型",
    "types": ["creature", "evolution"], "civs": ["zero"],
    "cost": 10, "power": 23000,
    "races": ["オラクリオン", "ワールド・コマンド"],
    "mana": 1, "evolve_from": {"races": ["オラクリオン"]},
    "keywords": ["quad_breaker", "eternal_omega"],
    "text": TEXT_1530,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self"},
         "effect": [_destroy("light"), _destroy("water"),
                    _destroy("darkness"), _destroy("fire"),
                    _destroy("nature")]}],
}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def test_pilot610_parse_and_skeleton():
    d = find(PROTO, "T1530")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1530
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def test_pilot610_attack_destroys_one_per_civ(rules):
    """攻撃誘発で各文明1体ずつ破壊（光は2体いても1体
    だけ）、Q・ブレイカーでシールドを4枚ブレイク。"""
    e = setup(rules,
              {"bz": ["T1530"], "shield": ["T001"] * 5},
              {"bz": ["T1146", "T1146", "T1062", "T1012",
                      "T1069", "T1053"],
               "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    attacked = False
    for _ in range(600):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "charge" and d["player"] == 1:
            break   # 相手ターン開始 = 攻撃は解決済み
        if d["kind"] == "attack" and d["player"] == 0 \
                and not attacked:
            key = "attack:T1530:player"
            assert key in keys, keys
            e.answer([keys.index(key)])
            attacked = True
        elif d["kind"] == "choose_cards":
            e.answer([0])
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif d["kind"] == "declare_strigger":
            e.answer([])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert attacked
    assert _defns(e, "graveyard", 1) == [
        "T1012", "T1053", "T1062", "T1069", "T1146"]
    assert _defns(e, "bz", 1) == ["T1146"]
    assert len(e.zlist("shield", 1)) == 1   # 5 - 4（Q・ブレイカー）


def test_pilot610_eternal_omega_returns_to_hand(rules):
    """破壊呪文 T710 で破壊される時、エターナル・Ωで
    墓地でなく手札に戻る（強制置換）。破壊対象は
    単一候補のため選択決定は出ず、離脱後は攻撃役が
    いないため攻撃決定も出ない。停止は相手の
    charge 決定で取る。"""
    e = setup(rules,
              {"bz": ["T1530"], "hand": ["T710"],
               "mana": ["T1069"], "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    played = False
    for _ in range(600):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if played and d["kind"] == "charge" and d["player"] == 1:
            break   # 相手ターン開始 = 呪文は解決済み
        if d["kind"] == "main" and d["player"] == 0 \
                and not played and "play:T710" in keys:
            e.answer([keys.index("play:T710")])
            played = True
        elif d["kind"] == "pay_mana":
            e.answer([0])
        elif d["kind"] == "choose_cards":
            idx = next((i for i, k in enumerate(keys)
                        if "T1530" in k), 0)
            e.answer([idx])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert played
    assert "T1530" in _defns(e, "hand", 0)
    assert "T1530" not in _defns(e, "graveyard", 0)
    assert "T1530" not in _defns(e, "bz", 0)
