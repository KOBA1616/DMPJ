"""第525弾: grant_sasageru（ササゲールの付与）

■ 家族の原文（2件）
- dm26rp3-051 邪鬼 コオニ-4（闇/火・コスト2）: スレイヤー。
  自分のターンの終わりに、自分のシールドを１つ手札に加える
  （その「S・トリガー」は使えない）。鬼タイム：自分と相手の
  シールドが合計６つ以下なら、このクリーチャーに
  「ササゲール４」を与える。
- dm23bd1-se010 星魂接続 パーフェクト・ワールド
  （光/闇/自然・コスト7）: EXライフ、W・ブレイカー。
  カードが自分のシールドゾーンから墓地に置かれた時、それが
  自分のマナゾーンの枚数以下のコストを持つディスタスまたは
  ディスペクターなら出す。そうでなければ手札に加える。
  自分の他のクリーチャーすべてに「ササゲール２」を与える。

■ 設計（新規語彙なし・既存部品の組み合わせ）
- ササゲール本体は第201弾で確立: mod {sac_reduce: N} を持つ
  自分の場のカードが、ディスペクター召喚時の生贄プールになる。
  「与える」は、付与先を affects にした static で同じ mod を
  載せればよい（chars は affects 経由の mod も集約する）。
  - コオニ型: 鬼タイムの if（両プレイヤーのシールド合計 ≤6、
    第dmrp13-s03型の常在 if）＋ affects: self ＋ sac_reduce: 4。
  - パーフェクト型: affects {owner: you, filter: {types:
    [creature]}, other: true} ＋ sac_reduce: 2（「他の」は
    selector の other: true。第dm23bd5-032型）。
- シールド→墓地の誘発: when {event: move, from: shield,
  to: graveyard, subject: {owner: you}}。対象は {ref:
  event.subject}、条件は exists {ref, filter}（種族 any_of は
  第201弾 T507 型、cost_le に {count: マナゾーン} は
  dm23ex2-055 の先例）。出すは move reason: put、手札へは
  move reason: return。
- ターン終わりのシールド手札化は move reason: break
  （dm24ex3-tf43 ハナコの先例。「S・トリガー」は使えない）。

■ プロト
- T1404 コオニ型（dm26rp3-051 の写し）
- T1405 パーフェクト型（dm23bd1-se010 の写し）
"""

import copy
import json
from pathlib import Path

import pytest

from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()


def test_parse():
    for tid in ("T1404", "T1405"):
        card = find(PROTO, tid)
        assert card is not None
        parse_card(card, TABLES)


def test_invalid_forms():
    card = find(PROTO, "T1404")
    bad = copy.deepcopy(card)
    bad["abilities"][1]["mod"]["sac_reduce"] = {"bogus": 1}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    card = find(PROTO, "T1405")
    bad = copy.deepcopy(card)
    bad["abilities"][0]["effect"][0]["cond"]["exists"]["filter"]["bogus_key"] = True
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def test_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (ROOT / "data/schema/card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    for tid in ("T1404", "T1405"):
        errs = list(v.iter_errors(find(PROTO, tid)))
        assert not errs, [str(e)[:200] for e in errs]


def _keys(d):
    return [o["key"] for o in d["options"]]


def _drive(e, play=None, sac=None, attack=None, stop=None):
    """play=(player, defn) を main で出し、sac は生贄選択で defn を
    含む選択肢を選び、attack はその defn のプレイヤー攻撃を選ぶ。
    yes_no は生贄の確認に備えて yes（play 指定時）／他は pass 寄り。"""
    for _ in range(600):
        if stop and stop(e):
            return
        d = e.advance()
        assert d is not None, "対戦が想定外に終了した"
        keys = _keys(d)
        kind = d["kind"]
        pl = d.get("player")
        if kind == "main" and play and pl == play[0] \
                and f"play:{play[1]}" in keys:
            e.answer([keys.index(f"play:{play[1]}")])
        elif kind == "pay_mana":
            e.answer(list(range(len(keys))))
        elif kind == "choose_cards" and sac \
                and any(sac in k for k in keys):
            e.answer([next(i for i, k in enumerate(keys) if sac in k)])
        elif kind == "attack" and attack \
                and f"attack:{attack}:player" in keys:
            e.answer([keys.index(f"attack:{attack}:player")])
        elif kind == "block":
            idx = next((i for i, k in enumerate(keys)
                        if "no_block" in k or k == "pass"), None)
            e.answer([idx] if idx is not None else [0])
        elif kind == "yes_no" and play and "yes" in keys:
            e.answer([keys.index("yes")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("drive did not finish")


def _in_zone(e, zone, player, defn):
    return any(e.s.cards[c].defn == defn for c in e.zlist(zone, player))


def test_kooni_sac_reduce_when_oni_time(rules):
    """コオニ型: シールド合計6つ以下なら sac_reduce 4 が効き、
    コスト8のディスペクター T1014 をマナ4で召喚できる。
    生贄にしたコオニ型は破壊される。"""
    e = setup(rules,
              {"bz": ["T1404"], "hand": ["T1014"],
               "mana": ["T003", "T277", "T001", "T002"],
               "shield": ["T001"] * 3},
              {"shield": ["T001"] * 3},
              seed=525)
    _drive(e, play=(0, "T1014"), sac="T1404",
           stop=lambda e: _in_zone(e, "bz", 0, "T1014"))
    assert _in_zone(e, "bz", 0, "T1014")
    assert _in_zone(e, "graveyard", 0, "T1404")


def test_kooni_no_sac_reduce_when_many_shields(rules):
    """コオニ型: シールド合計8つでは鬼タイムが不成立で、
    マナ4では T1014 を召喚できない（判別）。"""
    e = setup(rules,
              {"bz": ["T1404"], "hand": ["T1014"],
               "mana": ["T003", "T277", "T001", "T002"],
               "shield": ["T001"] * 4},
              {"shield": ["T001"] * 4},
              seed=526)
    assert "play:T1014" not in [o["key"] for o in e._play_options(0)]


def test_kooni_turn_end_shield_to_hand(rules):
    """コオニ型: 自分のターンの終わりにシールドが1つ手札へ移る。"""
    e = setup(rules,
              {"bz": ["T1404"], "shield": ["T001"] * 3},
              {"shield": ["T001"] * 3},
              seed=527)
    before = len(e.zlist("shield", 0))
    _drive(e, stop=lambda e: len(e.zlist("shield", 0)) < before)
    assert len(e.zlist("shield", 0)) == before - 1


def test_perfect_grants_sac_reduce(rules):
    """パーフェクト型: 他のクリーチャー T001 が生贄プールに入り、
    コスト8の T1014 をマナ6＋ササゲール2で召喚できる。"""
    mana = ["T003", "T277", "T001", "T002", "T009", "T005"]
    e = setup(rules,
              {"bz": ["T1405", "T001"], "hand": ["T1014"], "mana": mana},
              {"bz": ["T001"]},
              seed=528)
    _drive(e, play=(0, "T1014"), sac="T001",
           stop=lambda e: _in_zone(e, "bz", 0, "T1014"))
    assert _in_zone(e, "bz", 0, "T1014")
    assert _in_zone(e, "graveyard", 0, "T001")


def test_perfect_grant_discriminators(rules):
    """判別: パーフェクト型がいなければ T001 は生贄にならず、
    パーフェクト型自身も（other: true のため）生贄にならない。"""
    mana = ["T003", "T277", "T001", "T002", "T009", "T005"]
    e = setup(rules,
              {"bz": ["T001"], "hand": ["T1014"], "mana": mana},
              {"bz": ["T001"]},
              seed=529)
    assert "play:T1014" not in [o["key"] for o in e._play_options(0)]
    e = setup(rules,
              {"bz": ["T1405"], "hand": ["T1014"], "mana": mana},
              {"bz": ["T001"]},
              seed=530)
    assert "play:T1014" not in [o["key"] for o in e._play_options(0)]


def test_perfect_shield_to_graveyard_puts_distas(rules):
    """パーフェクト型: シールドから墓地に置かれたディスタス
    T1308（コスト3 ≤ マナ3）はバトルゾーンに出る。
    墓地への移動は T177 のブレイク置換で作る。"""
    e = setup(rules,
              {"bz": ["T1405"], "shield": ["T1308"],
               "mana": ["T001"] * 3},
              {"bz": ["T177"], "shield": ["T001"] * 3},
              seed=531)
    _drive(e, attack="T177",
           stop=lambda e: _in_zone(e, "bz", 0, "T1308"))
    assert _in_zone(e, "bz", 0, "T1308")
    assert not _in_zone(e, "graveyard", 0, "T1308")


def test_perfect_shield_to_graveyard_cost_over_goes_hand(rules):
    """パーフェクト型: ディスペクターでもコストがマナ枚数を
    超えれば（T1033 コスト10 > マナ3）手札に加わる。"""
    e = setup(rules,
              {"bz": ["T1405"], "shield": ["T1033"],
               "mana": ["T001"] * 3},
              {"bz": ["T177"], "shield": ["T001"] * 3},
              seed=532)
    _drive(e, attack="T177",
           stop=lambda e: _in_zone(e, "hand", 0, "T1033"))
    assert _in_zone(e, "hand", 0, "T1033")
    assert not _in_zone(e, "bz", 0, "T1033")


def test_perfect_shield_to_graveyard_non_distas_goes_hand(rules):
    """パーフェクト型: ディスタス／ディスペクターでないカード
    （T004）はコスト以下でも手札に加わる。"""
    e = setup(rules,
              {"bz": ["T1405"], "shield": ["T004"],
               "mana": ["T001"] * 3},
              {"bz": ["T177"], "shield": ["T001"] * 3},
              seed=533)
    _drive(e, attack="T177",
           stop=lambda e: _in_zone(e, "hand", 0, "T004"))
    assert _in_zone(e, "hand", 0, "T004")
    assert not _in_zone(e, "bz", 0, "T004")
