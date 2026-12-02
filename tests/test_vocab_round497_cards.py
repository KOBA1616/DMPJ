"""再変換ラウンド497（第463弾 discard_replacement_entry）
の記録テスト。

- 新規登録2件（ファミリー完全解消）:
  - dm28-017 氷牙提督マティアス卿（partial は
    断片 text のみのスタブ。**補完あり: text
    （公式全文）＋abilities（trigger → replace
    の2件）**。登録形は提出形と完全一致〔source
    以外の全フィールド〕、書かれた形で abilities
    は2件ちょうど、keywords なし、alias なし、
    text は公式全文）
  - dm28-018 海王提督ラネーバ・早雲（同型。
    種族フィルタはサムライ）
- 照合注意: CIP の最後の move は position:
  bottom / order: choose を含む形が提出形で、
  登録済み dm21-006 の bare 形（position 無し
  ＝既定 top で山札の上に戻る不整合形）には
  合わせていない。dm21-006 / dm21-015 /
  dm24ex1-042 の bare 形の不整合は潜在的な
  データ債務として記録のみ（本ラウンドでは
  直さない）。
- alias 畳み込み0件・stale クリーンアップ0件・
  差し戻し0件（reopen の出力は対象2件ちょうど
  ＝巻き込みなし）。
- converted 10,453→10,455 / rejects 1,855→1,853、
  canonical 重なり0・漏れ0。

実挙動は登録カード自身で固定する（第463弾本体の
ドライバで対象を proto T1282 / T1283 から登録
カードに差し替えたもの）。tests.conftest は
import しない（第319弾以降の作法）。
"""
import json
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards import cardstore  # noqa: E402
from dmsim.cards.defs import DATA, load_rules  # noqa: E402
from dmsim.cards.identity import aliases_for, canon_id  # noqa: E402
from tests import _conv_cache  # noqa: E402
from tests.test_vocab_pilot463 import (  # noqa: E402
    FORM_A, FORM_B, REPLACE, TRIGGER_A, TRIGGER_B, _defns,
    _discard_scenario, _summon_and_settle, _tops)

CONVERTED = cardstore.converted_path(DATA)
REJECTS = Path(__file__).parent.parent / "data" / "cards" / "raw" / "rejects.jsonl"
GAP = "discard_replacement_entry"
A = "dm28-017"
B = "dm28-018"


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


def test_round497_disposition():
    rej = _reject_rows()
    conv = _conv_cache.all_cards(CONVERTED)
    ids = {c["id"] for c in conv}
    assert not (ids & set(rej))          # canonical 重なり0
    # ファミリー完全解消: gaps == [本 gap] の行は残らない
    fam = sorted(rid for rid, r in rej.items()
                 if (r.get("gaps") or []) == [GAP])
    assert fam == []
    assert A not in rej and B not in rej  # 漏れ0
    for tid, form, trig in ((A, FORM_A, TRIGGER_A),
                            (B, FORM_B, TRIGGER_B)):
        a = _conv_cache.find(CONVERTED, tid)
        assert a is not None
        reg = {k: v for k, v in a.items() if k != "source"}
        assert reg == {"id": tid, **form}  # 登録形 == 提出形
        # 書かれた形で abilities は trigger → replace の2件ちょうど
        assert a["abilities"] == [trig, REPLACE]
        assert "keywords" not in a
        assert a["text"] == form["text"]  # text は公式全文
        assert not (a.get("source") or {}).get("unsupported")
        # alias は付かない
        assert not (a.get("source") or {}).get("aliases")
        # 最後の move は position: bottom / order: choose のまま
        mv = a["abilities"][0]["effect"][2]
        assert mv["position"] == "bottom"
        assert mv["order"] == "choose"
        assert canon_id(tid) == tid
        assert aliases_for(a["name"], tid) == []


# ---------- 実挙動（登録カード） ----------

def test_registered_017_cip_takes_knight_only(rules):
    """登録カード dm28-017: 出た時、上3枚
    [ナイト, サムライ, テスト] からナイトだけが
    手札に加わり、残り2枚は山札の一番下へ。"""
    e = _summon_and_settle(rules, A, ["T799", "T655", "T001"])
    assert _tops(e, 0) == [A]
    hand = [d for d in _defns(e, "hand", 0) if d != "T001"]
    assert hand == ["T799"]
    deck = _defns(e, "deck", 0)
    assert "T799" not in deck
    assert sorted(deck[-2:]) == ["T001", "T655"]


def test_registered_018_cip_takes_samurai_only(rules):
    """登録カード dm28-018: 同じ上3枚からサムライ
    だけが手札に加わり、ナイトは山札の一番下へ。"""
    e = _summon_and_settle(rules, B, ["T799", "T655", "T001"])
    assert _tops(e, 0) == [B]
    hand = [d for d in _defns(e, "hand", 0) if d != "T001"]
    assert hand == ["T655"]
    deck = _defns(e, "deck", 0)
    assert "T655" not in deck
    assert sorted(deck[-2:]) == ["T001", "T799"]


def test_registered_017_replace_enters_instead(rules):
    """登録カード dm28-017: 相手のターンに相手の
    呪文で手札から捨てられる時、置換を選べば
    墓地ではなくバトルゾーンに出る。"""
    e, victim, seen = _discard_scenario(rules, "opp", A, True)
    assert seen
    assert e.s.cards[victim].zone == "bz"
    assert victim not in e.zlist("graveyard", 0)


def test_registered_018_replace_enters_instead(rules):
    """登録カード dm28-018: 同じ置換が働く。"""
    e, victim, seen = _discard_scenario(rules, "opp", B, True)
    assert seen
    assert e.s.cards[victim].zone == "bz"
    assert victim not in e.zlist("graveyard", 0)


def test_registered_017_replace_decline_goes_graveyard(rules):
    """判別: 置換は任意。辞退すれば通常どおり
    墓地に置かれる。"""
    e, victim, seen = _discard_scenario(rules, "opp", A, False)
    assert seen
    assert e.s.cards[victim].zone == "graveyard"
    assert victim not in e.zlist("bz", 0)


def test_registered_017_no_replace_on_own_turn(rules):
    """判別: 自分のターンに自分の呪文で捨てる時は
    置換の提示自体が無く墓地に置かれる。"""
    e, victim, seen = _discard_scenario(rules, "you", A, None)
    assert not seen
    assert e.s.cards[victim].zone == "graveyard"
    assert victim not in e.zlist("bz", 0)
