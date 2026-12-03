"""語彙パイロット第482弾: exclude_ref
（「それ以外の」を selector の exclude で受ける、
pure 3件全件）— ドリフト（selector の exclude
〔C1 U35〕＋アバレチェーン〔第28弾〕＋
crossed 置換の確立形）。

gap 名 exclude_ref は古い記録で、部品はすべて
確立済み:
- selector の **exclude**（C1 U35）: ゾーン経路の
  候補（filter 適用後）から、exclude が指す
  カードをすべて引く。除外部は通常のセレクタ
  として再帰検証される（defs）。{ref: 変数} /
  {ref: event.subject} / {ref: crossed} の
  いずれの参照でも使える。
- アバレチェーンは第28弾の確立形: trigger
  {first_time: true, when: {event: attack,
  subject: {owner: you, filter: {types:
  [creature]}}}}（登録済み dmex13-s04 等）。
- マッハファイターはキーワードではなく、出た時
  modify {mod: {allow: [{action: attack_creature,
  other: {tapped: false}}]}, duration:
  end_of_turn}（登録済み dm22rp1-071 /
  dmex13-s04 の先例）。
- クロスギアの「これをクロスしたクリーチャー」は
  subject: crossed / affects: crossed /
  {ref: crossed} の確立参照（第170弾。
  登録済み dm14-028 は subject: crossed の誘発）。
  身代わり破壊は replace {optional: true,
  instead: [move {select: {..., exclude:
  {ref: crossed}}, to: graveyard,
  reason: destroy}]}（destroy op の move
  正規化形）。
第379弾では「exclude は参照（変数）除外であり
常在の発生源除外とは形が違う」「アバレチェーン
等の重い他条項が残る」として見送られたが、
exclude の除外部は任意のセレクタでよく
（{ref: crossed} も通常セレクタとして検証を
通る）、アバレチェーン・マッハファイターとも
確立形があるため、3件とも単一の確立形に落ちる。

対象は pure 3件全件:
- dmex14-s04 世界獣龍 テライグニス・アクアエル
  （proto T1319 型、alias 無し）
- dmex14-027 遅丸の鎖 アチョーボア
  （proto T1320 型、alias 無し）
- dm30-014 影武者 ソウル・ブリンガー
  （proto T1321 型、alias 無し。partial 骨格
  〔static affects: crossed の power +2000〕に
  replace を補完）
対象 id は real.yaml / real_akashic.yaml /
real_vocab.yaml / real_zone.yaml / proto.yaml /
converted.yaml のいずれにも未登録（選定段階
で実測）。

センサス（rejects 1,813件）: pure 1,667件 /
multi 128件 / 空 gaps 18件。

注意: conftest を import すると DMSIM_SKIP_CONVERTED
が復活するので scenario.build を直接使う
（第319弾以降の作法）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_rules, load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import proto_card  # noqa: E402

TABLES = load_tables()

_ABARE_WHEN = {"event": "attack",
               "subject": {"owner": "you",
                           "filter": {"types": ["creature"]}}}

FORM_TERA = {
    "id": "dmex14-s04", "name": "世界獣龍 テライグニス・アクアエル",
    "types": ["creature"],
    "civs": ["light", "nature"],
    "cost": 7, "power": 7000,
    "races": ["ビーストフォーク・ドラゴン", "暴拳王国"],
    "mana": 1,
    "text": ("マッハファイター（このクリーチャーは、バトルゾーンに"
             "出たターンの間、タップまたはアンタップしている"
             "クリーチャーを攻撃できる）\n"
             "W・ブレイカー\n"
             "このクリーチャーがバトルゾーンに出た時、自分の"
             "クリーチャーを１体選び、それ以外のクリーチャーを"
             "すべてタップしてもよい。\n"
             "アバレチェーン：自分のクリーチャーが攻撃する時、"
             "それがこのターン最初の攻撃なら、それ以外の自分の"
             "クリーチャーを１体選ぶ。その選んだクリーチャーを"
             "アンタップし、このターン、そのパワーを+7000し、"
             "「パワード・ブレイカー」を与える。"),
    "keywords": ["double_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [{"op": "modify", "select": {"ref": "self"},
                     "mod": {"allow": [{"action": "attack_creature",
                                        "other": {"tapped": False}}]},
                     "duration": "end_of_turn"}]},
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [{"op": "may", "body": [
             {"op": "choose",
              "select": {"zone": "bz", "owner": "you",
                         "filter": {"types": ["creature"]},
                         "count": 1},
              "as": "keep"},
             {"op": "tap",
              "select": {"zone": "bz", "owner": "any",
                         "filter": {"types": ["creature"]},
                         "exclude": {"ref": "keep"},
                         "count": "all"}}]}]},
        {"kind": "trigger", "first_time": True,
         "when": copy.deepcopy(_ABARE_WHEN),
         "effect": [
             {"op": "choose",
              "select": {"zone": "bz", "owner": "you",
                         "filter": {"types": ["creature"]},
                         "exclude": {"ref": "event.subject"},
                         "count": 1},
              "as": "c"},
             {"op": "untap", "select": {"ref": "c"}},
             {"op": "modify", "select": {"ref": "c"},
              "mod": {"power": 7000, "grant": ["powered_breaker"]},
              "duration": "end_of_turn"}]}]}

FORM_ACHO = {
    "id": "dmex14-027", "name": "遅丸の鎖 アチョーボア",
    "types": ["creature"],
    "civs": ["light", "nature"],
    "cost": 3, "power": 3000,
    "races": ["ビーストフォーク", "暴拳王国"],
    "mana": 1,
    "text": ("ブロッカー（このクリーチャーをタップして、相手"
             "クリーチャーの攻撃先をこのクリーチャーに変更しても"
             "よい）\n"
             "アバレチェーン：自分のクリーチャーが攻撃する時、"
             "それがこのターン最初の攻撃なら、それ以外の自分の"
             "クリーチャーを１体、マナゾーンに置いてもよい。"
             "そうしたら、相手は自身のクリーチャーを１体選び、"
             "マナゾーンに置く。"),
    "keywords": ["blocker"],
    "abilities": [
        {"kind": "trigger", "first_time": True,
         "when": copy.deepcopy(_ABARE_WHEN),
         "effect": [{"op": "may", "body": [
             {"op": "move",
              "select": {"zone": "bz", "owner": "you",
                         "filter": {"types": ["creature"]},
                         "exclude": {"ref": "event.subject"},
                         "count": 1},
              "to": "mana", "reason": "put"},
             {"op": "move",
              "select": {"zone": "bz", "owner": "opp",
                         "filter": {"types": ["creature"]},
                         "count": 1, "chooser": "opp"},
              "to": "mana", "reason": "put"}]}]}]}

FORM_SOUL = {
    "id": "dm30-014", "name": "影武者 ソウル・ブリンガー",
    "types": ["cross_gear"],
    "civs": ["darkness"],
    "cost": 2,
    "races": ["サムライ"],
    "mana": 1,
    "text": ("クロスギア : このカードをバトルゾーンに置く。"
             "クリーチャーにクロスするには、このカードのコストを"
             "もう一度支払う。そのクリーチャーがバトルゾーンを"
             "離れても、このカードはバトルゾーンに残る。\n"
             "これをクロスしたクリーチャーのパワーは+2000される。\n"
             "これをクロスしたクリーチャーが破壊される時、かわりに"
             "自分の他のクリーチャーを１体破壊してもよい。"),
    "abilities": [
        {"kind": "static", "affects": "crossed",
         "mod": {"power": 2000}},
        {"kind": "replace", "optional": True,
         "when": {"event": "move", "from": "bz", "to": "graveyard",
                  "reason": "destroy", "subject": "crossed"},
         "instead": [
             {"op": "move",
              "select": {"zone": "bz", "owner": "you",
                         "filter": {"types": ["creature"]},
                         "exclude": {"ref": "crossed"},
                         "count": 1},
              "to": "graveyard", "reason": "destroy"}]}]}

FORMS = {"dmex14-s04": FORM_TERA,
         "dmex14-027": FORM_ACHO,
         "dm30-014": FORM_SOUL}
PROTO_OF = {"dmex14-s04": "T1319",
            "dmex14-027": "T1320",
            "dm30-014": "T1321"}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def _defns(e, zone, p=0):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _cid(e, zone, defn, p=0):
    return next(c for c in e.zlist(zone, p)
                if e.s.cards[c].defn == defn
                and e.s.cards[c].controller == p)


# ---------- parse / validation ----------

def test_pilot482_proto_parse(rules):
    for tid, form in FORMS.items():
        c = proto_card(PROTO_OF[tid])
        for k in ("name", "types", "civs", "cost", "power", "races",
                  "mana", "text", "keywords", "abilities"):
            if k in form:
                assert c[k] == form[k], (PROTO_OF[tid], k)
        d = rules.cards[PROTO_OF[tid]]
        assert d.abilities[-len(form["abilities"]):] == \
            form["abilities"]


def test_pilot482_forms_raw_parse():
    for form in FORMS.values():
        d = parse_card(copy.deepcopy(form), TABLES)
        assert d.abilities[-len(form["abilities"]):] == \
            form["abilities"]


def test_pilot482_invalid_forms():
    bad = copy.deepcopy(FORM_TERA)
    bad["abilities"][1]["effect"][0]["body"][1]["select"]["exclude"] = \
        {"ref": "keep", "zone": "nowhere"}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_SOUL)
    bad["abilities"][1]["when"]["reason"] = "teleport"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def _drive(e, play=None, stop=None, limit=1200, choose_defn=None,
           attacker=None, choose_seq=None):
    played = False
    seq = list(choose_seq or [])
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        if stop and stop(e):
            return
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        atk = [i for i, o in enumerate(d["options"])
               if o["key"].startswith("attack")
               and "cid" in o
               and e.s.cards[o["cid"]].defn == attacker]
        if play and not played and kind == "main" \
                and f"play:{play}" in keys:
            e.answer([keys.index(f"play:{play}")])
            played = True
        elif atk:
            e.answer([atk[0]])
        elif kind == "choose_cards" and (choose_defn or seq):
            want = seq.pop(0) if seq else choose_defn
            idx = [i for i, o in enumerate(d["options"])
                   if e.s.cards[o["cid"]].defn == want]
            e.answer(idx[:max(d.get("min", 0), 1)] if idx
                     else list(range(d.get("min", 0))))
        elif "yes" in keys:
            e.answer([keys.index("yes")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "pay_mana":
            e.answer([0])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop and stop(e):
            return
    raise AssertionError("limit reached")


def test_pilot482_tera_cip_tap_others(rules):
    """テライグニス型: 出た時、自分のクリーチャー
    １体（T001）を残して、それ以外のクリーチャー
    （自身・相手の T008）をすべてタップする。"""
    e = _build(rules,
               {"hand": ["T1319"], "bz": ["T001"],
                "mana": ["T211"] + ["T001"] * 6},
               {"bz": ["T008"], "deck": ["T001"] * 15})
    _drive(e, play="T1319", choose_defn="T001",
           stop=lambda e: e.s.cards[_cid(e, "bz", "T008", 1)].tapped)
    assert e.s.cards[_cid(e, "bz", "T001", 0)].tapped is False
    assert e.s.cards[_cid(e, "bz", "T1319", 0)].tapped is True
    assert e.s.cards[_cid(e, "bz", "T008", 1)].tapped is True


def test_pilot482_tera_abare_chain(rules):
    """テライグニス型: 自分の T005 の最初の攻撃時、
    攻撃クリーチャー以外の自分のクリーチャー
    （タップしていた T1319）を選び、アンタップ
    ＋パワー+7000＋パワード・ブレイカー。"""
    e = _build(rules,
               {"bz": ["T1319", "T005"]},
               {"deck": ["T001"] * 15})
    e.s.cards[_cid(e, "bz", "T1319", 0)].tapped = True

    def stop(e):
        c = _cid(e, "bz", "T1319", 0)
        return not e.s.cards[c].tapped \
            and e.chars_ro(c)["power"] == 14000
    _drive(e, attacker="T005", choose_defn="T1319", stop=stop)
    c = _cid(e, "bz", "T1319", 0)
    assert e.s.cards[c].tapped is False
    assert e.chars_ro(c)["power"] == 14000
    assert "powered_breaker" in (e.chars_ro(c).get("keywords") or [])


def test_pilot482_acho_abare_chain(rules):
    """アチョーボア型: 自分の T005 の最初の攻撃時、
    それ以外の自分のクリーチャー（T001）を
    マナゾーンに置き、相手は自身のクリーチャー
    （T008）をマナゾーンに置く。"""
    e = _build(rules,
               {"bz": ["T1320", "T005", "T001"]},
               {"bz": ["T008"], "deck": ["T001"] * 15})
    _drive(e, attacker="T005", choose_defn="T001",
           stop=lambda e: "T001" in _defns(e, "mana", 0))
    # 相手の選択は choose の候補が T008 のみ
    _drive(e, choose_defn="T008",
           stop=lambda e: "T008" in _defns(e, "mana", 1))
    assert "T001" in _defns(e, "mana", 0)
    assert "T008" in _defns(e, "mana", 1)
    assert "T1320" in _defns(e, "bz", 0)


def _crossed_gear_board(rules):
    e = _build(rules,
               {"bz": ["T1321", "T001", "T005"]},
               {"hand": ["T056"], "mana": ["T008"] * 3})
    gear = _cid(e, "bz", "T1321", 0)
    host = _cid(e, "bz", "T001", 0)
    e.s.cards[gear].crossed = e.s.ref(host)
    return e


def test_pilot482_soul_power_and_replace(rules):
    """ソウル・ブリンガー型: クロスした
    クリーチャーはパワー+2000。破壊される時、
    かわりに自分の他のクリーチャー（T005）を
    破壊してもよい（crossed 自身は候補から
    exclude で外れる）。"""
    e = _crossed_gear_board(rules)
    host = _cid(e, "bz", "T001", 0)
    assert e.chars_ro(host)["power"] == 4000
    _drive(e, play="T056", choose_seq=["T001", "T005"],
           stop=lambda e: "T005" in _defns(e, "graveyard", 0))
    assert "T005" in _defns(e, "graveyard", 0)   # 身代わりが破壊
    assert "T001" in _defns(e, "bz", 0)          # クロス先は残る
    assert "T1321" in _defns(e, "bz", 0)         # ギアも残る


def test_pilot482_soul_replace_declined(rules):
    """ソウル・ブリンガー型: 身代わりを断ると
    クロス先がそのまま破壊される（ギアは残る）。"""
    e = _crossed_gear_board(rules)
    for _ in range(1200):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        if "T001" in _defns(e, "graveyard", 0):
            break
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if kind == "main" and "play:T056" in keys:
            e.answer([keys.index("play:T056")])
        elif "decline" in keys:
            e.answer([keys.index("decline")])
        elif kind == "choose_cards":
            idx = [i for i, o in enumerate(d["options"])
                   if e.s.cards[o["cid"]].defn == "T001"]
            e.answer(idx[:1] if idx
                     else list(range(d.get("min", 0))))
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "pay_mana":
            e.answer([0])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert "T001" in _defns(e, "graveyard", 0)
    assert "T1321" in _defns(e, "bz", 0)
    assert "T005" in _defns(e, "bz", 0)
