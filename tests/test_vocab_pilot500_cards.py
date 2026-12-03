"""語彙パイロット第500弾（cards 側）:
break_pre_event（このターン、その
クリーチャーの各ブレイクの前に、相手の
クリーチャーを1体破壊する、pure 2件）
— 対象:
- dmex02-010 ジョニー＆ジョラゴン
  〜Ｊの意志〜（proto T1360 型、alias 無し）
- dmex06-003 ブラッキング・ザ・ジョニーは
  差し戻し（公開3枚の着地＝各カードごとに
  上／下を選ぶ束の再配置に確立形が無い）

形は tests/test_vocab_pilot500.py の
FORM 参照（ドリフト: break_before 誘発
〔第239弾〕＋delayed_trigger の subject
{ref:} 束縛。追加語彙・エンジン変更なし）。

ラウンド534で登録（新規登録1件・alias
畳み込み1件〔promoy17-001。別 gap
master_breaker の行があったため手作業で
除去〕・stale クリーンアップ0件・
差し戻し1件。converted 10,526→10,527 /
rejects 1,775→1,773）。break_pre_event は
残り1件（dmex06-003）。

注意: conftest を import すると
DMSIM_SKIP_CONVERTED が復活するので
_conv_cache を直接使う（第319弾以降の
作法）。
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
from tests.test_vocab_pilot500 import FORMS, _build, _drive, _expand_destroy, _opp_creatures, _shields  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "break_pre_event"
JOHNNY = "dmex02-010"
BLACKING = "dmex06-003"
ALIASES = {JOHNNY: ["promoy17-001"]}
PROTO_OF = {JOHNNY: "T1360"}


def _reject_rows():
    return [json.loads(x) for x in
            (ROOT / "data/cards/raw/rejects.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]


def _official(cid, product_file):
    rows = [json.loads(x) for x in
            (ROOT / "data/cards/raw/by_product" / product_file)
            .read_text(encoding="utf-8").splitlines() if x.strip()]
    return next(r for r in rows if r["id"] == cid)


def test_target_registered():
    rows = _reject_rows()
    fam = sorted(r["id"] for r in rows
                 if (r.get("gaps") or []) == [GAP])
    assert fam == [BLACKING]  # 差し戻し1件が残る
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
    assert canon_id(BLACKING) == BLACKING


def test_not_registered_anywhere_else():
    for tid in (JOHNNY, BLACKING, *ALIASES[JOHNNY]):
        for f in ("data/cards/real.yaml",
                  "data/cards/real_akashic.yaml",
                  "data/cards/real_vocab.yaml",
                  "data/cards/real_zone.yaml"):
            assert find(str(ROOT / f), tid) is None, (f, tid)
        assert find(str(PROTO), tid) is None
    assert find(CONVERTED, BLACKING) is None


def test_submit_form_parse_and_match_proto():
    for tid, form in FORMS.items():
        d = parse_card(copy.deepcopy(form), TABLES)
        assert d.abilities[-len(form["abilities"]):] == \
            _expand_destroy(form["abilities"])
        proto = proto_card(PROTO_OF[tid])
        assert proto["name"] == form["name"]
        for k in ("types", "civs", "cost", "power", "races",
                  "mana", "text", "keywords", "abilities"):
            if k in form:
                assert proto[k] == form[k], k


def test_official_row_consistency():
    off = _official(JOHNNY, "ex02.jsonl")
    form = FORMS[JOHNNY]
    assert off["name"] == form["name"]
    assert int(off["cost"]) == form["cost"]
    assert int(str(off["power"]).rstrip("+")) == form["power"]
    assert off["text"] == form["text"]
    assert off["race"].split("/") == form["races"]


# ---------- 登録カード実挙動 ----------

@pytest.fixture(scope="module")
def rules():
    return load_rules()


def test_registered_johnny_destroys_before_each_break(rules):
    """登録済みジョニー＆ジョラゴン: 自身を
    選ぶと、3ブレイクそれぞれの前に相手
    クリーチャーを1体ずつ破壊する。"""
    e = _build(rules,
               {"hand": [JOHNNY], "mana": ["T423"] * 10,
                "deck": ["T001"] * 15},
               {"bz": ["T001", "T004", "T008"],
                "deck": ["T001"] * 15})
    before = _shields(e, 1)
    st = _drive(e, play=JOHNNY, choose_pref=[JOHNNY],
                attack=JOHNNY,
                stop=lambda e: e.s.active == 1)
    assert st.get("played") and st.get("attacked")
    assert _opp_creatures(e) == 0
    assert _shields(e, 1) == before - 3
