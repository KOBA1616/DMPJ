"""語彙パイロット第594弾: bakushin_double
（次のうちいずれかひとつを選ぶ。自分のクリーチャーを
２体まで選び、このターン、ブロックされない／この
ターンの終わりに、自分のクリーチャーを２体まで選んで
アンタップする。爆進ダブル＝自分の進化クリーチャーが
あれば両方選んでもよい、pure 1件）。

新語彙なし。部品はすべて確立済み:
- 爆進ダブルは if（自分の進化クリーチャーがあれば
  両方、なければ modal で1つ）の型（dm25ex3-tf08
  爆進イントゥ・ザ・ワイルドの登録形、鬼札王国の先例）。
  条件は exists {zone: bz, owner: you, filter:
  {types: [creature], evolution: true}}。
- 「ブロックされない」は modify {mod: {grant:
  [unblockable]}, duration: end_of_turn}（grant で
  キーワードを与える形は dm20-030 の登録形。
  unblockable は keywords.yaml で deny be_blocked に
  展開される）。対象は select の count: 2,
  up_to: true（「２体まで」）。
- 「このターンの終わりに選んでアンタップする」は
  op: delayed_trigger {when: {event: turn_end},
  effect: [untap {select: {..., count: 2,
  up_to: true}}]}（dm22bd1-017 ハヤブサリュウの
  delayed_trigger の確立形。選択はターン終わりに
  行うため untap の select は遅延効果の中に置く）。
残っていた dm32-016 は partial の text が
「爆進ダブル」の１行に退化し、本体が未構築だった
ドリフト。公式全文は rejects 行の text で確認した。
- T1514 レーザー・ネット型: dm32-016 と同形。
踏み台: T339（光マナ役）/ T001（通常獣・山札役）/
T068（通常獣）/ T017（進化獣）/ T004（相手ブロッカー）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1514 = ("次のうちいずれかひとつを選ぶ。\n"
             "バトルゾーンにある自分のクリーチャーを２体まで選ぶ。"
             "このターン、そのクリーチャーはブロックされない。\n"
             "このターンの終わりに、バトルゾーンにある自分の"
             "クリーチャーを２体まで選んでアンタップする。\n"
             "爆進ダブル(バトルゾーンに自分の進化クリーチャーが"
             "あれば、この効果を両方とも選んでもよい)")

_MODE1 = {"op": "modify",
          "select": {"zone": "bz", "owner": "you",
                     "filter": {"types": ["creature"]},
                     "count": 2, "up_to": True},
          "mod": {"grant": ["unblockable"]},
          "duration": "end_of_turn"}
_MODE2 = {"op": "delayed_trigger",
          "when": {"event": "turn_end"},
          "effect": [
              {"op": "untap",
               "select": {"zone": "bz", "owner": "you",
                          "filter": {"types": ["creature"]},
                          "count": 2, "up_to": True}}]}

FORM_1514 = {
    "id": "T1514", "name": "T1514 レーザー・ネット型",
    "types": ["spell"], "civs": ["light"], "cost": 4,
    "mana": 1,
    "text": TEXT_1514,
    "spell": [
        {"op": "if",
         "cond": {"exists": {"zone": "bz", "owner": "you",
                             "filter": {"types": ["creature"],
                                        "evolution": True}}},
         "then": [_MODE1, _MODE2],
         "else": [{"op": "modal", "modes": [[_MODE1], [_MODE2]]}]}],
}


def test_pilot594_parse_and_skeleton():
    d = find(PROTO, "T1514")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1514
    parse_card(d, TABLES)


def _tapped(e, p):
    return {e.s.cards[c].defn: e.s.cards[c].tapped
            for c in e.zlist("bz", p)
            if e.s.cards[c].controller == p}


def _pick_bz(e, d, defns):
    """choose_cards で defns に一致する自分の場のカードを
    すべて選ぶ。"""
    idx = [i for i, o in enumerate(d["options"])
           if o.get("cid") is not None
           and e.s.cards[o["cid"]].controller == 0
           and e.s.cards[o["cid"]].zone == "bz"
           and e.s.cards[o["cid"]].defn in defns]
    assert idx, [o["key"] for o in d["options"]]
    e.answer(idx)


def test_pilot594_mode1_grants_unblockable(rules):
    """進化なしでは modal になり、モード１を選ぶと
    選んだクリーチャー（T001）だけがブロックされない:
    相手ブロッカー（T004）がいてもブロック決定が出ず
    シールドが割れる。選ばなかった T068 の攻撃では
    ブロック決定が出る（対照）。"""
    e = setup(rules,
              {"hand": ["T1514"], "mana": ["T339"] * 4,
               "bz": ["T001", "T068"], "shield": ["T001"] * 5},
              {"bz": ["T004"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    played = moded = granted = False
    attacker = None
    blocked = {}
    for _ in range(800):
        d = e.advance()
        assert d is not None
        if d["kind"] == "charge" and d["player"] == 1:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d["player"] == 0 and not played \
                and "play:T1514" in keys:
            e.answer([keys.index("play:T1514")])
            played = True
        elif d["kind"] == "choose_mode" and d["player"] == 0:
            e.answer([0])
            moded = True
        elif d["kind"] == "choose_cards" and d["player"] == 0 \
                and played and not granted:
            _pick_bz(e, d, {"T001"})
            granted = True
        elif d["kind"] == "attack" and d["player"] == 0:
            todo = [k for k in keys if k.startswith("attack:")
                    and k.endswith(":player")]
            if todo:
                attacker = todo[0].split(":")[1]
                e.answer([keys.index(todo[0])])
            else:
                e.answer([keys.index("pass")])
        elif d["kind"] == "block":
            blocked[attacker] = True
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    else:
        raise AssertionError("相手の charge に到達しなかった")
    assert played and moded and granted
    # T001 はブロック決定が出ない（ブロックされない付与）
    assert blocked.get("T001") is not True
    # T068 は通常どおりブロック決定が出る（対照）
    assert blocked.get("T068") is True
    # 両方の攻撃が通り、相手シールドは５→３
    assert len(e.zlist("shield", 1)) == 3


def test_pilot594_mode2_delayed_untap(rules):
    """モード２を選ぶと、攻撃してタップした自分の
    クリーチャーはターンの終わりに選んでアンタップ
    できる（遅延誘発）。"""
    e = setup(rules,
              {"hand": ["T1514"], "mana": ["T339"] * 4,
               "bz": ["T001", "T068"], "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    played = moded = untapped = False
    for _ in range(800):
        d = e.advance()
        assert d is not None
        if d["kind"] == "charge" and d["player"] == 1:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d["player"] == 0 and not played \
                and "play:T1514" in keys:
            e.answer([keys.index("play:T1514")])
            played = True
        elif d["kind"] == "choose_mode" and d["player"] == 0:
            e.answer([1])
            moded = True
        elif d["kind"] == "attack" and d["player"] == 0:
            todo = [k for k in keys if k.startswith("attack:")
                    and k.endswith(":player")]
            if todo:
                e.answer([keys.index(todo[0])])
            else:
                e.answer([keys.index("pass")])
        elif d["kind"] == "choose_cards" and d["player"] == 0 \
                and played:
            _pick_bz(e, d, {"T001", "T068"})
            untapped = True
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    else:
        raise AssertionError("相手の charge に到達しなかった")
    assert played and moded and untapped
    assert _tapped(e, 0) == {"T001": False, "T068": False}
    assert len(e.zlist("shield", 1)) == 3


def test_pilot594_bakushin_both_with_evolution(rules):
    """自分の進化クリーチャー（T017）があれば modal に
    ならず両方の効果が働く: T001 はブロックされずに
    攻撃でき、攻撃した２体はターンの終わりに
    アンタップする（T017 は W・ブレイカー持ちで
    シールドは計３枚割れる）。"""
    e = setup(rules,
              {"hand": ["T1514"], "mana": ["T339"] * 4,
               "bz": ["T017", "T001"], "shield": ["T001"] * 5},
              {"bz": ["T004"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    played = granted = untapped = False
    saw_mode = False
    attacker = None
    blocked = {}
    for _ in range(800):
        d = e.advance()
        assert d is not None
        if d["kind"] == "charge" and d["player"] == 1:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d["player"] == 0 and not played \
                and "play:T1514" in keys:
            e.answer([keys.index("play:T1514")])
            played = True
        elif d["kind"] == "choose_mode":
            saw_mode = True
            e.answer([0])
        elif d["kind"] == "choose_cards" and d["player"] == 0 \
                and played and not granted:
            _pick_bz(e, d, {"T017", "T001"})
            granted = True
        elif d["kind"] == "choose_cards" and d["player"] == 0 \
                and granted:
            _pick_bz(e, d, {"T017", "T001"})
            untapped = True
        elif d["kind"] == "attack" and d["player"] == 0:
            todo = [k for k in keys if k.startswith("attack:")
                    and k.endswith(":player")]
            if todo:
                attacker = todo[0].split(":")[1]
                e.answer([keys.index(todo[0])])
            else:
                e.answer([keys.index("pass")])
        elif d["kind"] == "block":
            blocked[attacker] = True
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    else:
        raise AssertionError("相手の charge に到達しなかった")
    assert played and granted and untapped
    assert saw_mode is False  # 爆進ダブルでは modal にならない
    assert blocked.get("T001") is not True
    assert _tapped(e, 0) == {"T017": False, "T001": False}
    # T017 は W・ブレイカー（2枚）＋T001（1枚）で５→２
    assert len(e.zlist("shield", 1)) == 2
