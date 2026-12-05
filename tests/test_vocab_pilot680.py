# -*- coding: utf-8 -*-
"""第680弾: same_race_grant — 同じ種族を持つ自分のクリーチャーは
「スレイヤー」を得る＋リンク時の W・ブレイカー。

形: 新語彙なし。確立形の組み合わせのみ。
- 同じ種族の付与は static の affects フィルタ
  {races: {races_of: self}}（races は積集合 semantics。第619弾の select
  フィルタでの同形を static の affects へ転用。_subject_match が式値を
  照合時に評価し、env の self は付与元を指す）。
- リンク時の W・ブレイカーは affects: self＋if {cmp: [link_count: self,
  >=, 2]}＋mod {breaks: 2}（dm35-045 の確立形）。
- G・リンクは partial の keywords [left_g_link]（dm25-018 の
  right_g_link と対）。名前指定の link_to は使わない（第197弾の
  link_to は複数名指定の時に使う）。

テスト上の注意:
- スレイヤーの確認は負けバトルで取る。自分の小さいクリーチャーが相手の
  大きいクリーチャー（T1613・パワー10000）に攻撃して負け、相手も墓地へ
  行けばスレイヤー。相手が残れば付与されていない。攻撃先はタップした
  クリーチャーだけなので、T1613 は setup 直後に tapped=True にする
  （自分のターン1のうちに攻撃するため、相手ターン開始のアンタップ前に
  済ませる）。
- リンクの手順は第197弾のドライバ（main で召喚→choose_link_target で
  相手を選ぶ）。マナは闇の T082×4（ゴートは闇・コスト4）。
- リンクしたゴートの攻撃はターン3で行う（召喚したターン1は召喚酔い）。
  W・ブレイカーで相手のシールドは 5→3。ブレイクのシールド移動は
  choose_shields の回答直後には反映されず、停止点はターン4の決定に
  なるため、相手の手札はターン2ドロー1＋ブレイク2＋ターン4ドロー1の
  4枚になる（第660弾の留保）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_T1620 = {
    "id": "T1620", "name": "封神ゴート型",
    "types": ["creature"], "civs": ["darkness"],
    "cost": 4, "power": 3000, "mana": 1,
    "races": ["グランド・デビル", "ゴッド"],
    "text": ("このクリーチャーと同じ種族を持つ自分のクリーチャーは「スレイヤー」を得る。\n"
             "G・リンク《闘神タウロス》の左横(バトルゾーンに自分の指定ゴッドがあれば、このカードをリンクしてもよい。リンクしたゴッドは、各ゴッドの特性〔パワーや能力〕を持つ１体のクリーチャーとなる。バトルゾーンを離れる時は、どちらか１枚を選ぶ)\n"
             "このクリーチャーは、リンクしている時「W・ブレイカー」を得る。"),
    "keywords": ["left_g_link"],
    "abilities": [
        {"kind": "static",
         "affects": {"zone": "bz", "owner": "you",
                     "filter": {"races": {"races_of": "self"}}},
         "mod": {"grant": ["slayer"]}},
        {"kind": "static",
         "affects": "self",
         "if": {"cmp": [{"link_count": "self"}, ">=", 2]},
         "mod": {"breaks": 2}},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _cid(e, defn, player=0):
    return next(c for c in e.zlist("bz", player)
                if e.s.cards[c].defn == defn)


def _drive(e, stop, summons=None, link_targets=None, attack_with=None,
           attack_key=None, attacker=0, limit=800):
    """汎用ドライバ（第197弾のリンク対応＋第263弾の形）。"""
    summons = list(summons or [])
    link_targets = dict(link_targets or {})
    current = None
    seen_link = []
    for _ in range(limit):
        d = e.advance()
        assert d is not None, "game ended"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "main" and d.get("player") == 0 and summons:
            want = f"play:{summons[0]}"
            if want in keys:
                e.answer([keys.index(want)])
                current = summons.pop(0)
                if stop(e):
                    return seen_link
                continue
        if kind == "choose_link_target":
            seen_link.append(list(keys))
            tgt = link_targets.get(current)
            if tgt is not None and any(tgt in k for k in keys):
                e.answer([next(i for i, k in enumerate(keys) if tgt in k)])
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
            if stop(e):
                return seen_link
            continue
        if kind == "attack" and attack_with is not None and e.s.active == attacker:
            prefix = attack_key or f"attack:{attack_with}:"
            hit = next((i for i, k in enumerate(keys) if k.startswith(prefix)), None)
            if hit is not None:
                e.answer([hit])
                if stop(e):
                    return seen_link
                continue
        if kind == "block":
            if "no_block" in keys:
                e.answer([keys.index("no_block")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif kind == "pay_mana":
            e.answer(list(range(d["min"])))
        elif kind == "yes_no":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop(e):
            return seen_link
    raise AssertionError("limit reached")


def test_pilot680_parse():
    t = parse_card(FORM_T1620, TABLES)
    # left_g_link は abilities: [] のため static は追加されない。
    assert [a["kind"] for a in t.abilities] == ["static", "static"]
    assert t.abilities[0]["mod"] == {"grant": ["slayer"]}
    assert t.abilities[0]["affects"]["filter"] == {"races": {"races_of": "self"}}
    assert t.abilities[1]["mod"] == {"breaks": 2}
    assert t.abilities[1]["if"] == {"cmp": [{"link_count": "self"}, ">=", 2]}
    assert "left_g_link" in t.keywords


def test_pilot680_form_matches_json_schema():
    import json
    from pathlib import Path

    import jsonschema
    schema = json.loads((Path("data") / "schema" / "card.schema.json").read_text())
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(FORM_T1620))
    assert errs == [], [e.message for e in errs]


def test_pilot680_invalid():
    # grant できるのは既知のキーワードだけ。
    bad = copy.deepcopy(FORM_T1620)
    bad["abilities"][0]["mod"] = {"grant": ["no_such_keyword"]}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def test_pilot680_slayer_self(rules):
    """ゴート自身も同じ種族を持つためスレイヤーを得る。負けバトルで相手も死ぬ。"""
    e = setup(rules, {"bz": ["T1620"]}, {"bz": ["T1613"]})
    wall = _cid(e, "T1613", 1)
    e.s.cards[wall].tapped = True
    _drive(e, lambda e: any(e.s.cards[c].defn == "T1613"
                            for c in e.zlist("graveyard", 1)),
           attack_with="T1620", attack_key="attack:T1620:T1613")
    assert any(e.s.cards[c].defn == "T1620"
               for c in e.zlist("graveyard", 0))  # ゴートは負けて墓地へ
    assert any(e.s.cards[c].defn == "T1613"
               for c in e.zlist("graveyard", 1))  # 勝ったはずの相手も墓地へ


def test_pilot680_slayer_same_race_other(rules):
    """ゴッドを共有する他の自分のクリーチャーもスレイヤーを得る。"""
    e = setup(rules, {"bz": ["T1620", "T1621"]}, {"bz": ["T1613"]})
    wall = _cid(e, "T1613", 1)
    e.s.cards[wall].tapped = True
    _drive(e, lambda e: any(e.s.cards[c].defn == "T1613"
                            for c in e.zlist("graveyard", 1)),
           attack_with="T1621", attack_key="attack:T1621:T1613")
    assert any(e.s.cards[c].defn == "T1621"
               for c in e.zlist("graveyard", 0))
    assert any(e.s.cards[c].defn == "T1613"
               for c in e.zlist("graveyard", 1))
    # ゴートは場に残る。
    assert any(e.s.cards[c].defn == "T1620" for c in e.zlist("bz", 0))


def test_pilot680_no_slayer_other_race(rules):
    """種族を共有しないクリーチャーはスレイヤーを得ない。相手は生き残る。"""
    e = setup(rules, {"bz": ["T1620", "T1622"]}, {"bz": ["T1613"]})
    wall = _cid(e, "T1613", 1)
    e.s.cards[wall].tapped = True
    _drive(e, lambda e: any(e.s.cards[c].defn == "T1622"
                            for c in e.zlist("graveyard", 0)),
           attack_with="T1622", attack_key="attack:T1622:T1613")
    assert any(e.s.cards[c].defn == "T1622"
               for c in e.zlist("graveyard", 0))
    assert any(e.s.cards[c].defn == "T1613"
               for c in e.zlist("bz", 1))  # 相手は生き残る


def test_pilot680_link(rules):
    """召喚時にタウロス型とリンクし、パワーが合算され breaks が 2 になる。"""
    e = setup(rules, {"hand": ["T1620"], "mana": ["T082"] * 4, "bz": ["T1621"]},
              {})
    seen = _drive(e, lambda e: any(e.s.cards[c].defn == "T1620" and e.s.cards[c].link
                                   for c in e.zlist("bz", 0)),
                  summons=["T1620"], link_targets={"T1620": "T1621"})
    assert seen, "choose_link_target never appeared"
    goat, bull = _cid(e, "T1620"), _cid(e, "T1621")
    assert e.s.cards[goat].link and e.s.cards[goat].link == e.s.cards[bull].link
    assert sorted(e.s.cards[m].defn for m in e.link_members(goat)) == ["T1620", "T1621"]
    assert e.chars_ro(e.link_rep(goat))["power"] == 8000  # 3000 + 5000
    assert e.chars_ro(goat)["breaks"] == 2


def test_pilot680_no_partner_no_link(rules):
    """リンク先がいなければリンク手順は出ず、breaks は 1 のまま。"""
    e = setup(rules, {"hand": ["T1620"], "mana": ["T082"] * 4}, {})
    seen = _drive(e, lambda e: any(e.s.cards[c].defn == "T1620"
                                   for c in e.zlist("bz", 0)),
                  summons=["T1620"], link_targets={})
    assert seen == []
    goat = _cid(e, "T1620")
    assert e.s.cards[goat].link == 0
    assert e.chars_ro(goat)["breaks"] == 1


def test_pilot680_linked_w_breaker(rules):
    """リンクしたゴートの攻撃で相手のシールドが2枚ブレイクする。"""
    e = setup(rules, {"hand": ["T1620"], "mana": ["T082"] * 4, "bz": ["T1621"]},
              {})
    _drive(e, lambda e: len(e.zlist("shield", 1)) == 3,
           summons=["T1620"], link_targets={"T1620": "T1621"},
           attack_with="T1620", attack_key="attack:T1620:player")
    assert len(e.zlist("shield", 1)) == 3
    # 相手の手札4枚はターン2開始ドロー1＋ブレイク2＋停止点までに混ざった
    # ターン4開始ドロー1（第660弾の留保。ブレイクのシールド移動は
    # choose_shields の回答直後には反映されず、次ターンの決定で止まる）。
    assert len(e.zlist("hand", 1)) == 4
    assert any(e.s.cards[c].defn == "T1620" for c in e.zlist("bz", 0))
