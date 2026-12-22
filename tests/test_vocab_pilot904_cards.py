# -*- coding: utf-8 -*-
"""第904弾の実カード側: dm24ex3-rp4s06「陽炎の精霊メルキウス」。

次のラウンドは FORM_904 をそのまま提出する（補完は text＋abilities のみ）。

条項:
- ジャストダイバー誘発（partial に完成済み）: 出た時、ターン開始時まで
  自身を選ばれない・攻撃されない。
- 出た時誘発（partial に完成済み）: 山札上3枚を表向きにし、その中から
  好きな枚数の呪文を手札に加え、残りを好きな順序で山札の下に置く。
- ハイパーエナジー付与（第904弾の新規語彙 grant_tap_reduce）:
  static {affects: {owner: you, zone: hand, filter: {types: [spell]}},
  mod: {grant_tap_reduce: {amount: 2, once: true}}}
  （「各ターンに一度、自分が唱える呪文に「ハイパーエナジー」を与えても
  よい」）
- ターン終了時誘発（partial に完成済み）: 自身をアンタップする。
- alias の見込み: dm24ex3-rp4sec07 / dm24rp4-s06 / dm24rp4-sec07
  （partial の source.aliases。real / real_akashic / proto / converted
  に独自行なし。round 側で照合すること）。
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

TEXT_904 = ("ブロッカー\n"
            "ジャストダイバー\n"
            "このクリーチャーが出た時、自分の山札の上から３枚を表向きにする。その中から好きな枚数の呪文を手札に加え、残りを好きな順序で山札の下に置く。\n"
            "各ターンに一度、自分が唱える呪文に「ハイパーエナジー」を与えてもよい。（その呪文を唱える時、コストが異なる自分のクリーチャーを好きな数タップしてもよい。こうしてタップしたクリーチャー１体につき、その呪文のコストを２少なくする。ただし、コストは０以下にはならない）\n"
            "各ターンの終わりに、このクリーチャーをアンタップする。")

JUST_DIVER_904 = {
    "kind": "trigger",
    "when": {"event": "move", "to": "bz", "subject": "self"},
    "effect": [{"op": "modify", "select": {"ref": "self"},
                "mod": {"deny": ["be_chosen", "be_attacked"]},
                "duration": "until_next_own_turn_start"}],
}

ENTER_904 = {
    "kind": "trigger",
    "when": {"event": "move", "to": "bz", "subject": "self"},
    "effect": [
        {"op": "choose",
         "select": {"zone": "deck", "owner": "you", "from_top": 3,
                    "look": True, "count": "all"},
         "as": "pile"},
        {"op": "move",
         "select": {"ref": "pile", "filter": {"types": ["spell"]},
                    "count": "any"},
         "to": "hand", "reason": "return"},
        {"op": "move", "select": {"ref": "pile", "count": "all"},
         "to": "deck", "reason": "put", "position": "bottom"},
    ],
}

GRANT_904 = {
    "kind": "static",
    "affects": {"owner": "you", "zone": "hand",
                "filter": {"types": ["spell"]}},
    "mod": {"grant_tap_reduce": {"amount": 2, "once": True}},
}

TURN_END_904 = {
    "kind": "trigger",
    "when": {"event": "turn_end"},
    "effect": [{"op": "untap", "select": {"ref": "self"}}],
}

FORM_904 = {
    "id": "dm24ex3-rp4s06", "name": "陽炎の精霊メルキウス",
    "types": ["creature"], "civs": ["light", "water"],
    "cost": 4, "mana": 1, "power": 4000,
    "races": ["エンジェル・コマンド"],
    "keywords": ["blocker"],
    "text": TEXT_904,
    "abilities": [copy.deepcopy(JUST_DIVER_904), copy.deepcopy(ENTER_904),
                  copy.deepcopy(GRANT_904), copy.deepcopy(TURN_END_904)],
    "source": {"official": "dm24ex3-rp4s06", "review": "pending",
               "aliases": ["dm24ex3-rp4sec07", "dm24rp4-s06",
                           "dm24rp4-sec07"]},
}

FORMS = {"dm24ex3-rp4s06": FORM_904}


def test_pilot904_cards_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot904_cards_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (ROOT / "data" / "schema" / "card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    for form in FORMS.values():
        errs = list(v.iter_errors(copy.deepcopy(form)))
        assert not errs, [str(e)[:200] for e in errs]


def test_pilot904_cards_form_matches_proto():
    """提出形はプロト T1968 と同一（id・name・source を除く全項目）。"""
    proto = find(PROTO, "T1968")
    assert FORM_904["abilities"] == proto["abilities"]
    for key in ("types", "civs", "cost", "mana", "power", "races",
                "keywords", "text"):
        assert FORM_904[key] == proto[key], key


def test_pilot904_cards_registered():
    """ラウンド822で登録済み。converted にあり、rejects に無い。alias 3件
    も付与されている。"""
    import yaml
    conv = {"cards": all_cards(CONV)}  # 読み直し回避: _conv_cache（1プロセス1回パース）
    reg = next(c for c in conv["cards"] if c["id"] == "dm24ex3-rp4s06")
    assert reg == FORM_904
    assert reg["source"]["aliases"] == ["dm24ex3-rp4sec07", "dm24rp4-s06",
                                        "dm24rp4-sec07"]
    rows = [json.loads(l) for l in
            REJECTS.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert not any(r["id"] == "dm24ex3-rp4s06" for r in rows)
