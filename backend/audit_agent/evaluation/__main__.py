import json
import sys
from pathlib import Path

from .runner import run_evaluation, to_markdown

report = run_evaluation()
out = Path(__file__).resolve().parent.parent.parent / "eval_results"
out.mkdir(exist_ok=True)
(out / "RESULTS.md").write_text(to_markdown(report), encoding="utf-8")
(out / "results.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print(f"Seeded defects detected: {report['defects_detected']}/{report['defects_total']}")
print(f"Clean invoices correct:  {report['clean_correct']}/{report['clean_total']}")
for g, v in report["groups"].items():
    print(f"  {g}: {v['ok']}/{v['total']}")
for r in report["results"]:
    if not r["ok"]:
        print(f"  MISSED/FP: {r['id']}  expected={r['expected']} fired={r['fired']} status={r['audit_status']}")
sys.exit(0)
