"""語彙パイロット第478弾（cards 側）:
power_comparison（pure 3件全件）— 対象:
- sp-007 ボルスレッド・ファイアー・ドラゴン
  （proto T1307 型、alias 無し）
- dmrp20-014 Disグラークラ（proto T1308 型、
  alias 無し）
- dmx20-031 天守閣 龍王武陣（alias 3件
  dmd18-016 / dmr13-034 / promoy13-036）

形は tests/test_vocab_pilot478.py の FORM 群
参照（ドリフト: filter の式 power_of /
max_power の確立形。追加語彙・エンジン変更
なし）。

ラウンド512で登録済み（新規登録3件・alias
畳み込み0件〔alias 3件は独立行が無く、
source.aliases に自動付与〕・差し戻し0・
stale 0。converted 10,479→10,482 / rejects
1,825→1,822、登録形は提出形と完全一致
〔source 以外の全フィールド〕）。
power_comparison は完全解消。

注意: conftest を import すると DMSIM_SKIP_CONVERTED
が復活するので _conv_cache を直接使う
（第319弾以降の作法）。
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
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find, proto_card  # noqa: E402
from tests.test_vocab_pilot478 import (  # noqa: E402
    FORM_BOLS, FORM_DIS, FORM_TENSHUKAKU, _norm)

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "power_comparison"
TARGETS = {"sp-007": (FORM_BOLS, "T1307", "si.jsonl"),
           "dmrp20-014": (FORM_DIS, "T1308", "rp20.jsonl"),
           "dmx20-031": (FORM_TENSHUKAKU, None, "x20.jsonl")}
ALIASES = {"dmx20-031": ["dmd18-016", "dmr13-034", "promoy13-036"]}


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
    ids = {r["id"] for r in rows}
    fam = sorted(r["id"] for r in rows
                 if (r.get("gaps") or []) == [GAP])
    assert fam == []  # pure は完全解消
    for tid, (form, _t, _f) in TARGETS.items():
        assert tid not in ids  # 漏れ0
        a = find(CONVERTED, tid)
        assert a is not None
        assert {k: v for k, v in a.items() if k != "source"} == \
            {"id": tid, **{k: v for k, v in form.items()
                           if k != "id"}}
        assert not (a.get("source") or {}).get("unsupported")
        assert (a.get("source") or {}).get("aliases") == \
            ALIASES.get(tid)


def test_identity_not_stale():
    for tid, (form, _t, _f) in TARGETS.items():
        assert canon_id(tid) == tid
        assert aliases_for(form["name"], tid) == ALIASES.get(tid, [])
        for a in ALIASES.get(tid, []):
            assert a not in {r["id"] for r in _reject_rows()}
            assert canon_id(a) == tid


def test_not_registered_anywhere_else():
    for tid in list(TARGETS) + ALIASES["dmx20-031"]:
        for f in ("data/cards/real.yaml",
                  "data/cards/real_akashic.yaml",
                  "data/cards/real_vocab.yaml",
                  "data/cards/real_zone.yaml"):
            assert find(str(ROOT / f), tid) is None, (f, tid)
        assert find(str(PROTO), tid) is None


def test_submit_form_parse_and_match_proto():
    for tid, (form, tid_proto, _f) in TARGETS.items():
        d = parse_card(copy.deepcopy(form), TABLES)
        if "abilities" in form:
            assert d.abilities[-len(form["abilities"]):] == \
                _norm(form["abilities"])
        if tid_proto:
            proto = proto_card(tid_proto)
            assert proto["name"] == form["name"]
            for k in ("types", "civs", "cost", "power", "races",
                      "mana", "text", "keywords", "abilities"):
                assert proto[k] == form[k], k


def test_official_row_consistency():
    for tid, (form, _t, f) in TARGETS.items():
        off = _official(tid, f)
        assert off["name"] == form["name"]
        assert int(off["cost"]) == form["cost"]
        if form.get("power"):
            assert int(off["power"]) == form["power"]
        assert off["text"] == form["text"]
        if form.get("races"):
            assert off["race"].split("/") == form["races"]


# ---------- 登録カード実挙動 ----------

@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def _defns(e, zone, p=0):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def test_round512_tenshukaku_registered_behavior(rules):
    """登録済み天守閣 龍王武陣: 山札の上から5枚
    を見て火のクリーチャー（T329・パワー3000）
    を見せ、そのパワー以下の相手クリーチャーを
    破壊し、マナ武装5で見せたカードを手札に
    加える。"""
    e = _build(rules,
               {"hand": ["dmx20-031"], "mana": ["T329"] * 5,
                "deck": ["T329"] * 15},
               {"bz": ["T001", "T1033"], "deck": ["T001"] * 15})
    played = False
    for _ in range(400):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        if "T329" in _defns(e, "hand", 0) \
                and "T001" in _defns(e, "graveyard", 1):
            break
        keys = [o["key"] for o in d["options"]]
        if not played and d["kind"] == "main" \
                and "play:dmx20-031" in keys:
            e.answer([keys.index("play:dmx20-031")])
            played = True
        elif d["kind"] == "choose_cards":
            hit = next((i for i, o in enumerate(d["options"])
                        if e.s.cards[o["cid"]].defn
                        in ("T329", "T001")), None)
            # 見せる札は T329、破壊対象は T001 を優先
            pref = "T329" if any(
                e.s.cards[o["cid"]].defn == "T329"
                for o in d["options"]) else "T001"
            hit = next((i for i, o in enumerate(d["options"])
                        if e.s.cards[o["cid"]].defn == pref), None)
            e.answer([hit] if hit is not None
                     else list(range(d.get("min", 0))))
        elif "yes" in keys:
            e.answer([keys.index("yes")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif d["kind"] == "pay_mana":
            e.answer([0])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert "T001" in _defns(e, "graveyard", 1)   # 3000以下を破壊
    assert "T1033" in _defns(e, "bz", 1)         # 14000は残る
    assert "T329" in _defns(e, "hand", 0)        # マナ武装で手札へ
    assert "dmx20-031" in _defns(e, "graveyard", 0)  # 唱えた後は墓地
