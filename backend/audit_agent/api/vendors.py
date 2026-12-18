from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from ..container import Container
from ..repository import vendor_key
from ..rules.vendor import (
    AMOUNT_ANOMALY_MULTIPLIER, FIRST_TIME_VENDOR_THRESHOLD, MIN_HISTORY_FOR_ANOMALY, vendor_profile,
)
from .deps import get_container
from .views import invoice_summary

router = APIRouter(prefix="/api")

VENDOR_RULES = ["VENDOR_AMOUNT_ANOMALY", "VENDOR_FIRST_TIME_HIGH_VALUE", "VENDOR_GSTIN_CHANGED"]


def _profile(c: Container, key: str) -> dict | None:
    invoices = c.repo.vendor_history(key)
    if not invoices:
        return None
    profile = vendor_profile(invoices[-1].get("vendor") or key, invoices)
    profile["key"] = key
    return profile


@router.get("/vendors")
def list_vendors(c: Container = Depends(get_container)):
    profiles = [p for p in (_profile(c, k) for k in c.repo.all_vendor_keys()) if p]
    profiles.sort(key=lambda p: (-p["anomaly_flags"], -p["total_spend"]))
    return {"items": profiles}


@router.get("/vendors/anomalies")
def vendor_anomalies(c: Container = Depends(get_container)):
    """Invoices on which a vendor-intelligence rule fired, newest first."""
    flagged = []
    for doc in c.repo.list_invoices(limit=200):
        fired = [i for i in doc.get("issues", []) if i.get("rule") in VENDOR_RULES]
        if fired:
            row = invoice_summary(doc)
            row["vendor_flags"] = fired
            flagged.append(row)
    return {
        "items": flagged,
        "thresholds": {"amount_multiplier": AMOUNT_ANOMALY_MULTIPLIER,
                       "min_history": MIN_HISTORY_FOR_ANOMALY,
                       "first_time_vendor_threshold": FIRST_TIME_VENDOR_THRESHOLD},
    }


@router.get("/vendors/{key}")
def get_vendor(key: str, c: Container = Depends(get_container)):
    profile = _profile(c, vendor_key(key))
    if not profile:
        raise HTTPException(404, "Vendor not found")
    profile["invoices"] = [invoice_summary(d) for d in reversed(c.repo.vendor_history(profile["key"]))]
    return profile
