"""第534弾の実カード parse テスト: s_back_grant 2件（家族解消）。

- dmr16s-s02 龍素記号 Sb リュウイーソウ（T1421 と同形。新規登録）
- dm23rp2x-02a マジック・H・コレクター / ♪マジソンを 集めて早し
  ストリーム（T1422 と同形。新規登録。alias 6件は自動付与、独立
  rejects 行なし）

登録形は各 FORM と一致すること（source を除く）。
"""

import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from tests._conv_cache import full_rules, find  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402

TABLES = load_tables()

ROOT = Path(__file__).resolve().parents[1]
CONV = ROOT / "data/cards/converted.yaml"
REJ = ROOT / "data/cards/raw/rejects.jsonl"

RYU = "dmr16s-s02"
COL = "dm23rp2x-02a"
R = full_rules()

FORM_RYU = {
    "id": RYU, "name": "龍素記号 Sb リュウイーソウ(DMR16真 S2/S2)",
    "types": ["creature"], "civs": ["water"], "cost": 6, "mana": 1,
    "text": ("W・ブレイカー自分が呪文を唱えた時、カードを１枚引いてもよい。"
             "自分の手札にある呪文はすべて「S・バック-同文明」を得る。"
             "（その呪文と同じ文明のカードを自分のシールドゾーンから手札に加える時、"
             "そのカードを捨ててもよい。そうした場合、コストを支払わずにその呪文を唱える）"),
    "power": 7000, "races": ["クリスタル・コマンド・ドラゴン"],
    "keywords": ["double_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "cast",
                  "subject": {"owner": "you",
                              "filter": {"types": ["spell"]}}},
         "effect": [{"op": "may", "body": [{"op": "draw", "count": 1}]}]},
        {"kind": "static",
         "affects": {"zone": "hand", "owner": "you",
                     "filter": {"types": ["spell"]}},
         "mod": {"s_back": "same"}},
    ],
}

FORM_COL = {
    "id": COL,
    "faces": [
        {"name": "マジック・H・コレクター",
         "types": ["creature"], "civs": ["water"], "cost": 5,
         "power": 6000, "races": ["マジック・サイバー・コマンド"],
         "keywords": ["double_breaker"],
         "abilities": [
             {"kind": "trigger",
              "when": {"event": "move", "to": "bz", "subject": "self"},
              "effect": [
                  {"op": "modify", "select": {"ref": "self"},
                   "mod": {"deny": ["be_chosen", "be_attacked"]},
                   "duration": "until_next_own_turn_start"}]},
             {"kind": "static",
              "affects": {"zone": "hand", "owner": "you",
                          "filter": {"twinpact": True}},
              "mod": {"s_back": {"twinpact": True}}},
         ]},
        {"name": "♪マジソンを 集めて早し ストリーム",
         "types": ["spell"], "civs": ["water"], "cost": 3,
         "races": ["マジック・ソング"],
         "spell": [
             {"op": "choose",
              "select": {"zone": "deck", "owner": "you", "from_top": 3,
                         "look": True, "count": "all"},
              "as": "a"},
             {"op": "move",
              "select": {"ref": "a", "filter": {"twinpact": True},
                         "count": "any"},
              "to": "hand", "reason": "draw"},
             {"op": "move",
              "select": {"ref": "a", "count": "all"},
              "to": "deck", "reason": "put", "position": "bottom",
              "order": "choose"},
         ]},
    ],
    "mana": 1,
    "text": ("ジャストダイバー / W・ブレイカー / "
             "自分の手札にあるツインパクトカードに、「S・バック：ツインパクト」を与える。"
             "（ツインパクトカードを自分のシールドゾーンから手札に加える時、そのカードを捨ててもよい。"
             "そうしたら、自分の手札からツインパクトカード１枚の片側を、コストを支払わずに使う）"
             " ／ 自分の山札の上から３枚を見る。その中からツインパクトカードを好きな枚数選んで"
             "相手に見せ、手札に加える。残りを好きな順序で山札の下に置く。"),
}


def _registered(cid):
    card = find(CONV, cid)
    assert card is not None, cid
    return card


def test_form_matches_registered_ryu():
    card = _registered(RYU)
    got = {k: v for k, v in card.items() if k != "source"}
    assert got == FORM_RYU
    assert card["source"]["official"] == RYU
    assert RYU not in REJ.read_text()


def test_form_matches_registered_collector():
    card = _registered(COL)
    got = {k: v for k, v in card.items() if k != "source"}
    assert got == FORM_COL
    assert card["source"]["official"] == COL
    assert set(card["source"].get("aliases", [])) == {
        "dm23rp2-02a", "dm23rp2-04b", "dm23rp2-s02",
        "dm23rp2x-04b", "dm23rp2x-s02", "dm23rp2x-s02x"}
    assert COL not in REJ.read_text()


def test_parse_card_ok():
    for cid, n_ab in ((RYU, 3),):   # double_breaker のキーワード展開 static を含む
        card = _registered(cid)
        parsed = parse_card({k: v for k, v in card.items()
                             if k != "source"}, TABLES)
        assert parsed.id == cid
        assert len(parsed.abilities) == n_ab
    card = _registered(COL)
    parsed = parse_card({k: v for k, v in card.items() if k != "source"},
                        TABLES)
    assert parsed.id == COL
    assert len(parsed.faces) == 2


def test_real_ryu_grants_s_back_and_free_cast():
    """実カード: リュウイーソウがいる間、手札の水呪文は S・バック-同文明を
    得て、水のシールドが割れた時にそれを捨てて無料で唱えられる。"""
    e = scenario.build(R, {
        "p0": {"bz": [RYU], "hand": ["T003"], "shield": ["T003"]},
        "p1": {"bz": ["T004"]},
        "filler": "T001", "seed": 534})
    hand = next(c for c in e.zlist("hand", 0)
                if e.s.cards[c].defn == "T003")
    assert e.chars(hand)["s_back"] == "same"
    seen_sback = False
    for _ in range(600):
        if e.s.result is not None:
            break
        gy = [e.s.cards[c].defn for c in e.zlist("graveyard", 0)]
        if gy.count("T003") >= 2:
            break
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if kind == "attack" and d.get("player") == 1 \
                and "attack:T004:player" in keys:
            e.answer([keys.index("attack:T004:player")])
        elif kind == "declare_sback":
            hit = next((i for i, k in enumerate(keys)
                        if k.startswith("sback:")), None)
            if hit is not None:
                seen_sback = True
                e.answer([hit])
            else:
                e.answer([])
        elif kind == "declare_strigger":
            e.answer([])
        elif kind == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif kind == "yes_no":
            e.answer([keys.index("no")] if "no" in keys else [0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert seen_sback
    gy = [e.s.cards[c].defn for c in e.zlist("graveyard", 0)]
    assert gy.count("T003") == 2
