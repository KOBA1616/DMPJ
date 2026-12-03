"""再変換ラウンド517（cards 側）:
opponent_random_choice の登録カード実挙動。

- dmr05-031 瞬速チョッパヤ・ドラゴン:
  自分のターンの終わりに手札に戻り、相手が
  選んだ手札１枚を捨てること。
- dmr05-063 鬼奥義イッキウチ: 自分の
  ヒューマノイド（T332）がある時、シールド
  から S・トリガーで唱えられること。

注意: conftest を import すると DMSIM_SKIP_CONVERTED
が復活するので _conv_cache を直接使う。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from tests._conv_cache import full_rules  # noqa: E402
from tests.test_vocab_pilot483 import _build, _defns, _drive  # noqa: E402


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_registered_choppaya_return_and_discard(rules):
    e = _build(rules,
               {"bz": ["dmr05-031"], "hand": ["T001"]},
               {"deck": ["T001"] * 15})
    _drive(e, choose_defn="T001",
           stop=lambda e: e.s.active == 1
           and "dmr05-031" in _defns(e, "hand", 0))
    assert "dmr05-031" in _defns(e, "hand", 0)
    assert "T001" in _defns(e, "graveyard", 0)


def test_registered_ikkiuchi_s_trigger(rules):
    e = _build(rules,
               {"bz": ["T332"], "shield": ["dmr05-063"],
                "hand": ["T001"]},
               {"bz": ["T005"], "deck": ["T001"] * 15})
    used = {}

    def stop(e):
        return "dmr05-063" in _defns(e, "graveyard", 0)
    for _ in range(1200):
        d = e.advance()
        if d is None or e.s.result is not None or stop(e):
            break
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        atk = [i for i, o in enumerate(d["options"])
               if o["key"].startswith("attack")
               and "cid" in o
               and e.s.cards[o["cid"]].defn == "T005"]
        if kind == "declare_strigger" \
                and "strigger:dmr05-063" in keys:
            used["yes"] = True
            e.answer([keys.index("strigger:dmr05-063")])
        elif atk:
            e.answer([atk[0]])
        elif kind == "choose_cards":
            e.answer(list(range(d.get("min", 0))))
        elif "yes" in keys:
            e.answer([keys.index("yes")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "pay_mana":
            e.answer([0])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert used.get("yes")
    assert "dmr05-063" in _defns(e, "graveyard", 0)
