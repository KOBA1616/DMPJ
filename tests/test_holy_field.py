"""ホーリー・フィールド条件 cond {holy_field: true} と dm36-013 光源の使徒ラーサ。

- 既存ホーリー・フィールド・クリーチャー6枚の能力 if はシールド数 cmp から
  {holy_field: true} へ書き換えた（def_hash は変わる）。付与が無い盤面では
  従来 cmp と同一に評価されることをシールド数の全組合せで示す。
- 呪文 dm38-007 スター・フラッシュは対象外で、spell 内のシールド数 cmp のまま。
- ラーサの「すべて能力を持つ」は裁定未確認の解釈: mod {holy_field: true} の
  継続的効果（解決時固定の affected）を受けたクリーチャーは、期間中
  ホーリー・フィールド条件を満たすものとして扱う。後から出た個体には及ばない。
- (H・ソウル) は race_has で照合し、種族欄・souls 欄のどちらに書かれた
  ソウルにも当たる（データ遡及はしない）。
"""
import json
import pathlib

import pytest
import yaml
from conftest import setup

from dmsim.base.workspace import load_rules
from dmsim.cards.defs import DefError, card_yaml_files, load_tables, parse_card
from tests._conv_cache import find

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REJECTS = ROOT / "data" / "cards" / "raw" / "rejects.jsonl"

HF_CREATURES = ["dm36-045", "dm36-071", "dm36-072", "dm36-074", "dm37-022", "dm37-025"]
OLD_CMP = {"cmp": [{"count": {"zone": "shield", "owner": "you"}}, ">=",
                   {"count": {"zone": "shield", "owner": "opp"}}]}

SYNTHETIC = """
cards:
  - id: XH10
    name: 試験ソウル欄
    types: [creature]
    civs: [light]
    cost: 2
    power: 2000
    races: [テスト]
    souls: [H・ソウル]
    mana: 1
    text: ''
  - id: XH11
    name: 試験種族欄ソウル
    types: [creature]
    civs: [light]
    cost: 2
    power: 2000
    races: [テスト, H・ソウル]
    mana: 1
    text: ''
  - id: XH12
    name: 試験通常
    types: [creature]
    civs: [light]
    cost: 2
    power: 2000
    races: [テスト]
    mana: 1
    text: ''
  - id: XH13
    name: 試験破壊呪文
    types: [spell]
    civs: [light]
    cost: 1
    mana: 1
    text: クリーチャーを1体破壊する。
    spell:
    - op: destroy
      select: {zone: bz, owner: any, count: 1, filter: {types: [creature]}}
  - id: XH14
    name: 試験全体タップ呪文
    types: [spell]
    civs: [light]
    cost: 1
    mana: 1
    text: 自分のクリーチャーをすべてタップする。
    spell:
    - op: tap
      select: {zone: bz, owner: you, count: all, filter: {types: [creature]}}
  - id: XH20
    name: 試験光マナ
    types: [creature]
    civs: [light]
    cost: 1
    power: 1000
    races: [テスト]
    mana: 1
    text: ''
"""


@pytest.fixture(scope="module")
def hr(tmp_path_factory):
    real = [find(str(CONV), cid) for cid in HF_CREATURES + ["dm36-013", "dm38-007"]]
    assert all(real)
    synth = yaml.safe_load(SYNTHETIC)["cards"]
    p = tmp_path_factory.mktemp("holy") / "h_cards.yaml"
    p.write_text(yaml.safe_dump({"cards": real + synth}, allow_unicode=True),
                 encoding="utf-8")
    return load_rules(card_yaml_files() + [p])


def _bz(e, defn, controller=None):
    return [c for c in e.bz_tops(controller) if e.s.cards[c].defn == defn]


def _one(e, defn, controller=None):
    got = _bz(e, defn, controller)
    assert len(got) == 1, (defn, got)
    return got[0]


def _step(e, play=None, choose_name=None, yes=True):
    """決定を1つ捌く。play があればそのカードの実行を優先する。"""
    d = e.advance()
    assert d is not None
    ks = [o["key"] for o in d["options"]]
    if play and any(k.startswith(f"play:{play}") for k in ks):
        e.answer([next(i for i, k in enumerate(ks) if k.startswith(f"play:{play}"))])
    elif d["kind"] == "yes_no":
        e.answer([ks.index("yes" if yes else "no")])
    elif d["kind"] == "choose_cards":
        names = [o.get("name") for o in d["options"]]
        if choose_name and choose_name in names:
            e.answer([names.index(choose_name)])
        else:
            e.answer([0] * d["min"] if d["min"] else [0])
    elif d["kind"] == "order_cards":
        e.answer(list(range(len(ks))))
    elif "pass" in ks:
        e.answer([ks.index("pass")])
    else:
        e.answer([0])
    return d


def _play(e, defn, choose_name=None, max_steps=120):
    """defn を実行し、解決が落ち着いて自分の main/attack に戻るまで進める。"""
    played = False
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None
        ks = [o["key"] for o in d["options"]]
        if not played and any(k.startswith(f"play:{defn}") for k in ks):
            played = True
            e.answer([next(i for i, k in enumerate(ks) if k.startswith(f"play:{defn}"))])
        elif played and d["kind"] in ("main", "attack", "charge"):
            # main/attack が pass のみの自動通過で次ターンの charge まで
            # 進むことがある（手札が空の時など）。そこでも解決は済んでいる
            return
        else:
            # _step と同じ捌き方（advance 済みの決定をここで答える）
            if d["kind"] == "yes_no":
                e.answer([ks.index("yes")])
            elif d["kind"] == "choose_cards":
                names = [o.get("name") for o in d["options"]]
                if choose_name and choose_name in names:
                    e.answer([names.index(choose_name)])
                else:
                    e.answer([0] * d["min"] if d["min"] else [0])
            elif d["kind"] == "order_cards":
                e.answer(list(range(len(ks))))
            elif "pass" in ks:
                e.answer([ks.index("pass")])
            else:
                e.answer([0])
    raise AssertionError(f"did not settle after playing {defn}")


def _pass_until(e, pred, max_steps=300):
    for _ in range(max_steps):
        if pred(e):
            return
        _step(e)
    assert pred(e)


# --- データ形 -------------------------------------------------------------

def test_real_cards_rewritten_and_larsa_registered():
    for cid in HF_CREATURES:
        card = find(str(CONV), cid)
        assert card is not None, cid
        ifs = [ab.get("if") for ab in card.get("abilities") or []]
        assert {"holy_field": True} in ifs, (cid, ifs)
    spell = find(str(CONV), "dm38-007")
    assert spell["spell"][0]["cond"] == OLD_CMP   # 呪文は cmp のまま
    larsa = find(str(CONV), "dm36-013")
    assert larsa is not None
    cip, turn_end = larsa["abilities"]
    assert cip["when"] == {"event": "move", "subject": "self", "to": "bz"}
    mod_op = cip["effect"][0]
    assert mod_op["op"] == "modify" and mod_op["mod"] == {"holy_field": True}
    assert mod_op["duration"] == "until_next_own_turn_end"
    assert mod_op["select"]["filter"] == {"types": ["creature"], "holy_field": True}
    assert turn_end["when"] == {"event": "turn_end", "player": "you"}
    untap = turn_end["effect"][0]
    assert untap["op"] == "untap"
    assert untap["select"]["filter"] == {"types": ["creature"], "race_has": "H・ソウル"}
    assert "裁定未確認" in larsa["source"]["notes"]
    rejects = [json.loads(x) for x in REJECTS.read_text(encoding="utf-8").splitlines() if x]
    assert "dm36-013" not in {r["id"] for r in rejects}


def test_holy_field_vocab_validation_and_schema():
    tables = load_tables()
    base = {"id": "XH99", "name": "試験", "types": ["creature"], "civs": ["light"],
            "cost": 1, "power": 1000, "races": ["テスト"], "mana": 1, "text": ""}
    ok = dict(base, abilities=[{"kind": "static", "affects": "self",
                                "if": {"holy_field": True}, "mod": {"grant": ["blocker"]}}])
    assert parse_card(ok, tables) is not None
    for bad_ab in (
        {"kind": "static", "affects": "self", "if": {"holy_field": "yes"},
         "mod": {"grant": ["blocker"]}},
        {"kind": "static", "affects": "self", "mod": {"holy_field": False}},
        {"kind": "trigger", "when": {"event": "move", "subject": "self", "to": "bz"},
         "effect": [{"op": "draw", "count": {"count": {"zone": "bz", "owner": "you",
                                                       "filter": {"holy_field": 1}}}}]},
    ):
        with pytest.raises(DefError):
            parse_card(dict(base, abilities=[bad_ab]), tables)
    schema = json.loads((ROOT / "data" / "schema" / "card.schema.json")
                        .read_text(encoding="utf-8"))
    defs = schema["$defs"]
    assert "holy_field" in defs["cond"]["properties"]
    assert "holy_field" in defs["filter"]["properties"]
    assert "holy_field" in defs["mod"]["properties"]
    assert "holy_field" in defs["mod"]["propertyNames"]["enum"]


# --- 従来 cmp との等価性 ----------------------------------------------------

def test_cond_matches_old_cmp_without_grant(hr):
    for mine in range(4):
        for theirs in range(4):
            e = setup(hr, {"bz": ["dm36-072"], "shield": ["T001"] * mine},
                      {"shield": ["T001"] * theirs})
            cid = _one(e, "dm36-072", 0)
            for you in (0, 1):
                env = {"you": you, "self": e.s.ref(cid), "vars": {}}
                assert e.eval_cond({"holy_field": True}, env) == \
                    e.eval_cond(OLD_CMP, env), (mine, theirs, you)
            # 常在型（ブロッカー付与）もシールド比較どおりに付く／付かない
            assert ("blocker" in e.chars(cid)["keywords"]) == (mine >= theirs)


def test_filter_holy_field_is_definition_based(hr):
    e = setup(hr, {"bz": HF_CREATURES + ["dm36-013", "XH12"]},
              {"shield": ["T001"]})
    for cid in HF_CREATURES:
        assert e.filter_match(_one(e, cid, 0), {"holy_field": True})
    assert not e.filter_match(_one(e, "dm36-013", 0), {"holy_field": True})
    assert not e.filter_match(_one(e, "XH12", 0), {"holy_field": True})
    assert e.filter_match(_one(e, "XH12", 0), {"holy_field": False})


# --- ラーサの付与 -----------------------------------------------------------

def test_static_grant_scope_fixed_and_opponent_excluded(hr):
    e = setup(hr, {"bz": ["dm36-072", "dm36-071"],
                   "hand": ["dm36-013", "dm36-072"],
                   "mana": ["XH20"] * 8, "shield": ["T001"]},
              {"bz": ["dm36-072"], "shield": ["T001", "T001"]})
    own72 = _one(e, "dm36-072", 0)
    own71 = _one(e, "dm36-071", 0)
    opp72 = _one(e, "dm36-072", 1)
    assert "blocker" not in e.chars(own72)["keywords"]   # シールド不利 1<2
    assert e.chars(own71)["power"] == 4000
    _play(e, "dm36-013")
    assert "blocker" in e.chars(own72)["keywords"]
    ch71 = e.chars(own71)
    assert ch71["power"] == 7000 and "double_breaker" in ch71["keywords"]
    assert "holy_field" not in e.chars(own72)   # mod は特性計算に現れない
    ces = [ce for ce in e.s.continuous if (ce.get("mod") or {}).get("holy_field")]
    assert len(ces) == 1
    affected = {r[0] for r in ces[0]["affected"]}
    assert affected == {own72, own71}   # 相手のホーリー・フィールド持ちは非対象
    assert opp72 not in affected
    # 後から出た個体には及ばない（範囲は解決時固定）
    _play(e, "dm36-072")
    newcomers = [c for c in _bz(e, "dm36-072", 0) if c != own72]
    assert len(newcomers) == 1
    assert "blocker" not in e.chars(newcomers[0])["keywords"]
    assert "blocker" in e.chars(own72)["keywords"]


def test_trigger_and_replace_grant(hr):
    # 対照: ラーサ無し・シールド不利では置換も破壊時ドローも働かない
    e = setup(hr, {"bz": ["dm37-025", "dm36-074"], "hand": ["XH13", "XH13"],
                   "mana": ["XH20"] * 2, "shield": ["T001"]},
              {"shield": ["T001", "T001"]})
    _play(e, "XH13", choose_name="電脳王機タコ・ジュランゾ")
    assert any(e.s.cards[c].defn == "dm37-025" for c in e.zlist("graveyard", 0))
    hand_before = len(e.zlist("hand", 0))
    _play(e, "XH13", choose_name="神座の伝道師バーニアン")
    assert len(e.zlist("hand", 0)) == hand_before - 1   # ドロー無し

    # ラーサ後: 置換（破壊→手札）と誘発（破壊時ドロー、墓地で解決）が働く
    e = setup(hr, {"bz": ["dm37-025", "dm36-074"],
                   "hand": ["dm36-013", "XH13", "XH13"],
                   "mana": ["XH20"] * 7, "shield": ["T001"]},
              {"shield": ["T001", "T001"]})
    _play(e, "dm36-013")
    _play(e, "XH13", choose_name="電脳王機タコ・ジュランゾ")
    assert any(e.s.cards[c].defn == "dm37-025" for c in e.zlist("hand", 0))
    assert not any(e.s.cards[c].defn == "dm37-025" for c in e.zlist("graveyard", 0))
    hand_before = len(e.zlist("hand", 0))
    _play(e, "XH13", choose_name="神座の伝道師バーニアン")
    assert any(e.s.cards[c].defn == "dm36-074" for c in e.zlist("graveyard", 0))
    assert len(e.zlist("hand", 0)) == hand_before   # 呪文1枚消費＋ドロー1枚


def test_grant_duration_until_next_own_turn_end(hr):
    e = setup(hr, {"bz": ["dm36-072"], "hand": ["dm36-013"],
                   "mana": ["XH20"] * 5, "shield": ["T001"]},
              {"shield": ["T001", "T001"]})
    own72 = _one(e, "dm36-072", 0)
    _play(e, "dm36-013")
    assert "blocker" in e.chars(own72)["keywords"]
    seen = {}
    for _ in range(300):
        if e.s.turn >= 4 and e.s.active == 1:
            break
        d = _step(e)
        if d["kind"] in ("charge", "main", "attack"):
            seen[(e.s.turn, e.s.active)] = "blocker" in e.chars(own72)["keywords"]
    assert seen[(2, 1)] is True    # 相手ターン中も有効
    assert seen[(3, 0)] is True    # 次の自分のターン中も有効
    assert "blocker" not in e.chars(own72)["keywords"]   # そのターン終了で失効


def test_spell_holy_field_not_granted(hr):
    e = setup(hr, {"bz": ["dm36-072"], "hand": ["dm36-013", "dm38-007"],
                   "mana": ["XH20"] * 8, "shield": ["T001"]},
              {"bz": ["XH12", "XH12"], "shield": ["T001", "T001"]})
    _play(e, "dm36-013")
    # スター・フラッシュを唱える。シールド不利のままなので対象は1体まで
    played = False
    for _ in range(120):
        d = e.advance()
        ks = [o["key"] for o in d["options"]]
        if not played and any(k.startswith("play:dm38-007") for k in ks):
            played = True
            e.answer([next(i for i, k in enumerate(ks) if k.startswith("play:dm38-007"))])
        elif played and d["kind"] == "choose_cards":
            assert d["max"] == 1, d
            e.answer([0])
            # 解決が落ち着くまで進める（対象選択の直後はまだタップされていない）
            for _ in range(60):
                d2 = e.advance()
                assert d2 is not None
                if d2["kind"] in ("main", "attack", "charge"):
                    break
                ks2 = [o["key"] for o in d2["options"]]
                if d2["kind"] == "yes_no":
                    e.answer([ks2.index("yes")])
                elif d2["kind"] == "choose_cards":
                    e.answer([0] * d2["min"] if d2["min"] else [0])
                elif d2["kind"] == "order_cards":
                    e.answer(list(range(len(ks2))))
                elif "pass" in ks2:
                    e.answer([ks2.index("pass")])
                else:
                    e.answer([0])
            break
        elif "pass" in ks:
            e.answer([ks.index("pass")])
        elif d["kind"] == "yes_no":
            e.answer([ks.index("yes")])
        elif d["kind"] == "order_cards":
            e.answer(list(range(len(ks))))
        else:
            e.answer([0])
    else:
        raise AssertionError("スター・フラッシュの対象選択に届かなかった")
    assert sum(1 for c in _bz(e, "XH12", 1) if e.s.cards[c].tapped) == 1


# --- H・ソウル ---------------------------------------------------------------

def test_h_soul_untap_races_and_souls(hr):
    e = setup(hr, {"bz": ["dm36-013", "XH10", "XH11", "XH12"],
                   "hand": ["XH14", "XH12"], "mana": ["XH20"] * 3, "shield": ["T001"]},
              {"shield": ["T001"]})
    soul_field = _one(e, "XH10", 0)    # souls 欄
    soul_race = _one(e, "XH11", 0)     # 種族欄
    plain = _one(e, "XH12", 0)
    larsa = _one(e, "dm36-013", 0)
    for cid in (soul_field, soul_race):
        assert e.filter_match(cid, {"race_has": "H・ソウル"})
        assert e.filter_match(cid, {"races": ["H・ソウル"]})
        assert e.filter_match(cid, {"races_all": ["テスト", "H・ソウル"]})
        assert not e.filter_match(cid, {"not_race_has": "H・ソウル"})
    assert not e.filter_match(plain, {"race_has": "H・ソウル"})
    # souls 欄と種族欄の間でもソウル共有として当たる
    env = {"you": 0, "self": e.s.ref(soul_race), "vars": {}}
    assert e.filter_match(soul_field, {"souls_share_ref": {"ref": "self"}}, env=env)
    # 全体タップ呪文で全員タップし、ターン終了の誘発でアンタップを見る
    _play(e, "XH14")
    assert all(e.s.cards[c].tapped for c in (soul_field, soul_race, plain, larsa))
    _pass_until(e, lambda eng: eng.s.active == 1)
    assert not e.s.cards[soul_field].tapped
    assert not e.s.cards[soul_race].tapped
    assert e.s.cards[plain].tapped
    assert e.s.cards[larsa].tapped
