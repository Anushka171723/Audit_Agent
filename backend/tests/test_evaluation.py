from audit_agent.evaluation.runner import run_evaluation, to_markdown


def test_evaluation_set_is_measured_not_hardcoded():
    report = run_evaluation()
    assert report["defects_total"] == sum(v["total"] for g, v in report["groups"].items() if g != "clean")
    assert report["defects_detected"] == sum(r["ok"] for r in report["results"] if r["group"] != "clean")
    assert report["defects_total"] >= 30 and report["clean_total"] >= 8


def test_no_false_positives_and_all_designed_defects_detected():
    report = run_evaluation()
    assert report["groups"]["clean"]["ok"] == report["groups"]["clean"]["total"], \
        [r for r in report["results"] if r["group"] == "clean" and not r["ok"]]
    for group in ("seeded", "text"):
        missed = [r["id"] for r in report["results"] if r["group"] == group and not r["ok"]]
        assert not missed, missed


def test_adversarial_cases_are_reported_and_counted():
    report = run_evaluation()
    adv = report["groups"]["adversarial"]
    assert adv["total"] >= 3
    assert report["defects_detected"] <= report["defects_total"]  # they stay in the denominator


def test_no_case_is_contaminated_by_the_validity_gate():
    """Regression: cases once all failed with INVALID_DOCUMENT because the harness gave no OCR text."""
    for r in run_evaluation()["results"]:
        assert "INVALID_DOCUMENT" not in r["fired"] or r["id"] in {"missing-vendor", "missing-total"}, r["id"]


def test_markdown_report_states_counts_and_limits():
    report = run_evaluation()
    md = to_markdown(report)
    assert f"{report['defects_detected']}/{report['defects_total']}" in md
    assert "synthetic" in md and "adversarial" in md


def test_evaluation_endpoint(client):
    body = client.get("/api/evaluation").json()
    assert body["defects_total"] >= 30 and "results" in body
