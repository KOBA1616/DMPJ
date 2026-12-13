"""語彙パイロット第616弾: battle_lose_stay
（自分のハンターがバトルに負けて破壊される時、
墓地に置くかわりにバトルゾーンにとどまる、pure 1件）。

新規語彙なし。対象カードの他条項も含め、部品は
すべて確立済み:
- 「バトルに負けて破壊される時、かわりにとどまる」は
  とどまる型の置換（第34弾）: kind: replace ＋
  when {event: move, from: bz, to: graveyard,
  reason: destroy, battle: true, subject:
  {owner: you, filter: {races: [ハンター]}}} ＋
  instead: []。battle フラグはバトル敗者の移動
  レコードに載る（第332弾）。置換の発生源走査は
  自分の bz 全体を見るため、対象でないカード
  （このクリーチャー自身）が宿主でも発火する。
  必須の置換（optional なし）で候補が1件なら
  諮問は出ず自動適用される。
- 「自分のハンターはブロックされない」は常在型
  static {affects: {owner: you, filter:
  {races: [ハンター]}}, mod: {grant: [unblockable]}}
  （第628弾の grant unblockable と同系）。
- 「相手の呪文の効果または相手のクリーチャーの能力
  によって手札から捨てられる時、かわりにマナゾーンに
  置いてもよい」は zone: hand の任意置換
  （dm21-006 の登録形）＋ when の cause
  {by: opp, kind: [spell, ability]}（第290弾の
  「呪文の効果またはクリーチャーの能力によって」）。
  instead は move {ref: self, to: mana,
  reason: put}。マナに置く時は多色ルール（405.1）で
  自動的にタップして置かれる（第1条項は text のみ）。
- T1537 マザー型: dmr02-004 と同形。
踏み台: T1446（光ハンター、パワー2000のバニラ）、
T1085（強ブロッカー、パワー6000）、T686（相手に
1枚捨てさせるテスト呪文、闇・コスト2）、
T008（闇のマナ役）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.base.workspace import load_rules  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1537 = (
    "マナゾーンに置く時、このカードはタップして置く。\n"
    "自分のハンターはブロックされない。\n"
    "自分のハンターがバトルに負けて破壊される時、墓地に"
    "置くかわりにバトルゾーンにとどまる。\n"
    "相手の呪文の効果または相手のクリーチャーの能力によって、"
    "このクリーチャーが自分の手札から捨てられる時、墓地に"
    "置くかわりに自分のマナゾーンに置いてもよい。")

_HUNTER = {"types": ["creature"], "races": ["ハンター"]}

FORM_1537 = {
    "id": "T1537", "name": "T1537 マザー型",
    "types": ["creature"], "civs": ["light", "water"],
    "cost": 5, "power": 5000, "races": ["エイリアン"],
    "mana": 1, "text": TEXT_1537,
    "abilities": [
        {"kind": "static",
         "affects": {"owner": "you", "filter": _HUNTER},
         "mod": {"grant": ["unblockable"]}},
        {"kind": "replace",
         "when": {"event": "move", "from": "bz",
                  "to": "graveyard", "reason": "destroy",
                  "battle": True,
                  "subject": {"owner": "you", "filter": _HUNTER}},
         "instead": []},
        {"kind": "replace", "zone": "hand", "optional": True,
         "when": {"event": "move", "from": "hand",
                  "to": "graveyard", "reason": "discard",
                  "subject": "self",
                  "cause": {"by": "opp",
                            "kind": ["spell", "ability"]}},
         "instead": [
             {"op": "move",
              "select": {"ref": "self", "count": 1},
              "to": "mana", "reason": "put"}]}],
}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def test_pilot616_parse_and_skeleton():
    d = find(PROTO, "T1537")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1537
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _drive_hunter_attack(e, block, max_steps=400):
    """T1446（ハンター）でプレイヤー攻撃する。block が
    真なら相手は T1085 でブロックする。相手の charge
    決定まで進め、ブロック決定が提示されたかを返す。"""
    saw_block = False
    attacked = False
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if attacked and d["kind"] == "charge" and d["player"] == 1:
            return saw_block
        if d["kind"] == "attack" and d["player"] == 0 \
                and not attacked and "attack:T1446:player" in keys:
            e.answer([keys.index("attack:T1446:player")])
            attacked = True
        elif d["kind"] == "block":
            saw_block = True
            if block:
                idx = next((i for i, o in enumerate(d["options"])
                            if o.get("cid") is not None
                            and e.s.cards[o["cid"]].defn == "T1085"),
                           None)
                assert idx is not None
                e.answer([idx])
            else:
                e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("相手の charge 決定に到達しなかった")


def _drive_battle_with_tapped_foe(e, max_steps=600):
    """相手の T1085 にプレイヤー攻撃させてタップさせ、
    次の自分のターンに T1446（ハンター）でその
    T1085 を攻撃する（マザーがいるとハンターは
    ブロックされないため、バトル敗北の検証は
    タップ済みクリーチャーへの攻撃で取る）。
    自分のターン3の charge 決定まで進める。"""
    foe_attacked = False
    hunter_attacked = False
    charges_p0 = 0
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "charge" and d["player"] == 0:
            charges_p0 += 1
            if charges_p0 == 2:
                return
        if d["kind"] == "attack" and d["player"] == 1 \
                and not foe_attacked \
                and "attack:T1085:player" in keys:
            e.answer([keys.index("attack:T1085:player")])
            foe_attacked = True
        elif d["kind"] == "attack" and d["player"] == 0 \
                and foe_attacked and not hunter_attacked \
                and "attack:T1446:T1085" in keys:
            e.answer([keys.index("attack:T1446:T1085")])
            hunter_attacked = True
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("自分のターン3の charge に到達しなかった")


def test_pilot616_hunter_loses_battle_but_stays(rules):
    """バトル敗北の滞留: ハンター（2000）がタップ済みの
    強ブロッカー（6000）を攻撃してバトルに負けても、
    マザーがいれば破壊されずバトルゾーンにとどまる。"""
    e = setup(rules,
              {"bz": ["T1537", "T1446"], "shield": ["T001"] * 5},
              {"bz": ["T1085"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _drive_battle_with_tapped_foe(e)
    assert "T1446" in _defns(e, "bz", 0)
    assert _defns(e, "graveyard", 0) == []
    assert "T1085" in _defns(e, "bz", 1)


def test_pilot616_without_mother_hunter_destroyed(rules):
    """対照: マザーがいなければ、バトルに負けた
    ハンターは通常どおり破壊される。"""
    e = setup(rules,
              {"bz": ["T1446"], "shield": ["T001"] * 5},
              {"bz": ["T1085"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _drive_battle_with_tapped_foe(e)
    assert _defns(e, "graveyard", 0) == ["T1446"]
    assert "T1446" not in _defns(e, "bz", 0)


def test_pilot616_hunter_unblockable(rules):
    """ブロックされない: マザーがいれば、ハンターの
    攻撃にブロック決定自体が提示されず、シールドを
    ブレイクする。"""
    e = setup(rules,
              {"bz": ["T1537", "T1446"], "shield": ["T001"] * 5},
              {"bz": ["T1085"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    saw_block = _drive_hunter_attack(e, block=False)
    assert not saw_block
    assert len(e.zlist("shield", 1)) == 4


def test_pilot616_without_mother_blockable(rules):
    """対照: マザーがいなければブロック決定が
    提示される（ブロックしなければブレイクされる）。"""
    e = setup(rules,
              {"bz": ["T1446"], "shield": ["T001"] * 5},
              {"bz": ["T1085"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    saw_block = _drive_hunter_attack(e, block=False)
    assert saw_block
    assert len(e.zlist("shield", 1)) == 4   # ブロックせずブレイクされた


def _drive_discard(e, use_replace, max_steps=600):
    """相手が T686 を唱えて自分の手札の T1537 を
    捨てさせる。置換の諮問には use_replace で答える。
    use_replace の時は置換解決直後の決定で止める
    （自分のターン開始のアンタップ前にマナの
    タップ状態を見るため）。そうでない時は自分の
    ターン2の charge 決定まで進める。置換諮問が
    提示されたかを返す。"""
    saw_replace = False
    cast = False
    answered_replace = False
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if answered_replace:
            return saw_replace
        if cast and d["kind"] == "charge" and d["player"] == 0:
            return saw_replace
        if d["kind"] == "main" and d["player"] == 1 \
                and "play:T686" in keys:
            e.answer([keys.index("play:T686")])
            cast = True
        elif d["kind"] == "choose_replacement":
            saw_replace = True
            if use_replace:
                idx = next(i for i, k in enumerate(keys)
                           if k.startswith("replace:"))
                e.answer([idx])
                answered_replace = True
            else:
                e.answer([keys.index("decline")])
        elif d["kind"] == "choose_cards":
            idx = [i for i, o in enumerate(d["options"])
                   if o.get("cid") is not None
                   and e.s.cards[o["cid"]].defn == "T1537"]
            e.answer(idx[:1] if idx else list(range(d.get("min", 0))))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("自分のターン2の charge に到達しなかった")


def _setup_discard(rules):
    # 相手の場に T001 を置くのは、呪文解決後の相手ターン内に
    # 攻撃決定を出して、アンタップ前に止めるため
    return setup(rules,
                 {"hand": ["T1537"], "shield": ["T001"] * 5},
                 {"hand": ["T686"], "mana": ["T008", "T001"],
                  "bz": ["T001"], "shield": ["T001"] * 5},
                 filler="T001", deck_size=20)


def test_pilot616_discard_replaced_to_mana(rules):
    """手札破壊の置換: 相手の呪文で捨てられる時、
    かわりにマナゾーンに置く（多色なのでタップして
    置かれる）。"""
    e = _setup_discard(rules)
    saw_replace = _drive_discard(e, use_replace=True)
    assert saw_replace
    assert _defns(e, "mana", 0) == ["T1537"]
    assert _defns(e, "graveyard", 0) == []
    cid = next(c for c in e.zlist("mana", 0)
               if e.s.cards[c].defn == "T1537")
    assert e.s.cards[cid].tapped is True


def test_pilot616_discard_decline_goes_to_graveyard(rules):
    """対照: 置換を断れば通常どおり墓地に置かれる。"""
    e = _setup_discard(rules)
    saw_replace = _drive_discard(e, use_replace=False)
    assert saw_replace
    assert _defns(e, "graveyard", 0) == ["T1537"]
    assert _defns(e, "mana", 0) == []
