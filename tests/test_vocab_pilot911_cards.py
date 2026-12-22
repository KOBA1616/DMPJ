# -*- coding: utf-8 -*-
"""第911弾の実カード側: dm26rp2-dm001「烈しき切札 ドギラゴン逆」。

次のラウンド829は FORM_911 をそのまま提出する（補完は text＋abilities のみ）。
partial はマッハファイターまで銀行済み。alias の見込み:
dm26rp2-dm001sec（partial の source.aliases 記載。main の converted には無く、
local の real／real_akashic／proto／converted にも独自行なし。ラウンド側で
提出前に照合すること）。stale 除去の見込み: なし。

条項:
- 革命チェンジ（第911弾のドリフト）: declare zone: hand（filter {civs:
  [light, nature], power_ge: 8000}）＋swap。登録済み dm22rp1-tr2 と同形。
- マッハファイター（partial 銀行済み）: 出た時 modify allow attack_creature
  （untapped）duration end_of_turn。
- ターン終了時（第911弾のドリフト）: may［山札の上2枚→マナ］＋move {zone:
  [hand, mana], count: 2, up_to: true, total_cost_le: 7} → bz reason: put。
  登録済み dm26ex3-003 の total_cost_le 形と同形。
- 極限ファイナル革命（第911弾のドリフト）: 出た時 trigger、if {not: {marked:
  {name: final_revolution, scope: game}}}。効果は mark {scope: game}＋
  op: no_lose {duration: until_next_own_turn_start}＋modify {no_leave:
  {by_opp: true}, duration: until_next_own_turn_start, dynamic: true}。
  登録済み dm24bd1-005／promoy15-075 の極限ファイナル革命形と同形。
"""
import copy
import json
import os
import pathlib

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, all_cards  # noqa: E402
from tests.test_vocab_pilot911 import TEXT_911, _declare, _extreme, _mach, _turn_end  # noqa: E402

TABLES = load_tables()
ROOT = pathlib.Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REJECTS = ROOT / "data" / "cards" / "raw" / "rejects.jsonl"

FORM_911 = {
    "id": "dm26rp2-dm001", "name": "烈しき切札 ドギラゴン逆",
    "types": ["creature", "dream_creature"], "civs": ["light", "nature"],
    "cost": 8, "power": 15000,
    "races": ["エクスドリーマー", "メガ・コマンド・ドラゴン", "革命軍", "ハムカツ団"],
    "mana": 1, "keywords": ["blocker", "triple_breaker"], "text": TEXT_911,
    "abilities": [_declare(), _mach(), _turn_end(), _extreme()],
    "source": {"official": "dm26rp2-dm001", "review": "pending",
               "aliases": ["dm26rp2-dm001sec"],
               "notes": "第911弾のドリフト形。革命チェンジ＋ターン終了時＋極限ファイナル革命は"
                        "登録済みの確立形の合成。マッハファイターは partial 銀行済み。"},
}

FORMS = {"dm26rp2-dm001": FORM_911}


def test_pilot911_cards_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot911_cards_form_matches_json_schema():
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


def test_pilot911_cards_form_matches_proto():
    """提出形はプロト T2000 と同一（id・name・source を除く全項目）。"""
    proto = find(PROTO, "T2000")
    assert FORM_911["abilities"] == proto["abilities"]
    for key in ("types", "civs", "cost", "mana", "power", "races",
                "keywords", "text"):
        assert FORM_911[key] == proto[key], key


def test_pilot911_cards_registered():
    """ラウンド829で登録済み: converted にあり、rejects に無い。alias 付与も確認。"""
    import yaml
    conv = {"cards": all_cards(CONV)}  # 読み直し回避: _conv_cache（1プロセス1回パース）
    found = [c for c in conv["cards"] if c["id"] == "dm26rp2-dm001"]
    assert len(found) == 1
    assert found[0]["source"]["aliases"] == ["dm26rp2-dm001sec"]
    rows = [json.loads(l) for l in
            REJECTS.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert not any(r["id"] == "dm26rp2-dm001" for r in rows)
