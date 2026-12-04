"""語彙パイロット第591弾: compare_card_cost_to_attacker
（自分のクリーチャーが攻撃する時、山札の上から1枚目を
表向きにし、攻撃クリーチャーと同じコストのクリーチャー
またはタマシードなら出す。そうでなければ手札に加える、
pure 1件）。

新語彙なし。部品はすべて確立済み:
- 誘発は when {event: attack, subject: {owner: you,
  filter: {types: [creature]}}} の第三者観測形
  （dm23bd4-036 バルガザルムスの確立形。attack レコード
  の subject は攻撃クリーチャー＝dm22ex2-003 の先例）。
- 公開は choose {from_top: 1, look: true, count: 1}
  as t（バルガライザー dm23bd4-025 の確立形）。
- 「攻撃しているクリーチャーと同じコスト」は exists
  {ref: t, filter: {types: [creature, tamaseed],
  cost_le: {cost_of: event.subject}, cost_ge:
  {cost_of: event.subject}}} の同値対（第619・620弾の
  確立形を exists の中に入れた形。cost_of の
  event.subject 直接参照は第620・623弾）。
- 「出す」は move {ref: t, to: bz, reason: put}。
  山札上から表向き→出す の登録先例 dm23bd4-031 /
  dm23bd4-041 は play_free だが、submit の lint が
  「play_free は召喚・唱えるの意味。原文に召喚が無い」
  と警告し、原文の動詞「出す」に合わせる申し送り
  （reason は原文の動詞で判断）に従って put を採用
  した（play_free は 112.3g で召喚したことになり、
  本カードの「出す」は召喚ではない）。
  「そうでなければ、手札に加える」は move
  {ref: t, to: hand, reason: draw}（バルガザルムスの
  else と同形）。
残っていた dm22rp1-021 は「公開したカードのコストと
攻撃クリーチャーのコストを比較する式が無い」とされた
ドリフトで、フィルタ値に cost_of の式を書けるように
なったことで正確に表せる。
- T1511 暴竜爵の爪型: dm22rp1-021 と同形。
踏み台: T068（コスト3の攻撃役）/ T202（コスト3の
山札役クリーチャー）/ T112（コスト5の攻撃役）/
T079（コスト6の攻撃役）/ T1510（コスト6の呪文・
山札役）/ T001（コスト2の山札役・盾役）。
山札は filler で一色にし、公開されるカードを固定する。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1511 = ("自分のクリーチャーが攻撃する時、自分の山札の"
             "上から１枚目を表向きにする。それが攻撃している"
             "クリーチャーと同じコストの、クリーチャーまたは"
             "タマシードなら出す。そうでなければ、手札に加える。")

FORM_1511 = {
    "id": "T1511", "name": "T1511 暴竜爵の爪型",
    "types": ["tamaseed"], "civs": ["fire"], "cost": 5,
    "mana": 1,
    "text": TEXT_1511,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "attack",
                  "subject": {"owner": "you",
                              "filter": {"types": ["creature"]}}},
         "effect": [
             {"op": "choose",
              "select": {"zone": "deck", "owner": "you",
                         "from_top": 1, "look": True, "count": 1},
              "as": "t"},
             {"op": "if",
              "cond": {"exists": {"ref": "t",
                                  "filter": {
                                      "types": ["creature",
                                                "tamaseed"],
                                      "cost_le": {
                                          "cost_of": "event.subject"},
                                      "cost_ge": {
                                          "cost_of": "event.subject"}}}},
              "then": [{"op": "move",
                        "select": {"ref": "t", "count": "all"},
                        "to": "bz", "reason": "put"}],
              "else": [{"op": "move",
                        "select": {"ref": "t", "count": "all"},
                        "to": "hand", "reason": "draw"}]}]}],
}


def test_pilot591_parse_and_skeleton():
    d = find(PROTO, "T1511")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1511
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _run(rules, attacker, filler):
    """T1511 を場に置き、attacker でプレイヤーを攻撃する。
    山札は filler で一色。相手の charge 決定で止める。"""
    e = setup(rules,
              {"bz": ["T1511", attacker],
               "mana": ["T001"] * 3,
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler=filler, deck_size=20)
    attacked = False
    for _ in range(600):
        d = e.advance()
        assert d is not None
        if d["kind"] == "charge" and d["player"] == 1:
            return e
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "attack" and d["player"] == 0 \
                and not attacked \
                and f"attack:{attacker}:player" in keys:
            e.answer([keys.index(f"attack:{attacker}:player")])
            attacked = True
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("相手の charge に到達しなかった")


def test_pilot591_put_matching_creature(rules):
    """コスト3の T068 が攻撃し、公開されたコスト3の
    クリーチャー T202 がバトルゾーンに出る。"""
    e = _run(rules, "T068", "T202")
    assert _defns(e, "bz", 0) == ["T068", "T1511", "T202"]
    assert _defns(e, "hand", 0) == []
    assert len(e.zlist("deck", 0)) == 19


def test_pilot591_put_matching_tamaseed(rules):
    """コスト5の T112 が攻撃し、公開されたコスト5の
    タマシード T1511 がもう1枚バトルゾーンに出る。"""
    e = _run(rules, "T112", "T1511")
    assert _defns(e, "bz", 0) == ["T112", "T1511", "T1511"]
    assert _defns(e, "hand", 0) == []
    assert len(e.zlist("deck", 0)) == 19


def test_pilot591_cost_mismatch_to_hand(rules):
    """対照: コスト3の攻撃で公開されたコスト2の T001 は
    手札に加わる（出ない）。"""
    e = _run(rules, "T068", "T001")
    assert _defns(e, "bz", 0) == ["T068", "T1511"]
    assert _defns(e, "hand", 0) == ["T001"]
    assert len(e.zlist("deck", 0)) == 19


def test_pilot591_spell_to_hand_even_same_cost(rules):
    """対照: コスト6の T079 が攻撃し、同じコスト6でも
    呪文（T1510）は出ずに手札に加わる（種類の条件）。"""
    e = _run(rules, "T079", "T1510")
    assert _defns(e, "bz", 0) == ["T079", "T1511"]
    assert _defns(e, "hand", 0) == ["T1510"]
    assert len(e.zlist("deck", 0)) == 19
