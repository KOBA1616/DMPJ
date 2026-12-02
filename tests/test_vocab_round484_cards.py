"""再変換ラウンド484（第450弾 draw_up_to）の記録テスト。

- 新規登録1件: dm24ex3-rp2dm1 聖霊超王
  H・アルカディアス（提出形は partial の骨格
  〔光/水 / コスト6 / パワー6500 / 種族 エンジェル・
  コマンド/超化獣、マナ1、keywords [blocker,
  double_breaker]、hyper: true、text は通常面の
  公式全文、abilities 構築済み4件〕に CIP ドロー
  trigger 1件〔trigger {when: {event: move, to: bz,
  subject: self}, effect: [repeat {times: 3, body:
  [may [draw {count: 1}]]}]}〕をジャストダイバー
  trigger の直後へ挿入し、unsupported を外したもの。
  登録形は提出形と完全一致〔source 以外の全
  フィールド〕、abilities は書かれた形で5件ちょうど
  〔順序固定〕、keywords [blocker, double_breaker]、
  hyper: true 保持、text は通常面の公式全文、
  alias 3件は source.aliases に入った）。
- 補完あり: abilities のみ（CIP trigger 1件。
  text・keywords は partial の時点で公式全文・完備）。
- alias 畳み込み0件・stale クリーンアップ0件。
- 差し戻し1件: dmr09-v01 神人類 ヨミは partial の
  text が断片のみ・シールド保護の replace が
  instead: [] の未完成 placeholder・中央G・リンクの
  複合のため登録できないので、unsupported を残した
  partial のまま差し戻し（reopen の出力は対象2件
  ちょうど）。登録後の rejects は登録前から対象行
  のみ除去された集合と parsed で完全一致し、
  dmr09-v01 の行は gaps・partial 無傷で残留。
  draw_up_to は完全解消しない（残り dmr09-v01 の1件）。
- converted 10,430→10,431 / rejects 1,881→1,880、
  canonical 重なり0・漏れ0。
- dm02-046 の stale 行には本ラウンドでも触っていない。

実挙動は登録カード自身で固定する。ドライバは
第450弾本体と同形（対象を proto T1242 から登録
カードに差し替えたもの）で、tests.conftest は
import しない（第319弾以降の作法）。判別役は
既存 proto の T002（山札・手札のフィラー）。
"""
import json
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards import cardstore  # noqa: E402
from dmsim.cards.defs import DATA, load_rules  # noqa: E402
from dmsim.cards.identity import aliases_for, canon_id  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests import _conv_cache  # noqa: E402
from tests.test_vocab_pilot450_cards import (  # noqa: E402
    ALIASES, SUBMIT)
from tests.test_vocab_pilot450 import ABILITIES, NAME, TEXT  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)
REJECTS = Path(__file__).parent.parent / "data" / "cards" / "raw" / "rejects.jsonl"
TARGET = "dm24ex3-rp2dm1"
SIBLING = "dmr09-v01"
GAP = "draw_up_to"


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _reject_rows():
    out = {}
    for line in open(REJECTS, encoding="utf-8"):
        if line.strip():
            r = json.loads(line)
            out[r["id"]] = r
    return out


def test_round484_disposition():
    rej = _reject_rows()
    conv = _conv_cache.all_cards(CONVERTED)
    ids = {c["id"] for c in conv}
    assert not (ids & set(rej))          # canonical 重なり0
    assert TARGET not in rej             # 対象行は登録で解消（漏れ0）
    c = _conv_cache.find(CONVERTED, TARGET)
    assert c is not None
    reg = {k: v for k, v in c.items() if k != "source"}
    assert reg == SUBMIT                 # 登録形 == 提出形
    assert c["abilities"] == ABILITIES   # 書かれた形で5件ちょうど
    assert c["keywords"] == ["blocker", "double_breaker"]
    assert c["hyper"] is True
    assert c["text"] == TEXT             # text は通常面の公式全文
    assert not (c.get("source") or {}).get("unsupported")
    # alias 3件は source.aliases に入る（独自行は作られない）
    assert (c.get("source") or {}).get("aliases") == ALIASES
    assert canon_id(TARGET) == TARGET
    assert aliases_for(NAME, TARGET) == ALIASES
    # 差し戻し1件: dmr09-v01 は gaps・partial 無傷で残留
    fam = sorted(rid for rid, r in rej.items()
                 if (r.get("gaps") or []) == [GAP])
    assert fam == [SIBLING]              # ファミリーは解消しない
    row = rej[SIBLING]
    assert row["gaps"] == [GAP]
    assert row.get("reason") == "vocab"
    p = row["partial"]
    assert p["text"] == "G・リンク"
    assert p["abilities"][0]["kind"] == "replace"
    assert p["abilities"][0]["instead"] == []
    assert [u["need"] for u in p["source"]["unsupported"]] == [GAP]
    assert _conv_cache.find(CONVERTED, SIBLING) is None
    # 判断待ちの stale 行には触っていない
    assert rej["dm02-046"]["gaps"] == ["destroy_self_after_attacking_player"]


# ---------- 実挙動ドライバ（第450弾本体と同形、対象は登録カード） ----------

def _run(rules, script):
    """相手ターン中に登録カードを手札からバトルゾーンへ
    注入し（第443弾の ev_task 作法）、CIP ドローの
    yes_no 判断に script の順で答える。自分のターン2の
    charge 判断で止め、(yes_no の提示回数, 引いた枚数)
    を返す。引いた枚数は山札の減りからターン開始ドロー
    1枚を差し引いて数える。"""
    e = scenario.build(rules, {"p0": {"hand": [TARGET]},
                               "p1": {"hand": ["T002"],
                                      "mana": ["T002", "T002"]},
                               "filler": "T002", "seed": 1,
                               "deck_size": 20})
    src = next(c for c in e.zlist("hand", 0)
               if e.s.cards[c].defn == TARGET)
    deck0 = len(e.zlist("deck", 0))
    answers = list(script)
    injected = False
    yes_no = 0
    for _ in range(300):
        d = e.advance()
        assert d is not None, "game ended unexpectedly"
        keys = [o.get("key") for o in d["options"]]
        kind = d["kind"]
        if injected and kind == "yes_no" and d.get("player") == 0:
            yes_no += 1
            a = answers.pop(0) if answers else "no"
            e.answer([keys.index(a)])
            continue
        if kind == "block":
            e.answer([keys.index("no_block")])
            continue
        if kind in ("declare_strigger", "declare_sback"):
            e.answer([])
            continue
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if not injected and kind == "main" and d.get("player") == 1:
            injected = True
            e._push(e.ev_task([{"ev": "move",
                                "subject": e.s.ref(src),
                                "to": "bz", "reason": "summon"}]))
            continue
        if injected and kind == "charge" \
                and d.get("player") == 0 and e.s.turn == 3:
            break
    else:
        raise AssertionError("driver limit reached")
    assert injected
    drawn = deck0 - len(e.zlist("deck", 0)) - 1  # ターン開始ドロー
    return yes_no, drawn


def test_registered_draw_three(rules):
    """登録カード: 3回とも引く＝3枚（yes_no は3回提示）。"""
    yes_no, drawn = _run(rules, ["yes", "yes", "yes"])
    assert yes_no == 3
    assert drawn == 3


def test_registered_draw_zero(rules):
    """登録カード: すべて断る＝0枚（「まで」＝0枚も選べる）。"""
    yes_no, drawn = _run(rules, ["no", "no", "no"])
    assert yes_no == 3
    assert drawn == 0


def test_registered_draw_one_then_stop(rules):
    """登録カード: 1枚引いて残りを断る＝1枚。"""
    yes_no, drawn = _run(rules, ["yes", "no", "no"])
    assert yes_no == 3
    assert drawn == 1


def test_registered_draw_after_decline(rules):
    """登録カード: 1回断っても次の回は引ける＝合計1枚
    （repeat の各回が独立の may であることの判別）。"""
    yes_no, drawn = _run(rules, ["no", "yes", "no"])
    assert yes_no == 3
    assert drawn == 1
