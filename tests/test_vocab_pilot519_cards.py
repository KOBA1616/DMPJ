"""語彙パイロット第519弾（cards 側）:
ninja_k（ニンジャ・K、pure 2件のうち1件）を登録する。

- dm25ex1-026 裏切の決闘（alias 無し）を登録
- dm25ex4-003 怒流牙忍法 照宝闘の術は差し戻し
  （跳次元召喚＝超次元ゾーンからの召喚の
  確立形が無いため。ninja_k 自体は本弾の形で
  書ける）

形は tests/test_vocab_pilot519.py 参照
（新規語彙なし。declare + group: ninja +
may の move（as）+ if exists → play_free）。

ラウンド553で登録（新規登録1件・差し戻し
1件・alias 畳み込み0件・stale 0件。
converted 10,558→10,559 / rejects
1,742→1,741）。ninja_k は残り1件。
"""
import json
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards import cardstore  # noqa: E402
from dmsim.cards.defs import DATA  # noqa: E402
from dmsim.cards.identity import aliases_for, canon_id  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
R = full_rules()
GAP = "ninja_k"
CARD = "dm25ex1-026"
RET = "dm25ex4-003"

NINJA_K_TEXT = (
    "ニンジャ・K３（相手のクリーチャーが攻撃またはブロックした時、その攻撃中に自分が「ニンジャ」能力を使っていなければ、"
    "自分のコスト３以上の、メカまたはシノビのクリーチャーを１体、手札に戻してもよい。そうしたら、この呪文をコストを支払わずに唱える）")


def _ninja_k_effect():
    return [
        {"op": "may", "body": [
            {"op": "move",
             "select": {"zone": "bz", "owner": "you",
                        "filter": {"types": ["creature"], "cost_ge": 3,
                                   "any_of": [{"race_has": "メカ"},
                                              {"race_has": "シノビ"}]},
                        "count": 1},
             "to": "hand", "reason": "return", "as": "bounced"}]},
        {"op": "if", "cond": {"exists": {"ref": "bounced"}},
         "then": [{"op": "play_free", "select": {"ref": "self"}}]},
    ]


FORM = {
    "id": CARD, "name": "裏切の決闘",
    "types": ["spell"], "civs": ["darkness"], "cost": 6, "mana": 1,
    "abilities": [
        {"kind": "declare", "zone": "hand", "group": "ninja",
         "when": {"event": "attack", "subject": {"owner": "opp"}},
         "effect": _ninja_k_effect()},
        {"kind": "declare", "zone": "hand", "group": "ninja",
         "when": {"event": "block", "subject": {"owner": "opp"}},
         "effect": _ninja_k_effect()},
    ],
    "spell": [
        {"op": "destroy",
         "select": {"zone": "bz", "owner": "opp",
                    "filter": {"types": ["creature"]}, "count": 1}},
        {"op": "may", "body": [{"op": "mill", "owner": "you", "count": 3}]},
    ],
    "text": (NINJA_K_TEXT +
             "\n相手のクリーチャーを１体選び、破壊する。"
             "\n自分の山札の上から３枚を墓地に置いてもよい。"),
}


def _reject_rows():
    return [json.loads(x) for x in
            (ROOT / "data/cards/raw/rejects.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]


def test_family_remaining_only_shoho():
    rows = _reject_rows()
    fam = [r["id"] for r in rows if (r.get("gaps") or []) == [GAP]]
    assert fam == [RET]
    a = find(CONVERTED, CARD)
    assert a is not None
    assert {k: v for k, v in a.items() if k != "source"} == FORM
    assert not (a.get("source") or {}).get("unsupported")
    assert ((a.get("source") or {}).get("aliases") or []) == []


def test_identity_not_stale():
    assert canon_id(CARD) == CARD
    assert aliases_for(FORM["name"], CARD) == []


def test_not_registered_anywhere_else():
    for f in ("data/cards/real.yaml",
              "data/cards/real_akashic.yaml",
              "data/cards/real_vocab.yaml",
              "data/cards/real_zone.yaml"):
        assert find(str(ROOT / f), CARD) is None, f
    assert find(str(PROTO), CARD) is None


def _zone_has(e, zone, p, defn):
    return any(e.s.cards[c].defn == defn for c in e.zlist(zone, p))


def test_real_card_ninja_k_on_attack():
    """実カード: 相手の攻撃時にシノビを戻して
    無料で唱え、攻撃クリーチャーを破壊する。"""
    e = scenario.build(R, {
        "p0": {"bz": ["T707"], "hand": [CARD], "shield": ["T001"],
               "deck": ["T001"] * 8},
        "p1": {"bz": ["T001"], "shield": ["T001"] * 3},
        "seed": 519})
    choose_seq = ["T707", "T001"]
    mays = [True, False]
    done = False
    for _ in range(600):
        if _zone_has(e, "graveyard", 0, CARD):
            done = True
            break
        d = e.advance()
        assert d is not None, "game ended"
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if kind in ("declare_attack", "declare_block"):
            hit = [i for i, k in enumerate(keys)
                   if k.startswith(f"declare:{CARD}")]
            e.answer(hit)
        elif kind == "attack":
            atk = next((i for i, k in enumerate(keys)
                        if k.startswith("attack:T001")
                        and e.s.active == 1), None)
            if atk is not None:
                e.answer([atk])
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif kind == "choose_cards":
            hit = None
            if choose_seq:
                hit = next((i for i, o in enumerate(d["options"])
                            if e.s.cards[o["cid"]].defn == choose_seq[0]),
                           None)
                if hit is not None:
                    choose_seq.pop(0)
            e.answer([hit] if hit is not None
                     else list(range(d.get("min", 0))))
        elif kind == "yes_no":
            ans = mays.pop(0) if mays else False
            e.answer([keys.index("yes" if ans else "no")])
        elif kind == "order_pending":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert done
    assert _zone_has(e, "graveyard", 1, "T001")
    assert _zone_has(e, "hand", 0, "T707")
    assert not _zone_has(e, "bz", 0, "T707")
