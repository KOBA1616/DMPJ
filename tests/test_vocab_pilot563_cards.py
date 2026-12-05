"""語彙パイロット第563弾の実カード parse テスト（ラウンド597で登録）。

sasageru 家族1件:
- dmex18-054 Disマスター /「己の弱さが敗北させるのだよ！」
  （ツインパクト。クリーチャー面: ササゲール１＋ラスト・バースト。
  呪文面: S・トリガー、相手のシールドを１つ見てもよい＋１ドロー）
実挙動は full_rules で実カード自身（生贄召喚＋ラスト・バースト）を
固定する。召喚先のディスペクター役には proto T1479 を使う。
"""
from pathlib import Path

from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

TEXT = ("Disマスター： ササゲール１（ディスペクターを召喚する時、"
        "コストを１少なくしてもよい。そうしたら、このクリーチャーを"
        "破壊する。そのディスペクターのコストは０以下にはならない）\n"
        "ラスト・バースト（このクリーチャーが破壊された時、このカードの"
        "呪文側をコストを支払わずに唱えてもよい）"
        "／「己の弱さが敗北させるのだよ！」： S・トリガー\n"
        "相手のシールドを１つ見てもよい。\nカードを１枚引く。")

FORM = {
    "id": "dmex18-054",
    "name": "Disマスター /「己の弱さが敗北させるのだよ！」",
    "faces": [
        {"name": "Disマスター",
         "types": ["creature"], "civs": ["water"], "cost": 2, "power": 1000,
         "races": ["リキッド・ピープル", "ディスタス"], "mana": 1,
         "keywords": ["last_burst"],
         "abilities": [
             {"kind": "static", "affects": "self",
              "mod": {"sac_reduce": 1}}]},
        {"name": "「己の弱さが敗北させるのだよ！」",
         "types": ["spell"], "civs": ["water"], "cost": 2, "mana": 1,
         "keywords": ["s_trigger"],
         "spell": [
             {"op": "may", "body": [
                 {"op": "choose",
                  "select": {"zone": "shield", "owner": "opp",
                             "look": True, "count": 1},
                  "as": "s"}]},
             {"op": "draw", "count": 1}]},
    ],
    "text": TEXT,
}


def test_dismaster_registered_form():
    d = find(CONV, "dmex18-054")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    assert "aliases" not in d["source"]


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def test_dismaster_sac_summon_and_last_burst():
    """実カード Disマスターを生贄にディスペクター（コスト3）を
    水マナ2枚で召喚でき、ラスト・バーストで呪文面を唱えて
    相手のシールドを見て1枚引く。"""
    e = setup(full_rules(),
              {"bz": ["dmex18-054"], "hand": ["T1479"],
               "mana": ["dmex18-054", "dmex18-054"],
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5})
    played = False
    burst_cast = False
    for _ in range(300):
        if played and "T1479" in _defns(e, "bz", 0) \
                and "dmex18-054" in _defns(e, "graveyard", 0) \
                and len(e.zlist("hand", 0)) == 1:
            break
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and not played \
                and "play:T1479" in keys:
            e.answer([keys.index("play:T1479")])
            played = True
        elif d["kind"] == "choose_cards" \
                and any("dmex18-054" in k for k in keys):
            e.answer([next(i for i, k in enumerate(keys)
                           if "dmex18-054" in k)])
        elif d["kind"] == "yes_no" and "yes" in keys:
            e.answer([keys.index("yes")])
            burst_cast = True
        elif d["kind"] in ("choose_shields", "choose_cards"):
            e.answer([0])
        elif d["kind"] == "pay_mana":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert played
    assert burst_cast
    assert "T1479" in _defns(e, "bz", 0)
    assert "dmex18-054" in _defns(e, "graveyard", 0)
    assert "dmex18-054" not in _defns(e, "bz", 0)
    assert len(e.zlist("hand", 0)) == 1
    assert len(e.zlist("shield", 1)) == 5
