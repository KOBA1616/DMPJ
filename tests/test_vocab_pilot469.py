"""語彙パイロット第469弾: 「このクリーチャーを自分の
マナゾーンから召喚してもよい」（summon_from_mana、
pure 2件のうち1件）— ドリフト（確立キーワード
summon_from_mana）。

センサス（rejects 1,843件を取り直し）: pure 1,697件
（951家族）/ multi 127件 / 空 gaps 18件。範囲外は
第468弾の記録と同じ。在範囲の pure 家族はすべて
4件以下。第450〜468弾で個別評価して見送った候補群と
残置群は覆す根拠が無く再提案しない。

選定根拠: summon_from_mana の pure 2件は同名でなく
形も異なる。dmex15-a021 最強虫 ナゾまるは、第1条項
「このクリーチャーを自分のマナゾーンから召喚して
もよい」が確立キーワード summon_from_mana（converted
に77件の使用例。エンジンは turn.py _play_options の
seen_m 塊で permits(cid, "summon_from_mana") を見て
:msum 選択肢を出す）で、第2条項ミノまじかるは
partial で構築済み（コスト上限は filter の cost_le
にマナ枚数の count 式、dm23ex2-055 の先例）。
partial の旧注記は「split がミノまじかるの
『マナゾーンから出す』を summon_from_mana と誤認
するため登録を見送る」というものだったが、現行
split を実測すると第1条項がキーワードとして消費
され、rest はミノまじかる条項のみになる＝
キーワードの出所は第1条項で正しく、見送り理由は
現行 split で覆る（覆し型ドリフト）。
もう1件の dmr19-010 獣軍隊 キンコングは、本 gap 名
にもかかわらず未解決の実体が出た時の CIP 条項
（自分のクリーチャー1体につき自然の侵略者である
進化クリーチャーを1体、マナゾーンからその上に
タップして置く＝マナのカードを盤上のクリーチャーに
重ねる op が無い）で形が異なるため対象外とし、
ファミリーは解消しない（第420弾の does_not_untap
と同じ扱い）。

対象: dmex15-a021（canon は自身、aliases は
[dmex02-001] で rejects に独自行なし。real.yaml /
real_akashic.yaml / real_vocab.yaml / real_zone.yaml /
proto.yaml / converted.yaml のいずれにも未登録、
実測済み）。partial は骨格完備（text 公式全文、
keywords [summon_from_mana] と abilities 1件は
partial で構築済み）で、補完は unsupported の
除去のみ。

proto: T1291（dmex15-a021 型）。判別役: T001
（キーワード無しの素体）。

注意: conftest を import すると DMSIM_SKIP_CONVERTED が
復活するので scenario.build を直接使う（第319弾以降の作法）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import (  # noqa: E402
    load_rules, load_tables, parse_card)
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import proto_card  # noqa: E402

TABLES = load_tables()

NAME = "最強虫 ナゾまる"
TEXT = ("このクリーチャーを自分のマナゾーンから召喚してもよい。\n"
        "ミノまじかる：自分のターンのはじめに、このクリーチャーをタップして"
        "マナゾーンに置いてもよい。そうしたら、自分のマナゾーンにある"
        "カードの枚数以下のコストを持つ、進化ではないクリーチャーを１体、"
        "自分のマナゾーンから出す。")
MINO_TRIGGER = {
    "kind": "trigger",
    "when": {"event": "turn_start", "player": "you"},
    "effect": [{"op": "may", "body": [
        {"op": "move", "select": {"ref": "self"}, "to": "mana",
         "reason": "put", "tapped": True},
        {"op": "play_free",
         "select": {"zone": "mana", "owner": "you",
                    "filter": {"types": ["creature"], "evolution": False,
                               "cost_le": {"count": {"zone": "mana",
                                                     "owner": "you"}}},
                    "count": 1}}]}]}
FORM = {"id": "dmex15-a021", "name": NAME,
        "types": ["creature"], "civs": ["nature"], "cost": 2,
        "power": 1000, "races": ["グランセクト"], "mana": 1,
        "text": TEXT, "keywords": ["summon_from_mana"],
        "abilities": [MINO_TRIGGER]}


KEYWORD_STATIC = {"kind": "static", "zone": "mana", "affects": "self",
                  "mod": {"allow": ["summon_from_mana"]},
                  "keyword": "summon_from_mana"}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def _main_options(e, player=0, limit=600):
    """指定プレイヤーの main 判断の選択肢キーを集める。"""
    seen = []
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d.get("player") == player:
            seen.append(keys)
        if "pass" in keys:
            e.answer([keys.index("pass")])
        elif "no" in keys:
            e.answer([keys.index("no")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if seen and e.s.turn > 1:
            break
    return seen


# ---------- parse / validation ----------

def test_pilot469_proto_parse(rules):
    c = proto_card("T1291")
    for k in ("name", "types", "civs", "cost", "power",
              "races", "mana", "text"):
        assert c[k] == FORM[k], k
    assert c.get("keywords") == FORM["keywords"]
    assert c["abilities"] == FORM["abilities"]
    d = rules.cards["T1291"]
    # キーワードは parse で static 1件に展開される
    assert d.abilities == [KEYWORD_STATIC] + FORM["abilities"]
    assert d.keywords == ["summon_from_mana"]


def test_pilot469_form_raw_parse():
    d = parse_card(copy.deepcopy(FORM), TABLES)
    assert d.abilities == [KEYWORD_STATIC] + FORM["abilities"]
    assert d.keywords == ["summon_from_mana"]
    # キーワードを外すとマナ召喚の許可自体が消える（判別の前提）
    f = copy.deepcopy(FORM)
    del f["keywords"]
    d2 = parse_card(f, TABLES)
    assert d2.keywords == []


# ---------- 実挙動: マナゾーンからの召喚 ----------

def test_mana_summon_offered_and_works(rules):
    """T1291 がマナゾーンにあれば main で :msum の
    選択肢が出て、支払えばバトルゾーンに出る。"""
    e = _build(rules,
               {"mana": ["T1291", "T001", "T001"],
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    played = []
    for _ in range(600):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d.get("player") == 0:
            hit = [i for i, k in enumerate(keys)
                   if k == "play:T1291:msum"]
            if hit:
                played.append(keys)
                e.answer([hit[0]])
                continue
        if "pass" in keys:
            e.answer([keys.index("pass")])
        elif "no" in keys:
            e.answer([keys.index("no")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if any(e.cdef(c).id == "T1291" for c in e.bz_tops(0)):
            break
    assert played  # :msum 選択肢が提示された
    assert any(e.cdef(c).id == "T1291" for c in e.bz_tops(0))


def test_no_mana_summon_without_keyword(rules):
    """判別: キーワードの無い T001 がマナゾーンに
    あっても :msum 選択肢は出ない。"""
    e = _build(rules,
               {"mana": ["T001", "T001", "T001"],
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    seen = _main_options(e)
    assert seen
    for keys in seen:
        assert not any(k.endswith(":msum") for k in keys), keys


# ---------- 実挙動: ミノまじかる ----------

def test_mino_magical_decline(rules):
    """ミノまじかる: 自分のターンのはじめに may の
    判断が出て、断ればそのままバトルゾーンに残る。"""
    e = _build(rules,
               {"bz": ["T1291"], "mana": ["T001"],
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    prompted = []
    for _ in range(600):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        if "yes" in keys and "no" in keys:
            prompted.append(e.s.turn)
            e.answer([keys.index("no")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if prompted and e.s.turn > prompted[0]:
            break
    assert prompted  # ターン開始時に判断が出た
    assert any(e.cdef(c).id == "T1291" for c in e.bz_tops(0))
    assert not any(e.cdef(c).id == "T1291"
                   for c in e.zlist("mana", 0))
