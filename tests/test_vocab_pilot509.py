"""語彙パイロット第509弾:
shield_force_filter（「シールド・フォース」
能力を持つクリーチャーを filter で絞る、
pure 2件全件）— filter キー sforce の追加
（defs / schema / エンジン / Rust）。

gap 名 shield_force_filter と partial の
注記「シールド・フォースを filter で絞る
語彙が無い」は、filter に定義ベースの
述語（partner〔第260弾〕等）はあったが
シールド・フォース用が無かったため:

- filter キー sforce（真偽）を追加した:
  defs.py FILTER_KEYS に追加＋bool 検証、
  schema.py は FILTER_KEYS から生成する
  ため再生成のみ（差分は sforce の3箇所）、
  selectors.py filter_match は「定義に
  sforce_link の誘発か sforce 印の能力が
  あるか」で判定する（紐付けの有無では
  ない。原文は能力を持つこと自体を数える）、
  Rust の filter_ok にも同じ判定を追加
  （hyper / exlife と同型の同期。Rust の
  再ビルドはこの環境では行わない）。
- フォース・オペレーションの「１体に
  つき１枚引く」は draw の count に
  {count: {zone: bz, owner: you, filter:
  {types: [creature], sforce: true}}}
  を渡す確立形（dm22rp2x-tf6 の count 式
  先例）。
- フォース・リローデッドの「手札に戻す。
  その後、バトルゾーンに出してもよい」は
  move {to: hand, reason: return, as:
  back} → may [move {select: {ref: back},
  to: bz, reason: put}]（「出す」は
  move reason: put。第502弾の教訓）。

対象は pure 2件全件:
- dm28-021 フォース・オペレーション
  （水 / コスト3 呪文、proto T1377 型、
  alias 無し）
- dm30-025 フォース・リローデッド
  （水 / コスト1 呪文、proto T1378 型、
  alias 無し）
対象とも real.yaml / real_akashic.yaml /
real_vocab.yaml / real_zone.yaml /
proto.yaml / converted.yaml のいずれにも
未登録（選定段階で実測。canon は両件とも
自身と一致することも確認済み）。text は
公式行（by_product）に一致。

センサス（rejects 1,757件）: pure 1,611件 /
multi 128件 / 空 gaps 18件。

注意: conftest を import すると
DMSIM_SKIP_CONVERTED が復活するので
scenario.build を直接使う（第319弾以降の作法）。
"""
import copy
import json
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card
from dmsim.base.workspace import load_rules  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import proto_card  # noqa: E402

TABLES = load_tables()

_SFORCE_FILTER = {"types": ["creature"], "sforce": True}

FORM_FORCE_OP = {
    "id": "dm28-021", "name": "フォース・オペレーション",
    "types": ["spell"], "civs": ["water"],
    "cost": 3, "mana": 1,
    "text": ("S・トリガー(この呪文をシールドゾーンから手札に加える時、コストを支払わずにすぐ唱えてもよい)\n"
             "バトルゾーンにある自分の、「シールド・フォース」能力を持つクリーチャー１体につき１枚、カードを引く。"),
    "keywords": ["s_trigger"],
    "spell": [
        {"op": "draw",
         "count": {"count": {"zone": "bz", "owner": "you",
                             "filter": dict(_SFORCE_FILTER)}}}]}

FORM_FORCE_RELOADED = {
    "id": "dm30-025", "name": "フォース・リローデッド",
    "types": ["spell"], "civs": ["water"],
    "cost": 1, "mana": 1,
    "text": ("S・トリガー\n"
             "バトルゾーンにある自分の、「シールド・フォース」を持つクリーチャーを１体、自分の手札に戻す。その後、そのクリーチャーをバトルゾーンに出してもよい。"),
    "keywords": ["s_trigger"],
    "spell": [
        {"op": "move",
         "select": {"zone": "bz", "owner": "you",
                    "filter": dict(_SFORCE_FILTER), "count": 1},
         "to": "hand", "reason": "return", "as": "back"},
        {"op": "may", "body": [
            {"op": "move", "select": {"ref": "back"},
             "to": "bz", "reason": "put"}]}]}

FORMS = {"dm28-021": FORM_FORCE_OP,
         "dm30-025": FORM_FORCE_RELOADED}
PROTO_OF = {"dm28-021": "T1377", "dm30-025": "T1378"}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def _zone_defns(e, zone, player):
    return [e.s.cards[c].defn for c in e.zlist(zone, player)]


def _bz_defns(e, player):
    """バトルゾーンは共有ゾーンなので、持ち主で
    絞ってそのプレイヤーのクリーチャーを数える。"""
    return [e.s.cards[c].defn for c in e.zlist("bz", 0)
            if e.s.cards[c].owner == player]


def _drive(e, play=None, stop=None, may_yes=True, max_steps=1500):
    state = {}
    for _ in range(max_steps):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        if stop and stop(e):
            break
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if play and not state.get("played") and kind == "main" \
                and f"play:{play}" in keys:
            e.answer([keys.index(f"play:{play}")])
            state["played"] = True
        elif "yes" in keys and "no" in keys:
            e.answer([keys.index("yes" if may_yes else "no")])
        elif "yes" in keys:
            e.answer([keys.index("yes")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "declare_strigger":
            e.answer([])
        else:
            e.answer(list(range(d.get("min", 0))))
    return state


# ---------- parse / validation ----------

def test_pilot509_proto_parse(rules):
    for cid, form in FORMS.items():
        c = proto_card(PROTO_OF[cid])
        for k in ("name", "types", "civs", "cost", "power",
                  "races", "mana", "text", "abilities",
                  "spell", "keywords"):
            if k in form:
                assert c[k] == form[k], (PROTO_OF[cid], k)
        d = rules.cards[PROTO_OF[cid]]
        if "abilities" in form:
            assert d.abilities[-len(form["abilities"]):] == \
                form["abilities"]
        if "spell" in form:
            assert d.spell == form["spell"]


def test_pilot509_forms_raw_parse():
    for form in FORMS.values():
        d = parse_card(copy.deepcopy(form), TABLES)
        if "abilities" in form:
            assert d.abilities[-len(form["abilities"]):] == \
                form["abilities"]
        if "spell" in form:
            assert d.spell == form["spell"]


def test_pilot509_forms_match_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    from pathlib import Path
    schema = json.loads(
        (Path(__file__).resolve().parents[1]
         / "data/schema/card.schema.json")
        .read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    for form in FORMS.values():
        errs = [e.message[:200] for e in
                v.iter_errors(copy.deepcopy(form))][:2]
        assert not errs, errs


def test_pilot509_invalid_forms():
    bad = copy.deepcopy(FORM_FORCE_OP)
    bad["spell"][0]["count"]["count"]["filter"]["sforce"] = "yes"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_FORCE_RELOADED)
    bad["spell"][0]["select"]["filter"]["sforcee"] = True
    del bad["spell"][0]["select"]["filter"]["sforce"]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def test_pilot509_force_op_draws_per_sforce_creature(rules):
    """フォース・オペレーション型: 自分の
    シールド・フォース持ち（T310・T311）の
    2体につき2枚引く（通常クリーチャー
    T001 は数えない）。"""
    e = _build(rules,
               {"hand": ["T1377"],
                "mana": ["T003", "T001", "T001"],
                "bz": ["T310", "T311", "T001"],
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    h0 = len(e.zlist("hand", 0))
    st = _drive(e, play="T1377",
                stop=lambda e: "T1377" in _zone_defns(e, "graveyard", 0))
    assert st.get("played")
    assert len(e.zlist("hand", 0)) == h0 + 1   # -1（唱えた）+2（ドロー）


def test_pilot509_force_op_no_sforce_no_draw(rules):
    """対照: シールド・フォース持ちがいなければ
    1枚も引かない。"""
    e = _build(rules,
               {"hand": ["T1377"],
                "mana": ["T003", "T001", "T001"],
                "bz": ["T001"],
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    h0 = len(e.zlist("hand", 0))
    st = _drive(e, play="T1377",
                stop=lambda e: "T1377" in _zone_defns(e, "graveyard", 0))
    assert st.get("played")
    assert len(e.zlist("hand", 0)) == h0 - 1   # 唱えた分だけ減る


def test_pilot509_force_reloaded_returns_and_puts_back(rules):
    """フォース・リローデッド型: シールド・
    フォース持ち T310 を手札に戻し、その後
    出し直す（T001 は対象にならない）。"""
    e = _build(rules,
               {"hand": ["T1378"], "mana": ["T003"],
                "bz": ["T310", "T001"], "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    st = _drive(e, play="T1378",
                stop=lambda e: "T1378" in _zone_defns(e, "graveyard", 0)
                and "T310" in _bz_defns(e, 0))
    assert st.get("played")
    assert "T310" in _bz_defns(e, 0)
    assert "T310" not in _zone_defns(e, "hand", 0)
    assert "T001" in _bz_defns(e, 0)


def test_pilot509_force_reloaded_decline_stays_in_hand(rules):
    """フォース・リローデッド型: 出し直さない
    場合は、戻した T310 は手札に残る。"""
    e = _build(rules,
               {"hand": ["T1378"], "mana": ["T003"],
                "bz": ["T310", "T001"], "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    st = _drive(e, play="T1378", may_yes=False,
                stop=lambda e: "T310" in _zone_defns(e, "hand", 0))
    assert st.get("played")
    assert "T310" in _zone_defns(e, "hand", 0)
    assert "T310" not in _bz_defns(e, 0)
    assert "T001" in _bz_defns(e, 0)
