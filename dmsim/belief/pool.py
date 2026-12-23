"""残り札の分布 Pool（E3、docs/hidden-info-design.md §2）と、それを使う決定化。

viewer から見えない札 = 山札・盾（両者）と相手の手札。ただし known（効果で公開・確認済みの cid）と表向きの札は見える。
見えない位置どうしは、位置が分かるまで交換可能なので、持ち主ごとに1つの多重集合（comp）で持つ。
自分の山札と盾は「デッキリスト − 見えた札」で正確に決まる。相手は今は相手の真のデッキの多重集合（FAIR = 相手のデッキリスト既知）。

Pool は観測だけで決まる: 見えない位置（slots）と中身の多重集合（comp、種類順）だけを持ち、真の並びは持たない。
したがって同じ観測・同じ seed なら、決定化（sample）の結果も一致する（tests/test_info_guard.py）。"""
from __future__ import annotations

import random
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from math import comb

HIDDEN_ZONES = ("deck", "shield")   # 手札は相手のものだけ（viewer 自身の手札は見える）


def known_from_pub(s, viewer: int) -> set[int]:
    """公開イベント記録（s.pub、Engine.note_public）から、viewer が中身を知っている札の cid を求める。
    reveal/face_up は全員、look は viewers に含まれる場合のみ。札が動いて gen が変わった場合は無効
    （シャッフルで山札の位置知識は失われるが、中身を見たこと自体は cid 単位で残る）。"""
    out: set[int] = set()
    for r in getattr(s, "pub", []):
        if r.get("kind") not in ("reveal", "look", "face_up") or "cid" not in r:
            continue
        if viewer not in r.get("viewers", []):
            continue
        if s.cards[r["cid"]].gen == r["gen"]:
            out.add(r["cid"])
    return out


def offered_cids(s, viewer: int) -> set[int]:
    """viewer がいま答える決定の選択肢に、名前つきで出ている札の cid（「山札の上から5枚を見て1枚選ぶ」等で見ている札）。
    エンジンは見えない札の名前を "?" にするので、名前があるものは viewer に見えている。"""
    d = getattr(s, "waiting", None)
    if not d or d.get("player") != viewer:
        return set()
    return {o["cid"] for o in d.get("options", ()) if o.get("cid") is not None and o.get("name") not in (None, "?")}


def hidden_cids(s, viewer: int, known: Iterable[int] = ()) -> dict[int, list[int]]:
    """持ち主 -> 見えない位置の cid 一覧（ゾーン順・先頭が上）。known に加え、s.pub 由来の既知と、いま選択肢に見えている札も除く。
    見えている札まで並べ直すと、仮の局面では選んだ札が別の札に化け、どの札を選ぶかを比べられない。"""
    kn = set(known) | known_from_pub(s, viewer) | offered_cids(s, viewer)
    out: dict[int, list[int]] = {0: [], 1: []}
    for owner in (0, 1):
        zones = list(HIDDEN_ZONES) + (["hand"] if owner != viewer else [])
        for z in zones:
            for cid in s.zones[z][owner]:
                c = s.cards[cid]
                if cid in kn or c.face_up:
                    continue
                out[owner].append(cid)
    return out


@dataclass(frozen=True)
class Pool:
    """ある持ち主の見えない札の分布。slots = 見えない位置の cid（ゾーン順）、comp = 中身の多重集合（(defn, 枚数) の種類順）。
    位置の区別はしない（どの見えない位置にも同じ確率でどの札も入りうる）。"""
    owner: int
    slots: tuple[int, ...]
    comp: tuple[tuple[str, int], ...]

    @property
    def n(self) -> int:
        return len(self.slots)

    def counts(self) -> Counter:
        return Counter(dict(self.comp))

    def draw_dist(self) -> list[tuple[str, float]]:
        """次に引く・めくる1枚の種類ごとの確率（同じ種類はまとめる）。期待値ノードの分岐に使う。"""
        n = self.n
        return [(d, k / n) for d, k in self.comp] if n else []

    def prob_at_least(self, match: Iterable[str], k: int, m: int = 1) -> float:
        """見えない札から k 枚を見た時、match（defn の集合）に当たる札が m 枚以上ある確率（超幾何）。"""
        ms = set(match)
        n, good = self.n, sum(c for d, c in self.comp if d in ms)
        k = min(k, n)
        if k <= 0 or n == 0:
            return 1.0 if m <= 0 else 0.0
        tot = comb(n, k)
        return sum(comb(good, i) * comb(n - good, k - i) for i in range(m, min(good, k) + 1)) / tot

    def sample(self, rnd: random.Random) -> list[tuple[int, str]]:
        """1つの具体的な並び [(cid, defn)] を返す（決定化）。種類順に並べてから混ぜるので、結果は観測と rnd だけで決まる。"""
        bag = [d for d, k in self.comp for _ in range(k)]
        rnd.shuffle(bag)
        return list(zip(self.slots, bag))


def pools(s, viewer: int, known: Iterable[int] = ()) -> dict[int, Pool]:
    """持ち主 -> Pool。"""
    out = {}
    for owner, cids in hidden_cids(s, viewer, known).items():
        comp = Counter(s.cards[c].defn for c in cids)
        out[owner] = Pool(owner, tuple(cids), tuple(sorted(comp.items())))
    return out


def determinize(s, viewer: int, seed: int, known: Iterable[int] = ()):
    """s の複製を返す。見えない位置の中身を、持ち主ごとに Pool から並べ直す。
    乱数は state.rng ではなく seed から作る（真の乱数状態も観測外なので、複製側も seed で振り直す）。
    書き込みは mut_card を通す（copy-on-write の clone はカードを共有するので、直接書くと元の真の局面まで書き換わる。
    2026-12-16 まで、決定化が真の局面の見えない札を書き換えていた＝公平探索が自分の計画した世界をそのまま現実にしていた）。"""
    n = s.clone()
    rnd = random.Random(seed)
    for owner, pool in pools(n, viewer, known).items():
        for cid, defn in pool.sample(rnd):
            n.mut_card(cid).defn = defn
    n.rng = rnd.getrandbits(64)
    return n
