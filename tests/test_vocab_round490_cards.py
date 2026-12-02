"""再変換ラウンド490（第456弾 race_declaration）の
記録テスト。

- 新規登録1件:
  - dmx08-009 トラップ・コミューン（**補完あり:
    spell のみ**〔partial に spell キー自体が無く、
    op 列5件を構築: choose_race {as: kind},
    choose {bz/you, races: {race: kind},
    count: any, as: mine}, destroy {ref: mine},
    choose {bz/opp, count: {var: mine},
    up_to: true, as: theirs}, destroy
    {ref: theirs}〕。登録形は提出形と完全一致
    〔source 以外の全フィールド〕、spell は書かれた
    形で op 5件ちょうど〔destroy 2件含む。parse
    形では move {reason: destroy} に正規化〕、
    keywords [s_trigger]、text は公式全文、
    alias dm19-028 が source.aliases に付く）
- stale 解消1件:
  - dmx11-082 ハイドロ・コミューン（real.yaml に
    手変換済みのため converted へ二重登録せず、
    reject 行の除去のみ。ラウンド330の dmx19-s06
    先例・ラウンド200の Fiona 教訓。alias dm19-052
    は real.yaml 側の扱いに残る）
- alias 畳み込み0件・差し戻し0件（reopen の出力は
  対象2件ちょうど＝巻き込みなし）。
- converted 10,441→10,442 / rejects 1,869→1,867、
  canonical 重なり0・漏れ0。race_declaration は
  完全解消。

登録形 == 提出形の完全照合は
tests/test_vocab_pilot456_cards.py の登録形テストが
担う。本ファイルは disposition と登録カード自身の
実挙動を固定する。

注意: conftest を import すると DMSIM_SKIP_CONVERTED が
復活するので _conv_cache を直接使い、ドライバは
自前で持ち scenario.build を直接使う（第319弾以降
の作法）。
"""
import json
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards import cardstore  # noqa: E402
from dmsim.cards.defs import DATA  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests import _conv_cache  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)
REJECTS = (Path(__file__).parent.parent / "data" / "cards"
           / "raw" / "rejects.jsonl")
REAL = Path(__file__).parent.parent / "data" / "cards" / "real.yaml"
GAP = "race_declaration"


@pytest.fixture(scope="module")
def rules():
    # 収集時の import で DMSIM_SKIP_CONVERTED が戻るため、
    # 読む間だけ外す full_rules を使う（_conv_cache の作法）
    return _conv_cache.full_rules()


def _reject_rows():
    out = {}
    for line in open(REJECTS, encoding="utf-8"):
        if line.strip():
            r = json.loads(line)
            out[r["id"]] = r
    return out


def test_round490_disposition():
    rej = _reject_rows()
    conv = _conv_cache.all_cards(CONVERTED)
    ids = {c["id"] for c in conv}
    assert not (ids & set(rej))          # canonical 重なり0
    # ファミリー完全解消: gaps == [本 gap] の行は残らない
    fam = sorted(rid for rid, r in rej.items()
                 if (r.get("gaps") or []) == [GAP])
    assert fam == []
    # 新規登録1件: dmx08-009
    assert "dmx08-009" not in rej        # 漏れ0
    c = _conv_cache.find(CONVERTED, "dmx08-009")
    assert c is not None
    assert [o["op"] for o in c["spell"]] == [
        "choose_race", "choose", "destroy", "choose", "destroy"]
    assert c["keywords"] == ["s_trigger"]
    assert not (c.get("source") or {}).get("unsupported")
    assert (c.get("source") or {}).get("aliases") == ["dm19-028"]
    # stale 解消1件: dmx11-082 は rejects にも converted にも
    # 無く、所在は real.yaml（手変換済み）のみ
    assert "dmx11-082" not in rej
    assert _conv_cache.find(CONVERTED, "dmx11-082") is None
    assert _conv_cache.find(CONVERTED, "dm19-052") is None
    assert _conv_cache.find(str(REAL), "dmx11-082") is not None


# ---------- 実挙動（登録カード） ----------

def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def _bz(e, p):
    return sorted(e.cdef(c).id for c in e.bz_tops(p))


def _zone(e, z, p):
    return sorted(e.cdef(c).id for c in e.zlist(z, p))


def _cast(e, defn, race, picks):
    """defn を唱え、種族 race を選び、choose_cards
    判断を picks（{defn: 体数} のリスト）の順に答える。
    choose_cards 判断の回数を返す。
    第456弾本体の _cast と同じ作法。"""
    picks = list(picks)
    n_choose = 0
    for _ in range(600):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if kind == "main" and any(k.startswith(f"play:{defn}")
                                  for k in keys):
            e.answer([next(i for i, k in enumerate(keys)
                           if k.startswith(f"play:{defn}"))])
            continue
        if kind == "choose_race":
            e.answer([next(i for i, o in enumerate(d["options"])
                           if o["name"] == race)])
            continue
        if kind == "choose_cards":
            n_choose += 1
            want = picks.pop(0) if picks else {}
            ans, used = [], {}
            for i, o in enumerate(d["options"]):
                for dn, n in want.items():
                    if f":{dn}:" in o["key"] and used.get(dn, 0) < n:
                        ans.append(i)
                        used[dn] = used.get(dn, 0) + 1
            e.answer(ans)
            continue
        if kind == "block":
            e.answer([keys.index("no_block")])
        elif kind == "yes_no":
            e.answer([keys.index("no")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if e.s.turn >= 2:
            break
    return n_choose


def test_registered_destroy_chosen_race_and_same_number(rules):
    """登録カード dmx08-009: 種族「テスト」を選び、
    自分のテスト2体を破壊すると、相手のクリーチャーを
    2体まで破壊できる。選ばなかった自分のアンノウンと、
    残りの相手1体は場に残る。"""
    e = _build(rules,
               {"hand": ["dmx08-009"],
                "mana": ["T872", "T001", "T001", "T001"],
                "bz": ["T001", "T001", "T1267"]},
               {"bz": ["T001", "T001", "T1267"],
                "shield": ["T001"] * 5})
    n = _cast(e, "dmx08-009", "テスト", [{"T001": 2},
                                        {"T001": 1, "T1267": 1}])
    assert n == 2                       # 自分側と相手側の2回
    assert _bz(e, 0) == ["T1267"]       # 自分はアンノウンだけ残る
    assert _bz(e, 1) == ["T001"]        # 相手は1体だけ残る
    assert _zone(e, "graveyard", 0) == ["T001", "T001", "dmx08-009"]
    assert _zone(e, "graveyard", 1) == ["T001", "T1267"]


def test_registered_zero_chosen_means_no_opponent_choice(rules):
    """登録カード dmx08-009（判別）: 自分のクリーチャーを
    0体選ぶと「その数」は0になり、相手側の選択判断自体が
    出ず、何も破壊されない。"""
    e = _build(rules,
               {"hand": ["dmx08-009"],
                "mana": ["T872", "T001", "T001", "T001"],
                "bz": ["T001", "T001", "T1267"]},
               {"bz": ["T001", "T001", "T1267"],
                "shield": ["T001"] * 5})
    n = _cast(e, "dmx08-009", "テスト", [{}, {"T001": 1}])
    assert n == 1                       # 相手側の判断は出ない
    assert _bz(e, 0) == ["T001", "T001", "T1267"]
    assert _bz(e, 1) == ["T001", "T001", "T1267"]
    assert _zone(e, "graveyard", 0) == ["dmx08-009"]
    assert _zone(e, "graveyard", 1) == []
