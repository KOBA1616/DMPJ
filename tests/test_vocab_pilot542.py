"""語彙パイロット第542弾: enter_without_summon_trigger
（相手のクリーチャーが召喚以外の方法で手札から出た時に誘発）。

rejects の gap `enter_without_summon_trigger` は純粋1件
（dm22rp2x-030 星姫械 デネビア）。不足は誘発条件そのもので、
既存部品の組み合わせで足りることを固定する:
- when は第256弾の not_reason: summon（「召喚以外の方法で出た時」）
  ＋ from: hand ＋ subject {owner: opp, filter}（第520弾の replace と
  同じ when 形を trigger で使う）
- コスト上限は filter の cost_le に式 {cost_of: {ref: event.subject}}
  （第499弾の power_of {ref: event.*} と同系）
- 「手札から出す」は第536弾の確立形 move reason: put
  （play_free は召喚扱いになるため不可）
- 対象の「クリーチャーまたはタマシード」は filter の any_of

proto T1436 = 星姫械デネビア型。
"""
import copy
import json
from pathlib import Path

import pytest

from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
SCHEMA = json.loads((ROOT / "data" / "schema" / "card.schema.json")
                    .read_text(encoding="utf-8"))

FORM_DENEBIA = {
    "id": "T1436", "name": "星姫械デネビア型",
    "types": ["creature"], "civs": ["light"], "cost": 2, "power": 2000,
    "races": ["メカ・デル・ステラ"], "mana": 1,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "from": "hand", "to": "bz",
                  "not_reason": "summon",
                  "subject": {"owner": "opp",
                              "filter": {"types": ["creature"]}}},
         "effect": [
             {"op": "may",
              "body": [
                  {"op": "move",
                   "select": {"zone": "hand", "owner": "you",
                              "filter": {"civs": ["light"],
                                         "any_of": [{"types": ["creature"]},
                                                    {"types": ["tamaseed"]}],
                                         "cost_le": {"cost_of":
                                                     {"ref": "event.subject"}}},
                              "count": 1},
                   "to": "bz", "reason": "put"}]}]}],
    "text": ("相手のクリーチャーが召喚以外の方法で持ち主の手札から"
             "出た時、そのクリーチャーのコスト以下の、光のクリーチャー"
             "１体または光のタマシードを１枚、自分の手札から出してもよい。"),
}


def test_skeleton():
    d = find(PROTO, "T1436")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_DENEBIA


def test_parse():
    parse_card(find(PROTO, "T1436"), TABLES)


def test_schema():
    import jsonschema
    jsonschema.validate(find(PROTO, "T1436"), SCHEMA)


def test_invalid_forms():
    # 未知の reason の否定
    bad = copy.deepcopy(FORM_DENEBIA)
    bad["abilities"][0]["when"]["not_reason"] = "fly"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    # cost_le の値に未知の式
    bad = copy.deepcopy(FORM_DENEBIA)
    bad["abilities"][0]["effect"][0]["body"][0]["select"]["filter"]["cost_le"] = \
        {"bogus_of": {"ref": "event.subject"}}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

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


def _opp_puts_t706_hook(pick):
    """相手が T102 で T706（コスト4）を手札から出し、それに誘発した
    デネビア型の may を受けて pick を手札から出すフック。"""
    st = {}

    def hook(e, d, keys):
        if pick in _owners(e, "bz", 0):
            return "stop"
        if d["kind"] == "main" and d["player"] == 1 and not st.get("cast"):
            if "play:T102" in keys:
                st["cast"] = True
                return [keys.index("play:T102")]
            return None
        if d["kind"] == "choose_cards":
            for want in ("T706", pick):
                hit = next((i for i, o in enumerate(d["options"])
                            if e.s.cards[o["cid"]].defn == want), None)
                if hit is not None:
                    return [hit]
            return None
        if d["kind"] == "yes_no" and "yes" in keys:
            return [keys.index("yes")]
        return None

    return hook


def test_put_light_creature_within_cost(rules):
    """相手がコスト4を手札から出す（召喚でない）と誘発し、コスト以下の
    光クリーチャー（T103・コスト3）を手札から出せる。コスト超過の
    光クリーチャー（T157・コスト5）は対象にならず手札に残る。"""
    e = setup(rules,
              {"bz": ["T1436"], "hand": ["T103", "T157"]},
              {"hand": ["T102", "T706"],
               "mana": ["T706", "T001", "T001"]})
    _drive(e, _opp_puts_t706_hook("T103"))
    assert "T103" in _owners(e, "bz", 0)
    assert "T157" in _owners(e, "hand", 0)
    assert "T706" in _owners(e, "bz", 1)


def test_put_light_tamaseed_within_cost(rules):
    """タマシード側: コスト4の光タマシード（T404）も上限以下なら出せる。"""
    e = setup(rules,
              {"bz": ["T1436"], "hand": ["T404", "T157"]},
              {"hand": ["T102", "T706"],
               "mana": ["T706", "T001", "T001"]})
    _drive(e, _opp_puts_t706_hook("T404"))
    assert "T404" in _owners(e, "bz", 0)
    assert "T157" in _owners(e, "hand", 0)


def test_no_trigger_on_normal_summon(rules):
    """対照: 相手の通常召喚（reason: summon）では誘発しない。"""
    e = setup(rules,
              {"bz": ["T1436"], "hand": ["T103"]},
              {"hand": ["T004"], "mana": ["T004", "T001", "T001"]})
    st = {}

    def hook(e, d, keys):
        if "T004" in _owners(e, "bz", 1):
            return "stop"
        if d["kind"] == "main" and d["player"] == 1 and not st.get("played"):
            if "play:T004" in keys:
                st["played"] = True
                return [keys.index("play:T004")]
        return None

    _drive(e, hook)
    assert st.get("played")
    assert "T004" in _owners(e, "bz", 1)
    assert "T103" in _owners(e, "hand", 0)
    assert _owners(e, "bz", 0) == ["T1436"]


def test_no_trigger_on_own_put(rules):
    """対照: 自分のクリーチャーが手札から出ても（subject が相手でない）
    誘発しない。"""
    e = setup(rules,
              {"bz": ["T1436"], "hand": ["T102", "T001", "T103"],
               "mana": ["T706", "T001", "T001"]},
              {"bz": ["T001"]})
    st = {}

    def hook(e, d, keys):
        if "T001" in _owners(e, "bz", 0) and st.get("cast"):
            return "stop"
        if d["kind"] == "main" and d["player"] == 0 and not st.get("cast"):
            if "play:T102" in keys:
                st["cast"] = True
                return [keys.index("play:T102")]
            return None
        if d["kind"] == "choose_cards":
            hit = next((i for i, o in enumerate(d["options"])
                        if e.s.cards[o["cid"]].defn == "T001"), None)
            if hit is not None:
                return [hit]
        return None

    _drive(e, hook)
    assert st.get("cast")
    assert "T001" in _owners(e, "bz", 0)
    assert "T103" in _owners(e, "hand", 0)
