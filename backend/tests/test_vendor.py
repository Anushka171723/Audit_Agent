import pytest

from audit_agent.rules.vendor import (
    AMOUNT_ANOMALY_MULTIPLIER, FIRST_TIME_VENDOR_THRESHOLD, evaluate_vendor_rules, vendor_profile,
)
from tests.factories import VALID_GSTIN, clean_invoice
from tests.test_api_basic import upload


def hist(*totals, gstin=VALID_GSTIN):
    return [{"total": t, "gstin": gstin} for t in totals]


def rules(current, history):
    return {i["rule"]: i for i in evaluate_vendor_rules(current, history)}


# ------------------------------------------------------------------ amount anomaly
def test_amount_over_3x_median_is_flagged():
    r = rules({"vendor": "V", "total": 3001, "gstin": VALID_GSTIN}, hist(1000, 1000, 1000))
    assert r["VENDOR_AMOUNT_ANOMALY"]["severity"] == "medium"
    assert "3.0x" in r["VENDOR_AMOUNT_ANOMALY"]["message"]


def test_exactly_3x_median_is_not_flagged():
    assert "VENDOR_AMOUNT_ANOMALY" not in rules({"vendor": "V", "total": 3000, "gstin": VALID_GSTIN}, hist(1000, 1000, 1000))


def test_median_not_mean_is_the_baseline():
    # mean would be 2800 (limit 8400) but median is 1000 (limit 3000): one past outlier must not hide a new one
    assert "VENDOR_AMOUNT_ANOMALY" in rules({"vendor": "V", "total": 5000, "gstin": VALID_GSTIN}, hist(1000, 1000, 1000, 1000, 10000))


def test_needs_at_least_three_prior_invoices_for_a_baseline():
    assert "VENDOR_AMOUNT_ANOMALY" not in rules({"vendor": "V", "total": 99999, "gstin": VALID_GSTIN}, hist(1000, 1000))


def test_zero_total_history_is_ignored():
    assert "VENDOR_AMOUNT_ANOMALY" not in rules({"vendor": "V", "total": 5000, "gstin": VALID_GSTIN}, hist(0, 0, 0, 0))


# ------------------------------------------------------------------ first-time vendor
def test_first_time_vendor_above_threshold_is_flagged():
    r = rules({"vendor": "New Co", "total": FIRST_TIME_VENDOR_THRESHOLD + 1}, [])
    assert "VENDOR_FIRST_TIME_HIGH_VALUE" in r


def test_first_time_vendor_at_or_below_threshold_is_fine():
    assert not rules({"vendor": "New Co", "total": FIRST_TIME_VENDOR_THRESHOLD}, [])


def test_known_vendor_is_not_first_time():
    assert "VENDOR_FIRST_TIME_HIGH_VALUE" not in rules({"vendor": "V", "total": 10**6, "gstin": VALID_GSTIN}, hist(1000))


def test_no_vendor_name_means_no_vendor_rules():
    assert evaluate_vendor_rules({"vendor": "", "total": 10**7}, []) == []


# ------------------------------------------------------------------ GSTIN change
def test_new_gstin_for_known_vendor_is_flagged_high():
    r = rules({"vendor": "V", "total": 1000, "gstin": "29AAGCB7383J1Z4"}, hist(1000, gstin=VALID_GSTIN))
    assert r["VENDOR_GSTIN_CHANGED"]["severity"] == "high"
    assert VALID_GSTIN in r["VENDOR_GSTIN_CHANGED"]["message"]


def test_same_gstin_different_case_is_not_a_change():
    assert not rules({"vendor": "V", "total": 1000, "gstin": VALID_GSTIN.lower()}, hist(1000))


def test_missing_gstin_is_not_reported_as_a_change():
    assert "VENDOR_GSTIN_CHANGED" not in rules({"vendor": "V", "total": 1000, "gstin": ""}, hist(1000))


def test_any_previously_seen_gstin_is_accepted():
    history = hist(1000, gstin=VALID_GSTIN) + hist(1000, gstin="29AAGCB7383J1Z4")
    assert "VENDOR_GSTIN_CHANGED" not in rules({"vendor": "V", "total": 1000, "gstin": "29AAGCB7383J1Z4"}, history)


# ------------------------------------------------------------------ profile
def test_vendor_profile_aggregates():
    invoices = [
        {"total": 1000, "gstin": VALID_GSTIN, "date": "2024-01-01", "audit_status": "passed", "issues": []},
        {"total": 3000, "gstin": VALID_GSTIN, "date": "2024-02-01", "audit_status": "warning",
         "issues": [{"rule": "TOTAL_MISMATCH"}, {"rule": "VENDOR_AMOUNT_ANOMALY"}]},
        {"total": 2000, "gstin": "29AAGCB7383J1Z4", "date": "2024-03-01", "audit_status": "failed",
         "issues": [{"rule": "TOTAL_MISMATCH"}]},
    ]
    p = vendor_profile("Acme", invoices)
    assert (p["invoice_count"], p["total_spend"], p["average_amount"], p["median_amount"], p["max_amount"]) == (3, 6000, 2000, 2000, 3000)
    assert p["gstin_count"] == 2 and p["gstin_history"][0]["invoice_count"] == 2
    assert p["past_issues"] == {"TOTAL_MISMATCH": 2, "VENDOR_AMOUNT_ANOMALY": 1}
    assert p["status_counts"] == {"passed": 1, "warning": 1, "failed": 1} and p["anomaly_flags"] == 1


def test_empty_profile_is_safe():
    p = vendor_profile("X", [])
    assert p["invoice_count"] == 0 and p["average_amount"] == 0.0


# ------------------------------------------------------------------ end to end through the API
def vinv(no, total, **kw):
    return clean_invoice(invoice_no=no, amount=float(total), tax=0.0, total=float(total),
                         items=[{"product": f"item-{no}", "quantity": 1, "unit_price": float(total), "amount": float(total)}], **kw)


def test_amount_anomaly_end_to_end_and_profile_endpoint(client):
    for i, t in enumerate([1000, 1100, 900], start=1):
        assert upload(client, vinv(f"H-{i}", t)).json()["audit_status"] == "passed"
    spike = upload(client, vinv("H-4", 9000)).json()
    assert "VENDOR_AMOUNT_ANOMALY" in spike["rules_fired"]
    assert spike["audit_status"] == "warning" and spike["review_status"] == "awaiting_review"

    profile = client.get("/api/vendors/Acme Supplies Pvt Ltd").json()
    assert profile["invoice_count"] == 4 and profile["total_spend"] == 12000.0
    assert profile["past_issues"]["VENDOR_AMOUNT_ANOMALY"] == 1
    vendors = client.get("/api/vendors").json()["items"]
    assert vendors[0]["anomaly_flags"] == 1
    anomalies = client.get("/api/vendors/anomalies").json()
    assert [a["invoice_no"] for a in anomalies["items"]] == ["H-4"]
    assert anomalies["thresholds"]["amount_multiplier"] == AMOUNT_ANOMALY_MULTIPLIER
    assert client.get("/api/vendors/nobody").status_code == 404


def test_gstin_change_end_to_end(client):
    upload(client, vinv("G-1", 1000))
    changed = upload(client, vinv("G-2", 1000, gstin="29AAGCB7383J1Z4")).json()
    assert "VENDOR_GSTIN_CHANGED" in changed["rules_fired"]


def test_first_time_vendor_end_to_end(client):
    big = upload(client, vinv("F-1", 60000, vendor="Brand New Traders")).json()
    assert "VENDOR_FIRST_TIME_HIGH_VALUE" in big["rules_fired"]


def test_rejected_invoices_do_not_poison_the_vendor_baseline(client):
    for i, t in enumerate([1000, 1000, 1000], start=1):
        upload(client, vinv(f"B-{i}", t))
    huge = upload(client, vinv("B-9", 90000)).json()  # anomaly
    client.post(f"/api/invoices/{huge['id']}/review", json={"action": "reject", "note": "typo in total"})
    profile = client.get("/api/vendors/Acme Supplies Pvt Ltd").json()
    assert profile["invoice_count"] == 3 and profile["max_amount"] == 1000


def test_flagged_duplicates_are_not_counted_as_spend():
    invoices = [
        {"total": 1000, "issues": []},
        {"total": 1000, "issues": [{"rule": "DUPLICATE_INVOICE"}]},
    ]
    p = vendor_profile("V", invoices)
    assert p["invoice_count"] == 2 and p["total_spend"] == 1000 and p["average_amount"] == 1000
    assert p["duplicates_excluded_from_spend"] == 1
