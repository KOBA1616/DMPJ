"""第777弾: battle_substitute の逆方向（自身のバトルを代わらせる）。

replace when: {event: battle, subject: self} / instead: [{op: battle_substitute,
select: {...}}] と書くと、バトル開始時に select に合う自分のクリーチャーを
代わりにバトルさせるか諮問する（標準形＝他のクリーチャーのバトルを代わる形は
従来どおり）。「このクリーチャーがバトルする時、かわりに自分の〜にバトルさせてもよい」用。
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

TABLES = load_tables()


@pytest.fixture(scope="module")
def rules_full():
    return full_rules()


def _find(defn):
    c = proto_card(defn)
    if c is None:
        raise KeyError(defn)
    return c


def _schema_ok(ids):
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    import json
    schema = json.loads((Path(__file__).resolve().parent.parent
                         / "data/schema/card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    for did in ids:
        errs = list(v.iter_errors(_find(did)))
        assert not errs, (did, [str(e) for e in errs])


def _drive(e, want_key=None, player=0, limit=400):
    """want_key をメインで選ぶまで進め、選んだら解決後の決定で止める。"""
    for _ in range(limit):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if want_key and d["kind"] == "main" and d["player"] == player and want_key in keys:
            e.answer([keys.index(want_key)])
            return e.advance()
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError(f"{want_key} not offered")


def _settle(e, limit=200):
    for _ in range(limit):
        d = e.advance()
        if d is None or d["kind"] in ("main", "attack", "charge"):
            return d
        keys = [o["key"] for o in d["options"]]
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    return None



PROTO_IDS = ["T1791", "T1792"]


def test_pilot777_proto_parse_and_schema():
    for did in PROTO_IDS:
        parse_card(_find(did), TABLES)
    _schema_ok(PROTO_IDS)


def test_pilot777_substitute_battles_instead(rules_full):
    # 自分: 身代わり獣(3000)+プロト獣(5000)、相手: タップ済み想定の獣を攻撃対象にする
    e = setup(rules_full, {"bz": ["T1791", "T1792"]}, {"bz": ["T001"]})
    # 相手クリーチャーをタップして攻撃可能にする
    opp = next(c for c in e.bz_tops(1))
    e.s.mut_card(opp).tapped = True
    subbed = False
    for _ in range(400):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "attack" and d["player"] == 0 and "attack:T1791:T001" in keys:
            e.answer([keys.index("attack:T1791:T001")])
            continue
        if d["kind"] == "choose_replacement":
            pick = [k for k in keys if k.startswith("battle_sub:T1792")]
            if pick:
                e.answer([keys.index(pick[0])])
                subbed = True
                continue
        if "pass" in keys:
            e.answer([keys.index("pass")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "decline" in keys:
            e.answer([keys.index("decline")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if subbed and not any(e.s.cards[c].defn == "T001" for c in e.bz_tops(1)):
            break
    assert subbed, "battle substitute option not offered"
    # プロト獣(5000)が代わりにバトルして相手獣を破壊し、身代わり獣は残る
    assert any(e.s.cards[c].defn == "T1791" for c in e.bz_tops(0))
    assert not any(e.s.cards[c].defn == "T001" for c in e.bz_tops(1))
