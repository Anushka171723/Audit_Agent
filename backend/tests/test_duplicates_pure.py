"""The pure duplicate rule must behave exactly like the original database.find_duplicate_invoice.
Same scenarios as test_duplicates.py, run against audit_agent.rules.duplicates."""
from audit_agent.rules.duplicates import find_duplicate, item_fingerprint


def invoice(**overrides) -> dict:
    record = {
        "invoice_no": "INV-100",
        "vendor": "Acme Supplies Pvt Ltd",
        "customer_name": "Beta Traders",
        "date": "2024-02-01",
        "amount": 5000.0,
        "total": 5900.0,
        "items": [
            {"product": "Widget", "quantity": 10, "unit_price": 300.0, "amount": 3000.0},
            {"product": "Gadget", "quantity": 2, "unit_price": 1000.0, "amount": 2000.0},
        ],
    }
    record.update(overrides)
    return record


STORED = [invoice(_id="a1")]


def test_nothing_stored_means_no_duplicate():
    assert find_duplicate(invoice(), []) is None


def test_same_invoice_number():
    other = invoice(vendor="Other Vendor", amount=1.0, total=2.0, items=[])
    hit = find_duplicate(other, STORED)
    assert hit["reason"] == "invoice_no" and hit["invoice"]["invoice_no"] == "INV-100"


def test_same_vendor_date_amount_total_with_new_number():
    hit = find_duplicate(invoice(invoice_no="INV-101", items=[]), STORED)
    assert hit["reason"] == "vendor_date_amount_total"


def test_content_fingerprint_catches_changed_metadata():
    tampered = invoice(
        invoice_no="INV-777", date="2024-03-09", amount=5001.0, total=5901.0,
        items=[{"product": "  gadget ", "quantity": 2, "unit_price": 1000.0},
               {"product": "WIDGET", "quantity": 10, "unit_price": 300.0}],
    )
    hit = find_duplicate(tampered, STORED)
    assert hit["reason"] == "content_fingerprint"


def test_different_items_same_vendor_is_not_duplicate():
    different = invoice(invoice_no="INV-200", date="2024-05-05", amount=10.0, total=11.0,
                        items=[{"product": "Widget", "quantity": 99, "unit_price": 300.0}])
    assert find_duplicate(different, STORED) is None


def test_same_items_different_vendor_is_not_duplicate():
    other = invoice(invoice_no="INV-300", vendor="Gamma Corp", date="2024-06-06", amount=1.0, total=2.0)
    assert find_duplicate(other, STORED) is None


def test_customer_mismatch_blocks_fingerprint_match():
    other = invoice(invoice_no="INV-400", customer_name="Someone Else", date="2024-06-06", amount=1.0, total=2.0)
    assert find_duplicate(other, STORED) is None


def test_fingerprint_is_order_and_case_insensitive():
    a = item_fingerprint([{"product": "A", "quantity": 1, "unit_price": 2}, {"product": "B", "quantity": 3, "unit_price": 4}])
    b = item_fingerprint([{"product": "b", "quantity": 3, "unit_price": 4}, {"product": " a ", "quantity": 1, "unit_price": 2}])
    assert a == b != ""
    assert item_fingerprint([]) == ""
