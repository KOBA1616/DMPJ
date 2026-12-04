"""語彙パイロット第568弾: draw_until_hand_equal（相手と同じ
枚数になるまで引いてもよい、pure 1件）。

新規語彙は足さない: 「同じ枚数になるように引く」は第598弾で
確立した差分式ドロー {sum: [相手の手札数, {mul: [-1, 自分の
手札数]}]} で表せ、バラモン（強制ドロー）との差は
「引いてもよい」の任意性だけで、op if の then に op may を
挟む。得る能力は odrive: true 印の出た時誘発（第47弾）。
残っていた dm27-013 デリンダーの gap は drift。
- T1486 デリンダー型: dm27-013 と同形。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1486 = ("マナゾーンに置く時、このカードはタップして置く。\n"
             "ブロッカー\n"
             "このクリーチャーは、相手プレイヤーを攻撃できない。\n"
             "O・ドライブ-闇x１と火x１と自然x１(このクリーチャーを"
             "召喚する時、自分のマナゾーンでさらに闇１枚と火１枚と"
             "自然１枚をタップしてもよい。そうした場合、次の能力を"
             "得る)\n"
             "このクリーチャーをバトルゾーンに出した時、相手の手札の"
             "ほうが自分より多い場合、同じ枚数になるようにカードを"
             "引いてもよい。")

_DIFF_DRAW = {"sum": [{"count": {"zone": "hand", "owner": "opp"}},
                      {"mul": [-1, {"count": {"zone": "hand",
                                              "owner": "you"}}]}]}

FORM_1486 = {
    "id": "T1486", "name": "T1486 デリンダー型",
    "types": ["creature"], "civs": ["light", "water"], "cost": 2,
    "power": 3000,
    "races": ["グレートメカオー", "キカイヒーロー"], "mana": 1,
    "keywords": ["blocker", "cannot_attack_player"],
    "o_drive": {"civs": {"darkness": 1, "fire": 1, "nature": 1}},
    "text": TEXT_1486,
    "abilities": [
        {"kind": "trigger", "odrive": True,
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "if",
              "cond": {"cmp": [{"count": {"zone": "hand",
                                          "owner": "opp"}},
                               ">",
                               {"count": {"zone": "hand",
                                          "owner": "you"}}]},
              "then": [{"op": "may",
                        "body": [{"op": "draw",
                                  "count": _DIFF_DRAW}]}]}]}],
}

# マナ構成: 光（コストの文明）＋水＋闇・火・自然（O・ドライブ用）
MANA = ["T004", "T003", "T022", "T005", "T001"]


def test_pilot568_parse_and_skeleton():
    d = find(PROTO, "T1486")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1486
    parse_card(d, TABLES)


def _drive(yes_no_answers):
    """play:T1486 を選び、コスト支払いでは闇・火・自然を残し、
    yes_no には yes_no_answers を順に答えるドライバ。"""
    state = {"yn": 0, "played": False}

    def drive(e, d, keys):
        if d["kind"] == "main" and not state["played"]:
            if "play:T1486" in keys:
                e.answer([keys.index("play:T1486")])
                state["played"] = True
                return True
        if d["kind"] == "pay_mana":
            for i, o in enumerate(d["options"]):
                tapped = set(o.get("cids") or [])
                left = {}
                for c in e.zlist("mana", 0):
                    if c not in tapped:
                        for cv in e.chars(c)["civs"]:
                            left[cv] = left.get(cv, 0) + 1
                if all(left.get(cv, 0) >= 1
                       for cv in ("darkness", "fire", "nature")):
                    e.answer([i])
                    return True
            e.answer([0])
            return True
        if d["kind"] == "yes_no":
            ans = yes_no_answers[min(state["yn"],
                                     len(yes_no_answers) - 1)]
            state["yn"] += 1
            e.answer([keys.index("yes" if ans else "no")])
            return True
        return False

    return drive


def _settle(e, done, drive, max_steps=120):
    for _ in range(max_steps):
        if done(e):
            return True
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if drive(e, d, keys):
            continue
        e.answer([keys.index("pass")] if "pass" in keys
                 else list(range(d["min"])))
    return done(e)


def _in_bz(e, defn="T1486"):
    return any(e.s.cards[c].defn == defn for c in e.zlist("bz", 0))


def test_pilot568_paid_may_draws_until_equal(rules):
    """O・ドライブを払い、相手の手札4枚 > 自分0枚。
    may を受けると4枚引いて同数になる。"""
    e = setup(rules,
              {"hand": ["T1486"], "mana": MANA, "shield": ["T001"] * 5},
              {"hand": ["T001"] * 4, "shield": ["T001"] * 5})
    ok = _settle(e,
                 lambda e: _in_bz(e) and len(e.zlist("hand", 0)) == 4,
                 _drive([True, True]))
    assert ok
    # ちょうど4枚引いた（山札 20→16）。相手の手札の照合は
    # 観測時点が相手のターン開始ドローを含むため主検証にしない。
    assert len(e.zlist("deck", 0)) == 16


def test_pilot568_paid_may_declined(rules):
    """O・ドライブを払っても may を断れば引かない。"""
    e = setup(rules,
              {"hand": ["T1486"], "mana": MANA, "shield": ["T001"] * 5},
              {"hand": ["T001"] * 4, "shield": ["T001"] * 5})
    ok = _settle(e,
                 lambda e: _in_bz(e) and len(e.zlist("hand", 0)) == 0
                 and len(e.zlist("deck", 0)) == 20,
                 _drive([True, False]))
    assert ok


def test_pilot568_not_paid_no_draw(rules):
    """O・ドライブを払わなければ、得る能力自体が無い。"""
    e = setup(rules,
              {"hand": ["T1486"], "mana": MANA, "shield": ["T001"] * 5},
              {"hand": ["T001"] * 4, "shield": ["T001"] * 5})
    ok = _settle(e,
                 lambda e: _in_bz(e) and len(e.zlist("hand", 0)) == 0
                 and len(e.zlist("deck", 0)) == 20,
                 _drive([False]))
    assert ok


def test_pilot568_not_behind_no_draw(rules):
    """対照: 相手の手札が自分以下なら、払っても引かない。"""
    e = setup(rules,
              {"hand": ["T1486", "T001", "T001"], "mana": MANA,
               "shield": ["T001"] * 5},
              {"hand": ["T001"], "shield": ["T001"] * 5})
    ok = _settle(e,
                 lambda e: _in_bz(e) and len(e.zlist("hand", 0)) == 2
                 and len(e.zlist("deck", 0)) == 20,
                 _drive([True]))
    assert ok
