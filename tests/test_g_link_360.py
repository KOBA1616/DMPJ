"""中央G・リンク360（dmx15-002 名も無き神人類）。

keywords [center_g_link, g_link_360] の二重付けで表し、手順は h_g_link の
360 分岐が持つ: 自分または自分の他のゴッド（種族に「ゴッド」を含む）が出るたび、
(1) 名前を選び直して追加名（Card.extra_name）を上書き、(2) 自分のゴッド1体から
カード1枚のリンクを強制で外す、(3) 好きな数のリンク可能なカードとリンクする。

裁定の固定・逸脱（カード notes にも明記）:
- 「リンク可能なカード」は G・リンク持ち（位置型・名前指定型・360）なら条件不問で全部
- 選ぶ名前の候補は原文の任意の名前ではなく両デッキのクリーチャー名に限る
  （choose_name の既存慣行）
- 複数360・同時出場の処理順は固定順で割り切る
- 360合流時は、いずれかタップしていれば全員タップに寄せる（通常リンクには波及しない）

名前照合は名前集合（印刷名＋add_names＋追加名）で見る。duplicate_name /
names_of は add_names でも効かない範囲なので現行維持（印刷名のみ）。
"""
import json
import pathlib

import pytest
import yaml
from conftest import setup

from dmsim.base.workspace import load_rules
from dmsim.cards.defs import card_yaml_files, load_tables, parse_card
from dmsim.engine.rustcore import _is_plain
from tests._conv_cache import find

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REJECTS = ROOT / "data" / "cards" / "raw" / "rejects.jsonl"
SCHEMA = ROOT / "data" / "schema" / "card.schema.json"

SYNTHETIC = """
cards:
  - id: XG00
    name: 試験360神
    types: [creature]
    civs: [zero]
    cost: 2
    power: 3000
    races: [ゴッド・ノヴァ]
    mana: 1
    text: 中央G・リンク360
    keywords: [center_g_link, g_link_360]
  - id: XG01
    name: 試験360神乙
    types: [creature]
    civs: [zero]
    cost: 2
    power: 3000
    races: [ゴッド・ノヴァ]
    mana: 1
    text: 中央G・リンク360
    keywords: [center_g_link, g_link_360]
  - id: XG02
    name: 試験左神
    types: [creature]
    civs: [zero]
    cost: 2
    power: 2000
    races: [ゴッド]
    mana: 1
    text: 左G・リンク
    keywords: [left_g_link]
  - id: XG03
    name: 試験中央神
    types: [creature]
    civs: [zero]
    cost: 2
    power: 2000
    races: [ゴッド]
    mana: 1
    text: 中央G・リンク
    keywords: [center_g_link]
  - id: XG04
    name: 試験右神
    types: [creature]
    civs: [zero]
    cost: 2
    power: 2000
    races: [ゴッド]
    mana: 1
    text: 右G・リンク
    keywords: [right_g_link]
  - id: XG05
    name: 試験素神
    types: [creature]
    civs: [zero]
    cost: 2
    power: 2000
    races: [ゴッド]
    mana: 1
    text: ''
  - id: XG06
    name: 試験名指神
    types: [creature]
    civs: [zero]
    cost: 2
    power: 2000
    races: [ゴッド]
    mana: 1
    text: G・リンク《試験対象神》の右横
    link_to:
    - {name: 試験対象神, pos: right}
  - id: XG07
    name: 試験対象神
    types: [creature]
    civs: [zero]
    cost: 2
    power: 1000
    races: [ゴッド]
    mana: 1
    text: ''
  - id: XG08
    name: 試験別名獣
    types: [creature]
    civs: [zero]
    cost: 2
    power: 1000
    races: [テスト]
    mana: 1
    text: ''
  - id: XG09
    name: 試験左神乙
    types: [creature]
    civs: [zero]
    cost: 2
    power: 2000
    races: [ゴッド]
    mana: 1
    text: 左G・リンク
    keywords: [left_g_link]
  - id: XG11
    name: 試験帰還呪文
    types: [spell]
    civs: [zero]
    cost: 1
    mana: 1
    text: 自分のクリーチャーを1体、持ち主の手札に戻す。
    spell:
    - op: move
      select: {zone: bz, owner: you, count: 1, filter: {types: [creature]}}
      to: hand
      reason: put
  - id: XG13
    name: 試験成立神
    types: [creature]
    civs: [zero]
    cost: 2
    power: 2000
    races: [ゴッド]
    mana: 1
    text: 右G・リンク。このクリーチャーがゴッドとリンクした時、カードを1枚引く。
    keywords: [right_g_link]
    abilities:
    - kind: trigger
      when: {event: link_established, subject: self}
      effect:
      - op: draw
        count: 1
  - id: XG14
    name: 試験左神丙
    types: [creature]
    civs: [zero]
    cost: 2
    power: 2000
    races: [ゴッド]
    mana: 1
    text: 左G・リンク。このクリーチャーはタップしてバトルゾーンに出る。
    keywords: [left_g_link, enters_tapped]
  - id: XG20
    name: 試験マナ獣
    types: [creature]
    civs: [zero]
    cost: 1
    power: 1000
    races: [テスト]
    mana: 1
    text: ''
"""


@pytest.fixture(scope="module")
def lr(tmp_path_factory):
    real = find(str(CONV), "dmx15-002")
    assert real is not None
    synth = yaml.safe_load(SYNTHETIC)["cards"]
    p = tmp_path_factory.mktemp("g_link_360") / "xg_cards.yaml"
    p.write_text(yaml.safe_dump({"cards": [real] + synth}, allow_unicode=True),
                 encoding="utf-8")
    return load_rules(card_yaml_files() + [p])


def _cid(e, defn, player=0, zone="bz"):
    return next(c for c in e.zlist(zone, player)
                if e.s.cards[c].defn == defn and e.s.cards[c].controller == player)


def _defns(e, cids):
    return sorted(e.s.cards[c].defn for c in cids)


def _setup(lr, hand=(), bz=(), deck=(), mana=14):
    return setup(lr, {"hand": list(hand), "mana": ["XG20"] * mana,
                      "bz": list(bz), "deck": list(deck)},
                 {}, filler="XG20")


def _drive(e, plays, names=(), unlinks=(), links=(), cards=(), limit=400):
    """plays: 実行する defn の列。names: choose_name で選ぶ名前の列。
    unlinks: choose_unlink で選ぶ defn の列。links: choose_link_target ごとの
    選ぶ defn のリストの列（空リストは360では0枚、通常手順では pass）。
    cards: choose_cards で選ぶ defn の列（マナ支払い等は既定で先頭から）。
    実行が終わって自分のメイン／攻撃に戻ったら止め、決定の記録を返す。"""
    plays, names, unlinks, links, cards = (list(plays), list(names), list(unlinks),
                                           [list(x) for x in links], list(cards))
    decisions = []
    for _ in range(limit):
        d = e.advance()
        assert d is not None, "game ended while driving"
        decisions.append(d)
        keys = [o["key"] for o in d["options"]]
        if not plays and ((d["kind"] in ("main", "attack") and d.get("player") == 0)
                          or (d["kind"] == "charge" and d.get("player") == 1)):
            return decisions   # 自分のメインに戻った／ターンが相手へ渡った時点で止める（アンタップ前）
        if d["kind"] == "main" and d.get("player") == 0 and plays:
            hit = [i for i, k in enumerate(keys) if k.startswith(f"play:{plays[0]}")]
            assert hit, f"play:{plays[0]} not in {keys}"
            e.answer([hit[0]])
            plays.pop(0)
        elif d["kind"] == "choose_name":
            assert names, f"unexpected choose_name: {[o.get('name') for o in d['options']]}"
            want = names.pop(0)
            opts = [o.get("name") for o in d["options"]]
            assert want in opts, f"{want} not in {opts}"
            e.answer([opts.index(want)])
        elif d["kind"] == "choose_unlink":
            if "done" in keys and not unlinks:
                e.answer([keys.index("done")])
            else:
                assert unlinks, f"unexpected choose_unlink: {keys}"
                want = unlinks.pop(0)
                hit = [i for i, k in enumerate(keys) if want in k]
                assert hit, f"{want} not in {keys}"
                e.answer([hit[0]])
        elif d["kind"] == "choose_link_target":
            assert links, f"unexpected choose_link_target: {keys}"
            want = links.pop(0)
            if not want and "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                idx = []
                for w in want:
                    hit = [i for i, k in enumerate(keys) if w in k]
                    assert hit, f"{w} not in {keys}"
                    idx.append(hit[0])
                e.answer(idx)
        elif d["kind"] == "choose_cards" and cards:
            want = cards.pop(0)
            hit = [i for i, k in enumerate(keys) if want in k]
            assert hit, f"{want} not in {keys}"
            e.answer([hit[0]])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("did not settle")


def _kinds(decisions, kind):
    return [d for d in decisions if d["kind"] == kind]


# --- データ形・語彙 -------------------------------------------------------

def test_real_card_registered(lr):
    card = find(str(CONV), "dmx15-002")
    assert card is not None
    assert card["name"] == "名も無き神人類"
    assert card["types"] == ["creature"]
    assert card["civs"] == ["zero"]
    assert card["cost"] == 7 and card["power"] == 3000 and card["mana"] == 1
    assert card["races"] == ["ゴッド・ノヴァ"]
    assert set(card["keywords"]) == {"center_g_link", "g_link_360"}
    assert not card.get("abilities")
    assert not (card.get("source") or {}).get("unsupported")
    parse_card(card, load_tables())
    rejects = [json.loads(x) for x in REJECTS.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert "dmx15-002" not in {r["id"] for r in rejects}
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    assert "g_link_360" in json.dumps(schema)
    # ゴッド入りデッキは現状も Python 経路（リンク系キーワードは plain でない）
    assert _is_plain(lr.cards["dmx15-002"]) is False
    assert _is_plain(lr.cards["XG00"]) is False
    assert _is_plain(lr.cards["XG02"]) is False


def test_extra_name_state_field(lr):
    e = _setup(lr, bz=["XG00"])
    c = _cid(e, "XG00")
    assert e.s.cards[c].extra_name == ""
    assert '"extra_name":""' in e.s.to_json()   # digest の対象（全局で digest が変わる）
    e.s.mut_card(c).extra_name = "試験対象神"
    clone = e.s.clone()
    assert clone.cards[c].extra_name == "試験対象神"
    assert clone.digest() == e.s.digest()


# --- 360手順 --------------------------------------------------------------

def test_self_entry_name_forced_unlink_and_big_link(lr):
    """自身出場: 名前選択・強制リンク外し1枚・4枚以上のグループとリンク。"""
    e = _setup(lr, hand=["XG00"], bz=["XG02", "XG03", "XG04", "XG06", "XG09", "XG13"],
               deck=["XG07"])
    for dfn in ("XG02", "XG03", "XG04", "XG06"):
        e.s.cards[_cid(e, dfn)].link = 901
    hand_before = len(e.zlist("hand", 0))
    dec = _drive(e, ["XG00"], names=["試験対象神"], unlinks=["XG06"],
                 links=[["XG03", "XG06", "XG09", "XG13"]])
    god = _cid(e, "XG00")
    assert e.s.cards[god].extra_name == "試験対象神"
    assert set(e.chars_ro(god)["names"]) >= {"試験360神", "試験対象神"}
    members = e.link_members(god)
    assert _defns(e, members) == ["XG00", "XG02", "XG03", "XG04", "XG06", "XG09", "XG13"]
    assert len(e.bz_tops(0)) == 1
    # 強制リンク外しは1回だけ・done なし。リンク先選択も360の1回だけ（通常手順はガードで終了）
    un = _kinds(dec, "choose_unlink")
    assert len(un) == 1 and "done" not in [o["key"] for o in un[0]["options"]]
    assert len(_kinds(dec, "choose_link_target")) == 1
    # link_established が成立グループ全員に出る（XG13 のドロー）
    assert len(e.zlist("hand", 0)) == hand_before   # XG00 を出して1枚ドロー


def test_other_god_entry_triggers_including_unlinkable(lr):
    """他ゴッド（リンク不可ゴッド含む）出場で発動。リンク済みグループが無ければ
    リンク外しは飛ばす。ゴッドでないクリーチャーの出場では発動しない。"""
    e = _setup(lr, hand=["XG05", "XG08"], bz=["XG00", "XG02"], deck=["XG07"])
    dec = _drive(e, ["XG05", "XG08"], names=["試験対象神"], links=[["XG02"]])
    god, plain, beast = _cid(e, "XG00"), _cid(e, "XG05"), _cid(e, "XG08")
    assert e.s.cards[god].extra_name == "試験対象神"
    assert _defns(e, e.link_members(god)) == ["XG00", "XG02"]
    assert e.s.cards[plain].link == 0        # リンク不可ゴッド自身はリンクしない
    assert e.s.cards[beast].link == 0
    assert len(_kinds(dec, "choose_name")) == 1   # XG08（非ゴッド）では発動しない
    assert _kinds(dec, "choose_unlink") == []     # 候補ゼロならリンク外しを飛ばす


def test_rename_overwrites_old_name(lr):
    """名前付け替えで旧名が消える（特性・フィルタ base 経路とも）。"""
    e = _setup(lr, hand=["XG05", "XG00"], bz=["XG00"], deck=["XG07", "XG08"])
    god = _cid(e, "XG00")
    e.s.mut_card(god).extra_name = "試験別名獣"
    assert "試験別名獣" in e.chars_ro(god)["names"]
    _drive(e, ["XG05"], names=["試験対象神"], links=[])
    assert e.s.cards[god].extra_name == "試験対象神"
    assert e.chars_ro(god)["names"] == ["試験360神", "試験対象神"]
    assert e.filter_match(god, {"name": "試験対象神"})
    assert not e.filter_match(god, {"name": "試験別名獣"})
    assert e.filter_match(god, {"name": "試験対象神"}, base=True)
    assert not e.filter_match(god, {"name": "試験別名獣"}, base=True)
    # 同定義の別個体（手札の XG00）にテンプレートキャッシュ経由で汚染しない
    hand_god = _cid(e, "XG00", zone="hand")
    assert e.chars_ro(hand_god)["names"] == ["試験360神"]


def test_leave_and_reenter_resets_extra_name(lr):
    """離脱で追加名が消え、再出場で選び直す。"""
    e = _setup(lr, hand=["XG11"], bz=["XG00"], deck=["XG07", "XG08"])
    god = _cid(e, "XG00")
    e.s.mut_card(god).extra_name = "試験別名獣"
    _drive(e, ["XG11"], cards=["XG00"])
    assert e.s.cards[god].zone == "hand"
    assert e.s.cards[god].extra_name == ""
    dec = _drive(e, ["XG00"], names=["試験対象神"], links=[])
    assert len(_kinds(dec, "choose_name")) == 1
    assert e.s.cards[god].extra_name == "試験対象神"


def test_name_spec_god_links_via_chosen_name(lr):
    """選んだ名前で名前指定ゴッドがリンクできる（通常手順の名前集合照合）。"""
    e = _setup(lr, hand=["XG00", "XG06"], deck=["XG07"])
    _drive(e, ["XG00"], names=["試験対象神"], links=[])
    god = _cid(e, "XG00")
    named = _cid(e, "XG06", zone="hand")
    assert e.filter_match(named, {"linkable_with_bz_god": True}, env={"you": 0})
    dec = _drive(e, ["XG06"], names=["試験対象神"], links=[[], ["XG00"]])
    named = _cid(e, "XG06")
    assert e.s.cards[named].link and e.s.cards[named].link == e.s.cards[god].link
    # 360で0枚を選び、通常の名前指定手順でリンクした
    assert len(_kinds(dec, "choose_link_target")) == 2
    assert e.filter_match(named, {"linked_with_names": ["試験対象神"]})
    assert e.filter_match(named, {"linked_with_names": ["試験360神"]})
    assert not e.filter_match(named, {"linked_with_names": ["試験別名獣"]})


def test_two_groups_merge(lr):
    """2グループ合流: 選んだ各グループ全員の gid が360の gid に書き換わる。"""
    e = _setup(lr, hand=["XG05"], bz=["XG00", "XG02", "XG03", "XG04", "XG09"],
               deck=["XG07"])
    for dfn in ("XG02", "XG03"):
        e.s.cards[_cid(e, dfn)].link = 901
    for dfn in ("XG04", "XG09"):
        e.s.cards[_cid(e, dfn)].link = 902
    _drive(e, ["XG05"], names=["試験対象神"], unlinks=["XG02"],
           links=[["XG03", "XG09"]])
    god = _cid(e, "XG00")
    assert _defns(e, e.link_members(god)) == ["XG00", "XG03", "XG04", "XG09"]
    assert e.s.cards[_cid(e, "XG02")].link == 0   # 外した1枚は合流していない
    assert e.s.cards[_cid(e, "XG05")].link == 0


def test_unlink_one_from_four_group(lr):
    """4枚グループから離脱1枚を選択（候補は4枚・done なし・強制）。"""
    e = _setup(lr, hand=["XG05"], bz=["XG00", "XG02", "XG03", "XG04", "XG06"],
               deck=["XG07"])
    for dfn in ("XG02", "XG03", "XG04", "XG06"):
        e.s.cards[_cid(e, dfn)].link = 901
    dec = _drive(e, ["XG05"], names=["試験対象神"], unlinks=["XG04"], links=[[]])
    un = _kinds(dec, "choose_unlink")
    assert len(un) == 1
    keys = [o["key"] for o in un[0]["options"]]
    assert len(keys) == 4 and "done" not in keys
    assert e.s.cards[_cid(e, "XG04")].link == 0
    rest = [_cid(e, d) for d in ("XG02", "XG03", "XG06")]
    assert len({e.s.cards[c].link for c in rest}) == 1 and e.s.cards[rest[0]].link
    assert e.s.cards[_cid(e, "XG00")].link == 0   # 0枚選択ならリンクしない


def test_multiple_360(lr):
    """複数360: 全員分の手順が固定順（bz の並び）で走る。代表でないメンバーも含む。"""
    e = _setup(lr, hand=["XG05"], bz=["XG00", "XG01", "XG02"], deck=["XG07", "XG08"])
    dec = _drive(e, ["XG05"], names=["試験対象神", "試験別名獣"],
                 links=[[], ["XG02"]])
    assert len(_kinds(dec, "choose_name")) == 2
    assert e.s.cards[_cid(e, "XG00")].extra_name == "試験対象神"
    assert e.s.cards[_cid(e, "XG01")].extra_name == "試験別名獣"
    assert _defns(e, e.link_members(_cid(e, "XG01"))) == ["XG01", "XG02"]
    assert e.s.cards[_cid(e, "XG00")].link == 0


def test_non_rep_360_member_still_triggers(lr):
    """代表でないメンバーである360も、他ゴッド出場で手順が走る。"""
    e = _setup(lr, hand=["XG05"], bz=["XG03", "XG00"], deck=["XG07"])
    for dfn in ("XG03", "XG00"):
        e.s.cards[_cid(e, dfn)].link = 901
    assert e.link_rep(_cid(e, "XG00")) == _cid(e, "XG03")   # 代表は別中央
    dec = _drive(e, ["XG05"], names=["試験対象神"], unlinks=["XG03"], links=[[]])
    assert len(_kinds(dec, "choose_name")) == 1
    assert e.s.cards[_cid(e, "XG00")].extra_name == "試験対象神"
    # 代表（別中央）の特性にも追加名が見える（リンク統合の名前和集合）
    e.s.cards[_cid(e, "XG03")].link = e.s.cards[_cid(e, "XG00")].link or 901
    e.s.cards[_cid(e, "XG00")].link = 901
    assert "試験対象神" in e.chars_ro(_cid(e, "XG03"))["names"]


def test_tap_sync_on_360_merge(lr):
    """タップ同期: 合流時にいずれかタップなら全員タップに寄せる。"""
    e = _setup(lr, hand=["XG14"], bz=["XG00", "XG03"], deck=["XG07"])
    _drive(e, ["XG14"], names=["試験対象神"], links=[["XG03", "XG14"]])
    members = e.link_members(_cid(e, "XG00"))
    assert _defns(e, members) == ["XG00", "XG03", "XG14"]
    assert all(e.s.cards[m].tapped for m in members)   # XG14 はタップして出た


def test_guard_entering_god_already_linked_by_360(lr):
    """出場ゴッドが360手順でリンク済みなら、通常手順は分裂せず終了する。"""
    e = _setup(lr, hand=["XG02"], bz=["XG00", "XG04"], deck=["XG07"])
    dec = _drive(e, ["XG02"], names=["試験対象神"], links=[["XG02"]])
    assert len(_kinds(dec, "choose_link_target")) == 1   # 通常の左手順は出ない
    assert _kinds(dec, "choose_unlink") == []
    assert _defns(e, e.link_members(_cid(e, "XG00"))) == ["XG00", "XG02"]
    assert e.s.cards[_cid(e, "XG04")].link == 0


def test_normal_link_names_union_and_no_tap_sync(lr):
    """通常リンクでも名前は和集合になる（回帰）。タップ同期は360合流時のみ。"""
    e = _setup(lr, hand=["XG14"], bz=["XG03"])
    _drive(e, ["XG14"], links=[["XG03"]])
    center, left = _cid(e, "XG03"), _cid(e, "XG14")
    assert e.s.cards[center].link == e.s.cards[left].link != 0
    assert set(e.chars_ro(center)["names"]) == {"試験中央神", "試験左神丙"}
    assert e.s.cards[left].tapped and not e.s.cards[center].tapped
