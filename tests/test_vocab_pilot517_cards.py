"""語彙パイロット第517弾（cards 側）:
reveal_top_conditional_put（山札の上から
1枚を見て／表向きにし、条件に合えば出す、
pure 2件のうち1件）— 対象:
- dmrp07-007 メガブースト・チュリス/
  「ぶっ飛び特攻ッス！」（ツインパクト。
  proto T1389＋T1390 型、alias 無し）を登録
- dm25ex4-011 BOLSHA9-銅鑼-5 は差し戻し
  （[ff04] 代替コストの額が手元のデータ
  から確定できず、代替支払い連動の超次元
  配置も未検証の形のため）

形は tests/test_vocab_pilot517.py 参照
（reveal_until の limit: 1 が本弾の要点。
新規語彙・エンジン変更なし）。

ラウンド551で登録（新規登録1件・差し戻し
1件・alias 畳み込み0件・stale 0件。
converted 10,555→10,556 / rejects
1,745→1,744）。reveal_top_conditional_put
は残り1件。

注意: conftest を import すると
DMSIM_SKIP_CONVERTED が復活するので
_conv_cache を直接使う（第319弾以降の作法）。
"""
import json
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards import cardstore  # noqa: E402
from dmsim.cards.defs import DATA, load_rules  # noqa: E402
from dmsim.cards.identity import aliases_for, canon_id  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.test_vocab_pilot517 import FORM as T1389  # noqa: E402
from tests.test_vocab_pilot517 import FORM_SPELL as T1390  # noqa: E402
from tests.test_vocab_pilot517 import _drive_attack  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
R = load_rules()
GAP = "reveal_top_conditional_put"
TUL = "dmrp07-007"
BOL = "dm25ex4-011"

FORM = {
    "id": TUL,
    "name": "メガブースト・チュリス/「ぶっ飛び特攻ッス！」",
    "faces": [
        {"name": "メガブースト・チュリス",
         "types": ["creature"], "civs": ["fire"], "cost": 6,
         "power": 6000, "races": ["ビートジョッキー"],
         "mana": 1, "keywords": ["double_breaker"],
         "abilities": T1389["abilities"]},
        {"name": "「ぶっ飛び特攻ッス！」",
         "types": ["spell"], "civs": ["fire"], "cost": 2,
         "mana": 1, "spell": T1390["spell"]},
    ],
    "text": ("メガブースト・チュリス： W・ブレイカー\n"
             "自分の火のクリーチャーすべてに「スピードアタッカー」を与える。\n"
             "このクリーチャーが攻撃する時、自分の山札の上から１枚目を見る。それがコスト５以下のビートジョッキーなら、バトルゾーンに出してもよい。／「ぶっ飛び特攻ッス！」： 自分の手札を１枚選び、残りを捨てる。このターンの終わりに、このターン中に攻撃したクリーチャー１体につき１枚、カードを引く。"),
}


def _reject_rows():
    return [json.loads(x) for x in
            (ROOT / "data/cards/raw/rejects.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]


def test_family_remaining_only_bolsha9():
    rows = _reject_rows()
    fam = [r["id"] for r in rows if (r.get("gaps") or []) == [GAP]]
    assert fam == [BOL]
    a = find(CONVERTED, TUL)
    assert a is not None
    assert {k: v for k, v in a.items() if k != "source"} == FORM
    assert not (a.get("source") or {}).get("unsupported")
    assert ((a.get("source") or {}).get("aliases") or []) == []


def test_identity_not_stale():
    assert canon_id(TUL) == TUL
    assert aliases_for(FORM["name"], TUL) == []


def test_not_registered_anywhere_else():
    for f in ("data/cards/real.yaml",
              "data/cards/real_akashic.yaml",
              "data/cards/real_vocab.yaml",
              "data/cards/real_zone.yaml"):
        assert find(str(ROOT / f), TUL) is None, f
    assert find(str(PROTO), TUL) is None


def test_faces_match_official():
    rows = [json.loads(x) for x in
            (ROOT / "data/cards/raw/by_product/rp07.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]
    off = next(r for r in rows if r["id"] == TUL)
    f0, f1 = off["faces"]
    assert FORM["faces"][0]["cost"] == int(f0["cost"])
    assert FORM["faces"][0]["power"] == int(f0["power"])
    assert FORM["faces"][1]["cost"] == int(f1["cost"])
    assert f0["text"] in FORM["text"]
    assert f1["text"] in FORM["text"]
    assert FORM["name"] == off["name"]


def test_tulis_attack_reveals_and_puts(rules=None):
    """実カード: 攻撃時、山札の上の
    ビートジョッキー（コスト5）が出る。"""
    e = scenario.build(R, {
        "p0": {"bz": [TUL], "deck": ["T376"] * 8,
               "mana": ["T001"] * 3, "shield": ["T001"]},
        "p1": {"shield": ["T001"] * 3},
        "seed": 81})
    assert _drive_attack(e, TUL)
    assert any(e.s.cards[c].defn == "T376"
               for c in e.zlist("bz", 0))
