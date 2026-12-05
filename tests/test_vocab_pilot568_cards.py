"""語彙パイロット第568弾の実カード parse テスト（ラウンド602で登録）。

draw_until_hand_equal 家族1件:
- dm27-013 機械提督デリンダー（O・ドライブ-闇x1と火x1と自然x1で
  得る能力: 出た時、相手の手札のほうが自分より多い場合、
  同じ枚数になるようにカードを引いてもよい）
実挙動は full_rules で実カード自身を固定する。
"""
from pathlib import Path

from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

TEXT = ("マナゾーンに置く時、このカードはタップして置く。\n"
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

FORM = {
    "id": "dm27-013", "name": "機械提督デリンダー",
    "types": ["creature"], "civs": ["light", "water"], "cost": 2,
    "power": 3000,
    "races": ["グレートメカオー", "キカイヒーロー"], "mana": 1,
    "keywords": ["blocker", "cannot_attack_player"],
    "o_drive": {"civs": {"darkness": 1, "fire": 1, "nature": 1}},
    "text": TEXT,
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


def test_delinder_registered_form():
    d = find(CONV, "dm27-013")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    assert d["source"]["aliases"] == ["dm27-013cc"]


def _drive(yes_no_answers):
    state = {"yn": 0, "played": False}

    def drive(e, d, keys):
        if d["kind"] == "main" and not state["played"]:
            if "play:dm27-013" in keys:
                e.answer([keys.index("play:dm27-013")])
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


def _in_bz(e):
    return any(e.s.cards[c].defn == "dm27-013"
               for c in e.zlist("bz", 0))


def test_delinder_paid_may_draws_until_equal():
    """実カード: O・ドライブを払い、相手の手札4枚 > 自分0枚。
    may を受けると4枚引いて同数になる。"""
    e = setup(full_rules(),
              {"hand": ["dm27-013"], "mana": MANA,
               "shield": ["T001"] * 5},
              {"hand": ["T001"] * 4, "shield": ["T001"] * 5})
    ok = _settle(e,
                 lambda e: _in_bz(e) and len(e.zlist("hand", 0)) == 4,
                 _drive([True, True]))
    assert ok
    assert len(e.zlist("deck", 0)) == 16


def test_delinder_not_paid_no_draw():
    """実カード: O・ドライブを払わなければ引かない。"""
    e = setup(full_rules(),
              {"hand": ["dm27-013"], "mana": MANA,
               "shield": ["T001"] * 5},
              {"hand": ["T001"] * 4, "shield": ["T001"] * 5})
    ok = _settle(e,
                 lambda e: _in_bz(e) and len(e.zlist("hand", 0)) == 0
                 and len(e.zlist("deck", 0)) == 20,
                 _drive([False]))
    assert ok
