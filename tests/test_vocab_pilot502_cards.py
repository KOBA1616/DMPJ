"""語彙パイロット第502弾（cards 側）:
attack_flash_summon（相手のクリーチャーが
攻撃する時、手札からクリーチャーを出す、
pure 2件全件）— 対象:
- dmx12a-s01 真実の名 アラシ・タイガー
  （proto T1363 型、alias 無し）
- dmx22a-015 熱血逆転 バトライオウDX
  （proto T1364 型、alias promoy13-029 は
  独立した rejects 行なし）

形は tests/test_vocab_pilot502.py の FORM
参照（ドリフト: attack 誘発＋手札ゾーン
誘発＋move reason: put＋第186弾
battle_substitute＋battle_power。追加語彙・
エンジン変更なし）。

ラウンド536で登録（新規登録2件・alias
畳み込み0件・stale クリーンアップ0件・
差し戻し0件。converted 10,529→10,531 /
rejects 1,771→1,769）。attack_flash_summon
は完全解消。注: submit 時に play_free の
reason 警告（「出す」は召喚ではない）が出た
ため、提出形・proto・登録形を move
reason: put に統一してから照合した。
アラシの text は公式行（by_product）の
「３枚」が登録形（rejects 行の「３つ」は
旧スナップショット）。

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
from tests.test_vocab_pilot502 import FORMS, PROTO_OF, _build, _cid, _drive, _in_bz, _shields, _tap  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "attack_flash_summon"
ARASHI = "dmx12a-s01"
BATORAIOU = "dmx22a-015"
ALIASES = {ARASHI: [], BATORAIOU: ["promoy13-029"]}
OFFICIAL_FILE = {ARASHI: "x12.jsonl", BATORAIOU: "x22.jsonl"}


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
                  "mana", "text", "keywords", "abilities"):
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


def test_registered_arashi_flash_summon_on_opponent_attack(rules):
    """登録済み真実の名 アラシ・タイガー:
    相手クリーチャーが攻撃する時、手札の
    光のエンジェル・コマンド（2体目の
    アラシ）をバトルゾーンに出せる。"""
    e = _build(rules,
               {"bz": ["T005"], "deck": ["T001"] * 15},
               {"bz": [ARASHI], "hand": [ARASHI],
                "deck": ["T001"] * 15})
    st = _drive(e, attack="T005",
                stop=lambda e: e.s.active == 1)
    assert st.get("attacked")
    assert sum(1 for c in e.zlist("bz", 1)
               if e.s.cards[c].defn == ARASHI) == 2


def test_registered_batoraio_battle_substitute(rules):
    """登録済み熱血逆転 バトライオウDX:
    自分の他の火のクリーチャー（T329）が
    T1363（12000）に攻撃された時、かわりに
    バトルし、バトル中+5000で勝つ。"""
    e = _build(rules,
               {"bz": ["T1363"], "deck": ["T001"] * 15},
               {"bz": [BATORAIOU, "T329"], "deck": ["T001"] * 15})
    _tap(e, 1, "T329")
    atk = _cid(e, 0, "T1363")
    bat = _cid(e, 1, BATORAIOU)
    other = _cid(e, 1, "T329")
    st = _drive(e, attack="T1363", attack_target="T329",
                stop=lambda e: e.s.active == 1)
    assert st.get("attacked") and st.get("substituted")
    assert e.s.cards[atk].zone == "graveyard"
    assert e.s.cards[bat].zone == "bz"
    assert e.s.cards[other].zone == "bz"
