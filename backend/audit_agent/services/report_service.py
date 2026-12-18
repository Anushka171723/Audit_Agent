"""Consolidated exception report (CSV)."""
from __future__ import annotations

import csv
import io

COLUMNS = ["invoice_id", "source_file", "invoice_no", "vendor", "date", "total", "audit_status",
           "risk_score", "review_status", "rules_fired", "issues", "duplicate_of", "is_sample", "error"]


def _safe(value: object) -> str:
    """Neutralise spreadsheet formula injection (=, +, -, @ at the start of a cell)."""
    text = "" if value is None else str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


def exceptions_csv(invoices: list[dict], errors: list[dict] | None = None) -> str:
    """One row per non-passed invoice, plus one row per file that could not be processed."""
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(COLUMNS)
    for doc in invoices:
        if doc.get("audit_status") == "passed":
            continue
        issues = doc.get("issues", [])
        writer.writerow([_safe(v) for v in [
            doc["_id"], doc.get("source_filename", ""), doc.get("invoice_no", ""), doc.get("vendor", ""),
            doc.get("date", ""), doc.get("total", ""), doc.get("audit_status", ""), doc.get("risk_score", ""),
            doc.get("review_status", ""),
            ";".join(sorted({i.get("rule", "") for i in issues})),
            " | ".join(f"[{i.get('severity', '').upper()}] {i.get('rule', '')}: {i.get('message', '')}" for i in issues),
            (doc.get("duplicate_of") or {}).get("invoice_no", ""), "yes" if doc.get("is_sample") else "no", "",
        ]])
    for err in errors or []:
        writer.writerow([_safe(v) for v in ["", err.get("filename", ""), "", "", "", "", "error", "", "", "", "", "", "", err.get("error", "")]])
    return buf.getvalue()
