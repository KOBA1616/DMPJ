"""オーラ付け外し機構（crossed 機構の流用）。

- オーラは実行してバトルゾーンに出し、自分のクリーチャー1体を選んで付ける。
  付け先が無ければ実行の選択肢に出ない（S・トリガーでも同じ）。
- 付けた時は cross イベント（subject=オーラ、target=宿主）を発表する。
  効果で付ける場合（move to bz + cross_free）も同じ。
- 付いている間、宿主のパワーにオーラの印刷パワーを加える（エンジン規則）。
  宿主能力は affects: crossed、宿主の誘発は subject: crossed で書ける。
- オーラ枚数は式 {aura_count: <ref>} とフィルタ aura_ge / aura_le。
- 宿主がバトルゾーンを離れたらオーラは墓地へ。ドラグハート／クロスギアは場に残る。
- 進化で宿主が重なっても、トップだけ離れて下が残っても（スター進化）、
  同じクリーチャーとして残る側へ付着を引き継ぐ。
- 未付着のオーラは状況起因処理で墓地へ（出した直後の束だけ cross_free 定型のため免除）。
"""
import pytest
from conftest import setup

from dmsim.base.workspace import load_rules
from dmsim.cards.defs import card_yaml_files

A_CARDS = """
cards:
  - id: XA01
    name: 試験オーラ甲
    types: [aura]
    civs: [nature]
    cost: 2
    power: 3000
    races: [テスト]
    text: これを付けたクリーチャーにブロッカーを与える。これを付けた時、カードを1枚引く。
    abilities:
      - kind: static
        affects: crossed
        mod: {grant: [blocker]}
      - kind: trigger
        when: {event: cross, subject: self}
        effect: [{op: draw, count: 1}]
  - id: XA02
    name: 試験オーラ乙
    types: [aura]
    civs: [nature]
    cost: 1
    power: 0
    races: [テスト]
    keywords: [s_trigger]
    text: S・トリガー。これを付けたクリーチャーが破壊された時、そのクリーチャーに付いていたオーラ1枚につきカードを1枚引く。
    abilities:
      - kind: trigger
        when: {event: move, from: bz, to: graveyard, reason: destroy, subject: crossed}
        effect: [{op: draw, count: {aura_count: crossed}}]
  - id: XA03
    name: 試験ドラグハート
    types: [dragheart]
    civs: [nature]
    cost: 4
    power: 0
    races: [テスト]
    text: これを装備したクリーチャーにブロッカーを与える。
    abilities:
      - kind: static
        affects: crossed
        mod: {grant: [blocker]}
  - id: XA04
    name: 試験進化
    types: [creature, evolution]
    civs: [nature]
    cost: 3
    power: 5000
    races: [テスト]
    evolve_from: {races: [テスト]}
    text: 進化クリーチャー（試験用）
  - id: XA05
    name: 試験スター進化
    types: [creature, evolution]
    civs: [nature]
    cost: 3
    power: 6000
    races: [テスト]
    star: true
    evolve_from: {races: [テスト]}
    text: スター進化クリーチャー（試験用）
  - id: XA06
    name: 試験付与呪文
    types: [spell]
    civs: [nature]
    cost: 1
    text: 自分の墓地のオーラを1枚、自分のクリーチャー1体に付ける。
    spell:
      - {op: move, select: {zone: graveyard, owner: you, filter: {types: [aura]}, count: 1}, to: bz, reason: put, as: put_aura}
      - {op: cross_free, gear: {ref: put_aura}, to: {zone: bz, owner: you, filter: {types: [creature]}, count: 1}}
  - id: XA07
    name: 試験破壊呪文
    types: [spell]
    civs: [nature]
    cost: 1
    text: クリーチャーを1体破壊する。
    spell:
      - {op: destroy, select: {zone: bz, filter: {types: [creature]}, count: 1}}
"""


@pytest.fixture(scope="session")
def ar(tmp_path_factory):
    p = tmp_path_factory.mktemp("aura") / "a_cards.yaml"
    p.write_text(A_CARDS, encoding="utf-8")
    return load_rules(card_yaml_files() + [p])


def _cid(e, zone, p, defn):
    return next(c for c in e.zlist(zone, p) if e.cdef(c).id == defn)


def _drive(e, choose, limit=200):
    """choose(decision) -> 選択肢の添字リスト。None を返したら止める。"""
    for _ in range(limit):
        d = e.advance()
        if d is None:
            return None
        ans = choose(d)
        if ans is None:
            return d
        e.answer(ans)
    raise AssertionError("decision limit")


def _keys(d):
    return [o["key"] for o in d["options"]]


def _to_main(e):
    def choose(d):
        if d["kind"] == "charge":
            return [_keys(d).index("pass")]
        return None
    d = _drive(e, choose)
    assert d is not None and d["kind"] == "main", d and (d["kind"], _keys(d))
    return d


def _play_aura(e, defn="XA01"):
    """メインステップでオーラを実行し、付け先・支払い・誘発の順序を解決してメインへ戻す。"""
    d = _to_main(e)
    assert f"play:{defn}" in _keys(d), _keys(d)
    e.answer([_keys(d).index(f"play:{defn}")])

    def choose(d):
        ks = _keys(d)
        if d["kind"] == "main":
            return None
        if d["kind"] == "order_pending":
            return [0]
        return [0]
    d = _drive(e, choose)
    assert d is not None and d["kind"] == "main", d and (d["kind"], _keys(d))


def test_play_aura_attaches_and_adds_power(ar):
    e = setup(ar, {"bz": ["T001"], "hand": ["XA01"], "mana": ["T001", "T001"]})
    host = _cid(e, "bz", 0, "T001")
    hand_before = len(e.zlist("hand", 0))
    _play_aura(e)
    aura = _cid(e, "bz", 0, "XA01")
    assert e.s.cards[aura].crossed == e.s.ref(host)
    assert e.chars(host)["power"] == 2000 + 3000   # 印刷パワー加算
    assert "blocker" in e.chars(host)["keywords"]  # affects: crossed
    assert len(e.zlist("hand", 0)) == hand_before   # 付けた時誘発で1枚引いた（-1+1）
    # フィルタ・式でも見える
    assert e.filter_match(host, {"aura_ge": 1})
    assert e.filter_match(host, {"power_ge": 5000})
    assert not e.filter_match(host, {"aura_ge": 2})
    assert e.eval_expr({"aura_count": "self"}, {"you": 0, "self": e.s.ref(host)}) == 1
    assert e.eval_expr({"aura_count": "crossed"}, {"you": 0, "self": e.s.ref(aura)}) == 1
    assert e.candidates({"crossed_to": "self"}, {"you": 0, "self": e.s.ref(host)}) == [aura]
    assert e.candidates({"host_of": "self"}, {"you": 0, "self": e.s.ref(aura)}) == [host]


def test_aura_not_playable_without_host(ar):
    e = setup(ar, {"hand": ["XA01"], "mana": ["T001", "T001"]})
    d = _to_main(e)
    assert "play:XA01" not in _keys(d)


def test_zero_power_aura_adds_nothing(ar):
    e = setup(ar, {"bz": ["T001", "XA02"], "mana": ["T001"]})
    host = _cid(e, "bz", 0, "T001")
    aura = _cid(e, "bz", 0, "XA02")
    e.s.cards[aura].crossed = e.s.ref(host)
    assert e.chars(host)["power"] == 2000
    assert e.filter_match(host, {"aura_le": 1})


def test_host_leaves_aura_to_graveyard_dragheart_stays(ar):
    e = setup(ar, {"bz": ["T001", "XA01", "XA03"]})
    host = _cid(e, "bz", 0, "T001")
    aura = _cid(e, "bz", 0, "XA01")
    dh = _cid(e, "bz", 0, "XA03")
    e.s.cards[aura].crossed = e.s.ref(host)
    e.s.cards[dh].crossed = e.s.ref(host)
    e._apply_one({"ev": "move", "subject": e.s.ref(host), "to": "graveyard", "reason": "destroy"})
    assert e.s.cards[host].zone == "graveyard"
    assert e.s.cards[aura].zone == "graveyard"
    assert e.s.cards[aura].crossed is None
    assert e.s.cards[dh].zone == "bz"   # ドラグハートは外れて場に残る


def test_host_destroyed_trigger_counts_attached_auras(ar):
    e = setup(ar, {"bz": ["T001"], "hand": ["XA01", "XA02", "XA07"], "mana": ["T001", "T001", "T001", "T001"]})
    host = _cid(e, "bz", 0, "T001")
    _play_aura(e, "XA01")
    _play_aura(e, "XA02")
    assert e.filter_match(host, {"aura_ge": 2})
    hand_before = len(e.zlist("hand", 0))
    # 宿主を破壊し、誘発（付いていたオーラ2枚ぶん引く）を解決する
    d = _to_main(e)
    e.answer([_keys(d).index("play:XA07")])

    def choose(d):
        if d["kind"] in ("main", "attack"):
            return None
        return [0]
    _drive(e, choose)
    assert e.s.cards[host].zone == "graveyard"
    assert len(e.zlist("hand", 0)) == hand_before + 1   # 破壊呪文-1、オーラ2枚ぶん+2
    assert _cid(e, "graveyard", 0, "XA01") is not None
    assert _cid(e, "graveyard", 0, "XA02") is not None


def test_effect_attach_move_plus_cross_free(ar):
    e = setup(ar, {"bz": ["T001"], "graveyard": ["XA01"], "hand": ["XA06"], "mana": ["T001"]})
    host = _cid(e, "bz", 0, "T001")
    hand_before = len(e.zlist("hand", 0))
    d = _to_main(e)
    e.answer([_keys(d).index("play:XA06")])

    def choose(d):
        return None if d["kind"] == "main" else [0]
    _drive(e, choose)
    aura = _cid(e, "bz", 0, "XA01")
    assert e.s.cards[aura].crossed == e.s.ref(host)
    assert e.chars(host)["power"] == 5000
    assert len(e.zlist("hand", 0)) == hand_before   # 呪文-1、付けた時誘発で+1


def test_unattached_aura_sba_to_graveyard(ar):
    e = setup(ar, {"bz": ["XA01"]})
    aura = _cid(e, "bz", 0, "XA01")
    e._sba()
    _drive(e, lambda d: None if d["kind"] in ("charge", "main") else [0])
    assert e.s.cards[aura].zone == "graveyard"


def test_evolution_keeps_aura_on_new_top(ar):
    e = setup(ar, {"bz": ["T001", "XA01"], "hand": ["XA04"], "mana": ["T001", "T001", "T001"]})
    host = _cid(e, "bz", 0, "T001")
    aura = _cid(e, "bz", 0, "XA01")
    e.s.cards[aura].crossed = e.s.ref(host)
    d = _to_main(e)
    e.answer([_keys(d).index("play:XA04")])
    _drive(e, lambda d: None if d["kind"] == "main" else [0])
    evo = _cid(e, "bz", 0, "XA04")
    assert e.s.cards[aura].crossed == e.s.ref(evo)
    assert e.chars(evo)["power"] == 5000 + 3000


def test_star_top_leaves_aura_stays_on_rebuilt(ar):
    e = setup(ar, {"bz": ["T001", "XA01"], "hand": ["XA05"], "mana": ["T001", "T001", "T001"]})
    host = _cid(e, "bz", 0, "T001")
    aura = _cid(e, "bz", 0, "XA01")
    e.s.cards[aura].crossed = e.s.ref(host)
    d = _to_main(e)
    e.answer([_keys(d).index("play:XA05")])
    _drive(e, lambda d: None if d["kind"] == "main" else [0])
    star = _cid(e, "bz", 0, "XA05")
    assert e.s.cards[aura].crossed == e.s.ref(star)
    # スター進化のトップだけが離れる: 下のクリーチャーが残り、オーラはそちらに付いたまま
    e._apply_one({"ev": "move", "subject": e.s.ref(star), "to": "graveyard", "reason": "destroy"})
    assert e.s.cards[star].zone == "graveyard"
    assert e.s.cards[host].zone == "bz"
    assert e.s.cards[aura].zone == "bz"
    assert e.s.cards[aura].crossed == e.s.ref(host)
    assert e.chars(host)["power"] == 2000 + 3000


def test_s_trigger_aura(ar):
    # 相手の攻撃でシールドがブレイクされ、S・トリガーのオーラを自分のクリーチャーに付ける
    e = setup(ar, {"bz": ["T001"], "shield": ["XA02"]},
              {"bz": ["T001"]})
    host = _cid(e, "bz", 0, "T001")
    # 相手ターンまで進める: 自分はパスし続ける
    def choose(d):
        ks = _keys(d)
        if d["player"] == 1 and d["kind"] == "attack":
            atk = [i for i, k in enumerate(ks) if k.startswith("attack:") and k.endswith(":player")]
            return atk[:1] or [ks.index("pass")]
        if d["kind"] == "declare_strigger":
            return list(range(len(ks)))
        if d["kind"] == "choose_cards":
            return [0]
        if "pass" in ks:
            return [ks.index("pass")]
        if "no_block" in ks:
            return [ks.index("no_block")]
        return [0]
    for _ in range(300):
        d = e.advance()
        if d is None:
            break
        aura_in_bz = [c for c in e.zlist("bz", 0) if e.cdef(c).id == "XA02"]
        if aura_in_bz and e.s.cards[aura_in_bz[0]].crossed == e.s.ref(host):
            break
        e.answer(choose(d))
    aura = _cid(e, "bz", 0, "XA02")
    assert e.s.cards[aura].crossed == e.s.ref(host)


def test_gear_ge_counts_non_aura_attachments_only(ar):
    # gear_ge / gear_le はオーラを除く付着物（クロスギア・ドラグハート・ウエポン）の枚数。
    # crossed_ge はオーラも数えるため、「クロスギアがクロスされているかウエポンが
    # 装備されていれば」型の条件には gear_ge を使う（dm23ex2-cho006）。
    e = setup(ar, {"bz": ["T001", "XA01", "XA03"]})
    host = _cid(e, "bz", 0, "T001")
    aura = _cid(e, "bz", 0, "XA01")
    dh = _cid(e, "bz", 0, "XA03")
    e.s.cards[aura].crossed = e.s.ref(host)
    assert e.filter_match(host, {"crossed_ge": 1})
    assert not e.filter_match(host, {"gear_ge": 1})   # オーラだけでは満たさない
    assert e.filter_match(host, {"gear_le": 0})
    e.s.cards[dh].crossed = e.s.ref(host)
    assert e.filter_match(host, {"gear_ge": 1})
    assert e.filter_match(host, {"gear_le": 1})
    assert not e.filter_match(host, {"gear_ge": 2})
