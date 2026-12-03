"""語彙パイロット第540弾の実カード parse テスト（ラウンド574で登録）。

same_name_bounce 家族1件:
- dmrp04m-048 蓄積された魔力の渦（水の呪文・コスト4・S・トリガー。
  bounce で1体選んで束縛し、filter {name: {name_of: {ref: first}}} で
  同名すべてを持ち主の手札に戻す。owner: any で両軍が対象）

stale 是正（ラウンド576の前段）:
- dmr09-055 連弾スパイラル（登録済み同型カード）の登録形にあった
  2点の不整合を第540弾の正形へ是正した: (1) filter の name 値が
  {ref: first} で実行時の式評価が bad expr で落ちる（正形は
  {name_of: {ref: first}}）、(2) select に owner 指定が無く既定 you の
  ため相手の同名クリーチャーが漏れる（正形は owner: any を両段に明示）。
  FORM 一致と実挙動（相手の同名も戻る）の両方で固定する。
"""
from pathlib import Path

from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

FORM_UZU = {
    "id": "dmrp04m-048", "name": "蓄積された魔力の渦",
    "types": ["spell"], "civs": ["water"], "cost": 4, "mana": 1,
    "keywords": ["s_trigger"],
    "spell": [
        {"op": "bounce",
         "select": {"zone": "bz", "owner": "any",
                    "filter": {"types": ["creature"]},
                    "count": 1},
         "as": "first"},
        {"op": "bounce",
         "select": {"zone": "bz", "owner": "any",
                    "filter": {"types": ["creature"],
                               "name": {"name_of": {"ref": "first"}}},
                    "count": "all"}},
    ],
    "text": ("S・トリガー（この呪文をシールドゾーンから手札に加える時、"
             "コストを支払わずにすぐ唱えてもよい）\n"
             "クリーチャーを１体選ぶ。そのクリーチャーと、同じ名前を持つ"
             "他のクリーチャーをすべて、バトルゾーンから持ち主の手札に"
             "戻す。"),
}


def test_uzu_registered_form():
    d = find(CONV, "dmrp04m-048")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_UZU
    assert "aliases" not in d["source"]


FORM_SPIRAL = {
    "id": "dmr09-055", "name": "連弾スパイラル",
    "types": ["spell"], "civs": ["water"], "cost": 4, "mana": 1,
    "keywords": ["s_trigger"],
    "spell": [
        {"op": "bounce",
         "select": {"zone": "bz", "owner": "any",
                    "filter": {"types": ["creature"]},
                    "count": 1},
         "as": "first"},
        {"op": "bounce",
         "select": {"zone": "bz", "owner": "any",
                    "filter": {"types": ["creature"],
                               "name": {"name_of": {"ref": "first"}}},
                    "count": "all"}},
    ],
    "text": ("S・トリガー（この呪文をシールドゾーンから手札に加える時、"
             "コストを支払わずにすぐ唱えてもよい）バトルゾーンにある"
             "クリーチャーを１体選ぶ。そのクリーチャーと、バトルゾーンに"
             "ある同じ名前を持つクリーチャーをすべて、持ち主の手札に戻す。"),
}


def test_spiral_registered_form():
    d = find(CONV, "dmr09-055")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_SPIRAL
    assert "aliases" not in d["source"]


# ---------- 実挙動（是正の回帰） ----------

def _drive(e, hook, limit=900):
    """hook(e, d, keys) は答えのリスト / None（既定） / "stop" を返す。"""
    for _ in range(limit):
        d = e.advance()
        if d is None:
            return
        keys = [o["key"] for o in d["options"]]
        ans = hook(e, d, keys)
        if ans == "stop":
            return
        if ans is not None:
            e.answer(ans)
            continue
        kind = d["kind"]
        if kind == "pay_mana":
            e.answer([0])
        elif kind == "block":
            e.answer([keys.index("no_block")])
        elif kind == "declare_strigger":
            e.answer([])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("drive did not finish")


def _owners(e, zone, player):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, player)
                  if zone != "bz" or e.s.cards[c].controller == player)


def test_spiral_bounces_opponents_same_name_too():
    """是正後の連弾スパイラル: T001 を選ぶと相手の T001 も含め両軍の
    同名がすべてそれぞれの持ち主の手札に戻る（旧形は式評価で落ち、
    owner 未指定では相手分が漏れた）。converted 込みの full_rules で
    実カード自体を唱える。"""
    e = setup(full_rules(),
              {"hand": ["dmr09-055"],
               "mana": ["T009", "T001", "T004", "T005"],
               "bz": ["T001", "T005"]},
              {"bz": ["T001", "T008"]})
    st = {}

    def hook(e, d, keys):
        if d["kind"] == "main" and not st.get("played"):
            if "play:dmr09-055" in keys:
                st["played"] = True
                return [keys.index("play:dmr09-055")]
            return [keys.index("pass")] if "pass" in keys else None
        if d["kind"] == "choose_cards":
            hit = next((i for i, o in enumerate(d["options"])
                        if e.s.cards[o["cid"]].defn == "T001"), None)
            if hit is not None:
                return [hit]
        if st.get("played") and d["kind"] == "attack" and d["player"] == 0:
            return "stop"
        return None

    _drive(e, hook)
    assert st.get("played")
    assert _owners(e, "bz", 0) == ["T005"]
    assert _owners(e, "bz", 1) == ["T008"]
    assert _owners(e, "hand", 1) == ["T001"]
    assert "T001" in _owners(e, "hand", 0)
    assert _owners(e, "graveyard", 0) == ["dmr09-055"]
