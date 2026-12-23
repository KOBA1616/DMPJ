# -*- coding: utf-8 -*-
"""第893弾の実カード側: dmex08-308「スパイク・スピーゲル」+
dmx22b-136「レアリティ・レジスタンス」。

次のラウンドは FORM_893A / FORM_893B をそのまま提出する（alias は
real / real_akashic に無く、自動付与の見込みも無い。補完は text＋
abilities のみ。dmex08-308 の partial は骨格＋text 断片のみで、
abilities 3件はすべて本弾で新しく足す）。

dmex08-308 の3条項:
(1) battle_power {amount: 9000, opponent_filter: {rarity: [SR]}}
    （T1907 の形と同一）。
(2) 墓地への移動の置換: どこからでも墓地に置かれる時、かわりに山札に
    加えてシャッフルする（move to deck＋shuffle の既存形）。
(3) 手札以外からのバトルゾーン登場時（not_from: hand）に 2枚引く
    （not_from は第522弾の既存形）。
dmx22b-136 の呪文は T1906 の spell と同一。
"""
import copy
import json
import os
import pathlib

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, all_cards  # noqa: E402

TABLES = load_tables()
ROOT = pathlib.Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REJECTS = ROOT / "data" / "cards" / "raw" / "rejects.jsonl"

TEXT_893A = ("スーパーレアのクリーチャーとバトル中、このクリーチャーの"
             "パワーを+9000する。\n"
             "このクリーチャーがどこからでも自分の墓地に置かれる時、"
             "かわりに山札に加えてシャッフルする。\n"
             "このクリーチャーが、自分の手札以外のどこからでもバトルゾーンに"
             "出た時、カードを２枚引く。")

FORM_893A = {
    "id": "dmex08-308", "name": "スパイク・スピーゲル",
    "types": ["creature"], "civs": ["water", "fire"],
    "cost": 3, "power": 3000,
    "races": ["ヒューマノイド", "アウトレイジ", "ハンター"],
    "mana": 1,
    "abilities": [
        {"kind": "static", "affects": "self",
         "mod": {"battle_power": {"amount": 9000,
                                  "opponent_filter": {"rarity": ["SR"]}}}},
        {"kind": "replace",
         "when": {"event": "move", "to": "graveyard", "subject": "self"},
         "instead": [{"op": "move", "select": {"ref": "self"},
                      "to": "deck", "reason": "put"},
                     {"op": "shuffle"}]},
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "not_from": "hand",
                  "subject": "self"},
         "effect": [{"op": "draw", "player": "you", "count": 2}]},
    ],
    "text": TEXT_893A,
    "source": {"official": "dmex08-308", "review": "pending"},
}

FORM_893B = {
    "id": "dmx22b-136", "name": "レアリティ・レジスタンス",
    "types": ["spell"], "civs": ["water"], "cost": 4, "mana": 1,
    "spell": [{
        "op": "move",
        "select": {"zone": ["bz", "mana"], "owner": "any",
                   "filter": {"rarity": ["VR", "SR"]}, "count": "all"},
        "to": "hand", "reason": "return",
    }],
    "text": ("バトルゾーンとマナゾーンにあるベリーレアとスーパーレアの"
             "カードをすべて、持ち主の手札に戻す。"),
    "source": {"official": "dmx22b-136", "review": "pending"},
}


def test_pilot893_cards_parse():
    assert parse_card(copy.deepcopy(FORM_893A), TABLES) is not None
    assert parse_card(copy.deepcopy(FORM_893B), TABLES) is not None


def test_pilot893_cards_forms_match_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (ROOT / "data" / "schema" / "card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    for form in (FORM_893A, FORM_893B):
        errs = list(v.iter_errors(copy.deepcopy(form)))
        assert not errs, [str(e)[:200] for e in errs]


def test_pilot893_cards_forms_match_proto():
    """提出形の rarity 条項はプロトと同一。"""
    assert FORM_893A["abilities"][0] == find(PROTO, "T1907")["abilities"][0]
    assert FORM_893B["spell"] == find(PROTO, "T1906")["spell"]


def test_pilot893_cards_still_rejected():
    """ラウンド811で両対象を登録済み。gaps は [rarity_filter] のみだった。"""
    import yaml
    conv = {"cards": all_cards(CONV)}  # 読み直し回避: _conv_cache（1プロセス1回パース）
    assert any(c["id"] in ("dmex08-308", "dmx22b-136")
               for c in conv["cards"])
    assert all(any(c["id"] == cid for c in conv["cards"])
               for cid in ("dmex08-308", "dmx22b-136"))
    rows = [json.loads(l) for l in
            REJECTS.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert not any(r["id"] in ("dmex08-308", "dmx22b-136") for r in rows)
