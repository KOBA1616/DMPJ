"""語彙パイロット第510弾:
once_per_turn_free_summon_permission（各ターンに
一度の無料召喚の許可、pure 2件全件）—
allow 項目への free の追加
（defs / schema / エンジン）。

gap 名 once_per_turn_free_summon_permission と
partial の注記「無料召喚の許可を他カードへ与える
語彙が無い」「マナ召喚の選択肢に無料化を伝える
語彙が無い」は、許可（mod の allow、第37弾／
第50弾）に「その許可で使う時はコストを支払わ
ない」を伝える手段が無かったため:

- allow / deny 項目に free を追加した:
  defs.py の検証（true は無条件、辞書は
  フィルタ＝そのカードが合えば無料）、
  schema.py の perm に追加して
  card.schema.json を再生成、turn.py は
  _allow_free で判定し、(1) マナゾーンからの
  召喚（_mana_summon_grant）では grant に
  free を載せて選択肢へ伝える、(2) 手札から
  の召喚では allow {action: summon, free} を
  見る _hand_summon_grant を新設し、G・ゼロと
  同じ :free 選択肢を出す。回数制限（once）の
  消費は召喚完了時に summon_once:{src} へ
  印を付ける既存の経路で、対象ゾーンに hand
  を加えた。
- アクア・ブラザーズの許可の条件（自分の
  ターンに手札7枚以上）は、常在型の if
  （is_turn ＋ cmp の count 式）で表す。
  chars は発生源側で if を評価する。
- グレイトフル・ベンの「ディスタスなら
  無料」は free のフィルタ形
  {race_has: ディスタス} で表す。

対象は pure 2件全件:
- dmex15-b040 大集結！アクア・ブラザーズ
  （水 / コスト3 / パワー1000、proto T1379 型、
  alias dmx25-001 は独立 rejects 行なし）
- dm26ex3-023 砕慄接続 グレイトフル・ベン
  （光・闇・自然 / コスト8 / パワー13000、
  proto T1380 型、alias 7件はいずれも独立
  rejects 行なし）
対象とも real.yaml / real_vocab.yaml /
real_zone.yaml / proto.yaml / converted.yaml
のいずれにも未登録（選定段階で実測）。
text は公式行（rejects の text）に一致。

センサス（rejects 1,755件）: pure 1,609件 /
multi 128件 / 空 gaps 18件。

注意: conftest を import すると
DMSIM_SKIP_CONVERTED が復活するので
scenario.build を直接使う（第319弾以降の作法）。
"""
import copy
import json
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card
from dmsim.base.workspace import load_rules  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import proto_card  # noqa: E402

TABLES = load_tables()

FORM_AQUA = {
    "id": "dmex15-b040", "name": "大集結！アクア・ブラザーズ",
    "types": ["creature"], "civs": ["water"],
    "cost": 3, "power": 1000,
    "races": ["リキッド・ピープル", "ハンター"], "mana": 1,
    "text": ("自分のターンに自分の手札が７枚以上あれば、各ターンに一度、自分のリキッド・ピープルを１体、コストを支払わずに召喚してもよい。\n"
             "自分のターンの終わりに、バトルゾーンにある自分のタップしているリキッド・ピープル１体につき、カードを１枚引く。"),
    "abilities": [
        {"affects": {"filter": {"races": ["リキッド・ピープル"],
                                "types": ["creature"]},
                     "owner": "you", "zone": "hand"},
         "if": {"all": [{"is_turn": "you"},
                        {"cmp": [{"count": {"owner": "you",
                                            "zone": "hand"}},
                                  ">=", 7]}]},
         "kind": "static",
         "mod": {"allow": [{"action": "summon", "free": True,
                            "once": True}]}},
        {"effect": [{"count": {"count": {"filter": {"races": ["リキッド・ピープル"],
                                                    "tapped": True},
                                         "owner": "you", "zone": "bz"}},
                     "op": "draw"}],
         "if": {"is_turn": "you"},
         "kind": "trigger",
         "when": {"event": "turn_end"}}]}

FORM_BEN = {
    "id": "dm26ex3-023", "name": "砕慄接続 グレイトフル・ベン",
    "types": ["creature"], "civs": ["light", "darkness", "nature"],
    "cost": 8, "power": 13000,
    "races": ["ディスペクター", "キング・コマンド・ドラゴン",
              "ガイア・コマンド"],
    "mana": 1,
    "text": ("EXライフ（このクリーチャーを出す時、自分の山札の上から１枚をシールド化する。このクリーチャーが離れる時、かわりにそのシールドを墓地に置く）\n"
             "ブロッカー\n"
             "T・ブレイカー\n"
             "このクリーチャーが出た時、自分の墓地にあるカードをすべて、タップしてマナゾーンに置いてもよい。\n"
             "各ターンに１度、クリーチャーを自分のマナゾーンから召喚してもよい。それがディスタス・クリーチャーならコストを支払わずに召喚する。"),
    "keywords": ["ex_life", "blocker", "triple_breaker"],
    "abilities": [
        {"effect": [{"body": [{"op": "move", "reason": "put",
                               "select": {"count": "all", "owner": "you",
                                          "zone": "graveyard"},
                               "tapped": True, "to": "mana"}],
                     "op": "may"}],
         "kind": "trigger",
         "when": {"event": "move", "subject": "self", "to": "bz"}},
        {"affects": {"filter": {"types": ["creature"]},
                     "owner": "you", "zone": "mana"},
         "kind": "static",
         "mod": {"allow": [{"action": "summon_from_mana",
                            "free": {"race_has": "ディスタス"},
                            "once": True}]}}]}

FORMS = {"dmex15-b040": FORM_AQUA, "dm26ex3-023": FORM_BEN}
PROTO_OF = {"dmex15-b040": "T1379", "dm26ex3-023": "T1380"}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def _zone_defns(e, zone, player):
    return [e.s.cards[c].defn for c in e.zlist(zone, player)]


def _main_decision(e, max_steps=60):
    """メインステップの決定まで進め、その決定を返す。"""
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None, "game ended"
        if d["kind"] == "main":
            return d
        keys = [o["key"] for o in d["options"]]
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("main step not reached")


def _opts(d):
    return {o["key"]: o for o in d["options"]}


def _play_key(e, d, key, done_defn, max_steps=200):
    """メイン決定で key を選び、done_defn が場に
    出るまで進める。"""
    keys = [o["key"] for o in d["options"]]
    e.answer([keys.index(key)])
    for _ in range(max_steps):
        if done_defn in _zone_defns(e, "bz", 0):
            return
        d = e.advance()
        assert d is not None, "game ended"
        if d["kind"] == "main":
            return
        keys = [o["key"] for o in d["options"]]
        if "no" in keys:
            e.answer([keys.index("no")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError(f"{done_defn} not entered")


def _tapped_mana(e, player=0):
    return sum(1 for c in e.zlist("mana", player)
               if e.s.cards[c].tapped)


# ---------- parse / validation ----------

def test_pilot510_proto_parse(rules):
    for cid, form in FORMS.items():
        c = proto_card(PROTO_OF[cid])
        for k in ("name", "types", "civs", "cost", "power",
                  "races", "mana", "text", "abilities",
                  "keywords"):
            if k in form:
                assert c[k] == form[k], (PROTO_OF[cid], k)
        d = rules.cards[PROTO_OF[cid]]
        assert d.abilities[-len(form["abilities"]):] == \
            form["abilities"]


def test_pilot510_forms_raw_parse():
    for form in FORMS.values():
        d = parse_card(copy.deepcopy(form), TABLES)
        assert d.abilities[-len(form["abilities"]):] == \
            form["abilities"]


def test_pilot510_forms_match_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    from pathlib import Path
    schema = json.loads(
        (Path(__file__).resolve().parents[1]
         / "data/schema/card.schema.json")
        .read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    for form in FORMS.values():
        errs = [e.message[:200] for e in
                v.iter_errors(copy.deepcopy(form))][:2]
        assert not errs, errs


def test_pilot510_bad_free_forms():
    bad = copy.deepcopy(FORM_BEN)
    bad["abilities"][1]["mod"]["allow"][0]["free"] = "yes"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_BEN)
    bad["abilities"][1]["mod"]["allow"][0]["free"] = {"bogus": True}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_BEN)
    bad["abilities"][1]["mod"]["allow"][0]["charge"] = True
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def test_pilot510_ben_distas_free_from_mana(rules):
    """ベン型: マナゾーンのディスタス（T1098）は
    無料で召喚でき、マナはタップしない。ディスタス
    でない T001 の選択肢には free が付かない。"""
    e = _build(rules,
               {"bz": ["T1380"],
                "mana": ["T1098", "T1303", "T001", "T001", "T005", "T010"]},
               {"deck": ["T001"] * 15})
    d = _main_decision(e)
    opts = _opts(d)
    assert opts["play:T1098:msum"].get("free") is True
    assert opts["play:T1303:msum"].get("free") is True
    assert not opts["play:T001:msum"].get("free")
    _play_key(e, d, "play:T1098:msum", "T1098")
    assert _tapped_mana(e) == 0


def test_pilot510_ben_permission_once(rules):
    """ベン型: 許可は各ターン1度。使った後は、
    残りのディスタスにもマナ召喚の選択肢が
    出ない（同じターンの選択肢再計算で確認する。
    選択肢が pass だけになったメインステップは
    決定を出さずに進むため、次のメイン決定まで
    進めると次のターンになってしまう）。"""
    e = _build(rules,
               {"bz": ["T1380"],
                "mana": ["T1098", "T1303", "T001", "T001", "T005", "T010"]},
               {"deck": ["T001"] * 15})
    d = _main_decision(e)
    _play_key(e, d, "play:T1098:msum", "T1098")
    keys = [o["key"] for o in e._play_options(0)]
    assert "play:T1303:msum" not in keys
    assert "play:T001:msum" not in keys


def test_pilot510_aqua_free_summon_from_hand(rules):
    """アクア型: 手札7枚以上で、リキッド・ピープル
    （T384）をコストを支払わずに召喚できる。"""
    e = _build(rules,
               {"bz": ["T1379"],
                "hand": ["T384"] + ["T001"] * 7,
                "mana": ["T010", "T005", "T005"]},
               {"deck": ["T001"] * 15})
    d = _main_decision(e)
    keys = [o["key"] for o in d["options"]]
    assert "play:T384:free" in keys
    _play_key(e, d, "play:T384:free", "T384")
    assert _tapped_mana(e) == 0


def test_pilot510_aqua_needs_seven_cards(rules):
    """アクア型: 手札が7枚未満なら無料召喚の
    選択肢は出ない。"""
    e = _build(rules,
               {"bz": ["T1379"],
                "hand": ["T384"] + ["T001"] * 4,
                "mana": ["T010", "T005", "T005"]},
               {"deck": ["T001"] * 15})
    d = _main_decision(e)
    keys = [o["key"] for o in d["options"]]
    assert "play:T384:free" not in keys


def test_pilot510_aqua_once_per_turn(rules):
    """アクア型: 無料召喚は各ターンに一度。
    使った後は手札が7枚以上残っていても、
    別のリキッド・ピープル（T694）に :free は
    出ない（通常の召喚は出る）。"""
    e = _build(rules,
               {"bz": ["T1379"],
                "hand": ["T384", "T694"] + ["T001"] * 7,
                "mana": ["T010", "T005", "T005"]},
               {"deck": ["T001"] * 15})
    d = _main_decision(e)
    _play_key(e, d, "play:T384:free", "T384")
    d = _main_decision(e)
    keys = [o["key"] for o in d["options"]]
    assert "play:T694:free" not in keys
    assert "play:T694" in keys
