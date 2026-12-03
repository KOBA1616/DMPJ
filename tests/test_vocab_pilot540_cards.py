"""語彙パイロット第540弾の実カード parse テスト（ラウンド574で登録）。

same_name_bounce 家族1件:
- dmrp04m-048 蓄積された魔力の渦（水の呪文・コスト4・S・トリガー。
  bounce で1体選んで束縛し、filter {name: {name_of: {ref: first}}} で
  同名すべてを持ち主の手札に戻す。owner: any で両軍が対象）
"""
from pathlib import Path

from tests._conv_cache import find  # noqa: E402

CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

FORM_UZU = {
    "id": "dmrp04m-048", "name": "蓄積された魔力の渦",
    "types": ["spell"], "civs": ["water"], "cost": 4, "mana": 1,
    "keywords": ["s_trigger"],
    "spell": [
        {"op": "bounce",
         "select": {"zone": "bz", "owner": "any",
                    "filter": {"types": ["creature"]},
                    "count": 1},
         "as": "first"},
        {"op": "bounce",
         "select": {"zone": "bz", "owner": "any",
                    "filter": {"types": ["creature"],
                               "name": {"name_of": {"ref": "first"}}},
                    "count": "all"}},
    ],
    "text": ("S・トリガー（この呪文をシールドゾーンから手札に加える時、"
             "コストを支払わずにすぐ唱えてもよい）\n"
             "クリーチャーを１体選ぶ。そのクリーチャーと、同じ名前を持つ"
             "他のクリーチャーをすべて、バトルゾーンから持ち主の手札に"
             "戻す。"),
}


def test_uzu_registered_form():
    d = find(CONV, "dmrp04m-048")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_UZU
    assert "aliases" not in d["source"]
