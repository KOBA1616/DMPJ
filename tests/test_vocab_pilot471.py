"""語彙パイロット第471弾: from_hand_trigger（手札から
出た時／手札以外のゾーンから出た時、pure 2件のうち
1件）— ドリフト（move の when from 照合の確立
イディオム）。

センサス（rejects 1,840件）: pure 1,694件 / multi
128件 / 空 gaps 18件。範囲外は第470弾の記録と同じ。
在範囲の pure 家族はすべて4件以下。

精査: when の from 照合は既存対応（第226弾で cast
レコードに from を追加し「手札から唱えた時」が
照合可能に。move イベントでも _match_when が from
を見て、リスト指定は「いずれか」になる。converted
に from: [deck, ...] の登録先例あり）。後続条項は
2件で不均一なため1件ずつ確認した:
- dmrp03-010 ルツパーフェ・パンツァー: 後続は
  (1) 手札から出た時、自身をマナゾーンに置く
  (2) 手札以外のゾーンから出た時、相手の
  クリーチャー1体を持ち主のマナゾーンに置く。
  どちらも move op で書ける均一な形 → 対象。
- dmrp01-044 凶鬼33号 ブスート: 後続は「他の
  クリーチャーを破壊してもよい。そうしたら、
  その持ち主が同名のクリーチャーを自身の墓地
  から出す」。破壊を跨ぐと ref の gen が進んで
  name_of が引けなくなり（第395弾で実測した
  candidates の ref 分岐の性質）、持ち主動的の
  選択者（player / chooser の owner_of 対応は
  modal のみ）も要る複合のため対象外とし、
  ラウンドでは差し戻す（ファミリーは解消しない。
  第469弾と同じ扱い）。

対象: dmrp03-010（自然 / コスト3 / パワー12000 /
グランセクト、keywords [triple_breaker]、partial
骨格完備で未解決は本 gap 1件だけ）。canon は自身、
aliases は無し。対象 id は real.yaml /
real_akashic.yaml / real_vocab.yaml /
real_zone.yaml / proto.yaml / converted.yaml の
いずれにも未登録（選定段階で実測）。

形: abilities 2件 —
(1) trigger {when: {event: move, from: hand,
    to: bz, subject: self}, effect: [move
    {select: {ref: self}, to: mana, reason: put}]}
(2) trigger {when: {event: move, from: [deck,
    graveyard, mana, shield, hyper, gr, abyss],
    to: bz, subject: self}, effect: [move
    {select: {zone: bz, owner: opp, filter:
    {types: [creature]}, count: 1}, to: mana,
    reason: put}]}
「手札以外のゾーン」は hand と bz（重ね置きは
「出す」ではない）を除く全ゾーンのリスト。

proto: T1295（dmrp03-010 型）。判別役: T1293
（第470弾。モード2でマナゾーンから出す役）/
T001（相手クリーチャー役・マナ役）。

注意: conftest を import すると DMSIM_SKIP_CONVERTED
が復活するので scenario.build を直接使う
（第319弾以降の作法）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_rules, load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import proto_card  # noqa: E402
from tests.test_vocab_pilot470 import _defns, _drive  # noqa: E402

TABLES = load_tables()

TEXT = ("T・ブレイカー"
        "このクリーチャーを自分の手札からバトルゾーンに出した時、マナゾーンに置く。"
        "手札以外のゾーンから出した時、相手のクリーチャーを１体選び、持ち主のマナゾーンに置く。")
FORM = {"id": "dmrp03-010", "name": "ルツパーフェ・パンツァー",
        "types": ["creature"], "civs": ["nature"], "cost": 3,
        "power": 12000, "races": ["グランセクト"], "mana": 1,
        "text": TEXT, "keywords": ["triple_breaker"],
        "abilities": [
            {"kind": "trigger",
             "when": {"event": "move", "from": "hand", "to": "bz",
                      "subject": "self"},
             "effect": [{"op": "move", "select": {"ref": "self"},
                         "to": "mana", "reason": "put"}]},
            {"kind": "trigger",
             "when": {"event": "move",
                      "from": ["deck", "graveyard", "mana",
                               "shield", "hyper", "gr", "abyss"],
                      "to": "bz", "subject": "self"},
             "effect": [{"op": "move",
                         "select": {"zone": "bz", "owner": "opp",
                                    "filter": {"types": ["creature"]},
                                    "count": 1},
                         "to": "mana", "reason": "put"}]}]}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


# ---------- parse / validation ----------

def test_pilot471_proto_parse(rules):
    c = proto_card("T1295")
    for k in ("name", "types", "civs", "cost", "power",
              "races", "mana", "text", "keywords", "abilities"):
        assert c[k] == FORM[k], k
    d = rules.cards["T1295"]
    # triple_breaker の static 展開＋trigger 2件
    assert [a["kind"] for a in d.abilities] == \
        ["static", "trigger", "trigger"]
    assert d.abilities[1:] == FORM["abilities"]


def test_pilot471_form_raw_parse():
    d = parse_card(copy.deepcopy(FORM), TABLES)
    assert [a["kind"] for a in d.abilities] == \
        ["static", "trigger", "trigger"]
    assert d.abilities[1:] == FORM["abilities"]
    assert d.keywords == ["triple_breaker"]


# ---------- 実挙動 ----------

def test_from_hand_goes_to_mana(rules):
    """手札から召喚すると、出た時誘発で自身が
    マナゾーンに置かれる（バトルゾーンに残らない）。"""
    e = _build(rules,
               {"hand": ["T1295"],
                "mana": ["T001", "T001", "T001"],
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    played = _drive(e, play_key="play:T1295",
                    stop=lambda e: "T1295" in _defns(e, "mana"))
    assert played == ["play:T1295"]
    assert "T1295" in _defns(e, "mana")
    assert "T1295" not in _defns(e, "bz")


def test_from_mana_puts_opponent_creature_to_mana(rules):
    """マナゾーンから出ると（T1293 のモード2）、
    手札以外条項が誘発し、相手のクリーチャー1体が
    持ち主のマナゾーンに置かれる。自身は
    バトルゾーンに残る（手札条項は不発）。"""
    e = _build(rules,
               {"hand": ["T1293"],
                "mana": ["T1295", "T001", "T001", "T001",
                         "T001", "T001"],
                "deck": ["T001"] * 15},
               {"bz": ["T001"], "deck": ["T001"] * 15})
    played = _drive(
        e, play_key="play:T1293", modes=[1, 0],
        stop=lambda e: "T1295" in _defns(e, "bz")
        and "T001" in _defns(e, "mana", 1))
    assert played == ["play:T1293"]
    assert "T1295" in _defns(e, "bz")          # 自身は残る
    assert "T1295" not in _defns(e, "mana")
    # bz は共有ゾーンなので defn の有無で見る（相手は場を離れた）
    assert "T001" not in _defns(e, "bz")
    assert "T001" in _defns(e, "mana", 1)      # 持ち主のマナへ
