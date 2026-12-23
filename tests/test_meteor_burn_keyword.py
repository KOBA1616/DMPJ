"""meteor_burn キーワードは「離れる時、かわりに下のカードを墓地に置く」置換型だけに付ける（攻撃時型・呪文時型は誘発/置換の abilities で書く）。"""
import re
from pathlib import Path

from tests._conv_cache import all_cards

CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"


def test_meteor_burn_keyword_only_on_leave_replacement_text():
    cards = all_cards(CONV)  # 読み直し回避: _conv_cache（1プロセス1回パース）
    bad = []
    for c in cards:
        if "meteor_burn" not in (c.get("keywords") or []):
            continue
        m = re.search(r"メテオバーン[^\n]*", c.get("text") or "")
        if m and "離れる時" not in m.group(0):
            bad.append(c["id"])
    assert not bad, f"攻撃時型などの札に離脱置換キーワードが付いている: {bad}"
