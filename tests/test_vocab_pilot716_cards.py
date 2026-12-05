# -*- coding: utf-8 -*-
"""第716弾・実カード側: dm22ex1-073 光器ペトローバ / ソーラー・コミューン。

登録形（faces 形。convert_twin の生成形に一致: text は
「面名: 面 text（面内の改行は " / "）」を " ／ " で結合したもの）。
- クリーチャー面: T1698 と同一の CIP 誘発＋常在パンプ＋選ばれない
  静的。declares のキーは petro_race（呪文面の choose_race as: kind
  との干渉を避けるため。第716弾の本体テストの注記参照）。
- 呪文面: dm19-016《ソーラー・コミューン》の確立形をそのまま使う
  （choose_race as: kind → 自分の宣言種族クリーチャー1体につき
  相手クリーチャーを1体選んでタップ）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()
CONVERTED = "data/cards/converted.yaml"

DRAGON = "dm23rp1-066"  # ボルザード・バーンエッジ（火5、6000、アーマード・ドラゴン）
CARD = "dm22ex1-073"

CREATURE_ABILITIES = [
    {"kind": "trigger",
     "when": {"event": "move", "to": "bz", "subject": "self"},
     "effect": [
         {"op": "choose_race", "as": "petro_race",
          "exclude": ["メカ・デル・ソル"]},
     ]},
    {"kind": "static",
     "affects": {"zone": "bz", "owner": "any",
                 "filter": {"types": ["creature"],
                            "race_has": {"declared": "petro_race"}}},
     "mod": {"power": 4000}},
    {"kind": "static",
     "affects": "self",
     "mod": {"deny": ["be_chosen"]}},
]

SPELL_OPS = [
    {"op": "choose_race", "as": "kind"},
    {"op": "choose", "as": "t",
     "select": {
         "count": {"count": {"filter": {"races": {"race": "kind"},
                                          "types": ["creature"]},
                             "owner": "you", "zone": "bz"}},
         "filter": {"types": ["creature"]},
         "owner": "opp", "up_to": True, "zone": "bz"}},
    {"op": "tap", "select": {"count": "all", "ref": "t"}},
]

FORM_001 = {
    "id": CARD,
    "faces": [
        {"name": "光器ペトローバ", "types": ["creature"], "civs": ["light"],
         "cost": 5, "power": 3500, "races": ["メカ・デル・ソル"],
         "abilities": CREATURE_ABILITIES},
        {"name": "ソーラー・コミューン", "types": ["spell"], "civs": ["light"],
         "cost": 2, "keywords": ["s_trigger"], "spell": SPELL_OPS},
    ],
    "mana": 1,
    "text": ("光器ペトローバ: このクリーチャーが出た時、メカ・デル・ソル以外の種族を１つ選ぶ。"
             "その種族を持つクリーチャーすべてのパワーを+4000する。 / "
             "相手がクリーチャーを選ぶ時、このクリーチャーは選べない。 ／ "
             "ソーラー・コミューン: S・トリガー（この呪文をシールドゾーンから手札に加える時、コストを支払わずにすぐ唱えてもよい） / "
             "種族を１つ選ぶ。選んだ種族の自分のクリーチャー１体につき、相手のクリーチャーを１体選び、タップしてもよい。"),
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot716_cards_parse():
    d = find(CONVERTED, CARD)
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_001
    parsed = parse_card(d, TABLES)
    assert len(parsed.faces) == 2
    assert parsed.faces[0].name == "光器ペトローバ"
    assert len(parsed.faces[0].abilities) == 3
    assert parsed.faces[1].name == "ソーラー・コミューン"
    assert parsed.faces[1].keywords == ["s_trigger"]
    assert len(parsed.faces[1].spell) == 3


def _bz_cid(e, player, defn):
    return next(c for c in e.bz_tops(player)
                if e.s.cards[c].defn == defn)


def _drive(e, stop_kinds, max_steps=400):
    """stop_kinds に当たる決定が出るまで進める。charge は pass、
    pay_mana は [0]、declare 系は [] で答える。返り値はその決定。"""
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        if (d["kind"], d.get("player")) in stop_kinds:
            return d
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "charge":
            e.answer([keys.index("pass")])
        elif d["kind"] == "pay_mana":
            e.answer([0])
        elif d["kind"] in ("declare_strigger", "declare_sback"):
            e.answer([])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError(f"{stop_kinds} に到達しなかった")


def test_pilot716_cards_creature_face_pumps(rules):
    """実カードのクリーチャー面を召喚し、CIP で「ドラゴン」を選ぶと
    両プレイヤーのドラゴンが +4000 される（T1698 と同一）。"""
    e = setup(rules,
              {"hand": [CARD, DRAGON],
               "mana": ["T004"] * 5 + ["T005"] * 5,
               "bz": ["T532", "T001"]},
              {"bz": [DRAGON]},
              filler="T001", deck_size=20)
    chose = {}
    for _ in range(400):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "attack" and d.get("player") == 0:
            break
        if kind == "charge":
            e.answer([keys.index("pass")])
        elif kind == "main" and d.get("player") == 0:
            if f"play:{CARD}:0" in keys:
                e.answer([keys.index(f"play:{CARD}:0")])
            elif f"play:{DRAGON}" in keys:
                e.answer([keys.index(f"play:{DRAGON}")])
            else:
                e.answer([keys.index("pass")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "choose_race":
            names = [o["name"] for o in d["options"]]
            assert "メカ・デル・ソル" not in names, names
            chose["race"] = "ドラゴン"
            e.answer([names.index("ドラゴン")])
        elif kind in ("declare_strigger", "declare_sback"):
            e.answer([])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    else:
        raise AssertionError("自分の攻撃決定に到達しなかった")
    assert chose.get("race") == "ドラゴン"
    assert e.chars(_bz_cid(e, 0, "T532"))["power"] == 5000
    assert e.chars(_bz_cid(e, 0, DRAGON))["power"] == 10000
    assert e.chars(_bz_cid(e, 1, DRAGON))["power"] == 10000
    assert e.chars(_bz_cid(e, 0, "T001"))["power"] == 2000
    assert e.chars(_bz_cid(e, 0, CARD))["power"] == 3500
    assert e.permits(_bz_cid(e, 0, CARD), "be_chosen") is False


def test_pilot716_cards_spell_face_taps(rules):
    """実カードの呪文面を唱える。「ドラゴン」を選ぶと、自分のドラゴン
    1体につき相手クリーチャー1体をタップする。候補が2体あるので
    choose_cards が出る。"""
    e = setup(rules,
              {"hand": [CARD], "mana": ["T004"] * 2, "bz": ["T532"]},
              {"bz": ["T005", "T010"]},
              filler="T001", deck_size=20)
    tapped = {}
    for _ in range(400):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        # 呪文を唱えた後、手札に残りが無いため main 決定自体が省略され
        # 攻撃決定が来る（第635弾と同一）。タップはその時点で解決済み。
        if kind in ("main", "attack") and d.get("player") == 0 and tapped:
            break
        if kind == "charge":
            e.answer([keys.index("pass")])
        elif kind == "main" and d.get("player") == 0:
            if f"play:{CARD}:1" in keys:
                e.answer([keys.index(f"play:{CARD}:1")])
            else:
                e.answer([keys.index("pass")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "choose_race":
            names = [o["name"] for o in d["options"]]
            e.answer([names.index("ドラゴン")])
        elif kind == "choose_cards":
            picked = [k for k in keys if "T005" in k]
            assert len(picked) == 1, keys
            tapped["T005"] = True
            e.answer([keys.index(picked[0])])
        elif kind in ("declare_strigger", "declare_sback"):
            e.answer([])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    else:
        raise AssertionError("呪文の解決後の main 決定に到達しなかった")
    assert tapped.get("T005"), "choose_cards で T005 を選べなかった"
    assert e.s.cards[_bz_cid(e, 1, "T005")].tapped is True
    assert e.s.cards[_bz_cid(e, 1, "T010")].tapped is False
