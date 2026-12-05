"""第656弾 battle_evolution の実カードテスト。
dmr20-026《聖霊龍王 プロテジェレ》の登録形照合と実挙動。
プロトテスト（tests/test_vocab_pilot656.py）とは別 invocation で
実行すること。登録形は提出形と一致（source に aliases は無い。
同名別刷りなし）。

実挙動は T1583 型と同形で、実カードで次を確認する。
- 攻撃窓: 相手の T001 がタップした自分の光 T1446 へ攻撃すると、
  攻撃宣言窓で手札のプロテジェレを宣言でき、T1446 の上に重なる。
  バトルはプロテジェレ（6000）対 T001（2000）で行われる
- ブロック窓: 相手の T001 が自分へ直接攻撃し、自分の光ブロッカー
  T1584 でブロックすると、ブロック宣言窓で手札のプロテジェレを
  宣言でき、T1584 の上に重なる
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = __import__("pathlib").Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REAL_Y = ROOT / "data" / "cards" / "real.yaml"

TABLES = load_tables()

CARD = "dmr20-026"

TEXT_CARD = ("進化―自分の光のクリーチャー１体の上に置く。自分の光の"
             "クリーチャーがブロックした時または攻撃された時、手札にある"
             "このクリーチャーをそのクリーチャーの上に置いてもよい。"
             "W・ブレイカー（このクリーチャーはシールドを２つブレイクする）")

FORM_CARD = {
    "id": CARD, "name": "聖霊龍王 プロテジェレ",
    "types": ["creature", "evolution"], "civs": ["light"],
    "cost": 4, "power": 6000,
    "races": ["エンジェル・コマンド・ドラゴン", "革命軍"], "mana": 1,
    "text": TEXT_CARD,
    "evolve_from": {"civs": ["light"], "types": ["creature"]},
    "keywords": ["double_breaker"],
    "abilities": [
        {"kind": "declare", "zone": "hand",
         "when": {"event": "block",
                  "subject": {"owner": "you",
                              "filter": {"civs": ["light"]}}},
         "effect": [{"op": "may",
                     "body": [{"op": "invade",
                               "onto": {"ref": "event.subject"}}]}]},
        {"kind": "declare", "zone": "hand",
         "when": {"event": "attack",
                  "target": {"owner": "you",
                             "filter": {"civs": ["light"]}}},
         "effect": [{"op": "may",
                     "body": [{"op": "invade",
                               "onto": {"ref": "event.target"}}]}]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot656_cards_parse(rules):
    d = find(CONV, CARD)
    # 登録形は提出した2つの declare のみ。double_breaker の static
    # （breaks: 2）は parse 時のキーワード展開で先頭に追加されるため、
    # 登録形には現れない（プロトテストの parse で確認済み）。
    assert {k: v for k, v in d.items() if k != "source"} == FORM_CARD
    assert "aliases" not in d["source"]
    parse_card(d, TABLES)
    assert find(REAL_Y, CARD) is None


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _in_zone(e, zone, player, defn):
    return any(e.s.cards[c].defn == defn
               for c in e.zlist(zone, player))


def _under_top(e, defn):
    card = next((c for c in e.s.cards if c.defn == defn), None)
    if card is None:
        return None
    under = card.under
    return e.s.cards[under[0]].defn if under else None


def _drive(e, attack_plan=(), stop=None, limit=500, declare=(),
           tap_late=None):
    state = {"attacked": 0, "declared": 0, "may_yes": 0,
             "tapped_late": False}
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if tap_late and not state["tapped_late"] \
                and d.get("player") == tap_late[0] \
                and e.s.turn >= (tap_late[3] if len(tap_late) > 3 else 1):
            state["tapped_late"] = True
            e.s.cards[_bz_cid(e, tap_late[1], tap_late[2])].tapped = True
        if kind.startswith("declare"):
            hit = None
            for p, prefix in declare:
                if d.get("player") == p:
                    hit = [i for i, k in enumerate(keys)
                           if k.startswith(prefix)]
                    break
            if hit:
                state["declared"] += 1
                e.answer(hit)
            else:
                e.answer([])
        elif kind == "attack" and state["attacked"] < len(attack_plan):
            p, atk, tgt = attack_plan[state["attacked"]]
            if d.get("player") == p:
                want = f"attack:{atk}:{tgt}"
                if want in keys:
                    e.answer([keys.index(want)])
                    state["attacked"] += 1
                elif "pass" in keys:
                    e.answer([keys.index("pass")])
                else:
                    e.answer(list(range(d.get("min", 0))))
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif kind == "block":
            want = [i for i, k in enumerate(keys)
                    if k.startswith("bz:T1584")]
            e.answer(want if want else [keys.index("no_block")])
        elif kind == "choose_cards":
            e.answer(list(range(d.get("min", 0))))
        elif kind == "choose_shields":
            e.answer(list(range(d.get("min", 0))))
        elif kind == "yes_no":
            state["may_yes"] += 1
            e.answer([keys.index("yes")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind in ("charge", "main"):
            e.answer([keys.index("pass")] if "pass" in keys else [0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop and stop(e):
            break
    return state


def test_pilot656_cards_attack_window(rules):
    """実カード: 攻撃窓で手札のプロテジェレを T1446 の上に重ね、
    バトルはプロテジェレ（6000）対 T001（2000）で行われる。"""
    e = setup(rules,
              {"bz": ["T1446"], "hand": [CARD],
               "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001")
    e.s.cards[_bz_cid(e, 1, "T001")].entered_turn = -1
    st = _drive(e, attack_plan=((1, "T001", "T1446"),),
                stop=lambda e: e.s.turn >= 3,
                declare=((0, f"declare:{CARD}:2"),),
                tap_late=(1, 0, "T1446", 2))
    assert st["attacked"] == 1
    assert st["declared"] == 1
    assert st["may_yes"] == 1
    assert _in_zone(e, "bz", 0, CARD)
    assert _under_top(e, CARD) == "T1446"
    assert not _in_zone(e, "hand", 0, CARD)
    assert _in_zone(e, "graveyard", 1, "T001")
    assert not _in_zone(e, "graveyard", 0, CARD)
    assert len(e.zlist("shield", 0)) == 5


def test_pilot656_cards_block_window(rules):
    """実カード: ブロック窓で手札のプロテジェレを T1584 の上に重ね、
    バトルはプロテジェレ（6000）対 T001（2000）で行われる。"""
    e = setup(rules,
              {"bz": ["T1584"], "hand": [CARD],
               "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001")
    e.s.cards[_bz_cid(e, 1, "T001")].entered_turn = -1
    st = _drive(e, attack_plan=((1, "T001", "player"),),
                stop=lambda e: e.s.turn >= 3,
                declare=((0, f"declare:{CARD}:1"),))
    assert st["attacked"] == 1
    assert st["declared"] == 1
    assert st["may_yes"] == 1
    assert _in_zone(e, "bz", 0, CARD)
    assert _under_top(e, CARD) == "T1584"
    assert not _in_zone(e, "hand", 0, CARD)
    assert _in_zone(e, "graveyard", 1, "T001")
    assert not _in_zone(e, "graveyard", 0, CARD)
    assert len(e.zlist("shield", 0)) == 5
    assert len(e.zlist("shield", 1)) == 5
