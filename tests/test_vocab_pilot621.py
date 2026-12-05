"""語彙パイロット第621弾: replace_named_source_destroy_power_limit
（《ボルシャック・大和・ドラゴン》「《ボルメテウス・武者・ドラゴン》の
能力によって、相手のパワー6000以下のクリーチャーを１体破壊する時、
かわりに相手のパワー12000以下のクリーチャーを１体破壊する」、
pure 2件。対象は 26-s002 とツインパクト dmbd16-001）。
なお 26-s002 は非正準の旧刷りで、正準 dmx22b-074
（canon_id が dmx22b-074）の aliases に畳み込まれるため
別途登録しない。実カードテストは正準 dmx22b-074 で行う。

新規語彙は無し。既存の語彙の組み合わせで表す。
- 置換は kind: replace（when.cause で発生源を指定する第246弾の形）。
  when: {event: move, from: bz, to: graveyard, reason: destroy,
         subject: {owner: opp, filter: {types: [creature],
         power_le: 6000}},
         cause: {by: you, kind: ability,
                 name_has: ボルメテウス・武者・ドラゴン}}
  instead: [destroy {zone: bz, owner: opp,
             filter: {types: [creature], power_le: 12000}, count: 1}]
  「相手の」は置換元の破壊対象が相手のクリーチャーであることで、
  cause.by: you はその破壊が自分の能力によること。相手の
  ボルメテウスが自分のクリーチャーを破壊する場合は「相手の
  クリーチャー」ではないので置換しない（原文の読みどおり）。
  instead の破壊の cause は置換能力自身（大和）になるので、
  自分自身に再帰しない。
- 「攻撃中、墓地の火1枚につき+1000」は power_when（第246弾の
  dm23ex1-020「開眼」と同形。when: attacking はバトルをしていない
  攻撃中も含む。core.py _power_when / combat.py:212）。
- 踏み台: dmex01-026《ボルメテウス・武者・ドラゴン》（実カード。
  攻撃時誘発でシールド1枚を墓地に置いたら相手のパワー6000以下を
  1体破壊）、T1005（試験用ボルメテウス・剣誠・ドラゴン。攻撃時
  誘発で相手のパワー6000以下を1体破壊。名前は「ボルメテウス・
  武者・ドラゴン」を含まないので置換の対照になる）、T001
  （パワー2000＝置換元の破壊対象）、T1225（パワー9000＝6000の
  対象外・12000の対象内）、T914（火のバニラ＝墓地の火カウント用）。
- T1546 大和型: 26-s002 と同形。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1546 = ("スピードアタッカー（このクリーチャーは召喚酔いしない）\n"
             "攻撃中、このクリーチャーのパワーは、自分の墓地にある火のカード１枚につき+1000される。\n"
             "Ｗ・ブレイカー\n"
             "《ボルメテウス・武者・ドラゴン》の能力によって、相手のパワー6000以下のクリーチャーを１体破壊する時、かわりに相手のパワー12000以下のクリーチャーを１体破壊する。")

FORM_1546 = {
    "id": "T1546", "name": "T1546 大和型",
    "types": ["creature"], "civs": ["fire"],
    "cost": 6, "power": 6000, "races": ["アーマード・ドラゴン"],
    "mana": 1, "text": TEXT_1546,
    "abilities": [
        {"kind": "static",
         "affects": "self",
         "mod": {"power_when": {
             "amount": 1000, "when": "attacking",
             "count": {"zone": "graveyard", "owner": "you",
                       "filter": {"civs": ["fire"]}}}}},
        {"kind": "replace",
         "when": {"event": "move", "from": "bz", "to": "graveyard",
                  "reason": "destroy",
                  "subject": {"owner": "opp",
                              "filter": {"types": ["creature"],
                                         "power_le": 6000}},
                  "cause": {"by": "you", "kind": "ability",
                            "name_has": "ボルメテウス・武者・ドラゴン"}},
         "instead": [
             {"op": "destroy",
              "select": {"zone": "bz", "owner": "opp",
                         "filter": {"types": ["creature"],
                                    "power_le": 12000},
                         "count": 1}}]},
    ],
    "keywords": ["speed_attacker", "double_breaker"],
}

BOLMETEUS = "dmex01-026"
YAMATO = "T1546"


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot621_parse_and_skeleton():
    d = find(PROTO, "T1546")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1546
    parse_card(d, TABLES)


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _drive_attack(e, attack_key, picks, max_steps=500):
    """attack_key で攻撃し、choose_cards は picks の defn 順に選ぶ。
    相手の charge 決定まで進める。"""
    attacked = False
    picks = list(picks)
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if attacked and d["kind"] == "charge" and d["player"] == 1:
            return
        if d["kind"] == "attack" and d["player"] == 0 \
                and not attacked and attack_key in keys:
            e.answer([keys.index(attack_key)])
            attacked = True
        elif d["kind"] == "yes_no":
            e.answer([keys.index("yes")])
        elif d["kind"] == "pay_mana":
            e.answer([0])
        elif d["kind"] == "choose_cards" and picks:
            pick = picks.pop(0)
            idx = [i for i, o in enumerate(d["options"])
                   if o.get("cid") is not None
                   and e.s.cards[o["cid"]].defn == pick]
            assert idx, f"{pick} が候補に無い"
            e.answer(idx[:1])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("相手の charge 決定に到達しなかった")


def _attack_setup(rules, p0_bz, p1_bz, p0_extra=None, p1_extra=None):
    p0 = {"bz": p0_bz, "shield": ["T001"] * 5}
    p1 = {"bz": p1_bz, "shield": ["T001"] * 5}
    if p0_extra:
        p0.update(p0_extra)
    if p1_extra:
        p1.update(p1_extra)
    e = setup(rules, p0, p1, filler="T001", deck_size=20)
    for c in e.bz_tops(0):
        e.s.cards[c].entered_turn = -1
    return e


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def test_pilot621_replace_redirects_to_12000(rules):
    """ボルメテウスの破壊は置換され、パワー9000の
    T1225 がかわりに破壊される。元の対象 T001 は残る。"""
    e = _attack_setup(rules, [YAMATO, BOLMETEUS], ["T001", "T1225"])
    # 選択は2回だけ。破壊の対象選択は候補が T001 1体だけ
    # なので自動で決まる。置換後の破壊で T1225 を選ぶ。
    _drive_attack(e, f"attack:{BOLMETEUS}:player",
                  ["T001", "T1225"])
    assert "T001" in _defns(e, "bz", 1)
    assert "T1225" in _defns(e, "graveyard", 1)
    assert "T001" not in _defns(e, "graveyard", 1)


def test_pilot621_no_replace_without_yamato(rules):
    """対照: 大和がいなければボルメテウスの破壊は
    そのまま T001 に落ち、T1225 は残る。"""
    e = _attack_setup(rules, [BOLMETEUS], ["T001", "T1225"])
    # シールド選択1回だけ。破壊の対象は候補1体で自動。
    _drive_attack(e, f"attack:{BOLMETEUS}:player",
                  ["T001"])
    assert "T001" in _defns(e, "graveyard", 1)
    assert "T1225" in _defns(e, "bz", 1)


def test_pilot621_no_replace_for_other_source(rules):
    """対照: 名前に《ボルメテウス・武者・ドラゴン》を
    含まない T1005 の破壊では置換しない。T1005 の
    may には yes で答える。"""
    e = _attack_setup(rules, [YAMATO, "T1005"], ["T001", "T1225"])
    # may に yes。破壊の対象は候補1体で自動。
    _drive_attack(e, "attack:T1005:player", [])
    assert "T001" in _defns(e, "graveyard", 1)
    assert "T1225" in _defns(e, "bz", 1)


def _power_while_attacking(rules, n_fire):
    e = _attack_setup(rules, [YAMATO], ["T001"],
                      p0_extra={"graveyard": ["T914"] * n_fire})
    d = e.advance()
    assert d is not None and d["kind"] == "attack", d
    keys = [o["key"] for o in d["options"]]
    assert f"attack:{YAMATO}:player" in keys
    e.answer([keys.index(f"attack:{YAMATO}:player")])
    # 攻撃宣言は次の advance で処理される。相手にブロッカーが
    # いないので次はシールド選択（W・ブレイカーで2枚）。
    # その時点で power_when が乗り、攻撃中のパワーが読める。
    d = e.advance()
    assert d is not None and d["kind"] in ("block", "choose_shields"), d
    return e.chars_ro(_bz_cid(e, 0, YAMATO))["power"]


def test_pilot621_power_when_attacking(rules):
    """攻撃中、墓地の火2枚でパワー 6000+2000=8000。"""
    assert _power_while_attacking(rules, 2) == 8000


def test_pilot621_power_when_no_fire(rules):
    """対照: 墓地に火が無ければパワー 6000 のまま。"""
    assert _power_while_attacking(rules, 0) == 6000
