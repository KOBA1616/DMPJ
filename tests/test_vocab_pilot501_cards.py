"""語彙パイロット第501弾（cards 側）:
guardman_untap_variant（このクリーチャーを
アンタップして、相手クリーチャーの攻撃先を
このクリーチャーまたは自分のタップしている
クリーチャーに変更してもよい、pure 2件全件）
— 対象:
- dmbd04-014 奇石 トーパズ（proto T1361 型、
  alias dmrp02-060 は独立した rejects 行なし）
- dmex13-004 星の導き 翔天（proto T1362 型、
  alias dmrp01-002 は独立した rejects 行なし）

形は tests/test_vocab_pilot501.py の FORM
参照（ドリフト: 第171弾 attack_redirect の
activate {cost: {untap: self}, redirect: true}。
追加語彙・エンジン変更なし）。

ラウンド535で登録（新規登録2件・alias
畳み込み0件・stale クリーンアップ0件・
差し戻し0件。converted 10,527→10,529 /
rejects 1,773→1,771）。guardman_untap_variant
は完全解消。

注意: conftest を import すると
DMSIM_SKIP_CONVERTED が復活するので
_conv_cache を直接使う（第319弾以降の作法）。
"""
import copy
import json
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards import cardstore  # noqa: E402
from dmsim.cards.defs import DATA, load_rules, load_tables, parse_card  # noqa: E402
from dmsim.cards.identity import aliases_for, canon_id  # noqa: E402
from tests._conv_cache import PROTO, find, proto_card  # noqa: E402
from tests.test_vocab_pilot501 import FORMS, PROTO_OF, _build, _cid, _drive, _shields, _tap  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "guardman_untap_variant"
TOPAZ = "dmbd04-014"
SHOTEN = "dmex13-004"
ALIASES = {TOPAZ: ["dmrp02-060"], SHOTEN: ["dmrp01-002"]}
OFFICIAL_FILE = {TOPAZ: "bd04.jsonl", SHOTEN: "ex13.jsonl"}


def _reject_rows():
    return [json.loads(x) for x in
            (ROOT / "data/cards/raw/rejects.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]


def _official(cid, product_file):
    rows = [json.loads(x) for x in
            (ROOT / "data/cards/raw/by_product" / product_file)
            .read_text(encoding="utf-8").splitlines() if x.strip()]
    return next(r for r in rows if r["id"] == cid)


def test_family_resolved():
    rows = _reject_rows()
    fam = [r["id"] for r in rows if (r.get("gaps") or []) == [GAP]]
    assert fam == []
    for tid, form in FORMS.items():
        a = find(CONVERTED, tid)
        assert a is not None
        assert {k: v for k, v in a.items() if k != "source"} == \
            {"id": tid, **{k: v for k, v in form.items()
                           if k != "id"}}
        assert not (a.get("source") or {}).get("unsupported")
        assert ((a.get("source") or {}).get("aliases") or []) == \
            ALIASES[tid]


def test_identity_not_stale():
    for tid, als in ALIASES.items():
        assert canon_id(tid) == tid
        assert aliases_for(FORMS[tid]["name"], tid) == als
        for al in als:
            assert canon_id(al) == tid


def test_not_registered_anywhere_else():
    for tid in (*FORMS, *[al for als in ALIASES.values()
                          for al in als]):
        for f in ("data/cards/real.yaml",
                  "data/cards/real_akashic.yaml",
                  "data/cards/real_vocab.yaml",
                  "data/cards/real_zone.yaml"):
            assert find(str(ROOT / f), tid) is None, (f, tid)
        assert find(str(PROTO), tid) is None


def test_submit_form_parse_and_match_proto():
    for tid, form in FORMS.items():
        d = parse_card(copy.deepcopy(form), TABLES)
        assert d.abilities[-len(form["abilities"]):] == \
            form["abilities"]
        proto = proto_card(PROTO_OF[tid])
        assert proto["name"] == form["name"]
        for k in ("types", "civs", "cost", "power", "races",
                  "mana", "neo", "evolve_from", "text",
                  "keywords", "abilities"):
            if k in form:
                assert proto[k] == form[k], k


def test_official_row_consistency():
    for tid, form in FORMS.items():
        off = _official(tid, OFFICIAL_FILE[tid])
        assert off["name"] == form["name"]
        assert int(off["cost"]) == form["cost"]
        assert int(str(off["power"]).rstrip("+")) == form["power"]
        assert off["text"] == form["text"]
        assert off["race"].split("/") == form["races"]


# ---------- 登録カード実挙動 ----------

@pytest.fixture(scope="module")
def rules():
    return load_rules()


def test_registered_topaz_redirect_to_self(rules):
    """登録済み奇石 トーパズ: タップしている
    トーパズをアンタップして攻撃先を自身に変更
    すると、攻撃クリーチャーとバトルして
    破壊され、シールドは割れない。"""
    e = _build(rules,
               {"bz": ["T005"], "deck": ["T001"] * 15},
               {"bz": [TOPAZ], "deck": ["T001"] * 15})
    _tap(e, 1, TOPAZ)
    topaz = _cid(e, 1, TOPAZ)
    atk = _cid(e, 0, "T005")
    before = _shields(e, 1)
    st = _drive(e, attack="T005",
                redirect_key=f"redirect:{TOPAZ}:0:{TOPAZ}:{TOPAZ}",
                stop=lambda e: e.s.active == 1)
    assert st.get("attacked") and st.get("redirected")
    assert e.s.cards[topaz].zone == "graveyard"
    assert e.s.cards[atk].zone == "bz"
    assert _shields(e, 1) == before


def test_registered_shoten_turn_start_puts_creature(rules):
    """登録済み星の導き 翔天: 相手のターンの
    はじめに翔天がタップしていたら、手札の
    光クリーチャー（T004）を出せる。"""
    e = _build(rules,
               {"deck": ["T001"] * 15},
               {"bz": [SHOTEN], "hand": ["T004"],
                "deck": ["T001"] * 15})
    _tap(e, 1, SHOTEN)
    _drive(e, stop=lambda e: any(
        e.s.cards[c].defn == "T004" for c in e.zlist("bz", 1)))
    put = next(c for c in e.zlist("bz", 1)
               if e.s.cards[c].defn == "T004")
    assert e.s.cards[put].controller == 1
