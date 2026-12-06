"""第742弾パイロット: spell_replay（唱えた呪文そのものをもう一度唱える）。

実カード2件:
- dmrp18-036 かっ飛ばす者 ラカン:
  「自分の手札から呪文を唱えた時、このクリーチャーを破壊してもよい。
  そうしたら、その呪文をもう一度、墓地からコストを支払わずに唱える」
- dm24ex3-rp2s04 文藍月 Drache der'Zen（ハイパーモードの能力）:
  「自分の手札から呪文を唱えた時、その呪文を自分の墓地からもう一度、
  コストを支払わずに唱えてもよい」

どちらも rejects では「呪文の再演を表す語彙が無い」とされていたが、
新語彙なしで書ける:
- 誘発は when {event: cast, from: hand, subject: {owner: you,
  filter: {types: [spell]}}}（cast イベントは from を持ち、_match_when が
  照合する。第741弾ロマノフの墓地からの唱えは from: graveyard なので
  誤って誘発しない）。
- 「その呪文」は墓地から名前で引く。event.subject の ref は唱えた時点の
  gen を持ち、解決後に墓地へ移った呪文とは alive 照合（400.8）で一致
  しないため {ref: event.subject} では拾えない。name_of は gen を見ず
  名前だけを読むので、play_free の select を
  {zone: graveyard, owner: you, filter: {types: [spell],
  name: {name_of: event.subject}}} として「唱えた呪文と同じ名前の呪文」
  を選ぶ（第140弾の name_of 先例。同名コピーは代替可能で等価）。
- 「破壊してもよい。そうしたら」は may の中で move（reason: destroy）に
  as: paid を付け、if {exists: {ref: paid}} で続ける既存イディオム
  （メテオバーンと同じ）。
- der'Zen は partial の流儀どおり {hyper: true} 条件の trigger で表す
  （converted 内に先例あり）。

T1724 ラカン型 / T1725 デルツェン型で検証する:
(1) ラカン型が場にいる時に手札から呪文（T056）を唱えると、1体破壊の後に
    誘発し、ラカン型を破壊すると同じ呪文がもう一度唱えられて2体目も
    破壊される。再演された呪文は墓地に置かれる。
(2) may を断ると再演されず、ラカン型も場に残る（対照）。
(3) デルツェン型はハイパーモードの時だけ再演し、非ハイパーでは
    再演しない（対照）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402

TABLES = load_tables()

_CAST_WHEN = {"event": "cast", "from": "hand",
              "subject": {"owner": "you", "filter": {"types": ["spell"]}}}

# 「その呪文」は墓地から名前で引く。event.subject の ref は唱えた時点の
# gen を持ち、解決後に墓地へ移った呪文とは alive 照合で一致しないため、
# {ref: event.subject} では拾えない。name_of は gen を見ずに名前だけを
# 読む（_expr_refs）ので、filter {name: {name_of: event.subject}} で
# 「唱えた呪文と同じ名前の呪文」を墓地から選ぶ形にする（第140弾の先例。
# 同名コピーは代替可能なので「その呪文」と等価）。
_RECAST = {"op": "play_free",
           "select": {"zone": "graveyard", "owner": "you", "count": 1,
                      "filter": {"types": ["spell"],
                                 "name": {"name_of": "event.subject"}}}}

FORM_DMRP18_036 = {
    "id": "dmrp18-036",
    "name": "かっ飛ばす者 ラカン",
    "types": ["creature"], "civs": ["water"], "cost": 4, "power": 3000,
    "races": ["ムートピア"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [{"op": "draw", "count": 1}]},
        {"kind": "trigger", "when": _CAST_WHEN,
         "effect": [
             {"op": "may", "body": [
                 {"op": "move", "select": {"ref": "self", "count": 1},
                  "to": "graveyard", "reason": "destroy", "as": "paid"},
                 {"op": "if", "cond": {"exists": {"ref": "paid"}},
                  "then": [_RECAST]}]}]}],
    "mana": 1,
    "text": "このクリーチャーが出た時、カードを１枚引く。\n自分の手札から呪文を唱えた時、このクリーチャーを破壊してもよい。そうしたら、その呪文をもう一度、墓地からコストを支払わずに唱える。",
    "source": {"official": "dmrp18-036", "review": "pending"},
}

FORM_DM24EX3_RP2S04 = {
    "id": "dm24ex3-rp2s04",
    "name": "文藍月 Drache der'Zen",
    "types": ["creature"], "civs": ["water"], "cost": 4, "power": 6000,
    "races": ["マジック・コマンド・ドラゴン", "超化獣"],
    "keywords": ["blocker", "double_breaker"],
    "hyper": True,
    "abilities": [
        {"kind": "static", "affects": "self", "mod": {"power": 5000},
         "if": {"hyper": True}},
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self"},
         "effect": [
             {"op": "may", "body": [
                 {"op": "play_free",
                  "select": {"zone": "hand", "owner": "you", "count": 1,
                             "filter": {"types": ["spell"], "civs": ["water"],
                                        "cost_le": 5}}}]}]},
        {"kind": "trigger", "if": {"hyper": True}, "when": _CAST_WHEN,
         "effect": [
             {"op": "may", "body": [_RECAST]}]}],
    "mana": 1,
    "text": "ブロッカー\nW・ブレイカー\nこのクリーチャーが攻撃する時、水のコスト５以下の呪文を１枚、自分の手札からコストを支払わずに唱えてもよい。\nハイパー化：自分の他のクリーチャーを１体タップする。（自分のメインステップ中に、ハイパーモードを解放できる。ハイパーモードは次の自分のターンのはじめまで続く）",
    "source": {"official": "dm24ex3-rp2s04", "review": "pending",
               "aliases": ["dm24ex3-rp2sec03", "dm24rp2-s04", "dm24rp2-sec03"]},
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot742_parse():
    parse_card(copy.deepcopy(FORM_DMRP18_036), TABLES)
    parse_card(copy.deepcopy(FORM_DM24EX3_RP2S04), TABLES)
    parse_card(find(PROTO, "T1724"), TABLES)
    parse_card(find(PROTO, "T1725"), TABLES)


def test_pilot742_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    import json
    import pathlib
    schema = json.loads(
        (pathlib.Path(__file__).resolve().parent.parent
         / "data/schema/card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    for form in (FORM_DMRP18_036, FORM_DM24EX3_RP2S04):
        errs = list(v.iter_errors(copy.deepcopy(form)))
        assert not errs, [str(e)[:200] for e in errs]


def test_pilot742_invalid_forms():
    bad = copy.deepcopy(FORM_DMRP18_036)
    bad["abilities"][1]["when"]["event"] = "sing"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_DMRP18_036)
    bad["abilities"][1]["when"]["from"] = "pocket"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _drive(e, play_key=None, may="yes", on_main=None):
    s = e.s
    for _ in range(300):
        d = e.advance()
        if d is None or s.result is not None:
            return
        kind = d["kind"]
        opts = d["options"]
        keys = [o["key"] for o in opts]
        if kind == "main" and on_main is not None:
            on_main()
            on_main = None
        if kind == "main" and play_key and play_key in keys:
            e.answer([keys.index(play_key)])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "yes_no":
            e.answer([keys.index(may)])
        elif kind == "choose_cards":
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if s.active == 1:
            return


def _defns(e, zone, p=0):
    return [e.s.cards[c].defn for c in e.s.zones[zone][p]]


def _bz(e, p):
    # bz は共有ゾーン（zones["bz"][0] に両者が入り owner で区別する）
    return [e.s.cards[c].defn for c in e.s.zones["bz"][0]
            if e.s.cards[c].owner == p]


def _setup(rules, host):
    return scenario.build(rules, {
        "p0": {"bz": [host], "hand": ["T056"], "mana": ["T008"] * 3,
               "shield": ["T001"], "deck": ["T001"] * 8},
        "p1": {"bz": ["T001", "T004"],
               "shield": ["T001"] * 3, "deck": ["T001"] * 8},
        "seed": 5})


def test_pilot742_lakan_recasts_cast_spell(rules):
    e = _setup(rules, "T1724")
    _drive(e, play_key="play:T056")
    assert "T001" in _defns(e, "graveyard", p=1)
    assert "T004" in _defns(e, "graveyard", p=1)   # 再演でもう1体破壊
    assert "T1724" in _defns(e, "graveyard")        # 代償に自身を破壊
    assert "T056" in _defns(e, "graveyard")         # 再演後は墓地へ


def test_pilot742_lakan_decline_no_recast(rules):
    e = _setup(rules, "T1724")
    _drive(e, play_key="play:T056", may="no")
    gy1 = _defns(e, "graveyard", p=1)
    assert len(gy1) == 1                            # 破壊は最初の1体だけ
    assert "T1724" in _bz(e, 0)                     # ラカン型は場に残る


def test_pilot742_derzen_recast_only_in_hyper(rules):
    e = _setup(rules, "T1725")

    def _hyper_on():
        # ハイパーモードは自分のターンのはじめに解ける（st_start）ため、
        # 旗はメインステップに入ってから立てる（実ゲームではメイン中に解放する）
        for c in e.s.zones["bz"][0]:
            if e.s.cards[c].defn == "T1725":
                e.s.mut_card(c).hyper = True

    _drive(e, play_key="play:T056", on_main=_hyper_on)
    gy1 = _defns(e, "graveyard", p=1)
    assert len(gy1) == 2                            # ハイパー時は再演で2体破壊
    assert "T1725" in _bz(e, 0)                     # 自身は破壊しない

    e = _setup(rules, "T1725")
    _drive(e, play_key="play:T056")
    gy1 = _defns(e, "graveyard", p=1)
    assert len(gy1) == 1                            # 非ハイパーでは再演しない
