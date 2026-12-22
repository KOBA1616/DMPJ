"""発見の自動実行（Claude なしで回る本体、2026-12-03）: 対戦 → 対戦ログ監視 → run_candidate → 結果の記録 を人手なしで流す。

札の ID は書かない。デッキ・対局数・予算は設定（configs/auto_hunt.yaml）で渡す。入口は `python tools/auto_hunt.py`。
Claude の定期実行も、cron など Claude 無しの実行も、同じこの1コマンドを呼ぶだけ（切り替えは呼び出し側の差だけ）。
記録: data/discovery/hunt_runs.jsonl（1局1行、追記）と data/discovery/hunt_latest.json（直近の実行の要約）。
"""
from __future__ import annotations

from dmsim.base.jsonl import append_jsonl
import fnmatch
import json
import random
import subprocess
import time
from collections import Counter
from pathlib import Path

import yaml

from ..base import registry
from ..eval.results import KILL_TARGET
from . import logwatch as LW

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "data" / "discovery"
DEFAULTS = {"decks": [], "games_per_deck": 4, "seed": 1, "seconds": 600, "total_seconds": 3000, "tail": 3, "max_decisions": 20000,
            "killrate_decks": ["data/decks/saga_user_v1.yaml", "data/decks/jashin_abyss_user1.yaml", "data/decks/jashin_abyss_user2.yaml"], "regression": True, "exclude_decks": ["*fill*"], "killrate": True, "certgap": True, "certgap_seconds": 540, "certgap_item_seconds": 240, "rebuild": False, "rebuild_through": True, "autodeck_through": True, "autodeck_seconds": 600, "autodeck_groups": 1, "adopt_by_kill": True, "adopt_fair": True, "adopt_basis": "cheat", "adopt_min_kill_fair": 1, "autodeck_objectives": ["cheat", "fair"], "adopt_games": 16, "adopt_width": 100, "adopt_min_kill": 2, "rebuild_measure_games": 24, "killrate_games": 24, "killrate_seconds": 1200, "killrate_max_search": 2, "killrate_max_pairs": None, "policy": "mix", "search_ratio": 0.5, "macro": False, "max_turn": 8, "budget": 200, "n_det": 4}


def load_config(path, **over) -> dict:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    cfg = {**DEFAULTS, **raw, **{k: v for k, v in over.items() if v is not None}}
    if cfg["seed"] == "date":   # 毎日違う対局にする（同じ日・同じ設定なら再現できる）
        cfg["seed"] = int(time.strftime("%Y%m%d"))
    if cfg["decks"] == "auto":  # data/decks の 40枚デッキを全部（追加すれば自動で入る）
        cfg["decks"] = discover_decks(exclude=cfg["exclude_decks"])
    cfg["decks"] = target_first(cfg["decks"])
    return cfg


TARGET_DECKS = REPO / "configs/target_decks.yaml"   # ユーザー指定の測定対象デッキ（koba 2026-12-15）。時間切れで飛ばされないよう先頭で測る


def target_first(decks: list[str], path: Path = TARGET_DECKS) -> list[str]:
    """測定対象デッキ（configs/target_decks.yaml）を先頭に並べ替える（無ければ足す）。他の並びは保つ。"""
    try:
        tgt = [d["path"] for d in (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("decks", [])]
    except FileNotFoundError:
        return list(decks)
    return tgt + [d for d in decks if d not in tgt]


def entry_replace(path: Path = TARGET_DECKS) -> dict[str, dict[str, str]]:
    """測定対象デッキごとの入口の入れ替え {デッキのパス: {元の入口: 使う入口}}（target_decks.yaml の entry_replace）。"""
    try:
        return {d["path"]: dict(d["entry_replace"]) for d in (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("decks", []) if d.get("entry_replace")}
    except FileNotFoundError:
        return {}


def discover_decks(root: Path = REPO, exclude=()) -> list[str]:
    out = []
    for p in sorted([*(root / "data/decks").glob("*.yaml"), *(root / "data/decks/auto").glob("*.yaml")]):
        if p.stem.startswith("lw-"):
            continue   # 監視役が候補ごとに書く入口用デッキは対局の対象にしない
        if any(fnmatch.fnmatch(p.stem, x) for x in exclude):
            continue   # 無能力の穴埋め入りデッキ(*fill*)は対象にしない（koba 指示 2026-12-05）
        try:
            load_deck(str(p))
            out.append(str(p.relative_to(root)))
        except Exception:
            continue   # 40枚のデッキ形式でないもの（基盤選びの設定など）は除く
    return out


def load_deck(ref: str, root: Path = REPO) -> list[str]:
    from ..cards.decks import load_deck as _load   # デッキ YAML を読む窓口（{deck: [...]} と {cards: {id: 枚数}} の両形式）
    p = Path(ref) if Path(ref).is_absolute() else root / ref
    d = _load(p)
    if len(d) != 40:
        raise ValueError(f"{ref}: 40枚ではない ({len(d)})")
    return list(d)


def random_policy(rng: random.Random):
    def pick(e, d):
        n = len(d["options"])
        k = min(max(d["min"], 0), n) if d["min"] == d.get("max", d["min"]) else rng.randint(d["min"], min(d.get("max", n), n))
        return rng.sample(range(n), k)
    return pick


def _head() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=REPO, capture_output=True, text=True).stdout.strip()
    except Exception:
        return ""


def pick_policy(cfg: dict, seed: int) -> str:
    """この局の方策。random=完全ランダム / search=公平探索（play_api）/ mix=局ごとに search_ratio の確率で search。"""
    if cfg["policy"] != "mix":
        return cfg["policy"]
    return "search" if random.Random(seed * 31 + 7).random() < cfg["search_ratio"] else "random"


def play_game_watched(rules, deck, opp, seed: int, policy: str, w: LW.GameWatcher, cfg: dict) -> dict | None:
    """方策を閉じ込める1か所（差し替え口）。戻り: 終局の result。"""
    from ..engine import Engine
    eng = Engine.new_game(rules, [deck, opp], seed, 0)
    if policy == "random":
        rng = random.Random(seed)
        return LW.play_watched(rules, eng, [random_policy(rng)] * 2, w, cfg["max_decisions"])
    from .. import play_api as PA
    vf = PA.macro_value_fn(deck) if cfg.get("macro") else None   # 大局観(経路の段・control)を葉の評価に足す。経路が無ければ汎用評価のまま
    pc = PA.PlayConfig(seed=seed, max_turn=cfg["max_turn"], budget=cfg["budget"], n_det=cfg["n_det"], value_fn=vf)
    end = PA.play_turns(eng, pc, PA.InfoLevel.FAIR, on_turn=lambda e, ot, n: w.observe(e) or False)
    return end.s.result


def fit_board(cand: dict, deck: list[str]) -> dict | None:
    """候補の盤面（bz・graveyard・hand）を、対局のデッキに収まる形に直す。デッキに無い札（試験用ダミー等）・枚数を超える札は落とし、
    中核を bz に残った札で作り直す。盤面がデッキ（手札5・シールド5・マナ分を除く）に収まらない、または bz が空になる時は None。"""
    from collections import Counter
    left = Counter(deck)
    out = {}
    for z in ("bz", "graveyard", "hand"):
        keep = []
        for c in cand.get(z, []):
            if left[c] > 0:
                left[c] -= 1
                keep.append(c)
        out[z] = keep
    if not out["bz"] or sum(len(v) for v in out.values()) > len(deck) - 10 - cand.get("mana", 5):
        return None
    ids = set(out["bz"])
    core = [c for c in cand.get("core", []) if c["id"] in ids] or [{"id": i} for i in sorted(ids)]
    return {**cand, **out, "core": core}


def _run_in_deck(base, rules, cand: dict, deck: list[str], **kw) -> dict:
    fitted = fit_board(cand, deck)
    if fitted is None:   # デッキに収まらない盤面（山札切れ・生成物だけの盤面）は候補にしない
        return {"id": cand.get("id"), "stage": "none", "note": "盤面がデッキに収まらない"}
    r = base(rules, {**fitted, "deck": list(deck)}, **kw)
    if isinstance(r, dict):
        r.setdefault("core_ids", sorted({c["id"] for c in fitted.get("core", [])}))   # 候補の中核札(採否で中核を増やした案を作る材料)
    return r


def boost_core(deck: list[str], core_ids, limit: int = 4) -> list[str]:
    """中核札を最大 limit 枚まで増やした案(同名の中核以外で最も枚数の少ない札の1枚と入れ替え)。attack 型など M を経由しない候補を、元デッキの基準線と比べる材料。
    増やせない(既に limit 枚・入れ替える札が無い)なら元のまま。"""
    from collections import Counter
    out, cnt = list(deck), Counter(deck)
    core = set(core_ids)
    for c in sorted(core):
        while cnt[c] < limit:
            pool = [x for x in cnt if x not in core and cnt[x] > 0]
            if not pool:
                break
            d = min(pool, key=lambda x: (cnt[x], x))
            out.remove(d)
            out.append(c)
            cnt[d] -= 1
            cnt[c] += 1
            if cnt[d] == 0:
                del cnt[d]
    return out


def adopt_by_kill(rules, deck: list[str], rep: dict, cfg: dict, *, root: Path = REPO, measure=None) -> dict:
    """候補の採否を、ループ証明書ではなく通しキル率(開幕から同じ局で自分の4T以内に勝つ率)で決める(2026-12-15)。
    証明書が通った候補(certified/registered)は、その入口の M を経由した通しキル率を、デッキ単位の「M を経由しない勝ち」(attack 型を含む)と並べて測る。
    採用(adopted)は、M 経由が adopt_min_kill 局以上で勝った時(既定 16局中2局＝約12%。M を経由しない勝ちはデッキ単位の基準線 win として並記するだけ)。証明書は採否ではなく手順の再生(finish=script)の材料。戻り: {adopted, via, m: 要約, win: 要約}。"""
    from ..eval.api import KillSettings, measure_kill_with
    measure = measure or measure_kill_with
    n, seeds = cfg.get("adopt_games", 8), range(100, 100 + cfg.get("adopt_games", 8))
    out: dict = {"adopted": False, "via": None, "m": None, "win": None}
    ent = root / "data/loops/entry/auto" / f"{rep.get('id')}.json"
    st = dict(max_own_turn=4, width=cfg.get("adopt_width", 100), workers=cfg.get("killrate_workers"))
    if ent.exists() and rep.get("stage") in ("certified", "registered"):
        k, _ = measure(rules, deck, [f"auto/{rep['id']}"], seeds, KillSettings(finish=("script", "direct"), **st))
        out["m"] = k.brief()
    key = ("win", tuple(sorted(deck)), n, st["width"])   # M を経由しない勝ち(殴り型を含む)はデッキ単位の基準線で候補に依らない。採否には使わず、デッキごとに1回だけ測って並記する(実測 2026-12-15: 候補ごとの採否に使うと同じデッキの候補が全部採用になった)
    cache = cfg.setdefault("_win_cache", {})
    if key not in cache:
        k, _ = measure(rules, deck, [], seeds, KillSettings(target="win", **st))
        cache[key] = k.brief()
    out["win"] = cache[key]
    if out["m"] and out["m"]["kill"] >= cfg.get("adopt_min_kill", 2):
        out.update(adopted=True, via="m")
    cdeck = rep.get("deck")   # M を経由しない(attack 型)候補: 候補を入れたデッキの勝ちが、元デッキの基準線より adopt_win_margin 局以上多ければ採用(元と同じデッキでは差が出ないので、候補のデッキが別の時だけ)
    if not out["adopted"] and cdeck and sorted(cdeck) != sorted(deck):
        k, _ = measure(rules, list(cdeck), [], seeds, KillSettings(target="win", **st))
        out["win_cand"] = k.brief()
        if k.kill - out["win"]["kill"] >= cfg.get("adopt_win_margin", 3):
            out.update(adopted=True, via="win")
    out["adopted_cheat"] = out["adopted"]
    if cfg.get("adopt_fair") and ent.exists() and rep.get("stage") in ("certified", "registered"):   # 山札を見ない(公平)水準の採否も同じ入口で測り、2基準の違いを残す(M を経由しない勝ちは公平では測れない)
        k, _ = measure(rules, deck, [f"auto/{rep['id']}"], seeds, KillSettings(**st).fair())
        out["fair"] = {"n": k.n, "reach": k.reach, "kill": k.kill, "kill_rate": k.kill_rate}
    out["adopted_fair"] = bool(out.get("fair") and out["fair"]["kill"] >= cfg.get("adopt_min_kill_fair", 1))
    basis = cfg.get("adopt_basis", "cheat")   # 最終の採否に使う基準: cheat(山札可視) / fair(公平) / both(両方満たす) / either(どちらか)
    out["adopt_basis"] = basis
    out["adopted"] = {"cheat": out["adopted_cheat"], "fair": out["adopted_fair"], "both": out["adopted_cheat"] and out["adopted_fair"], "either": out["adopted_cheat"] or out["adopted_fair"]}[basis]
    return out


def play_one(rules, deck, opp, seed: int, *, seen: set, cfg: dict, path=registry.PATH, run=None) -> dict:
    policy = pick_policy(cfg, seed)
    w = LW.GameWatcher()
    res = play_game_watched(rules, deck, opp, seed, policy, w, cfg)
    if run is None:
        from .pipeline import run_candidate as run
    base = run
    run = lambda r, c, **k: _run_in_deck(base, r, c, deck, **k)   # 盤面の札は対局のデッキから配る（中核4枚ずつのデッキでは足りない）
    out = LW.watch_game(rules, w, res, run=run, tail=cfg["tail"], path=path, seen=seen)
    reg = registry.load(path)
    in_registry = {row["id"] for k in ("entries", "rejected") for row in reg[k]}   # 登録簿に行がある候補のファイルは消さない（再発見で段が none の時に、入口が欠落する原因だった）
    for r in out["reports"]:   # 回帰が無かった候補の入口・デッキは残さない（候補ごとに書かれるため溜まる）
        if r.get("stage") == "none" and str(r.get("id", "")).startswith("lw-") and r["id"] not in in_registry:
            for f in (REPO / "data/loops/entry/auto" / f"{r['id']}.json", REPO / "data/decks/auto" / f"{r['id']}.yaml"):
                f.unlink(missing_ok=True)
    reports = [{"id": r.get("id"), "stage": r.get("stage")} for r in out["reports"]]
    if cfg.get("adopt_by_kill") and reports:   # 採否は通しキル率で(証明書は材料)。失敗しても発見は止めない
        for rp, r in zip(reports, out["reports"]):
            try:
                r = {**r, "deck": boost_core(deck, r.get("core_ids") or [])}   # 中核を増やした案を attack 型の比較用に持たせる
                rp["adoption"] = adopt_by_kill(rules, deck, r, cfg)
            except Exception as ex:
                rp["adoption"] = {"adopted": False, "error": f"{type(ex).__name__}: {ex}"}
    return {"seed": seed, "policy": policy, "result": res and {k: res.get(k) for k in ("winner", "reason", "turn")}, "signals": out["signals"],
            "stages": dict(out["stages"]), "skipped": [s["why"] for s in out["skipped"]], "reports": reports}


def regression_check(rules, path=registry.PATH, root: Path = REPO) -> dict:
    """登録簿の証明書つきの入口を再生し、段1（ループ成立）が今のエンジンでも保たれているか確かめる。新規発見には数えない。
    戻り: {id: {ok, laps, detail}}。証明書の無い項目は {skipped: "no_certificate"}。"""
    from ..base.loopspec import LoopSpec
    from ..eval import verify as V
    out = {}
    for e in registry.entries(path):
        cert, entry = e.get("certificate"), e.get("entry")
        if not (cert and entry):
            out[e["id"]] = {"skipped": "no_certificate"}
            continue
        try:
            ls = LoopSpec.from_json((root / entry).read_text(encoding="utf-8"))
            m: dict = {}
            ok = V._check_cert(rules, ls, cert, m)
            out[e["id"]] = {"ok": bool(ok), "detail": m["stage1_cert"]["detail"][:40]}
        except Exception as ex:   # 1件の失敗で止めない
            out[e["id"]] = {"ok": False, "detail": f"{type(ex).__name__}: {ex}"}
    return out


def run_killrate_for(rules, cfg: dict, *, path=registry.PATH, log=print, clock=time.time, measure=None) -> dict:
    """設定のデッキ × 登録簿の入口 の3〜4Tキル率。登録簿に入口が増えれば自動で対象になる。"""
    from . import killrate as KR
    auto = KR.auto_entries(path)   # 登録簿の entries＋証明書つき rejected から自動で拾う。手書きの候補（killrate_candidates）の入口も加える
    cands = cfg.get("killrate_candidates") or {}
    entries = sorted(set(auto) | set(cands))
    decks = {}
    for ref in (cfg.get("killrate_decks") or cfg["decks"]):   # 日次のキル率の対象はユーザー指定の3デッキに固定(2026-12-15 koba: saga_user_v1 / jashin_abyss_user1 / jashin_abyss_user2)
        try:
            decks[ref] = load_deck(ref)
        except Exception:
            continue
    res = _run_killrate(rules, cfg, entries, decks, auto, cands, log=log, clock=clock, measure=measure)
    if isinstance(res, dict):
        res["attack"] = attack_rows(path)   # 攻撃型（Mを経由しない直接探索）の登録時の通しの4Tキル率。入口型と同じ目標15%で並べる
    return res


def attack_rows(path=registry.PATH) -> list[dict]:
    """登録簿の攻撃型(types に attack)の行ごとの通しキル率（登録時の測定値）。登録簿に行が増えれば自動で対象になる。"""
    out = []
    for kind in ("entries", "rejected"):
        for r in registry.load(path)[kind]:
            a = (r.get("measured") or {}).get("attack")
            if "attack" in (r.get("types") or []) and a:
                out.append({"id": r["id"], "deck": r.get("setup"), "kill": a["kill"], "n": a["n"], "kill_rate": a["kill_rate"], "kill_ci": a["kill_ci"],
                            "meets_target": a["kill_rate"] >= KILL_TARGET, "registered": kind == "entries"})
    return sorted(out, key=lambda x: -x["kill_rate"])


def _run_killrate(rules, cfg: dict, entries, decks, auto, cands, *, log=print, clock=time.time, measure=None):
    from . import killrate as KR
    if cfg.get("killrate_through", True):   # 既定: 開幕から同じ局の通しキル率（相手段階1・自分の4T）。False で従来の到達×勝ち切り
        return KR.run_through(rules, entries, decks, certs=auto, games=cfg.get("killrate_games", 24), seed=cfg.get("killrate_seed", 1), seconds=cfg.get("killrate_seconds", 1200),
                              max_turn=4, opp_level=1, info=cfg.get("killrate_info", "cheat"), width=cfg.get("killrate_width", 300), workers=cfg.get("killrate_workers"),
                              log=log, clock=clock, measure=measure, replace=entry_replace())
    return KR.run_killrate(rules, entries, decks, cands=cands, certs=auto, max_search=cfg.get("killrate_max_search", 2), max_pairs=cfg.get("killrate_max_pairs"), games=cfg.get("killrate_games", 24), seed=cfg["seed"], seconds=cfg.get("killrate_seconds", 1200),
                           max_turn=4, log=log, clock=clock, measure=measure, state_path=cfg.get("killrate_state"), replace=entry_replace())


def finish_rates(killrate: dict | None) -> dict:
    """killrate の結果から入口ごとのMからの勝ち切り率(finish_within、組ごとの最大)を取る。手順実行はデッキに依らないので、どの組でも同じ値。"""
    out: dict = {}
    for r in (killrate or {}).get("rows", []):
        if "finish_within" in r:
            out[r["entry"]] = max(out.get(r["entry"], 0.0), float(r["finish_within"]))
    return out


def run_rebuild_for(rules, cfg: dict, *, path=registry.PATH, log=print, killrate: dict | None = None, left=None) -> dict:
    from . import rebuild as RB
    entries = sorted({n for e in registry.entries(path) if (n := registry.entry_name(e)) and not registry.is_legacy_entry(n)})
    decks = {}
    for ref in cfg["decks"]:
        try:
            decks[Path(ref).stem] = load_deck(ref)
        except Exception:
            continue
    return RB.run_rebuild(rules, entries, decks, log=log, measure_games=cfg.get("rebuild_measure_games", 0), finish=finish_rates(killrate), left=left)


def run_rebuild_through_for(rules, cfg: dict, *, path=registry.PATH, log=print, killrate: dict | None = None) -> dict:
    """通しキル率が目標未満のデッキ(日次の killrate の行)を、通しキル率で組み直す(rebuild_through)。入口は行の入口、証明書は登録簿から。結果は {デッキ: 報告の辞書}。
    cfg の rebuild_through_decks が空でなければ、その数だけ(既定1)を、キル率の低い順に回す。"""
    from . import killrate as KR
    from .rebuild_through import RebuildSpec, rebuild_through
    certs = KR.replace_certs(KR.auto_entries(path), entry_replace())
    rows = [r for r in (killrate or {}).get("rows", []) if "kill_estimate" in r and not r.get("meets_target")]
    rows.sort(key=lambda r: r["kill_estimate"])
    out = {}
    spec = RebuildSpec(tag="daily", confirm_n=cfg.get("rebuild_through_n", 60), screen_n=cfg.get("rebuild_through_screen_n", 24), workers=cfg.get("killrate_workers"))
    for r in rows[: cfg.get("rebuild_through_decks", 1)]:
        try:
            out[r["deck"]] = rebuild_through(rules, load_deck(r["deck"]), [e for e in r["entry"].split(",") if e], certs=certs, spec=spec, log=log).as_dict()
        except Exception as ex:   # 1件の失敗で止めない
            out[r["deck"]] = {"error": f"{type(ex).__name__}: {ex}"}
    return out


def run_autodeck_through_for(rules, cfg: dict, adopted: list[str], *, path=registry.PATH, out_dir: Path = OUT, deck_dir: Path | None = None, log=print, clock=time.time) -> dict:
    """発見→デッキ生成: 今日採用された入口（adopt_by_kill）と、まだ案の無い登録済み入口から、候補デッキを通しキル率で組み、data/decks/auto/through_* に残す。
    1日 autodeck_groups 組・autodeck_seconds 秒まで。時間切れは状態(キャッシュ)に残り、翌日の実行が続きから回す。"""
    import json as _json
    from . import autodeck_through as AT
    from . import killrate as KR
    deck_dir = deck_dir or REPO / "data/decks/auto"
    certs = {k: v for k, v in KR.auto_entries(path).items() if v}
    rows_p = out_dir / "autodeck_rows.json"
    rows = _json.loads(rows_p.read_text(encoding="utf-8")) if rows_p.exists() else []
    cache = AT.Cache(out_dir / "autodeck_cache.json", time.time() + cfg.get("autodeck_seconds", 600))
    res: dict = {"groups": [], "partial": False, "compare": []}
    for obj in cfg.get("autodeck_objectives", ["cheat", "fair"]):   # 山登りの採否基準ごと(山札可視 / 公平)に同じ入口で案を作り、最終の公平の通しキル率を比べる
        spec = AT.DeckSpec(workers=cfg.get("killrate_workers"), confirm_n=cfg.get("autodeck_confirm_n", 60), objective=obj)
        for g in AT.pending_groups(list(certs) or list(KR.auto_entries(path)), deck_dir, rows, first=adopted, limit=cfg.get("autodeck_groups", 1), objective=obj):
            try:
                row = AT.run_group(rules, g, spec, cache, certs=certs, log=log)
            except AT.TimeUp:
                res["partial"] = True
                break
            except Exception as ex:   # 1組の失敗で止めない
                res["groups"].append({"entries": g, "objective": obj, "error": f"{type(ex).__name__}: {ex}"})
                continue
            if row:
                AT.save_row(row, deck_dir)
                rows.append(row)
                out_dir.mkdir(parents=True, exist_ok=True)
                rows_p.write_text(_json.dumps(rows, ensure_ascii=False), encoding="utf-8")
                res["groups"].append({"entries": g, "objective": obj, "design": row["design"], "kill": row["cheat"]["kill"], "n": row["cheat"]["n"]})
        if res["partial"]:
            break
    res["compare"] = AT.compare_objectives(rows)
    return res


ROTATE_LINES = 1000   # 追記ログ(killrate_runs / hunt_runs)の行数上限


def daily_killrate(summary: dict) -> dict:
    """毎日残す小さな記録: 日付・目標・最良・組ごとの3〜4Tキル率。履歴は killrate_daily.jsonl に1日1行で溜める。"""
    k = summary.get("killrate") or {}
    pairs = {f"{r['entry']}|{r['deck']}": r["kill_estimate"] for r in k.get("rows", []) if "kill_estimate" in r}
    return {"date": summary["time"][:10], "head": summary["head"], "target": k.get("target"), "measured": k.get("measured"), "errors": k.get("errors"),
            "best": k.get("best"), "meets_target": k.get("meets_target"), "pairs": pairs, "seconds": k.get("seconds")}


def run_hunt(rules, cfg: dict, *, out_dir: Path = OUT, path=registry.PATH, run=None, log=print, clock=time.time) -> dict:
    """設定の全デッキを予算内で回し、記録を書く。戻り: 要約。"""
    t0, seen, stages, skipped = clock(), set(), Counter(), Counter()
    regression = regression_check(rules, path) if cfg.get("regression") else {}
    rows, games = [], 0
    over = False
    for ref in cfg["decks"]:
        if over:
            break
        deck = load_deck(ref)
        for i in range(cfg["games_per_deck"]):
            if clock() - t0 > cfg["seconds"]:
                over = True   # 外側のデッキ巡回も止める
                break
            seed = cfg["seed"] * 100003 + i
            try:
                g = play_one(rules, deck, deck, seed, seen=seen, cfg=cfg, path=path, run=run)
            except Exception as ex:   # 1局の失敗で全体を止めない（記録して続ける）
                g = {"seed": seed, "error": f"{type(ex).__name__}: {ex}"}
            g["deck"] = ref
            rows.append(g)
            games += 1
            stages.update(g.get("stages", {}))
            skipped.update(g.get("skipped", []))
            log(f"{ref} seed={seed} {g.get('result')} {g.get('stages') or g.get('error', '')}")
    summary = {"time": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "head": _head(), "games": games, "errors": sum("error" in r for r in rows),
               "regression": regression, "regression_failed": [k for k, v in regression.items() if v.get("ok") is False],
               "stages": dict(stages), "skipped": dict(skipped), "registered": [x["id"] for r in rows for x in r.get("reports", []) if x["stage"] == "registered"],
               "adopted": [x["id"] for r in rows for x in r.get("reports", []) if (x.get("adoption") or {}).get("adopted")],
               "adopted_by_basis": {b: [x["id"] for r in rows for x in r.get("reports", []) if (x.get("adoption") or {}).get(f"adopted_{b}")] for b in ("cheat", "fair")},
               "certified": [x["id"] for r in rows for x in r.get("reports", []) if x["stage"] == "certified"],
               "seconds": round(clock() - t0, 1), "config": {k: cfg[k] for k in DEFAULTS if k in cfg}}
    def left() -> float:   # 全体の上限(total_seconds)までの残り。各段はこれと自分の予算の小さい方で動く
        return cfg.get("total_seconds", 1500) - (clock() - t0)
    cfg = dict(cfg)
    cfg.setdefault("killrate_state", str(out_dir / "killrate_state.json"))   # 日をまたいでも同じ設定・同じ日のシードなら続きから
    summary["partial_phases"] = []
    out_dir.mkdir(parents=True, exist_ok=True)   # 途中で止まっても結果が残るよう、ゲーム段の直後にも書く
    (out_dir / "hunt_latest.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    if cfg.get("certgap") and left() <= 0:
        summary["partial_phases"].append("certgap")
        cfg["certgap"] = False
    if cfg.get("killrate") and left() <= 0:
        summary["partial_phases"].append("killrate")
        cfg["killrate"] = False
    if cfg.get("rebuild") and left() <= 0:
        summary["partial_phases"].append("rebuild")
        cfg["rebuild"] = False
    if cfg.get("killrate") and left() > 0:   # 登録済みの入口×デッキの3〜4Tキル率（計画→到達→手順実行）を測り、目標15%と比べる
        cfg["killrate_seconds"] = min(cfg.get("killrate_seconds", 1200), max(left(), 1))
        summary["killrate"] = run_killrate_for(rules, cfg, path=path, log=log, clock=clock)
        out_dir.mkdir(parents=True, exist_ok=True)
        append_jsonl(out_dir / "killrate_runs.jsonl", [{"head": summary["head"], **summary["killrate"]}])
        append_jsonl(out_dir / "killrate_daily.jsonl", [daily_killrate(summary)])
        (out_dir / "hunt_latest.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")   # 後段が時間切れで止まっても数字は残す
    if cfg.get("certgap"):   # 証明書の無い入口へ自動で証明書を作る（done は飛ばし、作れなかった分を毎日少しずつ続ける。certgap.fill）
        from . import certgap as CG
        summary["certgap"] = {k: v.get("status") for k, v in CG.fill(seconds=min(cfg["certgap_seconds"], left()), item_seconds=cfg["certgap_item_seconds"], retry=True).items()}
    if cfg.get("rebuild") and left() > 0:   # 届かない組(4T到達の上限が目標未満)を判定し、デッキを組み直す(新デッキは data/decks/auto/rebuilt_*)
        summary["rebuild"] = run_rebuild_for(rules, cfg, path=path, log=log, killrate=summary.get("killrate"), left=left)
    if cfg.get("rebuild_through") and left() > 0:   # 目標未満の組を通しキル率で組み直す(既定は切。重い)
        summary["rebuild_through"] = run_rebuild_through_for(rules, cfg, path=path, log=log, killrate=summary.get("killrate"))
    if cfg.get("autodeck_through") and left() > 0:   # 発見(採用された入口)から新規デッキを自動生成し、通しキル率で入れ替え探索する(1日少しずつ)
        adopted = [f"auto/{rp['id']}" for r in rows for rp in r.get("reports", []) if (rp.get("adoption") or {}).get("adopted")]
        cfg["autodeck_seconds"] = min(cfg.get("autodeck_seconds", 600), max(left(), 1))
        try:
            summary["autodeck_through"] = run_autodeck_through_for(rules, cfg, adopted, path=path, out_dir=out_dir, log=log, clock=clock)
            append_jsonl(out_dir / "autodeck_daily.jsonl", [{"date": summary["time"][:10], "head": summary["head"], "compare": summary["autodeck_through"].get("compare"),
                                                           "adopted_by_basis": summary.get("adopted_by_basis")}])   # 山札可視/公平の採否の違いを毎日1行
        except Exception as ex:
            summary["autodeck_through"] = {"error": f"{type(ex).__name__}: {ex}"}
    out_dir.mkdir(parents=True, exist_ok=True)
    append_jsonl(out_dir / "hunt_runs.jsonl", [{"head": summary["head"], "time": summary["time"], **r} for r in rows])
    from ..base import retention
    for nm in ("killrate_runs.jsonl", "hunt_runs.jsonl"):   # 追記だけのログは上限を超えたら古い行を gz に退避
        retention.rotate_jsonl(out_dir / nm, max_lines=ROTATE_LINES)
    (out_dir / "hunt_latest.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    return summary
