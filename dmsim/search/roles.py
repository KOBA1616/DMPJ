"""選択肢の key を「役割」で当てはめる共通の仕組み（S3、2026-12-04）。札の区別をどこまで畳むかの、最も粗い段階（role）。

key は ":" と "," で区切った部品の並びで、札の ID にあたる部品だけを役割に置き換える:
keep（必ず同じ札でなければならない札。中核・必要部品）はそのまま、それ以外の札は役割 "*"（どれでもよい札）。
手順実行器（eval/executor）と、証明書の再生（compose.replay の roles=）が同じ当てはめを使う。
畳み（resolution.py の count/type/effect/name 段階）は札の区別を段階的に粗くする別の軸で、role はそれらより粗い。
"""
from __future__ import annotations


def norm(key: str, keep: set, idset: set) -> tuple:
    """key の札 ID の部品のうち keep に無いものを "*" に置き換えた、役割での key。"""
    def is_id(t: str) -> bool:
        return t in idset or (len(t) == 4 and t[0] == "T" and t[1:].isdigit())   # T001 などのトークン（filler）も札
    return tuple("*" if (is_id(t) and t not in keep) else t for t in key.replace(",", ":").split(":"))


def pick(want: list, have: list, keep: set, idset: set) -> list | None:
    """台本の手 want（key の列）を今の選択肢 have に当てはめた選択肢の位置。まず同じ key、無ければ役割が同じ選択肢。
    1つでも当てはまらなければ None。"""
    used, out = set(), []
    for w in want:
        j = next((j for j, h in enumerate(have) if h == w and j not in used), None)
        if j is None:
            nw = norm(w, keep, idset)
            j = next((j for j, h in enumerate(have) if j not in used and norm(h, keep, idset) == nw), None)
        if j is None:
            return None
        used.add(j)
        out.append(j)
    return out
