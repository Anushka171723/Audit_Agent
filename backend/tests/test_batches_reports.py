import csv
import io
import json

from tests.factories import clean_invoice, future_date
from tests.test_vendor import vinv


def vbad(no, amount, **overrides):
    """vinv() with fields overridden afterwards (e.g. a wrong total)."""
    inv = vinv(no, amount)
    inv.update(overrides)
    return inv


def files(*invs, names=None):
    names = names or [f"f{i}.png" for i in range(len(invs))]
    return [("files", (n, json.dumps(i).encode(), "image/png")) for n, i in zip(names, invs)]


def rows(text):
    return list(csv.DictReader(io.StringIO(text)))


def test_batch_processes_all_files_in_order_and_summarises(client):
    r = client.post("/api/batches", files=files(vinv("B1", 1000), vbad("B2", 2000, total=1.0), vinv("B3", 3000)))
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["counts"] == {"passed": 2, "warning": 1, "failed": 0, "error": 0}
    assert [i["filename"] for i in b["items"]] == ["f0.png", "f1.png", "f2.png"]
    assert len(b["invoices"]) == 3 and all(i["batch_id"] == b["id"] for i in b["invoices"])
    assert client.get(f"/api/batches/{b['id']}").json()["counts"] == b["counts"]
    assert len(client.get("/api/batches").json()["items"]) == 1
    assert client.get("/api/batches/zzz").status_code == 404


def test_one_bad_file_does_not_sink_the_batch(client):
    bad = ("files", ("evil.exe", b"MZ", "application/octet-stream"))
    r = client.post("/api/batches", files=files(vinv("OK1", 1000)) + [bad])
    b = r.json()
    assert b["counts"]["passed"] == 1 and b["counts"]["error"] == 1
    err = next(i for i in b["items"] if i["error"])
    assert err["filename"] == "evil.exe" and "Unsupported file type" in err["error"]


def test_duplicate_inside_one_batch_is_caught(client):
    b = client.post("/api/batches", files=files(vinv("D1", 1000), vinv("D1", 1000))).json()
    assert b["counts"]["passed"] == 1 and b["counts"]["warning"] == 1


def test_batch_exception_report_lists_only_exceptions_and_errors(client):
    bad = ("files", ("note.txt", b"hi", "text/plain"))
    b = client.post("/api/batches", files=files(vinv("R1", 1000), vbad("R2", 2000, total=5.0, date=future_date())) + [bad]).json()
    resp = client.get(f"/api/batches/{b['id']}/report.csv")
    assert resp.status_code == 200 and resp.headers["content-type"].startswith("text/csv")
    assert "attachment" in resp.headers["content-disposition"]
    data = rows(resp.text)
    assert [r["invoice_no"] for r in data if r["audit_status"] != "error"] == ["R2"]
    r2 = next(r for r in data if r["invoice_no"] == "R2")
    assert {"TOTAL_MISMATCH", "FUTURE_DATE"} <= set(r2["rules_fired"].split(";"))
    assert "[HIGH] TOTAL_MISMATCH" in r2["issues"]
    assert [r["source_file"] for r in data if r["audit_status"] == "error"] == ["note.txt"]


def test_global_report_and_unresolved_filter(client):
    a = client.post("/api/batches", files=files(vbad("G1", 1000, total=1.0), vbad("G2", 2000, total=2.0))).json()
    first = a["invoices"][-1]  # list is newest-first
    client.post(f"/api/invoices/{first['id']}/review", json={"action": "approve", "note": "ok"})
    assert len(rows(client.get("/api/reports/exceptions.csv").text)) == 2
    unresolved = rows(client.get("/api/reports/exceptions.csv?unresolved_only=true").text)
    assert len(unresolved) == 1 and unresolved[0]["review_status"] == "awaiting_review"


def test_csv_neutralises_formula_injection(client):
    b = client.post("/api/batches", files=files(vbad("=HYPERLINK(1)", 1000, total=3.0, vendor="@evil"))).json()
    row = rows(client.get(f"/api/batches/{b['id']}/report.csv").text)[0]
    assert row["invoice_no"].startswith("'=") and row["vendor"].startswith("'@")


def test_empty_report_has_only_a_header(client):
    assert rows(client.get("/api/reports/exceptions.csv").text) == []
    assert client.get("/api/reports/exceptions.csv").text.startswith("invoice_id,")


# ------------------------------------------------------------------ sample mode
def test_samples_describe_then_load_through_the_real_workflow(client):
    d = client.get("/api/samples").json()
    assert d["loaded"] is False and len(d["items"]) == 10 and "synthetic" in d["note"].lower()
    r = client.post("/api/samples/load").json()
    assert r["already_loaded"] is False
    b = r["batch"]
    assert b["counts"] == {"passed": 4, "warning": 5, "failed": 1, "error": 0}
    assert all(i["is_sample"] for i in b["invoices"])
    rules = {i["invoice_no"] + ("*" if "DUPLICATE_INVOICE" in i["rules_fired"] else ""): set(i["rules_fired"]) for i in b["invoices"]}
    assert "VENDOR_AMOUNT_ANOMALY" in rules["SMP-1004"] and "VENDOR_GSTIN_CHANGED" in rules["SMP-1005"]
    assert "TOTAL_MISMATCH" in rules["SMP-2001"] and {"FUTURE_DATE", "GSTIN_CHECKSUM_INVALID"} <= rules["SMP-2002"]
    assert "DUPLICATE_INVOICE" in rules["SMP-3001*"] and "VENDOR_FIRST_TIME_HIGH_VALUE" in rules["SMP-4001"]


def test_loading_samples_twice_is_idempotent(client):
    client.post("/api/samples/load")
    again = client.post("/api/samples/load").json()
    assert again["already_loaded"] is True
    assert client.get("/api/invoices?limit=200").json()["total"] == 10
    assert client.get("/api/samples").json()["loaded"] is True


def test_sample_invoices_are_reviewable_like_real_ones(client):
    client.post("/api/samples/load")
    q = client.get("/api/review-queue").json()
    assert q["total"] == 6
    target = q["items"][0]
    r = client.post(f"/api/invoices/{target['id']}/review", json={"action": "request_correction", "note": "demo"})
    assert r.status_code == 200 and r.json()["is_sample"] is True


def test_sample_4001_has_one_gstin_finding_and_is_scored_once(client):
    """Before de-duplication SMP-4001 had a generic 'missing field' AND 'GSTIN missing' finding (3 findings,
    score 70). It now has 2 findings and score 80."""
    client.post("/api/samples/load")
    items = client.get("/api/invoices?limit=100").json()["items"]
    inv = client.get("/api/invoices/" + next(i["id"] for i in items if i["invoice_no"] == "SMP-4001")).json()
    assert sorted(i["rule"] for i in inv["issues"]) == ["GSTIN_MISSING", "VENDOR_FIRST_TIME_HIGH_VALUE"]
    assert inv["risk_score"] == 80


def test_loading_samples_twice_is_safe_and_reports_already_loaded(client):
    first = client.post("/api/samples/load")
    assert first.status_code == 200 and first.json()["already_loaded"] is False
    second = client.post("/api/samples/load")
    assert second.status_code == 200 and second.json()["already_loaded"] is True
    assert second.json()["batch"]["id"] == first.json()["batch"]["id"]
    assert client.get("/api/invoices?limit=100").json()["total"] == 10  # nothing was added the second time


def test_simultaneous_sample_loads_do_not_duplicate(client, monkeypatch):
    """A double click or two open tabs: the requests used to pass the 'already loaded?' check together
    and each load a full copy (30 sample invoices from 3 clicks)."""
    import threading
    import time

    from audit_agent.repository import Repository

    real_count = Repository.count_invoices

    def slow_count(self, *a, **kw):  # widen the check-then-load window so the overlap is certain
        n = real_count(self, *a, **kw)
        time.sleep(0.15)
        return n

    monkeypatch.setattr(Repository, "count_invoices", slow_count)
    results = []

    def go():
        results.append(client.post("/api/samples/load").json()["already_loaded"])

    threads = [threading.Thread(target=go) for _ in range(4)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sorted(results) == [False, True, True, True]
    assert client.get("/api/invoices?limit=100").json()["total"] == 10
    assert len(client.get("/api/batches").json()["items"]) == 1
