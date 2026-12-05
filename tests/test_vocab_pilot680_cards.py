# -*- coding: utf-8 -*-
"""第680弾の実カード側: dm25-011《封神ゴート》。

登録形 == 提出形の照合（FORM_001）と、実カードでの実挙動（同じ種族への
スレイヤー付与／リンク時の W・ブレイカー）。リンク相手は実カードの
dm25-018《闘神タウロス》（登録済み）を使う。タウロスの攻撃時誘発は
本テストの局面では発火しない（攻撃しない／ゴートの攻撃は cards 側では
行わない）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

FORM_001 = {
    "id": "dm25-011", "name": "封神ゴート",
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
    "source": {"official": "dm25-011", "review": "pending"},
}


def _cid(e, defn, player=0):
    return next(c for c in e.zlist("bz", player)
                if e.s.cards[c].defn == defn)


def _drive(e, stop, summons=None, link_targets=None, attack_with=None,
           attack_key=None, attacker=0, limit=800):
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


def test_pilot680_cards_parse():
    from dmsim.cards.defs import load_tables, parse_card
    assert parse_card(FORM_001, load_tables()) is not None


def test_pilot680_cards_slayer_same_race():
    rules = full_rules()
    e = setup(rules, {"bz": ["dm25-011", "T1621"]}, {"bz": ["T1613"]})
    wall = _cid(e, "T1613", 1)
    e.s.cards[wall].tapped = True
    _drive(e, lambda e: any(e.s.cards[c].defn == "T1613"
                            for c in e.zlist("graveyard", 1)),
           attack_with="T1621", attack_key="attack:T1621:T1613")
    assert any(e.s.cards[c].defn == "T1613"
               for c in e.zlist("graveyard", 1))
    assert any(e.s.cards[c].defn == "dm25-011" for c in e.zlist("bz", 0))


def test_pilot680_cards_link_with_taurus():
    rules = full_rules()
    e = setup(rules, {"hand": ["dm25-011"], "mana": ["T082"] * 4,
                      "bz": ["dm25-018"]}, {})
    seen = _drive(e, lambda e: any(e.s.cards[c].defn == "dm25-011"
                                   and e.s.cards[c].link
                                   for c in e.zlist("bz", 0)),
                  summons=["dm25-011"], link_targets={"dm25-011": "dm25-018"})
    assert seen, "choose_link_target never appeared"
    goat, bull = _cid(e, "dm25-011"), _cid(e, "dm25-018")
    assert e.s.cards[goat].link and e.s.cards[goat].link == e.s.cards[bull].link
    assert e.chars_ro(e.link_rep(goat))["power"] == 8000  # 3000 + 5000
    assert e.chars_ro(goat)["breaks"] == 2
