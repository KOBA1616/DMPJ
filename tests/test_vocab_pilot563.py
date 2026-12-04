"""語彙パイロット第563弾: sasageru（ササゲール本体、pure 1件）。

新規語彙は足さない: ササゲール本体は第201弾で確認済みのイディオム
static {affects: self, mod: {sac_reduce: N}}（int 形＝ディスペクター
召喚専用、コストは0以下にならない）で表せる。残っていた
dmex18-054 Disマスターは、ラスト・バースト（keywords.yaml の
last_burst キーワード）と呪文面（相手のシールドを見る choose
look＋ドロー）も既存形で足り、gap は split が sac_reduce を
組まなかっただけのドリフトだった。
- T1478 Disマスター型: dmex18-054 と同形（ツインパクト）。
- T1479 ディスペクター役: 生贄召喚の召喚先。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1478 = ("Disマスター： ササゲール１（ディスペクターを召喚する時、"
             "コストを１少なくしてもよい。そうしたら、このクリーチャーを"
             "破壊する。そのディスペクターのコストは０以下にはならない）\n"
             "ラスト・バースト（このクリーチャーが破壊された時、このカードの"
             "呪文側をコストを支払わずに唱えてもよい）"
             "／「己の弱さが敗北させるのだよ！」： S・トリガー\n"
             "相手のシールドを１つ見てもよい。\nカードを１枚引く。")

FORM_1478 = {
    "id": "T1478", "name": "T1478 Disマスター型",
    "text": TEXT_1478,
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
}


def test_pilot563_parse_and_skeleton():
    d = find(PROTO, "T1478")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1478
    parse_card(d, TABLES)
    parse_card(find(PROTO, "T1479"), TABLES)


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def test_pilot563_sac_summon_and_last_burst(rules):
    """T1478 を生贄に T1479（コスト3）を水マナ2枚で召喚でき、
    破壊された T1478 のラスト・バーストで呪文面を唱え、
    相手のシールドを見て1枚引く。"""
    e = setup(rules,
              {"bz": ["T1478"], "hand": ["T1479"],
               "mana": ["T1478", "T1478"], "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5})
    played = False
    burst_cast = False
    for _ in range(300):
        if played and "T1479" in _defns(e, "bz", 0) \
                and "T1478" in _defns(e, "graveyard", 0) \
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
                and any("T1478" in k for k in keys):
            e.answer([next(i for i, k in enumerate(keys)
                           if "T1478" in k)])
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
    assert "T1478" in _defns(e, "graveyard", 0)
    assert "T1478" not in _defns(e, "bz", 0)
    assert len(e.zlist("hand", 0)) == 1       # 呪文面のドロー
    assert len(e.zlist("shield", 1)) == 5     # 見ただけでシールドは動かない


def test_pilot563_no_sac_no_summon(rules):
    """判別: 生贄が居なければ、コスト3は水マナ2枚では召喚できない。"""
    e = setup(rules,
              {"hand": ["T1479"], "mana": ["T1478", "T1478"],
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5})
    assert "play:T1479" not in [o["key"] for o in e._play_options(0)]
