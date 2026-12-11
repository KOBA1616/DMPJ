"""第764弾（語彙追加バッチ第10弾・機構追加）: 新規フィルタ destroyed_this_turn / left_bz_this_turn /
name_not_has / name_suffix / duplicate_name、turn_count kind graveyard_put、choose_civ の exclude、
FaceDef over_hyper（OVERハイパー化）、op unlink。

- destroyed_this_turn: 「このターンに破壊された」カードを墓地セレクタで拾える（events が
  turn_counters['destroyed:<ctrl>'] に cid を記録し、filter_match が照合する）。
- left_bz_this_turn: 「このターンにバトルゾーンを離れた」カード（bz→墓地/マナ）を拾える。
- graveyard_put: このターンに墓地に置かれた枚数を turn_count で数えられる（墓地に置く置換・
  シールド回収など理由を問わない全移動が対象）。
- name_not_has: 名前に部分文字列を含まないカード（NEO進化元「名前に《・》を含まない」用）。
- name_suffix: 名前の末尾がその文字列（「名前の最後が『ん』の音」用）。
- duplicate_name: 同じゾーン・同じ側に同名のカードが他にもある（「同じ名前のクリーチャーが
  2体以上あれば、それらをすべて破壊する」用）。
- choose_civ exclude: 「〜以外の文明を1つ選ぶ」を choose_civ の exclude で表す。
- over_hyper: 解放コストが「自分の他のクリーチャー2体をタップする」ハイパー化。
- unlink: ゴッドのリンクを外す効果 op（既存 eng.unlink の op 化）。
"""
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("DMSIM_SKIP_CONVERTED", "0")   # full rules で読む

from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import full_rules, proto_card  # noqa: E402
from tests.conftest import setup  # noqa: E402

PROTO_IDS = [f"T{i}" for i in range(1753, 1767)]
TABLES = load_tables()


@pytest.fixture(scope="module")
def rules764():
    return full_rules()


def _find(defn):
    c = proto_card(defn)
    if c is None:
        raise KeyError(defn)
    return c


def _zone(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p))


def _settle(e):
    """保留タスクを捌き、次の charge/main 決定まで進める。"""
    for _ in range(80):
        d = e.advance()
        if d is None or d["kind"] in ("charge", "main"):
            return d
        e.answer([0])
    raise AssertionError("did not settle")


def _move(e, cid, to, reason):
    e._push(e.ev_task({"ev": "move", "subject": e.s.ref(cid), "to": to, "reason": reason}))
    _settle(e)


def _advance_to_main(e, player=0):
    """指定プレイヤーのメイン決定まで進める（このターンの履歴が消えないよう、開始処理を通過させる）。"""
    for _ in range(80):
        d = e.advance()
        if d is None:
            break
        if d["kind"] == "main" and d["player"] == player:
            return d
        keys = [o["key"] for o in d["options"]]
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("main decision not reached")


def _move_during_main(e, cid, to, reason, player=0):
    """メイン決定の提示中にイベントを差し込む。次の advance でイベントが処理され、
    メイン決定が再提示される（履歴はこのターン内に記録される）。"""
    _advance_to_main(e, player)
    e._push(e.ev_task({"ev": "move", "subject": e.s.ref(cid), "to": to, "reason": reason}))


def _drive_play(e, player, defn):
    """対象の play 選択肢が出るまでターンを進め、選んで解決まで進める。

    差し込みイベントがあると、play への回答がイベント処理に消費されてメイン決定が
    再提示されることがあるため、対象カードが手札を離れるまで play を選び直す。"""
    started = False
    for _ in range(300):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if started and d["kind"] in ("charge", "main", "attack") \
                and defn not in [e.s.cards[c].defn for c in e.zlist("hand", player)]:
            return d   # 解決済み（次のステップ決定まで進んだ）
        if d["kind"] == "main" and d["player"] == player and f"play:{defn}" in keys:
            e.answer([keys.index(f"play:{defn}")])
            started = True
            continue
        if e.s.turn > 8:
            break
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError(f"play:{defn} not offered or not resolved")


def test_pilot764_proto_parse():
    for did in PROTO_IDS:
        parse_card(_find(did), TABLES)


def test_pilot764_schema():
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
        assert not errs, [str(e)[:200] for e in errs]


def _bad(raw):
    with pytest.raises(DefError):
        parse_card(raw, TABLES)


def test_pilot764_invalid_forms():
    base = {"id": "TX764", "name": "x", "types": ["creature"], "civs": ["fire"],
            "cost": 1, "power": 1000, "mana": 1}
    _bad({**base, "spell": [{"op": "move", "select": {"zone": "graveyard", "filter": {"destroyed_this_turn": "yes"}}, "to": "hand"}]})
    _bad({**base, "spell": [{"op": "move", "select": {"zone": "graveyard", "filter": {"name_suffix": 3}}, "to": "hand"}]})
    _bad({**base, "spell": [{"op": "move", "select": {"zone": "graveyard", "filter": {"duplicate_name": "yes"}}, "to": "hand"}]})
    _bad({**base, "spell": [{"op": "if", "cond": {"cmp": [{"turn_count": {"kind": "bogus_kind"}}, ">=", 1]}, "then": [{"op": "draw", "count": 1}]}]})
    _bad({**base, "spell": [{"op": "unlink"}]})


def test_pilot764_destroyed_this_turn(rules764):
    e = setup(rules764, {"bz": ["T001", "T004"], "hand": ["T1753"], "mana": ["T001", "T007", "T008"]}, {})
    c1 = next(c for c in e.bz_tops(0) if e.s.cards[c].defn == "T001")
    _move_during_main(e, c1, "graveyard", "destroy")
    _drive_play(e, 0, "T1753")   # このターン破壊された T001 だけを手札に戻す
    assert _zone(e, "hand", 0) == ["T001"]
    assert _zone(e, "graveyard", 0) == ["T1753"]


def test_pilot764_left_bz_this_turn(rules764):
    e = setup(rules764, {"bz": ["T001", "T004"], "hand": ["T1754"], "mana": ["T001", "T007", "T008"]}, {})
    c1 = next(c for c in e.bz_tops(0) if e.s.cards[c].defn == "T001")
    _move_during_main(e, c1, "mana", "put")
    _drive_play(e, 0, "T1754")   # このターン bz を離れた T001（今はマナ）を手札に戻す
    assert _zone(e, "hand", 0) == ["T001"]


def test_pilot764_graveyard_put(rules764):
    # 対照: 何も墓地に置いていないターンは発動しない（手札に残る）
    e = setup(rules764, {"hand": ["T1755"], "mana": ["T009", "T009", "T001", "T002", "T008"]}, {})
    _drive_play(e, 0, "T1755")
    assert _zone(e, "hand", 0) == []
    assert _zone(e, "graveyard", 0) == ["T1755"]
    # 本体: 相手の手札1枚を墓地に置いた後なら、2枚ドローする
    e = setup(rules764, {"hand": ["T1755"], "mana": ["T009", "T009", "T001", "T002", "T008"]},
              {"hand": ["T002", "T002"]})
    opp = e.zlist("hand", 1)[0]
    _move_during_main(e, opp, "graveyard", "discard")
    before = len(e.zlist("hand", 0))
    _drive_play(e, 0, "T1755")
    assert len(e.zlist("hand", 0)) == before - 1 + 2   # 呪文を唱えて -1、条件成立で +2


def test_pilot764_name_not_has(rules764):
    e = setup(rules764, {"hand": ["T1756"], "mana": ["T001", "T002", "T007", "T008", "T009"]}, {})
    # 進化元が無いので出せない
    d = _settle(e)
    keys = [o["key"] for o in d["options"]] if d else []
    assert "play:T1756" not in keys
    # 「・」を含まない T001 の上には進化できる
    e = setup(rules764, {"bz": ["T001"], "hand": ["T1756"], "mana": ["T001", "T002", "T007", "T008", "T009"]}, {})
    _drive_play(e, 0, "T1756")
    assert "T1756" in _zone(e, "bz", 0)
    # 「・」を含む T1757 の上には進化できない
    e = setup(rules764, {"bz": ["T1757"], "hand": ["T1756"], "mana": ["T001", "T002", "T007", "T008", "T009"]}, {})
    d = _settle(e)
    keys = [o["key"] for o in d["options"]] if d else []
    assert "play:T1756" not in keys


def test_pilot764_choose_civ_exclude(rules764):
    e = setup(rules764, {"hand": ["T1758"], "mana": ["T009", "T004", "T015"]}, {})
    for _ in range(300):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and "play:T1758" in keys:
            e.answer([keys.index("play:T1758")])
            continue
        if d["kind"] == "choose_civ" and any(k.startswith("civ:") for k in keys):
            assert "civ:darkness" not in keys          # exclude した文明は選べない
            assert "civ:fire" not in keys
            assert "civ:water" not in keys
            assert "civ:nature" not in keys
            assert keys == ["civ:light"]               # T1758 は光以外をすべて exclude する
            e.answer([keys.index("civ:light")])
            break
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    else:
        raise AssertionError("choose civ decision not reached")
    _settle(e)
    assert e.s.declares.get("c") == "light"


def test_pilot764_over_hyper_needs_two(rules764):
    # 他のクリーチャーが1体だけでは OVER ハイパー化できない
    e = setup(rules764, {"bz": ["T1759", "T001"], "mana": ["T008"] * 3}, {})
    d = _settle(e)
    keys = [o["key"] for o in d["options"]] if d else []
    assert not any(k.startswith("hyper:") for k in keys), keys
    # 2体いれば解放でき、1体タップでは解放できない
    e = setup(rules764, {"bz": ["T1759", "T001", "T004"], "mana": ["T008"] * 3}, {})
    for _ in range(300):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        hyper = [k for k in keys if k.startswith("hyper:")]
        if d["kind"] == "main" and hyper:
            e.answer([keys.index(hyper[0])])
            continue
        if d["kind"] == "select" and d.get("max") == 2:
            assert d["min"] == 2                       # 必ず2体タップする
            e.answer([0, 1])
            break
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    else:
        raise AssertionError("hyper release not reached")
    _settle(e)
    host = next(c for c in e.bz_tops(0) if e.s.cards[c].defn == "T1759")
    assert e.s.cards[host].hyper is True


def test_pilot764_duplicate_name_and_suffix(rules764):
    # duplicate_name: 同名が2体いるものだけが一掃される
    e = setup(rules764, {"bz": ["T001", "T001", "T004"], "hand": ["T1763"], "mana": ["T004", "T015", "T008", "T001"]}, {})
    _drive_play(e, 0, "T1763")
    assert _zone(e, "bz", 0) == ["T004"]
    assert _zone(e, "graveyard", 0) == ["T001", "T001", "T1763"]
    # name_suffix: 名前が「・ダミー」で終わる相手クリーチャーだけが破壊される
    e = setup(rules764, {"hand": ["T1764"], "mana": ["T005", "T025", "T008", "T001"]}, {"bz": ["T1757", "T001"]})
    _drive_play(e, 0, "T1764")
    assert _zone(e, "bz", 1) == ["T001"]
    assert _zone(e, "graveyard", 1) == ["T1757"]


def test_pilot764_name_has_list_and(rules764):
    # name_has リスト形: 「試験」と「・」の両方を含む名前だけが対象（T001 試験用ダミーは「・」を含まない）
    e = setup(rules764, {"hand": ["T1765"], "mana": ["T008", "T008", "T001"]}, {"bz": ["T1757", "T001"]})
    _drive_play(e, 0, "T1765")
    assert _zone(e, "bz", 1) == ["T001"]
    assert _zone(e, "graveyard", 1) == ["T1757"]


def _drive_cast_may_yes(e, player, defn):
    """may の yes_no には yes と答える専用ドライバ。"""
    started = False
    for _ in range(300):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if started and d["kind"] in ("charge", "main", "attack") \
                and defn not in [e.s.cards[c].defn for c in e.zlist("hand", player)]:
            return d
        if d["kind"] == "main" and d["player"] == player and f"play:{defn}" in keys:
            e.answer([keys.index(f"play:{defn}")])
            started = True
            continue
        if d["kind"] == "yes_no" and "yes" in keys:
            e.answer([keys.index("yes")])
            continue
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError(f"play:{defn} not resolved")


def test_pilot764_unlink_as_branch(rules764):
    # リンクを外せた場合だけ「そうした場合」のドローが起きる
    e = setup(rules764, {"bz": ["T1760", "T1761"], "hand": ["T1766"], "mana": ["T009", "T009", "T001"]}, {})
    left = next(c for c in e.zlist("bz", 0) if e.s.cards[c].defn == "T1760")
    right = next(c for c in e.zlist("bz", 0) if e.s.cards[c].defn == "T1761")
    e.s.cards[left].link = 999
    e.s.cards[right].link = 999
    deck_before = len(e.zlist("deck", 0))
    _drive_cast_may_yes(e, 0, "T1766")
    assert e.s.cards[left].link == 0 and e.s.cards[right].link == 0
    assert len(e.zlist("deck", 0)) == deck_before - 1   # ドローした
    # 対照: リンクしたゴッドがいなければドローしない
    e = setup(rules764, {"bz": ["T001"], "hand": ["T1766"], "mana": ["T009", "T009", "T001"]}, {})
    deck_before = len(e.zlist("deck", 0))
    _drive_cast_may_yes(e, 0, "T1766")
    assert len(e.zlist("deck", 0)) == deck_before


def test_pilot764_unlink(rules764):
    e = setup(rules764, {"bz": ["T1760", "T1761"], "hand": ["T1762"], "mana": ["T009", "T009", "T001"]}, {})
    left = next(c for c in e.zlist("bz", 0) if e.s.cards[c].defn == "T1760")
    right = next(c for c in e.zlist("bz", 0) if e.s.cards[c].defn == "T1761")
    e.s.cards[left].link = 999                         # 配置済みの2体をリンク済みにする
    e.s.cards[right].link = 999
    assert set(e.link_members(left)) == {left, right}  # リンク成立を確認
    _drive_play(e, 0, "T1762")
    assert e.s.cards[left].link == 0
    assert e.s.cards[right].link == 0
    assert e.link_members(left) == [left]
    assert e.link_members(right) == [right]
