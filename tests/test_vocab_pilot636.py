"""第636弾 battle_win_cost_reference_mana（「バトルに勝った時、負けたクリーチャーの
コストと同じ枚数まで、山札の上からマナゾーンに置いてもよい」）の語彙パイロット。

T1561 帝哲人型（自然・コスト5・パワー5000・ジュラシック・コマンド・ドラゴン・
ハイパー・Zラッシュ）。dm26ex3-071 の partial はハイパー面の battle_win 句だけを
欠くが、ついでに partial 内の死んだ event: battle 誘発（「自分のドラゴンが
バトルする時」のパワー2倍）も battle_start の2誘発に書き換える。
- 「自分のドラゴンがバトルする時」は battle_start で表す（第635弾と同じく
  event: battle は不発）。攻撃側は subject: {owner: you, filter: {race_has:
  ドラゴン}}＋select {ref: subject}（＝event.subject＝攻撃者）、防御側は
  opponent: {owner: you, filter: {race_has: ドラゴン}}＋select
  {ref: event.opponent}（＝防御者）。効果は modify double_power: true。
- battle_win の新能力は when {event: battle_win, subject: self}＋if {hyper: true}
  ＋may [move {select: {zone: deck, owner: you, from_top: {cost_of:
  event.opponent}}, to: mana, reason: put}]。battle_win レコードは subject＝
  勝者・opponent＝敗者を持つ（combat.py）。from_top の式は eval_expr で評価
  される。move は from_top＋count 無しで上から N 枚すべてを動かす確立形
  （dm18-136／dm22rp2-045 の山札→マナ型）。「〜まで」は may の yes/no と
  from_top の上限で表す。
- ハイパーモードは Zラッシュで解放する。シールドが離れるとその時点で bz にいる
  Zラッシュ持ち全員の hyper 旗が立つ（events.py）。旗は自分の次のターンのはじめに
  解けるため（第157弾）、バトルと同じ自ターン中にシールドを割って解放するのが筋。
  対照試験（解放なし）では battle_win の if: {hyper: true} が不成立で may が出ない。
- マッハファイターは partial の形のまま（move→bz の誘発で allow attack_creature
  other {tapped: false} を付与。召喚酔いの特例は combat.py の第445弾の分岐が
  担い、出たターンでもクリーチャーへの攻撃選択肢が出る。dm22rp1-071 等の確立形）。

試験用カード: T001（自然・コスト2・パワー2000＝単色の山札役／相手役／盾割り役）、
T030（光/水・コスト2・パワー2000＝多色の山札役）、T1023（闇/火・コスト4・
パワー4000・能力なしのドラゴン＝「他の自分のドラゴン」役）、T1139（自然・
コスト5・パワー6000・能力なし＝強さ判定の相手役）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = __import__("pathlib").Path(__file__).resolve().parent.parent

TABLES = load_tables()

MACH_EFFECT = [
    {"op": "modify", "select": {"ref": "self"},
     "mod": {"allow": [{"action": "attack_creature",
                        "other": {"tapped": False}}]},
     "duration": "end_of_turn"},
]

DRAGON_ATK_EFFECT = [
    {"op": "modify", "select": {"ref": "subject"},
     "mod": {"double_power": True}, "duration": "end_of_turn"},
]

DRAGON_DEF_EFFECT = [
    {"op": "modify", "select": {"ref": "event.opponent"},
     "mod": {"double_power": True}, "duration": "end_of_turn"},
]

BATTLE_WIN_EFFECT = [
    {"op": "may",
     "body": [{"op": "move",
               "select": {"zone": "deck", "owner": "you",
                          "from_top": {"cost_of": "event.opponent"}},
               "to": "mana", "reason": "put"}]},
]

FORM_1561 = {
    "id": "T1561", "name": "帝哲人型",
    "types": ["creature"], "civs": ["nature"],
    "cost": 5, "power": 5000,
    "races": ["ジュラシック・コマンド・ドラゴン"], "mana": 1,
    "hyper": True,
    "text": ("マッハファイター（このクリーチャーは、出たターンの間、タップまたはアンタップしているクリーチャーを攻撃できる）\n"
             "自分のドラゴンがバトルする時、このターン、そのクリーチャーのパワーを２倍にする。\n"
             "Zラッシュ（シールドが離れたら、次の自分のターンのはじめまで、このクリーチャーのハイパーモードを解放する）"),
    "keywords": ["z_rush"],
    "abilities": [
        {"kind": "static", "affects": "self", "mod": {"power": 3000},
         "if": {"hyper": True}},
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": MACH_EFFECT},
        {"kind": "trigger",
         "when": {"event": "battle_start",
                  "subject": {"owner": "you",
                              "filter": {"race_has": "ドラゴン"}}},
         "effect": DRAGON_ATK_EFFECT},
        {"kind": "trigger",
         "when": {"event": "battle_start",
                  "opponent": {"owner": "you",
                               "filter": {"race_has": "ドラゴン"}}},
         "effect": DRAGON_DEF_EFFECT},
        {"kind": "static", "affects": "self",
         "mod": {"grant": ["double_breaker"]}, "if": {"hyper": True}},
        {"kind": "trigger",
         "when": {"event": "battle_win", "subject": "self"},
         "if": {"hyper": True},
         "effect": BATTLE_WIN_EFFECT},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot636_parse_and_skeleton():
    d = find(PROTO, "T1561")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1561
    parse_card(d, TABLES)


def test_pilot636_form_matches_json_schema():
    import copy
    import json
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads((ROOT / "data" / "schema" / "card.schema.json").read_text())
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_1561)))
    assert not errs, [str(e)[:200] for e in errs]


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _drive(rules, my_bz, opp, deck, mode):
    """T1561 のバトルを回す汎用ドライバ。mode は次のいずれか。
    - self_double: 自ターン2に T1561 で相手を攻撃（自分のドラゴン＝自身の2倍）
    - other_double: 自ターン2に T1023 で相手を攻撃（他の自分のドラゴンの2倍）
    - defender: 自ターン1に T1561 でプレイヤーを攻撃してタップさせ、相手ターン1に
      相手が T1561 を攻撃（防御側の2倍）
    - mana_hyper: 自ターン2にまず T001 でプレイヤーを攻撃してシールドを割り
      Zラッシュでハイパーを解放し、次に T1561 で相手 T001 を攻撃してバトルに勝ち、
      may に yes（マナへ2枚）
    - mana_no_hyper: mana_hyper の対照。T001 で盾割りせず T1561 で直接攻撃し、
      ハイパー無しでバトルに勝つ（may は出ない）
    戻り値は (e, info) で、info は saw_yesno / power_at_may / hyper_at_may を持つ。"""
    e = setup(rules,
              {"bz": my_bz, "deck": deck, "shield": ["T001"] * 5},
              {"bz": [opp], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    t1561 = next(c for c in e.zlist("bz", 0)
                 if e.s.cards[c].defn == "T1561")
    info = {"saw_yesno": False, "power_at_may": None, "hyper_at_may": None}
    phase = 0  # 0: 自ターン1 / 1: 相手ターン1 / 2: 自ターン2
    a_done = False  # mana_hyper で T001 の盾割り攻撃を済ませた
    attacked = False  # T1561（または T1023）のバトルになる攻撃に回答済み
    for _ in range(300):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        if mode in ("self_double", "other_double", "defender"):
            if attacked and (opp in _defns(e, "graveyard", 1)
                             or "T1561" in _defns(e, "graveyard", 0)
                             or "T1023" in _defns(e, "graveyard", 0)):
                return e, info
        elif mode == "mana_hyper":
            if len(e.zlist("mana", 0)) >= 2:
                return e, info
        elif mode == "mana_no_hyper":
            if attacked and e.s.turn >= 4:
                return e, info
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "yes_no":
            info["saw_yesno"] = True
            info["power_at_may"] = e.chars_ro(t1561)["power"]
            info["hyper_at_may"] = e.is_hyper(t1561)
            e.answer([keys.index("yes")] if "yes" in keys else [0])
        elif kind == "attack" and d["player"] == 0:
            if phase == 0 and mode == "defender":
                assert "attack:T1561:player" in keys, keys
                e.answer([keys.index("attack:T1561:player")])
                phase = 1
            elif phase == 0:
                assert "pass" in keys, keys
                e.answer([keys.index("pass")])
                phase = 1
            elif phase == 2 and mode == "mana_hyper" and not a_done \
                    and not attacked:
                assert "attack:T001:player" in keys, keys
                e.answer([keys.index("attack:T001:player")])
                a_done = True
            elif phase == 2 and mode == "mana_hyper" and not attacked:
                assert "attack:T1561:T001" in keys, keys
                e.answer([keys.index("attack:T1561:T001")])
                attacked = True
            elif phase == 2 and mode == "other_double" and not attacked:
                assert "attack:T1023:T1139" in keys, keys
                e.answer([keys.index("attack:T1023:T1139")])
                attacked = True
            elif phase == 2 and not attacked:
                assert f"attack:T1561:{opp}" in keys, keys
                e.answer([keys.index(f"attack:T1561:{opp}")])
                attacked = True
            else:
                e.answer([keys.index("pass")] if "pass" in keys
                         else list(range(d["min"])))
        elif kind == "attack" and d["player"] == 1:
            if mode == "defender":
                assert f"attack:{opp}:T1561" in keys, keys
                e.answer([keys.index(f"attack:{opp}:T1561")])
                phase = 2
                attacked = True
            else:
                assert f"attack:{opp}:player" in keys, keys
                e.answer([keys.index(f"attack:{opp}:player")])
                phase = 2
        elif kind == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif kind == "choose_shields":
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("バトルの解決を確認できなかった")


def test_pilot636_dragon_double_self(rules):
    """自分のドラゴン（自身）が攻撃する時、パワーが2倍になる。T1561（5000→10000）は
    T1139（6000）に勝つ。ハイパーは付いていない（相手ターン1の盾割りで解放された
    旗は自ターン2のはじめに解けている）。"""
    e, _ = _drive(rules, ["T1561"], "T1139", ["T001"] * 3, "self_double")
    assert "T1139" in _defns(e, "graveyard", 1)
    assert "T1561" in _defns(e, "bz", 0)


def test_pilot636_dragon_double_other(rules):
    """他の自分のドラゴンが攻撃する時も、そのドラゴンのパワーが2倍になる。T1023
    （4000→8000）は T1139（6000）に勝つ。T1561 自身は攻撃しない。"""
    e, _ = _drive(rules, ["T1561", "T1023"], "T1139", ["T001"] * 3,
                  "other_double")
    assert "T1139" in _defns(e, "graveyard", 1)
    assert "T1023" in _defns(e, "bz", 0)
    assert "T1561" in _defns(e, "bz", 0)


def test_pilot636_dragon_double_defender(rules):
    """自分のドラゴンが攻撃される時も、パワーが2倍になる。T1561 は自ターン1の
    プレイヤー攻撃でタップされており、相手 T1139 の攻撃を受ける。2倍（ハイパー
    込みで 8000→16000）で T1139 を破壊する。"""
    e, _ = _drive(rules, ["T1561"], "T1139", ["T001"] * 3, "defender")
    assert "T1139" in _defns(e, "graveyard", 1)
    assert "T1561" in _defns(e, "bz", 0)


def test_pilot636_battle_win_mana_with_hyper(rules):
    """ハイパー解放あり: 自ターン2に T001 でシールドを割って Zラッシュで解放し、
    T1561 で相手 T001 に勝つ。may が出て yes で、山札の上2枚（T001 のコスト2）が
    マナゾーンへ行く。may 時点のパワーは 16000（ハイパー 8000 の2倍）。"""
    e, info = _drive(rules, ["T1561", "T001"], "T001",
                     ["T001", "T030", "T001"], "mana_hyper")
    assert info["saw_yesno"]
    assert info["hyper_at_may"] is True
    assert info["power_at_may"] == 16000
    assert sorted(_defns(e, "mana", 0)) == ["T001", "T030"]
    assert "T001" in _defns(e, "graveyard", 1)
    assert "T1561" in _defns(e, "bz", 0)


def test_pilot636_battle_win_mana_without_hyper(rules):
    """ハイパー解放なし（対照）: 盾割りをせず T1561 で直接攻撃して勝っても、may は
    出ず、マナは増えない。山札の上2枚は動かない。"""
    e, info = _drive(rules, ["T1561", "T001"], "T001",
                     ["T001", "T030", "T001"], "mana_no_hyper")
    assert not info["saw_yesno"]
    assert len(e.zlist("mana", 0)) == 0
    assert _defns(e, "deck", 0)[:2] == ["T030", "T001"]
    assert "T001" in _defns(e, "graveyard", 1)
    assert "T1561" in _defns(e, "bz", 0)
