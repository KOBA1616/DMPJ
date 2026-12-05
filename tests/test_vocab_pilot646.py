"""語彙パイロット第646弾: destroy_replaces_to_mana
（《鎧亜の咆哮キリュー・ジルヴェス》の出た時「そのターン、自分
のクリーチャーすべてに『スピードアタッカー』と『スレイヤー』を
与える。そのターン中、それらのクリーチャーが破壊される時、墓地
に置くかわりに自分のマナゾーンに置く」、pure 1件）。

新規語彙なし。既存部品の組み合わせで完結する。
- キーワード付与＋破壊置換の付与は、dm22-023 フラッシュ・
  アーマーと同型の modify（select: 全自クリーチャー、mod:
  {grant: [...], gain: [置換能力]}、duration: end_of_turn）。
  置換は kind: replace（when: move to: graveyard reason:
  destroy subject: self、instead: move {ref: self} to: mana
  reason: put。dm10-035 の確立形）。modify の mod は grant
  と gain を併せ持てる（defs.py の mod 検証は両方を独立に
  見る）。
- 置換の発生源は _replacement の走査対象（bz トップ）にある
  付与先クリーチャー自身で、gained replace は abilities() が
  CE から負の添字で返す（第240弾）。duration: end_of_turn の
  CE はターン終了で消えるため、付与はそのターンのみ。
- T1571 キリュー型: dmex08-021 と同形。踏み台は T001（試験用
  ダミー、自然・コスト2・パワー2000）と T143（試験用超巨獣、
  火・コスト5・パワー14000、相手のバトル相手役。攻撃対象に
  するにはタップしている必要があるため setup 後に tapped を
  立てる＝第640弾の確立形）。マナは T053（闇）×2＋T143（火）
  ×2＋T002（自然）×1＝5枚で、コスト5・3文明の支払いは1通り
  しかないため pay_mana 決定自体が出ない（ask の仕様）。
- バトルで負けた側のスレイヤーは勝者を破壊する（combat.py
  の slay。敗者の置換とは別窓で解決する）。
- 付与は出たターンのみ（duration: end_of_turn）なので、破壊
  の観測は T1571 が出たターン1のうちに行うこと。相手ターン
  （ターン2）のバトルでは既に切れている。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1571 = ("このクリーチャーがバトルゾーンに出た時、そのターン、"
             "自分のクリーチャーすべてに「スピードアタッカー」と"
             "「スレイヤー」を与える。そのターン中、それらのクリー"
             "チャーが破壊される時、墓地に置くかわりに自分のマナ"
             "ゾーンに置く。")

FORM_1571 = {
    "id": "T1571", "name": "T1571 キリュー型",
    "types": ["creature"], "civs": ["darkness", "fire", "nature"],
    "cost": 5, "power": 1000, "races": ["ロスト・クルセイダー"],
    "mana": 1, "text": TEXT_1571,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "modify",
              "select": {"zone": "bz", "owner": "you",
                         "filter": {"types": ["creature"]},
                         "count": "all"},
              "mod": {
                  "grant": ["speed_attacker", "slayer"],
                  "gain": [
                      {"kind": "replace",
                       "when": {"event": "move", "to": "graveyard",
                                "reason": "destroy", "subject": "self"},
                       "instead": [
                           {"op": "move", "select": {"ref": "self"},
                            "to": "mana", "reason": "put"},
                       ]},
                  ],
              },
              "duration": "end_of_turn"},
         ]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot646_parse_and_skeleton():
    d = find(PROTO, "T1571")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1571
    parse_card(d, TABLES)


def test_pilot646_form_matches_json_schema():
    import copy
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_1571)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot646_invalid_forms():
    bad = copy.deepcopy(FORM_1571)
    bad["abilities"][0]["effect"][0]["duration"] = "forever"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _in_zone(e, zone, player, defn):
    # bz は共有ゾーンのため owner で絞る（第640弾と同型）
    if zone == "bz":
        return any(e.s.cards[c].defn == defn
                   and e.s.cards[c].owner == player
                   for c in e.zlist(zone, player))
    return any(e.s.cards[c].defn == defn
               for c in e.zlist(zone, player))


def _defns(e, zone, p):
    if zone == "bz":
        return [e.s.cards[c].defn for c in e.zlist(zone, p)
                if e.s.cards[c].owner == p]
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _setup(rules, opp_tapped=()):
    e = setup(rules,
              {"hand": ["T1571"],
               "mana": ["T053", "T053", "T143", "T143", "T002"],
               "bz": ["T001"], "shield": ["T001"] * 5},
              {"bz": ["T143"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    for defn in opp_tapped:
        e.s.cards[_bz_cid(e, 1, defn)].tapped = True
    return e


def test_pilot646_grant_slayer_and_replace_to_mana(rules):
    """出た時: T001・T1571 が speed_attacker＋slayer を得る。
    T1571 は出たターンに攻撃でき、T001 はタップされた T143 を
    攻撃して負ける。T001 は破壊されるが墓地へ行かずマナへ行き、
    スレイヤーで T143 が墓地へ行く。付与はそのターンのものなの
    で、破壊は T1571 が出たターン1に起こす（相手ターンでは既に
    切れている）。"""
    e = _setup(rules, opp_tapped=["T143"])
    played = False
    checked_grant = False
    attacked_t1571 = False
    attacked_t001 = False
    for _ in range(600):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "attack" and d["player"] == 0 and e.s.turn == 1 \
                and not checked_grant:
            # CIP 解決後の付与を確認（出た時誘発の解決済み）
            for defn in ("T001", "T1571"):
                kws = e.chars_ro(_bz_cid(e, 0, defn))["keywords"]
                assert "speed_attacker" in kws, (defn, kws)
                assert "slayer" in kws, (defn, kws)
            checked_grant = True
        if kind == "main" and d["player"] == 0:
            if "play:T1571" in keys:
                e.answer([keys.index("play:T1571")])
                played = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "attack" and d["player"] == 0:
            if e.s.turn == 1 and "attack:T001:T143" in keys \
                    and not attacked_t001:
                e.answer([keys.index("attack:T001:T143")])
                attacked_t001 = True
            elif e.s.turn == 1 and "attack:T1571:player" in keys \
                    and not attacked_t1571:
                # 出たターンの攻撃＝speed_attacker の証明
                e.answer([keys.index("attack:T1571:player")])
                attacked_t1571 = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "choose_replacement":
            e.answer([0])
        elif kind == "choose_shields":
            e.answer(list(range(d.get("min", 0))))
        elif kind == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if _in_zone(e, "mana", 0, "T001") \
                and _in_zone(e, "graveyard", 1, "T143"):
            break
    assert played
    assert checked_grant
    assert attacked_t1571 and attacked_t001
    assert _in_zone(e, "mana", 0, "T001"), _defns(e, "mana", 0)
    assert not _in_zone(e, "graveyard", 0, "T001")
    assert _in_zone(e, "graveyard", 1, "T143"), _defns(e, "graveyard", 1)
    assert not _in_zone(e, "bz", 1, "T143")
    assert _in_zone(e, "bz", 0, "T1571")


def test_pilot646_no_grant_without_cip(rules):
    """対照: T1571 を出さなければ付与は無く、出たターンの攻撃も
    できない（T001 は setup 配置のため攻撃できる）。"""
    e = _setup(rules)
    for _ in range(600):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "attack" and d["player"] == 0 and e.s.turn == 1:
            assert "attack:T1571:player" not in keys
            assert "attack:T001:player" in keys
            kws = e.chars_ro(_bz_cid(e, 0, "T001"))["keywords"]
            assert "speed_attacker" not in kws
            assert "slayer" not in kws
            break
        if kind == "main" and d["player"] == 0:
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "choose_shields":
            e.answer(list(range(d.get("min", 0))))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))


def test_pilot646_grant_expires_next_turn(rules):
    """対照: ターンが変わると付与は消える。T1571 が出たターンに
    プレイヤーを攻撃してタップし、相手ターンに T143 が攻撃する
    と、T1571 は置換されず墓地へ行く（スレイヤーも無いので
    T143 は残る）。"""
    e = _setup(rules)
    played = False
    checked_expired = False
    attacked_t1571 = False
    for _ in range(600):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if e.s.turn == 2 and not checked_expired:
            kws = e.chars_ro(_bz_cid(e, 0, "T1571"))["keywords"]
            assert "speed_attacker" not in kws, kws
            assert "slayer" not in kws, kws
            checked_expired = True
        if kind == "main" and d["player"] == 0:
            if "play:T1571" in keys:
                e.answer([keys.index("play:T1571")])
                played = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "attack" and d["player"] == 0:
            if e.s.turn == 1 and "attack:T1571:player" in keys \
                    and not attacked_t1571:
                e.answer([keys.index("attack:T1571:player")])
                attacked_t1571 = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "attack" and d["player"] == 1:
            if e.s.turn == 2 and "attack:T143:T1571" in keys:
                e.answer([keys.index("attack:T143:T1571")])
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "choose_replacement":
            e.answer([0])
        elif kind == "choose_shields":
            e.answer(list(range(d.get("min", 0))))
        elif kind == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if _in_zone(e, "graveyard", 0, "T1571"):
            break
    assert played
    assert checked_expired
    assert attacked_t1571
    assert _in_zone(e, "graveyard", 0, "T1571"), _defns(e, "graveyard", 0)
    assert not _in_zone(e, "mana", 0, "T1571")
    assert _in_zone(e, "bz", 1, "T143")
