# -*- coding: utf-8 -*-
"""第918弾: 登録形カード（dm24ex3-rp1s08）の検査。

第918弾はドリフト（新規語彙なし）。このファイルは登録形の照合だけを行う。
"""
import json
import pathlib
import yaml

from tests.test_vocab_pilot918 import (
    _attack_918, _grant_trigger, _replace_918, TEXT_918,
)
from dmsim.cards.defs import load_tables, parse_card

ROOT = pathlib.Path(__file__).resolve().parent.parent
TABLES = load_tables()


def _form_918():
    return {
        "id": "dm24ex3-rp1s08", "name": "グラディアン・バレット・ドラゴン",
        "types": ["creature"], "civs": ["fire"],
        "cost": 5, "mana": 1, "power": 7000, "races": ["アーマード・ドラゴン"],
        "keywords": ["speed_attacker", "double_breaker"],
        "text": TEXT_918,
        "abilities": [_attack_918(), _replace_918(),
                      _grant_trigger("dm24ex3-rp1s08")],
        "source": {
            "official": "dm24ex3-rp1s08", "review": "pending",
            "notes": "第918弾の形。攻撃時誘発（捨てて引く）は partial 銀行済み。"
                     "「各ターンに一度、コスト３以下のクリーチャーを１体以上自分の"
                     "手札から捨てる時、それらを墓地に置くかわりにすべて出してもよい。"
                     "このターン、それらに「スピードアタッカー」を与える。」は確立形の"
                     "組合せ（ドリフト）: 手札→墓地・理由 discard の置換（dmex09-029／"
                     "dm26ex3-dcr006）＋他カード発生源（dmrp04s-005）＋instead の move "
                     "event.subject→bz＋mark of_self＋if not self_marked による束単位の各ターン"
                     "一度（c47-sec002 の印パターン）。once_per_turn は使わない（同時捨ての"
                     "2枚目を置換できなくなるため）。付与は置換後の誘発で、cause {defn: 自カード}"
                     "を照合して modify event.subject へ grant speed_attacker（dm26rp2-018／"
                     "dm24ex3-rp4tr5 の確立形。dmx25-l01 が cause defn 自己参照の先例）。"
                     "instead 内の modify は働かない（move が capture され as が空になるため）"
                     "ので誘発へ分離した。",
        },
    }


def test_pilot918_cards_parse():
    assert parse_card(_form_918(), TABLES) is not None


def test_pilot918_cards_form_matches_proto():
    import copy
    from tests._conv_cache import PROTO, find
    proto = find(PROTO, "T2042")
    form = _form_918()
    # proto 形と登録形は cause defn（自カード id）だけが違うので読み替えて比較する。
    proto_abs = copy.deepcopy(proto["abilities"])
    for a in proto_abs:
        if a.get("kind") == "trigger" and "cause" in a.get("when", {}):
            a["when"]["cause"]["defn"] = "dm24ex3-rp1s08"
    assert form["abilities"] == proto_abs
    for key in ("types", "civs", "cost", "mana", "power", "races",
                "keywords", "text"):
        assert form[key] == proto[key]


def test_pilot918_cards_schema():
    import jsonschema
    schema = json.loads(
        (ROOT / "data" / "schema" / "card.schema.json")
        .read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(_form_918()))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot918_cards_registered():
    """2026-12-14 の形式内移植（5e5af29e）で登録済み。converted にあり、rejects に無い（登録前の確認から更新）。"""
    rows = [json.loads(l) for l in
            (ROOT / "data" / "cards" / "raw" / "rejects.jsonl")
            .read_text(encoding="utf-8").splitlines() if l.strip()]
    assert not any(r["id"] == "dm24ex3-rp1s08" for r in rows)
    conv = yaml.safe_load(
        (ROOT / "data" / "cards" / "converted.yaml")
        .read_text(encoding="utf-8"))
    assert any(c["id"] == "dm24ex3-rp1s08" for c in conv["cards"])
