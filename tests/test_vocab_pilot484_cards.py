"""語彙パイロット第484弾（cards 側）:
attack_chance（ツインパクト呪文面の
アタック・チャンス、pure 3件全件）— 対象:
- dmex17-110 緊急機装エクス・コプター /
  合身秘伝メカ・マシーン（proto T1325 型、
  alias 無し）
- dmex17-131 味息子サン・グリル /
  千切秘伝ワイルド・ベジタブル
  （proto T1326 型、alias 無し）
- dmex17-124 熱血姫様プリン /
  狩人秘伝ハンター・ファイア
  （proto T1327 型、alias 無し）

形は tests/test_vocab_pilot484.py の FORM 群
参照（ドリフト: 呪文面の declare {zone:
hand, when: {event: attack, subject:
{owner: you, filter: {race_has: ...}}}}
＋play_free {face: spell}。追加語彙・
エンジン変更なし）。

ラウンド518で登録済み（新規登録3件・alias
畳み込み0件・差し戻し0・stale 0。converted
10,497→10,500 / rejects 1,807→1,804、登録形は
提出形と完全一致〔source 以外の全フィールド〕）。
attack_chance は完全解消。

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
from tests.test_vocab_pilot484 import (  # noqa: E402
    FORMS, _attack_drive, _build, _defns, _ready_attacker)

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "attack_chance"
TARGETS = {"dmex17-110": (FORMS["dmex17-110"], "T1325",
                          "ex17.jsonl"),
           "dmex17-131": (FORMS["dmex17-131"], "T1326",
                          "ex17.jsonl"),
           "dmex17-124": (FORMS["dmex17-124"], "T1327",
                          "ex17.jsonl")}
NAMES = {"dmex17-110": "緊急機装エクス・コプター / 合身秘伝メカ・マシーン",
         "dmex17-131": "味息子サン・グリル / 千切秘伝ワイルド・ベジタブル",
         "dmex17-124": "熱血姫様プリン / 狩人秘伝ハンター・ファイア"}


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
        assert (a.get("source") or {}).get("aliases") is None


def test_identity_not_stale():
    for tid in TARGETS:
        assert canon_id(tid) == tid
        assert aliases_for(NAMES[tid], tid) == []


def test_not_registered_anywhere_else():
    for tid in TARGETS:
        for f in ("data/cards/real.yaml",
                  "data/cards/real_akashic.yaml",
                  "data/cards/real_vocab.yaml",
                  "data/cards/real_zone.yaml"):
            assert find(str(ROOT / f), tid) is None, (f, tid)
        assert find(str(PROTO), tid) is None


def test_submit_form_parse_and_match_proto():
    for tid, (form, tid_proto, _f) in TARGETS.items():
        d = parse_card(copy.deepcopy(form), TABLES)
        proto = proto_card(tid_proto)
        assert proto["mana"] == form["mana"]
        assert proto["text"] == form["text"]
        for fi, ff in enumerate(form["faces"]):
            for k in ("name", "types", "civs", "cost", "power",
                      "races", "keywords", "abilities", "spell"):
                if k in ff:
                    assert proto["faces"][fi][k] == ff[k], \
                        (tid_proto, fi, k)
            if "abilities" in ff:
                got = d.faces[fi].abilities
                assert got[-len(ff["abilities"]):] == \
                    ff["abilities"]
            if "spell" in ff:
                assert d.faces[fi].spell == ff["spell"]


def test_official_row_consistency():
    for tid, (form, _t, f) in TARGETS.items():
        off = _official(tid, f)
        assert off["name"] == NAMES[tid]
        f0, f1 = off["faces"]
        assert int(f0["cost"]) == form["faces"][0]["cost"]
        assert int(f0["power"]) == form["faces"][0]["power"]
        assert f0["race"].split("/") == form["faces"][0]["races"]
        assert int(f1["cost"]) == form["faces"][1]["cost"]
        combined = (f"{f0['name']}: "
                    + f0["text"].replace("\n", " / ")
                    + " ／ " + f"{f1['name']}: "
                    + f1["text"].replace("\n", " / "))
        assert form["text"] == combined


# ---------- 登録カード実挙動 ----------

@pytest.fixture(scope="module")
def rules():
    return load_rules()


def test_registered_copter_attack_chance(rules):
    """登録済みコプター: 自分のグレートメカオー
    （T1109）の攻撃時に手札から宣言して呪文面を
    唱え、2枚引いて墓地へ行く。"""
    e = _build(rules,
               {"bz": ["T1109"], "hand": ["dmex17-110"]},
               {"deck": ["T001"] * 15})
    _ready_attacker(e, "T1109")
    seen = _attack_drive(
        e, "T1109", "dmex17-110",
        stop=lambda e: "dmex17-110" in _defns(e, "graveyard", 0))
    assert seen["declare"]
    assert "dmex17-110" in _defns(e, "graveyard", 0)
    assert _defns(e, "hand", 0).count("T001") == 2


def test_registered_grill_attack_chance(rules):
    """登録済みグリル: 自分のワイルド・ベジーズ
    （dm10-035）の攻撃時に手札から宣言して
    唱え、+6000 でシールドを2枚ブレイクする。"""
    e = _build(rules,
               {"bz": ["dm10-035"], "hand": ["dmex17-131"]},
               {"deck": ["T001"] * 15})
    _ready_attacker(e, "dm10-035")
    shields0 = len(e.zlist("shield", 1))
    seen = _attack_drive(
        e, "dm10-035", "dmex17-131",
        stop=lambda e: len(e.zlist("shield", 1)) <= shields0 - 2,
        choose_defn="dm10-035")
    assert seen["declare"]
    assert len(e.zlist("shield", 1)) <= shields0 - 2
    assert "dmex17-131" in _defns(e, "graveyard", 0)
