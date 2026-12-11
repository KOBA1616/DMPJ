"""第768弾: ムゲンクライムの支払いタップのイベント化（when.via: mugen_climb）。

- 従来は支払いタップが直接 tapped を立てるだけで tap イベントが出なかった。
  第436弾のマナタップと同じ作法で ev_task に載せ、via: mugen_climb を付ける。
- 「ムゲンクライム能力を使ってこのクリーチャーをタップした時」は
  when: {event: tap, subject: self, via: mugen_climb} と書く。
  通常のタップ（攻撃・効果）では via が無いため誘発しない。
"""
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("DMSIM_SKIP_CONVERTED", "0")

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import full_rules, proto_card  # noqa: E402
from tests.conftest import setup  # noqa: E402

PROTO_IDS = ["T1780", "T1781"]
TABLES = load_tables()


@pytest.fixture(scope="module")
def rules768():
    return full_rules()


def _find(defn):
    c = proto_card(defn)
    if c is None:
        raise KeyError(defn)
    return c


def test_pilot768_proto_parse():
    for did in PROTO_IDS:
        parse_card(_find(did), TABLES)


def test_pilot768_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    import json
    import pathlib

    schema = json.loads((pathlib.Path(__file__).resolve().parent.parent
                         / "data/schema/card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    for did in PROTO_IDS:
        errs = list(v.iter_errors(_find(did)))
        assert not errs, (did, [str(e) for e in errs])


def test_pilot768_mugen_climb_tap_trigger(rules768):
    # 自分の場に誘発獣、手札にムゲンクライム獣、マナ1枚（水）
    e = setup(rules768, {"bz": ["T1780"], "hand": ["T1781"], "mana": ["T1780"]})
    hand0 = len(e.zlist("hand", 0))
    played = False
    for _ in range(400):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if not played and d["kind"] == "main" and d["player"] == 0:
            climb = [k for k in keys if k.startswith("play:") and "T1781" in k]
            if climb:
                e.answer([keys.index(climb[0])])
                played = True
                continue
        if "pass" in keys:
            e.answer([keys.index("pass")])
        elif d["kind"] == "choose_cards":
            # ムゲンクライムの支払い: 誘発獣を選ぶ（選択肢の先頭）
            e.answer(list(range(d.get("min", 0))))
        else:
            e.answer(list(range(d.get("min", 0))))
        if played and any(e.s.cards[c].defn == "T1781" for c in e.zlist("bz", 0)):
            # 出場と誘発解決が済んだら、少し進めて手札を確認する
            for _ in range(50):
                d = e.advance()
                if d is None or d["kind"] in ("main", "attack", "charge"):
                    break
                keys = [o["key"] for o in d["options"]]
                if "pass" in keys:
                    e.answer([keys.index("pass")])
                else:
                    e.answer(list(range(d.get("min", 0))))
            break
    assert played, "mugen climb play not offered"
    assert any(e.s.cards[c].defn == "T1781" for c in e.zlist("bz", 0))
    # 手札: ターン開始ドロー+1、ムゲンクライム獣を出して-1、誘発で1枚引いて+1
    # （誘発しなければ hand0 のままなので、+1 が誘発の証拠）
    assert len(e.zlist("hand", 0)) == hand0 + 1
