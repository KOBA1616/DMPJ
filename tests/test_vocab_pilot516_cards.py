"""語彙パイロット第516弾（cards 側）:
bazurenda_use_count（バズレンダの [OL]
能力の使用回数を条件式から参照する、
pure 2件のうち1件）— 対象:
- dmrp13-s02 コスパンダメソッド
  （proto T1388 型、alias 無し）を登録
- dmex19-s10 水の魔術師マジックスは
  差し戻し（[OL] 使用時の誘発とターン内
  使用カウンタ、合計コスト制約つき選択が
  未実装のため。alias dmrp14-s02 は
  独立 rejects 行なし）

形は tests/test_vocab_pilot516.py 参照
（式原子 bazurenda_uses の追加が本弾の
新規点）。

ラウンド550で登録（新規登録1件・差し戻し
1件・alias 畳み込み0件・stale 0件。
converted 10,554→10,555 / rejects
1,746→1,745）。bazurenda_use_count は
残り1件。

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
from tests.test_vocab_pilot516 import FORM as PROTO_FORM  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
R = load_rules()
GAP = "bazurenda_use_count"
COS = "dmrp13-s02"
MAG = "dmex19-s10"

FORM = {
    "id": COS, "name": "コスパンダメソッド",
    "types": ["creature"], "civs": ["water"], "cost": 7,
    "power": 9000, "races": ["トリックス", "チームウェイブ"],
    "mana": 1, "keywords": ["double_breaker"],
    "bazurenda": {"cost": 2, "civs": []},
    "abilities": PROTO_FORM["abilities"],
    "text": ("バズレンダ [cc02]（このクリーチャーのコストを支払う時、追加で [cc02]を好きな回数支払ってもよい。このクリーチャーがバトルゾーンに出た時、その{OL} 能力を１回と、追加で [cc02]支払った回数、使う）\n"
             "{OL}相手のクリーチャーを１体選び、持ち主の手札に戻す。\n"
             "W・ブレイカー\n"
             "このクリーチャーがバトルゾーンに出た時、その{OL}能力を４回以上使った場合、このターンの後にもう一度自分のターンを行う。"),
}


def _reject_rows():
    return [json.loads(x) for x in
            (ROOT / "data/cards/raw/rejects.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]


def test_family_remaining_only_magix():
    rows = _reject_rows()
    fam = [r["id"] for r in rows if (r.get("gaps") or []) == [GAP]]
    assert fam == [MAG]
    a = find(CONVERTED, COS)
    assert a is not None
    assert {k: v for k, v in a.items() if k != "source"} == FORM
    assert not (a.get("source") or {}).get("unsupported")
    assert ((a.get("source") or {}).get("aliases") or []) == []


def test_identity_not_stale():
    assert canon_id(COS) == COS
    assert aliases_for(FORM["name"], COS) == []


def test_not_registered_anywhere_else():
    for f in ("data/cards/real.yaml",
              "data/cards/real_akashic.yaml",
              "data/cards/real_vocab.yaml",
              "data/cards/real_zone.yaml"):
        assert find(str(ROOT / f), COS) is None, f
    assert find(str(PROTO), COS) is None


def test_text_matches_official():
    rows = [json.loads(x) for x in
            (ROOT / "data/cards/raw/by_product/rp13.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]
    off = next(r for r in rows if r["id"] == COS)
    assert FORM["text"] == off["text"]
    assert FORM["name"] == off["name"]


def test_cospanda_extra_turn_real():
    """実カード: 追加支払い3回＝使用4回で
    出すと、自分のターンが連続する。"""
    e = scenario.build(R, {
        "p0": {"hand": [COS],
               "mana": ["T079"] * 4 + ["T001"] * 12,
               "shield": ["T001"]},
        "p1": {"bz": ["T001"], "shield": ["T001"]},
        "seed": 61})
    state = {"yn": 0, "played": False, "charges": []}
    for _ in range(400):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge":
            state["charges"].append(e.s.active)
            if len(state["charges"]) >= 3:
                break
        if kind == "main" and not state["played"] \
                and f"play:{COS}" in keys:
            e.answer([keys.index(f"play:{COS}")])
            state["played"] = True
        elif kind == "yes_no":
            state["yn"] += 1
            want = "yes" if state["yn"] <= 3 else "no"
            e.answer([keys.index(want)])
        elif kind == "pay_mana":
            hit = [i for i, o in enumerate(d["options"])
                   if o["key"].count("T079") == 1]
            e.answer([hit[0] if hit else 0])
        elif kind == "choose_cards":
            hit = [i for i, o in enumerate(d["options"])
                   if e.s.cards[o["cid"]].defn == "T001"]
            e.answer(hit[:1] if hit else [0])
        elif kind == "order_pending":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert state["played"] and state["yn"] == 4
    assert state["charges"][:3] == [0, 0, 1]
    assert any(e.s.cards[c].defn == "T001"
               for c in e.zlist("hand", 1))
