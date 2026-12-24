"""Vendor intelligence: anomaly rules against a vendor's own history, and vendor profiles.

All pure functions: the caller supplies the vendor's prior invoices (non-rejected, excluding the
invoice being audited). Thresholds are plain module constants so they are visible and testable.
"""
from __future__ import annotations

from collections import Counter
from statistics import median

from ..extraction.currency import DEFAULT_CURRENCY, currency_of

AMOUNT_ANOMALY_MULTIPLIER = 3.0     # flag when total > 3x the vendor's own median
MIN_HISTORY_FOR_ANOMALY = 3         # a median of 1-2 invoices is not a baseline
FIRST_TIME_VENDOR_THRESHOLD = 50_000  # INR; first invoice from an unknown vendor above this is flagged


def _num(value: object) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _gstin(value: object) -> str:
    return str(value or "").strip().upper()


def evaluate_vendor_rules(current: dict, history: list[dict]) -> list[dict]:
    """Return issue dicts ({field, message, severity, rule}) for the three vendor rules."""
    if not str(current.get("vendor") or "").strip():
        return []
    issues: list[dict] = []
    currency = currency_of(current)
    foreign = currency != DEFAULT_CURRENCY
    total = _num(current.get("total"))
    # An amount is only comparable with amounts in the same currency.
    same = [h for h in history if currency_of(h) == currency]
    totals = [t for t in (_num(h.get("total")) for h in same) if t > 0]

    if len(totals) >= MIN_HISTORY_FOR_ANOMALY and total > 0:
        baseline = median(totals)
        if baseline > 0 and total > AMOUNT_ANOMALY_MULTIPLIER * baseline:
            issues.append({
                "field": "total", "severity": "medium", "rule": "VENDOR_AMOUNT_ANOMALY",
                "message": (f"Total {total:,.2f} is {total / baseline:.1f}x this vendor's median invoice "
                            f"({baseline:,.2f} over {len(totals)} prior invoices); limit is "
                            f"{AMOUNT_ANOMALY_MULTIPLIER:g}x"),
            })

    if not history and total > FIRST_TIME_VENDOR_THRESHOLD and not foreign:  # the threshold is a rupee amount
        issues.append({
            "field": "vendor", "severity": "medium", "rule": "VENDOR_FIRST_TIME_HIGH_VALUE",
            "message": (f"First invoice from this vendor and total {total:,.2f} exceeds the "
                        f"first-time-vendor threshold {FIRST_TIME_VENDOR_THRESHOLD:,.0f}"),
        })

    known = {g for g in (_gstin(h.get("gstin")) for h in history) if g}
    now = _gstin(current.get("gstin"))
    if known and now and now not in known and not foreign:  # GSTINs are an Indian-rupee concept
        issues.append({
            "field": "gstin", "severity": "high", "rule": "VENDOR_GSTIN_CHANGED",
            "message": f"GSTIN {now} differs from the GSTIN(s) previously used by this vendor: {', '.join(sorted(known))}",
        })
    return issues


def vendor_profile(name: str, invoices: list[dict]) -> dict:
    """Summary of a vendor from all of its stored (non-rejected) invoices, oldest first.

    Money is never mixed across currencies: the statistics use the vendor's main currency (the one most of
    its invoices are in, rupees on a tie) and any other currency is listed separately in `other_currencies`.
    """
    # A stored invoice flagged as a duplicate is the same spend counted twice: keep it out of the money.
    is_dup = lambda inv: any(x.get("rule") == "DUPLICATE_INVOICE" for x in inv.get("issues", []))  # noqa: E731
    counted = [i for i in invoices if not is_dup(i)]
    by_currency: Counter = Counter(currency_of(i) for i in counted)
    main = max(by_currency, key=lambda c: (by_currency[c], c == DEFAULT_CURRENCY)) if by_currency else DEFAULT_CURRENCY
    in_main = [i for i in counted if currency_of(i) == main]
    totals = [t for t in (_num(i.get("total")) for i in in_main) if t > 0]
    other: dict[str, dict] = {}
    for inv in counted:
        code = currency_of(inv)
        if code == main:
            continue
        entry = other.setdefault(code, {"currency": code, "invoice_count": 0, "total": 0.0})
        entry["invoice_count"] += 1
        entry["total"] = round(entry["total"] + max(_num(inv.get("total")), 0.0), 2)
    gstins: dict[str, dict] = {}
    for inv in invoices:
        g = _gstin(inv.get("gstin"))
        if not g:
            continue
        seen = str(inv.get("date") or inv.get("created_at") or "")
        entry = gstins.setdefault(g, {"gstin": g, "invoice_count": 0, "first_seen": seen, "last_seen": seen})
        entry["invoice_count"] += 1
        entry["last_seen"] = seen
    rule_counts: Counter = Counter()
    status_counts: Counter = Counter()
    for inv in invoices:
        status_counts[inv.get("audit_status", "")] += 1
        for issue in inv.get("issues", []):
            rule_counts[issue.get("rule", "")] += 1
    vendor_flag_rules = {r for r in rule_counts if r.startswith("VENDOR_")}
    return {
        "vendor": name,
        "invoice_count": len(invoices),
        "duplicates_excluded_from_spend": len(invoices) - len(counted),
        "currency": main,
        "other_currencies": list(other.values()),
        "total_spend": round(sum(totals), 2),
        "average_amount": round(sum(totals) / len(totals), 2) if totals else 0.0,
        "median_amount": round(median(totals), 2) if totals else 0.0,
        "max_amount": max(totals) if totals else 0.0,
        "gstin_history": list(gstins.values()),
        "gstin_count": len(gstins),
        "status_counts": {k: v for k, v in status_counts.items() if k},
        "past_issues": dict(rule_counts.most_common()),
        "anomaly_flags": sum(rule_counts[r] for r in vendor_flag_rules),
    }
