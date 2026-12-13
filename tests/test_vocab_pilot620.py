"""語彙パイロット第620弾: abilities_cannot_be_used
（《タリスマン・リザード》「誰も、自分自身の
クリーチャーの能力を使うことはできない」、pure 1件）。

新規語彙は deny のアクション use_ability 1件
（data/rules/permissions.yaml、default: true）。
「能力を使う」は誘発・起動・宣言・サイレント・
[P] を指す。常在型・置換効果・state は「使う」
ものではないので対象外（第620弾の設計判断。
置換効果は総合ルール上も常在型能力に分類される）。
- T1545 タリスマン型: dm11-015 と同形。常在型
  {affects: {zone: bz, owner: any, filter:
  {types: [creature]}}, mod: {deny: [use_ability]}}
  が場の全クリーチャーに及ぶ。「自分自身の」は
  両プレイヤー分の和集合なので owner: any が
  そのまま対応する。
- ゲートは core.abilities() の末尾（第620弾）。
  kind が trigger / activate / declare / silent /
  partner の能力だけを permits(cid, "use_ability")
  で絞る。常在型は絞らないので、タリスマン自身の
  常在型が自分の deny で消える自己矛盾は起きない
  （このことは「抑制が働く」テスト自体が証明する）。
  得た能力（mod.gain・ダイナモ・超魂X）も同じ列
  で絞る。場を離れたカードの誘発（lki 経路）は
  abilities() を通らないため対象外（場のクリーチャー
  だけが「クリーチャー」である読みどおり）。
- 踏み台: T009（出た時ミル1の誘発）、T110
  （タップして1ドローの起動型）、T001（バニラ）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.base.workspace import load_rules  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1545 = "誰も、自分自身のクリーチャーの能力を使うことはできない。"

FORM_1545 = {
    "id": "T1545", "name": "T1545 タリスマン型",
    "types": ["creature"], "civs": ["fire"],
    "cost": 4, "power": 3000, "races": ["メルト・ウォリアー"],
    "mana": 1, "text": TEXT_1545,
    "abilities": [
        {"kind": "static",
         "affects": {"zone": "bz", "owner": "any",
                     "filter": {"types": ["creature"]}},
         "mod": {"deny": ["use_ability"]}}],
}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def test_pilot620_parse_and_skeleton():
    d = find(PROTO, "T1545")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1545
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _drive_enter(e, play_key, max_steps=400):
    """play_key のクリーチャーを手札から出し、
    相手の charge 決定まで進める。"""
    played = False
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if played and d["kind"] == "charge" and d["player"] == 1:
            return
        if d["kind"] == "main" and d["player"] == 0 \
                and not played and play_key in keys:
            e.answer([keys.index(play_key)])
            played = True
        elif d["kind"] == "yes_no":
            e.answer([keys.index("no")])
        elif d["kind"] == "pay_mana":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("相手の charge 決定に到達しなかった")


def test_pilot620_trigger_suppressed_own(rules):
    """自分のタリスマンがいる間、自分のクリーチャー
    の誘発は使えない。T009 を出しても相手の山札は
    削れない。deny が T009 の chars に届いている
    ことと、タリスマン自身の常在型が残っていること
    も直接確認する。"""
    e = setup(rules,
              {"bz": ["T1545"], "hand": ["T009"],
               "mana": ["T009"],  # 水マナが要る（T009 は水）
               "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    assert len(e.zlist("deck", 1)) == 20
    _drive_enter(e, "play:T009")
    # 相手の charge 決定までに相手は1枚ドローするので
    # 19（ミルされていなければ）。対照は18になる。
    assert len(e.zlist("deck", 1)) == 19
    assert "T009" in _defns(e, "bz", 0)
    assert "use_ability" in e.chars_ro(_bz_cid(e, 0, "T009"))["deny"]
    assert e.abilities(_bz_cid(e, 0, "T1545"), "static")


def test_pilot620_trigger_suppressed_opp(rules):
    """相手のタリスマンがいる間も、自分のクリーチャー
    の誘発は使えない（owner: any の両面）。"""
    e = setup(rules,
              {"hand": ["T009"], "mana": ["T009"],  # 水マナが要る
               "shield": ["T001"] * 5},
              {"bz": ["T1545", "T001"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _drive_enter(e, "play:T009")
    assert len(e.zlist("deck", 1)) == 19
    assert "T009" in _defns(e, "bz", 0)


def test_pilot620_trigger_fires_without_talisman(rules):
    """対照: タリスマンがいなければ T009 の誘発は
    普通にミルする。"""
    e = setup(rules,
              {"hand": ["T009"], "mana": ["T009"],  # 水マナが要る
               "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _drive_enter(e, "play:T009")
    assert len(e.zlist("deck", 1)) == 18


def _attack_keys(e, p0_bz):
    """攻撃決定まで進め、その選択肢キーを返す。
    手札が無い配置では charge / main は飛ばされる。"""
    e2 = e
    for c in e2.bz_tops(0):
        e2.s.cards[c].entered_turn = -1
    d = e2.advance()
    assert d is not None and d["kind"] == "attack", d
    return [o["key"] for o in d["options"]]


def test_pilot620_activate_suppressed(rules):
    """タリスマンがいる間、起動型能力は選択肢に出ない。
    攻撃自体はできる（deny は能力の使用だけ）。"""
    e = setup(rules,
              {"bz": ["T1545", "T110"]},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    keys = _attack_keys(e, ["T1545", "T110"])
    assert "activate:T110:0" not in keys
    assert "attack:T110:player" in keys


def test_pilot620_activate_offered_without_talisman(rules):
    """対照: タリスマンがいなければ起動型能力は
    選択肢に出る。"""
    e = setup(rules,
              {"bz": ["T110"]},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    keys = _attack_keys(e, ["T110"])
    assert "activate:T110:0" in keys
