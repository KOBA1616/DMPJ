"""最小盤面のループ部品を、同じ役割の別の札に替えて回帰が残るかを測る（dmsim/discovery/substitute.py）。
  python tools/substitute.py bz=dm25sd1-001,dm20-013,dm26ex1-018,dm25sd1-003 gy=dm26ex2-pr004 origin=dm25sd1-001"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.pop("DMSIM_SKIP_CONVERTED", None)
from dmsim.base.workspace import load_rules  # noqa: E402
from dmsim.discovery import substitute as S  # noqa: E402

a = dict(x.split("=", 1) for x in sys.argv[1:])
rules = load_rules(only_approved=False)
r = S.try_all(rules, a["bz"].split(","), a["gy"].split(","), a["origin"], log=lambda s: print(s, flush=True))
print(json.dumps(r, ensure_ascii=False))
