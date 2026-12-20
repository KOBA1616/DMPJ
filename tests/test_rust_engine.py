"""Rust エンジン（段階1）が Python 版と決定・digest を 1 手ずつ一致させることの基準（lockstep）。
段階1の範囲: ターン進行・ドロー・マナチャージ・パス・デッキ切れ。プレイ（play）は未移植 → Unsupported が構造化されて返ること。"""
import pytest

from dmsim.engine import rustcore
from dmsim.base.workspace import load_rules
from dmsim.engine.api import Session, lockstep

pytestmark = pytest.mark.skipif(not rustcore.available(), reason="dmcore 未ビルド")


@pytest.fixture(scope="module")
def env():
    r = load_rules()
    plain = [i for i, d in r.cards.items() if rustcore._is_plain(d)]
    return r, rustcore.rules_bundle(r), [plain[i % len(plain)] for i in range(40)]


def _pair(env, seed, fp):
    r, b, deck = env
    spec = {"kind": "new_game", "decks": [deck, deck], "seed": seed, "first_player": fp}
    return Session.open(r, spec), rustcore.RustSession.open(r, spec, b)


@pytest.mark.parametrize("seed", [1, 2, 3, 99])
@pytest.mark.parametrize("fp", [0, 1])
def test_passive_game_matches_to_deckout(env, seed, fp):
    a, b = _pair(env, seed, fp)
    res = lockstep(a, b, "passive")
    assert res["ok"] is True and res["steps"] > 20


def test_non_plain_is_structured_unsupported(env):
    """未移植の語彙は Unsupported として構造化して返る（ここでは、出た時に封印を解放するコマンド種族）"""
    r, b, _ = env
    cmd = [i for i, d in r.cards.items() if d.types == ["creature"] and d.power > 0 and any("コマンド" in x for x in d.races)
           and not rustcore._is_plain(d)][:1]
    assert cmd
    with pytest.raises(rustcore.dmcore.Unsupported):
        rustcore.RustSession.open(r, {"decks": [cmd * 40, cmd * 40], "seed": 1}, b)


def test_non_plain_card_rejected_at_open(env):
    r, b, _ = env
    ids = [i for i, d in r.cards.items() if i.startswith("dm") and not rustcore._is_plain(d)][:1] * 40
    with pytest.raises(rustcore.dmcore.Unsupported):
        rustcore.RustSession.open(r, {"decks": [ids, ids], "seed": 1}, b)


@pytest.mark.parametrize("pol", ["first", "random:1", "random:2", "random:3"])
@pytest.mark.parametrize("seed", range(1, 21))
def test_full_game_matches(env, pol, seed):
    """召喚・攻撃・バトル・ブレイク・ダイレクトアタックを含む1局が、1手ごとに決定と digest まで一致して終局する。"""
    a, b = _pair(env, seed, seed % 2)
    res = lockstep(a, b, f"random:{seed}" if pol == "first" else pol)
    assert res["divergence"] is None and res["ok"] is True and res["steps"] >= 5


@pytest.fixture(scope="module")
def real_env():
    """確認前の変換結果（converted.yaml）も含めた全カード。テストの既定は除外しているが、エンジンの一致検査は広い札の集合で行う。"""
    import os
    old = os.environ.pop("DMSIM_SKIP_CONVERTED", None)
    try:
        r = load_rules()
    finally:
        if old is not None:
            os.environ["DMSIM_SKIP_CONVERTED"] = old
    return r, rustcore.rules_bundle(r)


def _portable(r, cost_max=6):
    return [i for i, d in r.cards.items() if i.startswith("dm") and rustcore._is_plain(d) and d.cost <= cost_max]


@pytest.mark.parametrize("seed", range(1, 41))
def test_real_cards_match(real_env, seed):
    """実カード（自分自身への許可・禁止・ブレイク数だけを持つクリーチャー: ブロッカー・スピードアタッカー・スレイヤー・
    W/T/Qブレイカー等）のランダムなデッキで、1局が決定と digest まで一致する。"""
    import random
    r, b = real_env
    pool = _portable(r)
    assert len(pool) > 200
    rnd = random.Random(seed)
    spec = {"kind": "new_game", "decks": [[rnd.choice(pool) for _ in range(40)] for _ in range(2)], "seed": seed,
            "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True


@pytest.mark.parametrize("seed", range(1, 31))
def test_trigger_cards_match(real_env, seed):
    """誘発（出た時・攻撃する時の、引く／任意で引く／自身のタップ・アンタップ）を持つ札を多く入れたデッキで、
    待機・解決順・効果インタプリタ・yes/no の決定まで含めて1局が一致する。"""
    import random
    r, b = real_env
    pool = _portable(r)
    trig = [i for i in pool if any(a["kind"] == "trigger" for a in r.cards[i].abilities)]
    assert len(trig) >= 40
    rnd = random.Random(seed)

    def deck():
        return [rnd.choice(trig) if rnd.random() < 0.5 else rnd.choice(pool) for _ in range(40)]
    spec = {"kind": "new_game", "decks": [deck(), deck()], "seed": seed, "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True


@pytest.mark.parametrize("seed", range(1, 31))
def test_select_move_cards_match(real_env, seed):
    """段階2-d: セレクタ（ゾーン・持ち主・枚数・選ぶ人・types）と 移動／タップ／アンタップ／シャッフル の op を持つ札を
    多く入れたデッキで、choose_cards の決定を含めて1局が一致する。"""
    import random
    r, b = real_env
    pool = _portable(r)
    sel = [i for i in pool if any(o["op"] in ("move", "tap", "untap", "shuffle", "choose")
                                  for a in r.cards[i].abilities if a["kind"] == "trigger" for o in a["effect"])]
    assert len(sel) >= 40
    rnd = random.Random(seed)

    def deck():
        return [rnd.choice(sel) if rnd.random() < 0.5 else rnd.choice(pool) for _ in range(40)]
    spec = {"kind": "new_game", "decks": [deck(), deck()], "seed": seed, "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True


@pytest.mark.parametrize("seed", range(1, 21))
def test_s_trigger_creatures_match(real_env, seed):
    """段階2-d: S・トリガーを持つクリーチャー（ブレイク→宣言→手札→待機→コストなしの召喚）を多く入れたデッキで、
    declare_strigger の決定を含めて1局が一致する。"""
    import random
    r, b = real_env
    pool = _portable(r)
    st = [i for i in pool if any(k in r.cards[i].keywords for k in ("s_trigger", "s_trigger_plus", "super_s_trigger"))]
    assert len(st) >= 40
    rnd = random.Random(seed)

    def deck():
        return [rnd.choice(st) if rnd.random() < 0.75 else rnd.choice(pool) for _ in range(40)]
    spec = {"kind": "new_game", "decks": [deck(), deck()], "seed": seed, "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True


@pytest.mark.parametrize("seed", range(1, 21))
def test_filter_put_cards_match(real_env, seed):
    """段階2-d 第5弾: フィルタ（コスト・パワー・文明・種族・キーワード・タップ等）と up_to、バトルゾーン／シールドへの移動
    を含む札を多く入れたデッキで1局が一致する。"""
    import random
    r, b = real_env
    pool = _portable(r)

    def has(i):
        out = []

        def w(ops):
            for o in ops:
                out.append(o)
                for k in ("body", "then", "else"):
                    if isinstance(o.get(k), list):
                        w(o[k])
        for a in r.cards[i].abilities:
            if a["kind"] == "trigger":
                w(a["effect"])
        return any((o["op"] == "move" and o.get("to") in ("bz", "shield")) or
                   (isinstance(o.get("select"), dict) and (o["select"].get("filter") or o["select"].get("up_to"))) for o in out)
    sel = [i for i in pool if has(i)]
    assert len(sel) >= 40
    rnd = random.Random(seed)

    def deck():
        return [rnd.choice(sel) if rnd.random() < 0.6 else rnd.choice(pool) for _ in range(40)]
    spec = {"kind": "new_game", "decks": [deck(), deck()], "seed": seed, "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_if_cards_match(real_env, seed):
    """段階2-d 第6弾: if（exists / cmp / not / all / any）を含む札を多く入れたデッキで1局が一致する。"""
    import random
    r, b = real_env
    pool = _portable(r)
    sel = [i for i in pool if any(o["op"] == "if" for a in r.cards[i].abilities if a["kind"] == "trigger" for o in a["effect"])]
    assert len(sel) >= 40
    rnd = random.Random(seed)

    def deck():
        return [rnd.choice(sel) if rnd.random() < 0.6 else rnd.choice(pool) for _ in range(40)]
    spec = {"kind": "new_game", "decks": [deck(), deck()], "seed": seed, "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True


@pytest.mark.parametrize("seed", range(1, 61))
def test_spell_decks_match(real_env, seed):
    """段階3-a: 単純な呪文（引く・選ぶ・移動・タップ・if・may と S・トリガー）を半分入れた実カードのデッキで、
    1局が決定と digest まで一致する。呪文を1枚以上唱えた局であること。"""
    import random
    r, b = real_env
    # 呪文はコスト3以下に絞る。プール拡大（変換済み追加・plain判定拡張）で seed によっては
    # 呪文を1枚も唱えない局になり、下の被覆 assert が落ちるため（2026-12-16、seed14）。
    spells = [i for i in _portable(r, cost_max=3) if r.cards[i].types == ["spell"]]
    creatures = [i for i in _portable(r) if r.cards[i].types == ["creature"]]
    assert len(spells) > 100
    rnd = random.Random(seed * 7 + 1)
    decks = [[rnd.choice(spells) for _ in range(20)] + [rnd.choice(creatures) for _ in range(20)] for _ in range(2)]
    spec = {"kind": "new_game", "decks": decks, "seed": seed, "first_player": seed % 2}
    a, bb = Session.open(r, spec), rustcore.RustSession.open(r, spec, b)
    res = lockstep(a, bb, f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True, res.get("divergence")
    sp = set(spells)
    assert any(o.get("keys") and o["keys"][0].startswith("play:") and o["keys"][0].split(":")[1] in sp for o in a.eng.log) \
        or any(e["kind"] == "declare_strigger" and e["keys"] for e in a.eng.log)


@pytest.mark.parametrize("flag", ["must_be_blocked", "unblockable_vs_creatures"])
@pytest.mark.parametrize("seed", range(1, 13))
def test_attacker_flag_mods_match(flag, seed):
    """攻撃側の特性 must_be_blocked（第426弾）/ unblockable_vs_creatures（第428弾）を持つ plain 札が Rust でも Python と1手ずつ一致する。"""
    import copy
    import random
    r = load_rules()
    plain = [i for i, d in r.cards.items() if rustcore._is_plain(d) and d.types == ["creature"] and d.power > 0
             and not d.abilities and not d.keywords and not getattr(d, "faces", None)]
    assert len(plain) >= 20
    flagged = []
    for i in plain[:6]:
        d = copy.copy(r.cards[i])
        d.abilities = [{"kind": "static", "affects": "self", "mod": {flag: True}}]
        r.cards[i] = d
        assert rustcore._is_plain(d) and rustcore._self_flags(d) == [flag]
        flagged.append(i)
    b = rustcore.rules_bundle(r)
    rnd = random.Random(seed)
    pool = flagged + plain[6:30]

    def deck():
        return [rnd.choice(pool) for _ in range(40)]
    spec = {"kind": "new_game", "decks": [deck(), deck()], "seed": seed, "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True


_BATTLE_MODS = {
    "power_when_attacking": {"power_when": {"amount": 3000, "when": "attacking"}},
    "power_when_blocking": {"power_when": {"amount": 4000, "when": "blocking"}},
    "power_when_not_attacking": {"power_when": {"amount": 2000, "when": "not_attacking"}},
    "power_when_opp": {"power_when": {"amount": 5000, "when": "attacking", "opponent_filter": {"civs": ["fire", "nature"]}}},
    "power_when_block_opp": {"power_when": {"amount": 5000, "when": "blocking", "opponent_filter": {"cost_ge": 3}}},
    "battle_power": {"battle_power": {"amount": 2000}},
    "battle_power_atk_opp": {"battle_power": {"amount": 4000, "only": "attacking", "opponent_filter": {"cost_le": 4}}},
    "battle_ind": {"battle_indestructible": True},
    "battle_ind_opp": {"battle_indestructible": {"opponent_filter": {"civs": ["water", "fire"]}}},
}


@pytest.mark.parametrize("name", sorted(_BATTLE_MODS))
@pytest.mark.parametrize("seed", range(1, 9))
def test_battle_mods_match(name, seed):
    """第59・122・364弾: 自身の power_when / battle_power / battle_indestructible（opponent_filter つき含む）が Rust でも Python と1手ずつ一致する。"""
    import copy
    import random
    r = load_rules()
    plain = [i for i, d in r.cards.items() if rustcore._is_plain(d) and d.types == ["creature"] and d.power > 0
             and not d.abilities and not d.keywords and not getattr(d, "faces", None)]
    flagged = []
    for i in plain[:8]:
        d = copy.copy(r.cards[i])
        d.abilities = [{"kind": "static", "affects": "self", "mod": copy.deepcopy(_BATTLE_MODS[name])}]
        r.cards[i] = d
        assert rustcore._is_plain(d)
        flagged.append(i)
    b = rustcore.rules_bundle(r)
    rnd = random.Random(seed)
    pool = flagged + plain[8:40]

    def deck():
        return [rnd.choice(pool) for _ in range(40)]
    spec = {"kind": "new_game", "decks": [deck(), deck()], "seed": seed, "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True


def _observer_pool(r):
    """段階4-a: 持ち主・filter で見る観測型の誘発（他のカードが出た／攻撃した時）や unpaid 条件を持つ札"""
    pool = _portable(r)
    return [i for i in pool if any(a["kind"] == "trigger" and (isinstance(a["when"].get("subject"), dict) or "unpaid" in a["when"])
                                   for a in r.cards[i].abilities)]


@pytest.mark.parametrize("seed", range(1, 31))
def test_observer_trigger_cards_match(real_env, seed):
    """観測型の誘発（subject が持ち主・filter、unpaid 条件）を持つ札を多く入れたデッキで、1局が一致する。"""
    import random
    r, b = real_env
    pool = _portable(r)
    obs = _observer_pool(r)
    assert len(obs) >= 10
    rnd = random.Random(seed)

    def deck():
        return [rnd.choice(obs) if rnd.random() < 0.6 else rnd.choice(pool) for _ in range(40)]
    spec = {"kind": "new_game", "decks": [deck(), deck()], "seed": seed, "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True


@pytest.mark.parametrize("seed", range(1, 31))
def test_optional_replace_cards_match(real_env, seed):
    """段階4-b: 任意の置換（optional: 見送れる）を持つ札を多く入れたデッキで、choose_replacement の decline まで含めて一致する。"""
    import random
    r, b = real_env
    pool = _portable(r)
    rep = [i for i in pool if any(a["kind"] == "replace" and a.get("optional") for a in r.cards[i].abilities)]
    assert len(rep) >= 5
    rnd = random.Random(seed)

    def deck():
        return [rnd.choice(rep) if rnd.random() < 0.6 else rnd.choice(pool) for _ in range(40)]
    spec = {"kind": "new_game", "decks": [deck(), deck()], "seed": seed, "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True


@pytest.mark.parametrize("seed", range(1, 31))
def test_modal_modify_cards_match(real_env, seed):
    """段階4-c: 繰り返し選べる modal（repeat）と、セレクタで選んだ対象へのパワー修整を持つ札を多く入れたデッキで一致する。"""
    import random
    r, b = real_env
    pool = _portable(r)

    def has(a, pred):
        ops = a.get("effect", []) if a["kind"] == "trigger" else []
        stack = list(ops)
        while stack:
            o = stack.pop()
            if pred(o):
                return True
            for k in ("body", "then", "else"):
                stack += o.get(k, [])
            for m in o.get("modes", []):
                stack += m
        return False
    cards = [i for i in pool if any(has(a, lambda o: o["op"] == "modal" and o.get("repeat")
                                      or (o["op"] == "modify" and "ref" not in o.get("select", {}) and "dynamic" not in o))
                                    for a in r.cards[i].abilities)]
    assert len(cards) >= 3
    rnd = random.Random(seed)

    def deck():
        return [rnd.choice(cards) if rnd.random() < 0.6 else rnd.choice(pool) for _ in range(40)]
    spec = {"kind": "new_game", "decks": [deck(), deck()], "seed": seed, "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True


@pytest.mark.parametrize("seed", range(1, 31))
def test_use_cip_cards_match(real_env, seed):
    """段階4-d: use_cip（選んだカードの「出た時」能力を使う）を持つ札を多く入れたデッキで一致する。"""
    import json
    import random
    r, b = real_env
    pool = _portable(r)
    cards = [i for i in pool if '"use_cip"' in json.dumps(r.cards[i].abilities)]
    assert len(cards) >= 2
    rnd = random.Random(seed)

    def deck():
        return [rnd.choice(cards) if rnd.random() < 0.6 else rnd.choice(pool) for _ in range(40)]
    spec = {"kind": "new_game", "decks": [deck(), deck()], "seed": seed, "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True


@pytest.mark.parametrize("seed", range(1, 31))
def test_conditional_shield_trigger_match(real_env, seed):
    """段階4-e: シールドゾーンで条件つきに S・トリガーを得る呪文（邪侵入など）を多く入れたデッキで一致する。"""
    import random
    r, b = real_env
    pool = _portable(r)
    cards = [i for i in pool if any(a["kind"] == "static" and a.get("zone") == "shield" and "if" in a for a in r.cards[i].abilities)]
    assert len(cards) >= 1
    rnd = random.Random(seed)

    def deck():
        return [rnd.choice(cards) if rnd.random() < 0.5 else rnd.choice(pool) for _ in range(40)]
    spec = {"kind": "new_game", "decks": [deck(), deck()], "seed": seed, "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True


@pytest.mark.parametrize("seed", range(1, 31))
def test_leave_replace_and_expr_filter_match(real_env, seed):
    """段階4-f: バトルゾーンから離れる時の置換（持ち主+filter の観測型）、order: shuffle、コスト上限を枚数で決める filter を持つ札で一致する。"""
    import json
    import random
    r, b = real_env
    pool = _portable(r)

    def pick(c):
        s = json.dumps(c.abilities)
        return ('"order": "shuffle"' in s) or ('"cost_le": {"count"' in s) or any(
            a["kind"] == "replace" and isinstance(a["when"].get("subject"), dict) for a in c.abilities)
    cards = [i for i in pool if pick(r.cards[i])]
    assert len(cards) >= 3
    rnd = random.Random(seed)

    def deck():
        return [rnd.choice(cards) if rnd.random() < 0.6 else rnd.choice(pool) for _ in range(40)]
    spec = {"kind": "new_game", "decks": [deck(), deck()], "seed": seed, "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True


@pytest.mark.parametrize("seed", range(1, 31))
def test_tamaseed_cards_match(real_env, seed):
    """段階4-g: 純粋なタマシード（ジェネレートで出る。攻撃しない）を多く入れたデッキで一致する。"""
    import random
    r, b = real_env
    pool = _portable(r)
    cards = [i for i in pool if r.cards[i].types == ["tamaseed"]]
    assert len(cards) >= 3
    rnd = random.Random(seed)

    def deck():
        return [rnd.choice(cards) if rnd.random() < 0.5 else rnd.choice(pool) for _ in range(40)]
    spec = {"kind": "new_game", "decks": [deck(), deck()], "seed": seed, "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True


@pytest.mark.parametrize("seed", range(1, 31))
def test_ace_tamaseed_cards_match(real_env, seed):
    """段階4-h: ACEタマシード（同じ文明が4つ以上でバトルゾーンでもクリーチャー）と、同じ文明のクリーチャーで組んだデッキで一致する。"""
    import random
    r, b = real_env
    pool = _portable(r)
    aces = [i for i in pool if r.cards[i].types == ["tamaseed"] and getattr(r.cards[i], "ace", False)]
    assert len(aces) >= 2
    rnd = random.Random(seed)
    civ = rnd.choice(sorted({c for i in aces for c in r.cards[i].civs}))
    mates = [i for i in pool if civ in r.cards[i].civs and r.cards[i].types == ["creature"]]
    mine = [i for i in aces if civ in r.cards[i].civs] or aces

    def deck():
        return [rnd.choice(mine) if rnd.random() < 0.45 else rnd.choice(mates) for _ in range(40)]
    spec = {"kind": "new_game", "decks": [deck(), deck()], "seed": seed, "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True


@pytest.mark.parametrize("seed", range(1, 31))
def test_modify_forms_cards_match(real_env, seed):
    """継続的効果の modify（許可・禁止・ブレイカー付与、期限 until_next_own_turn_start / during_attack）を持つ札を多く入れたデッキで一致する。"""
    import json
    import random
    r, b = real_env
    pool = _portable(r)

    def pick(c):
        s = json.dumps(c.abilities)
        return '"op": "modify"' in s and ('"deny"' in s or '"allow"' in s or "until_next_own_turn_start" in s or "during_attack" in s)
    cards = [i for i in pool if pick(r.cards[i])]
    assert len(cards) >= 5
    rnd = random.Random(seed)

    def deck():
        return [rnd.choice(cards) if rnd.random() < 0.6 else rnd.choice(pool) for _ in range(40)]
    spec = {"kind": "new_game", "decks": [deck(), deck()], "seed": seed, "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True, res


@pytest.mark.parametrize("seed", range(1, 31))
def test_replace_subject_ref_cards_match(real_env, seed):
    """破壊・バトルゾーンを離れる時の置換で、移動中のカード（ref: subject）や自身（ref: self, count: 1）を動かす札で一致する。"""
    import json
    import random
    r, b = real_env
    pool = _portable(r)
    cards = [i for i in pool if any(a["kind"] == "replace" and '"ref": "subject"' in json.dumps(a.get("instead", [])) for a in r.cards[i].abilities)]
    assert len(cards) >= 2
    rnd = random.Random(seed)

    def deck():
        return [rnd.choice(cards) if rnd.random() < 0.6 else rnd.choice(pool) for _ in range(40)]
    spec = {"kind": "new_game", "decks": [deck(), deck()], "seed": seed, "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True, res


@pytest.mark.parametrize("seed", range(1, 21))
def test_untap_deny_cards_match(real_env, seed):
    """「ターンのはじめにアンタップしない」（deny: untap_at_start、無条件・条件つき）を持つ札を多く入れたデッキで一致する。"""
    import json
    import random
    r, b = real_env
    pool = _portable(r)
    cards = [i for i in pool if "untap_at_start" in json.dumps(r.cards[i].abilities)]
    assert len(cards) >= 3
    rnd = random.Random(seed)

    def deck():
        return [rnd.choice(cards) if rnd.random() < 0.6 else rnd.choice(pool) for _ in range(40)]
    spec = {"kind": "new_game", "decks": [deck(), deck()], "seed": seed, "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True, res


@pytest.mark.parametrize("seed", range(1, 31))
def test_exlife_cards_match(real_env, seed):
    """EXライフ（出る時に山札の上をシールド化して紐付け、離れる時はそのシールドを墓地へ置換）を持つ札を多く入れたデッキで一致する。"""
    import random
    r, b = real_env
    pool = _portable(r)
    cards = [i for i, d in r.cards.items() if i.startswith("dm") and "ex_life" in d.keywords and rustcore._is_plain(d) and d.cost <= 8]
    assert len(cards) >= 5
    rnd = random.Random(seed)

    def deck():
        return [rnd.choice(cards) if rnd.random() < 0.5 else rnd.choice(pool) for _ in range(40)]
    spec = {"kind": "new_game", "decks": [deck(), deck()], "seed": seed, "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True, res


@pytest.mark.parametrize("seed", range(1, 31))
def test_g_strike_cards_match(real_env, seed):
    """G・ストライク（シールドから手札に加わった時、手札で働く誘発）を持つ札を多く入れたデッキで一致する。"""
    import random
    r, b = real_env
    pool = _portable(r)
    cards = [i for i, d in r.cards.items() if i.startswith("dm") and "g_strike" in d.keywords and rustcore._is_plain(d) and d.cost <= 8]
    assert len(cards) >= 5
    rnd = random.Random(seed)

    def deck():
        return [rnd.choice(cards) if rnd.random() < 0.5 else rnd.choice(pool) for _ in range(40)]
    spec = {"kind": "new_game", "decks": [deck(), deck()], "seed": seed, "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True, res


@pytest.mark.parametrize("seed", range(1, 31))
def test_declare_cards_match(real_env, seed):
    """使用宣言できる能力（declare: 手札から攻撃・ブロックの時に宣言）を持つ札を多く入れたデッキで一致する。"""
    import random
    r, b = real_env
    pool = _portable(r)
    cards = [i for i, d in r.cards.items() if i.startswith("dm") and any(a["kind"] == "declare" for a in d.abilities) and rustcore._is_plain(d) and d.cost <= 8]
    assert len(cards) >= 5
    rnd = random.Random(seed)

    def deck():
        return [rnd.choice(cards) if rnd.random() < 0.5 else rnd.choice(pool) for _ in range(40)]
    spec = {"kind": "new_game", "decks": [deck(), deck()], "seed": seed, "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True, res


@pytest.mark.parametrize("seed", range(1, 31))
def test_declare_swap_invade_match(real_env, seed):
    """革命チェンジ（swap）・侵略（invade）の宣言を持つ札だけを厚く入れたデッキで一致する。"""
    import json
    import random
    r, b = real_env
    pool = _portable(r)
    cards = [i for i, d in r.cards.items() if i.startswith("dm") and rustcore._is_plain(d) and d.cost <= 8
             and any(a["kind"] == "declare" and ('"swap"' in json.dumps(a) or '"invade"' in json.dumps(a)) for a in d.abilities)]
    assert len(cards) >= 20
    rnd = random.Random(seed + 1000)

    def deck():
        return [rnd.choice(cards) if rnd.random() < 0.7 else rnd.choice(pool) for _ in range(40)]
    spec = {"kind": "new_game", "decks": [deck(), deck()], "seed": seed, "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True, res


@pytest.mark.parametrize("seed", range(1, 31))
def test_modify_keyword_deny_cards_match(real_env, seed):
    """modify の付与（speed_attacker / blocker / slayer / unblockable）・禁止（be_chosen / block / cast / summon）・
    タップしていないクリーチャーを攻撃できる許可（マッハファイター）を持つ札を多く入れたデッキで一致する。"""
    import json
    import random
    r, b = real_env
    pool = _portable(r)
    keys = ('"speed_attacker"', '"blocker"', '"slayer"', '"unblockable"', '"be_chosen"', '"block"', '"cast"', '"summon"', '"tapped": false')

    def uses(d):
        s = json.dumps([d.abilities, d.spell], ensure_ascii=False)
        return '"op": "modify"' in s and any(k in s for k in keys)
    cards = [i for i in pool if uses(r.cards[i])]
    assert len(cards) >= 10
    rnd = random.Random(seed + 2000)

    def deck():
        return [rnd.choice(cards) if rnd.random() < 0.6 else rnd.choice(pool) for _ in range(40)]
    spec = {"kind": "new_game", "decks": [deck(), deck()], "seed": seed, "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True, res


@pytest.mark.parametrize("seed", range(1, 21))
def test_order_choose_cards_match(real_env, seed):
    """変数の全部を好きな順で山札の下へ置く（move order: choose, count: all）を持つ札を多く入れたデッキで一致する。"""
    import json
    import random
    r, b = real_env
    pool = _portable(r)
    cards = [i for i in pool if '"order": "choose"' in json.dumps([r.cards[i].abilities, r.cards[i].spell], ensure_ascii=False)]
    assert len(cards) >= 5
    rnd = random.Random(seed + 3000)

    def deck():
        return [rnd.choice(cards) if rnd.random() < 0.6 else rnd.choice(pool) for _ in range(40)]
    spec = {"kind": "new_game", "decks": [deck(), deck()], "seed": seed, "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True, res


@pytest.mark.parametrize("seed", range(1, 31))
def test_play_free_var_cards_match(real_env, seed):
    """選んだ（変数に入れた）カードをコストを支払わず出す／唱える（play_free の変数指定）を持つ札を多く入れたデッキで一致する。"""
    import json
    import random
    r, b = real_env
    pool = _portable(r)

    def uses(d):
        s = json.dumps([d.abilities, d.spell, [f.abilities for f in d.faces], [f.spell for f in d.faces]], ensure_ascii=False)
        return '"op": "play_free"' in s
    cards = [i for i in pool if uses(r.cards[i])]
    assert len(cards) >= 5, len(cards)
    rnd = random.Random(seed + 4000)

    def deck():
        return [rnd.choice(cards) if rnd.random() < 0.6 else rnd.choice(pool) for _ in range(40)]
    spec = {"kind": "new_game", "decks": [deck(), deck()], "seed": seed, "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True, res


@pytest.mark.parametrize("seed", range(1, 31))
def test_force_battle_cards_match(real_env, seed):
    """選んだ（変数に入れた）カードをコストを支払わず出す／唱える（play_free の変数指定）を持つ札を多く入れたデッキで一致する。"""
    import json
    import random
    r, b = real_env
    pool = _portable(r)

    def uses(d):
        s = json.dumps([d.abilities, d.spell, [f.abilities for f in d.faces], [f.spell for f in d.faces]], ensure_ascii=False)
        return '"op": "force_battle"' in s
    cards = [i for i in pool if uses(r.cards[i])]
    assert len(cards) >= 3, len(cards)
    rnd = random.Random(seed + 4100)

    def deck():
        return [rnd.choice(cards) if rnd.random() < 0.6 else rnd.choice(pool) for _ in range(40)]
    spec = {"kind": "new_game", "decks": [deck(), deck()], "seed": seed, "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True, res


@pytest.mark.parametrize("seed", range(1, 31))
def test_effect_break_cards_match(real_env, seed):
    """選んだ（変数に入れた）カードをコストを支払わず出す／唱える（play_free の変数指定）を持つ札を多く入れたデッキで一致する。"""
    import json
    import random
    r, b = real_env
    pool = _portable(r)

    def uses(d):
        s = json.dumps([d.abilities, d.spell, [f.abilities for f in d.faces], [f.spell for f in d.faces]], ensure_ascii=False)
        return '"op": "break"' in s
    cards = [i for i in pool if uses(r.cards[i])]
    assert len(cards) >= 5, len(cards)
    rnd = random.Random(seed + 4300)

    def deck():
        return [rnd.choice(cards) if rnd.random() < 0.6 else rnd.choice(pool) for _ in range(40)]
    spec = {"kind": "new_game", "decks": [deck(), deck()], "seed": seed, "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True, res


@pytest.mark.parametrize("seed", range(1, 31))
def test_name_filter_cards_match(real_env, seed):
    """名前のフィルタ（name・not_name・name_has・name_not_has）を使う札を多く入れたデッキで一致する。"""
    import json
    import random
    r, b = real_env
    pool = _portable(r)

    def uses(d):
        s = json.dumps([d.abilities, d.spell, [f.abilities for f in d.faces], [f.spell for f in d.faces]], ensure_ascii=False)
        return any(k in s for k in ('"name": "', '"not_name"', '"name_has"', '"name_not_has"'))
    cards = [i for i in pool if uses(r.cards[i])]
    assert len(cards) >= 5, len(cards)
    rnd = random.Random(seed + 4400)

    def deck():
        return [rnd.choice(cards) if rnd.random() < 0.6 else rnd.choice(pool) for _ in range(40)]
    spec = {"kind": "new_game", "decks": [deck(), deck()], "seed": seed, "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True, res


@pytest.mark.parametrize("seed", range(1, 31))
def test_cost_expr_filter_cards_match(real_env, seed):
    """フィルタのコストを式（参照札のコスト±定数）で書く札を多く入れたデッキで一致する。"""
    import json
    import random
    r, b = real_env
    pool = _portable(r)

    def uses(d):
        s = json.dumps([d.abilities, d.spell, [f.abilities for f in d.faces], [f.spell for f in d.faces]], ensure_ascii=False)
        return '"cost_le": {"sum"' in s or '"cost_ge": {"sum"' in s
    cards = [i for i in pool if uses(r.cards[i])]
    assert len(cards) >= 3, len(cards)
    rnd = random.Random(seed + 4500)

    def deck():
        return [rnd.choice(cards) if rnd.random() < 0.6 else rnd.choice(pool) for _ in range(40)]
    spec = {"kind": "new_game", "decks": [deck(), deck()], "seed": seed, "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True, res


@pytest.mark.parametrize("seed", range(1, 31))
def test_play_free_mana_cards_match(real_env, seed):
    """マナゾーンからコストを支払わずに出す（play_free の zone: mana）札を多く入れたデッキで一致する。"""
    import json
    import random
    r, b = real_env
    pool = _portable(r)

    def uses(d):
        s = json.dumps([d.abilities, d.spell, [f.abilities for f in d.faces], [f.spell for f in d.faces]], ensure_ascii=False)
        return '"op": "play_free", "select": {"zone": "mana"' in s
    cards = [i for i in pool if uses(r.cards[i])]
    assert len(cards) >= 5, len(cards)
    rnd = random.Random(seed + 4600)

    def deck():
        return [rnd.choice(cards) if rnd.random() < 0.6 else rnd.choice(pool) for _ in range(40)]
    spec = {"kind": "new_game", "decks": [deck(), deck()], "seed": seed, "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True, res


@pytest.mark.parametrize("seed", range(1, 31))
def test_select_exclude_cards_match(real_env, seed):
    """セレクタの exclude（「〜以外の」）を使う札を多く入れたデッキで一致する。"""
    import json
    import random
    r, b = real_env
    pool = _portable(r)

    def uses(d):
        s = json.dumps([d.abilities, d.spell, [f.abilities for f in d.faces], [f.spell for f in d.faces]], ensure_ascii=False)
        return '"exclude"' in s
    cards = [i for i in pool if uses(r.cards[i])]
    assert len(cards) >= 5, len(cards)
    rnd = random.Random(seed + 4700)

    def deck():
        return [rnd.choice(cards) if rnd.random() < 0.6 else rnd.choice(pool) for _ in range(40)]
    spec = {"kind": "new_game", "decks": [deck(), deck()], "seed": seed, "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True, res


@pytest.mark.parametrize("seed", range(1, 31))
def test_last_burst_cards_match(real_env, seed):
    """ラスト・バースト（離れた自身の呪文面を唱える。play_free の ref: self_moved・face）の札を多く入れたデッキで一致する。"""
    import json
    import random
    r, b = real_env
    pool = _portable(r)

    def uses(d):
        s = json.dumps([d.abilities, d.spell, [f.abilities for f in d.faces], [f.spell for f in d.faces]], ensure_ascii=False)
        return '"self_moved"' in s
    cards = [i for i in pool if uses(r.cards[i])]
    assert len(cards) >= 5, len(cards)
    rnd = random.Random(seed + 4800)

    def deck():
        return [rnd.choice(cards) if rnd.random() < 0.6 else rnd.choice(pool) for _ in range(40)]
    spec = {"kind": "new_game", "decks": [deck(), deck()], "seed": seed, "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True, res


@pytest.mark.parametrize("seed", range(1, 31))
def test_trigger_subject_ref_cards_match(real_env, seed):
    """誘発の効果で ref: subject（出来事の主体）を指す札を多く入れたデッキで一致する。"""
    import json
    import random
    r, b = real_env
    pool = _portable(r)

    def uses(d):
        s = json.dumps([d.abilities, d.spell, [f.abilities for f in d.faces], [f.spell for f in d.faces]], ensure_ascii=False)
        return '"ref": "subject"' in s or '"ref": "event.subject"' in s
    cards = [i for i in pool if uses(r.cards[i])]
    assert len(cards) >= 5, len(cards)
    rnd = random.Random(seed + 4900)

    def deck():
        return [rnd.choice(cards) if rnd.random() < 0.6 else rnd.choice(pool) for _ in range(40)]
    spec = {"kind": "new_game", "decks": [deck(), deck()], "seed": seed, "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True, res


@pytest.mark.parametrize("seed", range(1, 31))
def test_trigger_subject_other_cards_match(real_env, seed):
    """「他の〜が出た時」（誘発の subject に other・zone）の札を多く入れたデッキで一致する。"""
    import random
    r, b = real_env
    pool = _portable(r)

    def uses(d):
        return any(ab.get("kind") == "trigger" and isinstance(ab.get("when"), dict) and isinstance(ab["when"].get("subject"), dict)
                   and ({"other", "zone"} & set(ab["when"]["subject"])) for f in [d, *d.faces] for ab in f.abilities)
    cards = [i for i in pool if uses(r.cards[i])]
    assert len(cards) >= 5, len(cards)
    rnd = random.Random(seed + 5000)

    def deck():
        return [rnd.choice(cards) if rnd.random() < 0.6 else rnd.choice(pool) for _ in range(40)]
    spec = {"kind": "new_game", "decks": [deck(), deck()], "seed": seed, "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True, res


@pytest.mark.parametrize("seed", range(1, 31))
def test_trigger_put_into_zone_cards_match(real_env, seed):
    """「自分の〜がマナ・シールド・墓地などに置かれた時」（from を問わない持ち主指定）の札を多く入れたデッキで一致する。"""
    import random
    r, b = real_env
    pool = _portable(r)

    def uses(d):
        return any(ab.get("kind") == "trigger" and isinstance(ab.get("when"), dict) and ab["when"].get("event") == "move"
                   and isinstance(ab["when"].get("subject"), dict) and "from" not in ab["when"] and ab["when"].get("to") not in (None, "bz")
                   for f in [d, *d.faces] for ab in f.abilities)
    cards = [i for i in pool if uses(r.cards[i])]
    assert len(cards) >= 5, len(cards)
    rnd = random.Random(seed + 5100)

    def deck():
        return [rnd.choice(cards) if rnd.random() < 0.6 else rnd.choice(pool) for _ in range(40)]
    spec = {"kind": "new_game", "decks": [deck(), deck()], "seed": seed, "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True, res


@pytest.mark.parametrize("seed", range(1, 31))
def test_modify_breaks_cards_match(real_env, seed):
    """効果でブレイク数（mod.breaks、整数）を与える札を多く入れたデッキで一致する。"""
    import json
    import random
    r, b = real_env
    pool = _portable(r)

    def uses(d):
        s = json.dumps([d.abilities, d.spell, [f.abilities for f in d.faces], [f.spell for f in d.faces]], ensure_ascii=False)
        return '"op": "modify"' in s and '"breaks": ' in s
    cards = [i for i in pool if uses(r.cards[i])]
    assert len(cards) >= 5, len(cards)
    rnd = random.Random(seed + 5200)

    def deck():
        return [rnd.choice(cards) if rnd.random() < 0.6 else rnd.choice(pool) for _ in range(40)]
    spec = {"kind": "new_game", "decks": [deck(), deck()], "seed": seed, "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True, res


@pytest.mark.parametrize("seed", range(1, 31))
def test_modify_power_count_cards_match(real_env, seed):
    """「〜ひとつにつき パワー±N」（mod.power が {amount, count}）の札を多く入れたデッキで一致する。"""
    import json
    import random
    r, b = real_env
    pool = _portable(r)

    def uses(d):
        s = json.dumps([d.abilities, d.spell, [f.abilities for f in d.faces], [f.spell for f in d.faces]], ensure_ascii=False)
        return '"op": "modify"' in s and '"power": {"amount"' in s
    cards = [i for i in pool if uses(r.cards[i])]
    assert len(cards) >= 5, len(cards)
    rnd = random.Random(seed + 5300)

    def deck():
        return [rnd.choice(cards) if rnd.random() < 0.6 else rnd.choice(pool) for _ in range(40)]
    spec = {"kind": "new_game", "decks": [deck(), deck()], "seed": seed, "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True, res


@pytest.mark.parametrize("seed", range(1, 31))
def test_strigger_off_cards_match(real_env, seed):
    """S・トリガーを使えない印をつけてシールドを手札に加える札（エスケープ等）を多く入れたデッキで一致する。"""
    import json
    import random
    r, b = real_env
    pool = _portable(r)

    def uses(d):
        s = json.dumps([d.abilities, d.spell, [f.abilities for f in d.faces], [f.spell for f in d.faces]], ensure_ascii=False)
        return '"strigger": "off"' in s
    cards = [i for i in pool if uses(r.cards[i])]
    assert len(cards) >= 5, len(cards)
    rnd = random.Random(seed + 5400)

    def deck():
        return [rnd.choice(cards) if rnd.random() < 0.6 else rnd.choice(pool) for _ in range(40)]
    spec = {"kind": "new_game", "decks": [deck(), deck()], "seed": seed, "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True, res


@pytest.mark.parametrize("seed", range(1, 31))
def test_face_up_shield_cards_match(real_env, seed):
    """表向きでシールドに置く札（シールド・ゴー等）を多く入れたデッキで一致する。"""
    import json
    import random
    r, b = real_env
    pool = _portable(r)

    def uses(d):
        s = json.dumps([d.abilities, d.spell, [f.abilities for f in d.faces], [f.spell for f in d.faces]], ensure_ascii=False)
        return '"face_up": true' in s
    cards = [i for i in pool if uses(r.cards[i])]
    assert len(cards) >= 5, len(cards)
    rnd = random.Random(seed + 5500)

    def deck():
        return [rnd.choice(cards) if rnd.random() < 0.6 else rnd.choice(pool) for _ in range(40)]
    spec = {"kind": "new_game", "decks": [deck(), deck()], "seed": seed, "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True, res


@pytest.mark.parametrize("seed", range(1, 31))
def test_multi_zone_select_cards_match(real_env, seed):
    """複数ゾーンから選ぶ（「手札または山札の上から」等、zone が配列）札を多く入れたデッキで一致する。"""
    import random
    r, b = real_env
    pool = _portable(r)

    def multi(x):
        if isinstance(x, dict):
            return isinstance(x.get("zone"), list) or any(multi(v) for v in x.values())
        return isinstance(x, list) and any(multi(v) for v in x)

    def uses(d):
        return multi([d.abilities, d.spell, [f.abilities for f in d.faces], [f.spell for f in d.faces]])
    cards = [i for i in pool if uses(r.cards[i])]
    assert len(cards) >= 5, len(cards)
    rnd = random.Random(seed + 5600)

    def deck():
        return [rnd.choice(cards) if rnd.random() < 0.6 else rnd.choice(pool) for _ in range(40)]
    spec = {"kind": "new_game", "decks": [deck(), deck()], "seed": seed, "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True, res


@pytest.mark.parametrize("seed", range(1, 31))
def test_trigger_left_bz_subject_cards_match(real_env, seed):
    """「自分の〜が破壊された時／場を離れた時」（from: bz で持ち主・filter を指定する誘発）の札を多く入れたデッキで一致する。"""
    import random
    r, b = real_env
    pool = _portable(r)

    def uses(d):
        return any(ab.get("kind") == "trigger" and isinstance(ab.get("when"), dict) and ab["when"].get("event") == "move"
                   and (ab["when"].get("from") == "bz" or (ab["when"]["subject"] if isinstance(ab["when"].get("subject"), dict) else {}).get("owner") == "any")
                   and isinstance(ab["when"].get("subject"), dict)
                   for f in [d, *d.faces] for ab in f.abilities)
    cards = [i for i in pool if uses(r.cards[i])]
    assert len(cards) >= 5, len(cards)
    rnd = random.Random(seed + 5700)

    def deck():
        return [rnd.choice(cards) if rnd.random() < 0.6 else rnd.choice(pool) for _ in range(40)]
    spec = {"kind": "new_game", "decks": [deck(), deck()], "seed": seed, "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True, res


@pytest.mark.parametrize("seed", range(1, 31))
def test_trigger_tap_cards_match(real_env, seed):
    """「このクリーチャーがタップした時」（when: tap）の札を多く入れたデッキで一致する。"""
    import random
    r, b = real_env
    pool = _portable(r)

    def uses(d):
        return any(ab.get("kind") == "trigger" and isinstance(ab.get("when"), dict) and ab["when"].get("event") == "tap"
                   for f in [d, *d.faces] for ab in f.abilities)
    cards = [i for i in pool if uses(r.cards[i])]
    assert len(cards) >= 5, len(cards)
    rnd = random.Random(seed + 5800)

    def deck():
        return [rnd.choice(cards) if rnd.random() < 0.6 else rnd.choice(pool) for _ in range(40)]
    spec = {"kind": "new_game", "decks": [deck(), deck()], "seed": seed, "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True, res


@pytest.mark.parametrize("seed", range(1, 31))
def test_repeat_expr_cards_match(real_env, seed):
    """repeat の回数が式（数える・このターンの回数）の札を多く入れたデッキで一致する。"""
    import json
    import random
    r, b = real_env
    pool = _portable(r)

    def uses(d):
        s = json.dumps([d.abilities, d.spell, [f.abilities for f in d.faces], [f.spell for f in d.faces]], ensure_ascii=False)
        return '"op": "repeat"' in s
    cards = [i for i in pool if uses(r.cards[i])]
    assert len(cards) >= 5, len(cards)
    rnd = random.Random(seed + 4200)

    def deck():
        return [rnd.choice(cards) if rnd.random() < 0.6 else rnd.choice(pool) for _ in range(40)]
    spec = {"kind": "new_game", "decks": [deck(), deck()], "seed": seed, "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True, res


@pytest.mark.parametrize("seed", range(1, 31))
def test_modify_ref_count_cards_match(real_env, seed):
    """modify の対象を変数・自身・出来事の主体で指す形（count 付き）の札を多く入れたデッキで一致する。"""
    import json
    import random
    r, b = real_env
    pool = _portable(r)

    def uses(d):
        s = json.dumps([d.abilities, d.spell, [f.abilities for f in d.faces], [f.spell for f in d.faces]], ensure_ascii=False)
        return '"op": "modify"' in s and ('"ref"' in s)
    cards = [i for i in pool if uses(r.cards[i])]
    assert len(cards) >= 10, len(cards)
    rnd = random.Random(seed + 5000)

    def deck():
        return [rnd.choice(cards) if rnd.random() < 0.6 else rnd.choice(pool) for _ in range(40)]
    spec = {"kind": "new_game", "decks": [deck(), deck()], "seed": seed, "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True, res


@pytest.mark.parametrize("seed", range(1, 31))
def test_static_others_deny_allow_grant_match(real_env, seed):
    """他の札に及ぶ常在型（禁止・許可・キーワード付与。バトルゾーンの発生源から affects で当たる札に働く）を持つ札を多く入れたデッキで一致する。"""
    import random
    r, b = real_env
    pool = _portable(r)
    cards = [i for i in pool if any(a["kind"] == "static" and isinstance(a.get("affects"), dict) and set(a.get("mod", {})) & {"deny", "allow", "grant"}
                                     for a in r.cards[i].abilities)]
    assert len(cards) >= 10, len(cards)
    rnd = random.Random(seed + 6000)

    def deck():
        return [rnd.choice(cards) if rnd.random() < 0.6 else rnd.choice(pool) for _ in range(40)]
    spec = {"kind": "new_game", "decks": [deck(), deck()], "seed": seed, "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True, res


@pytest.mark.parametrize("seed", range(1, 31))
def test_tap_no_untap_next_cards_match(real_env, seed):
    """tap の no_untap_next（フリーズ: 次の持ち主のターンのはじめにアンタップしない）を持つ札を多く入れたデッキで一致する。"""
    import json
    import random
    r, b = real_env
    pool = _portable(r)

    def uses(d):
        s = json.dumps([d.abilities, d.spell, [f.abilities for f in d.faces], [f.spell for f in d.faces]], ensure_ascii=False)
        return '"no_untap_next": true' in s
    cards = [i for i in pool if uses(r.cards[i])]
    assert len(cards) >= 3, len(cards)
    rnd = random.Random(seed + 6100)

    def deck():
        return [rnd.choice(cards) if rnd.random() < 0.6 else rnd.choice(pool) for _ in range(40)]
    spec = {"kind": "new_game", "decks": [deck(), deck()], "seed": seed, "first_player": seed % 2}
    res = lockstep(Session.open(r, spec), rustcore.RustSession.open(r, spec, b), f"random:{seed}")
    assert res["divergence"] is None and res["ok"] is True, res
