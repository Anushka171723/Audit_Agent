"""Characterisation tests for the existing duplicate detection in database.py.

MongoDB is replaced by mongomock; the matching logic itself is unchanged.
"""
import mongomock
import pytest

from audit_agent.legacy import database


@pytest.fixture()
def db(monkeypatch):
    client = mongomock.MongoClient()
    monkeypatch.setenv("MONGODB_URI", "mongodb://mock")
    monkeypatch.setenv("MONGODB_DB", "test_audit")
    monkeypatch.setattr(database, "MongoClient", lambda *a, **k: client)
    return database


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


def test_empty_database_has_no_duplicates(db):
    assert db.find_duplicate_invoice(invoice()) is None


def test_same_invoice_number_is_duplicate(db):
    db.save_invoice_record(invoice())
    other = invoice(vendor="Other Vendor", amount=1.0, total=2.0, items=[])
    assert db.find_duplicate_invoice(other)["invoice_no"] == "INV-100"
    assert db.check_duplicate_invoice("INV-100") is True
    assert db.check_duplicate_invoice("INV-999") is False


def test_same_vendor_date_amount_total_is_duplicate_even_with_new_number(db):
    db.save_invoice_record(invoice())
    resubmitted = invoice(invoice_no="INV-101", items=[])
    assert db.find_duplicate_invoice(resubmitted)["invoice_no"] == "INV-100"


def test_content_fingerprint_catches_changed_metadata(db):
    db.save_invoice_record(invoice())
    tampered = invoice(
        invoice_no="INV-777", date="2024-03-09", amount=5001.0, total=5901.0,
        items=[  # same items, reordered, different case/whitespace
            {"product": "  gadget ", "quantity": 2, "unit_price": 1000.0},
            {"product": "WIDGET", "quantity": 10, "unit_price": 300.0},
        ],
    )
    assert db.find_duplicate_invoice(tampered)["invoice_no"] == "INV-100"


def test_different_items_same_vendor_is_not_duplicate(db):
    db.save_invoice_record(invoice())
    different = invoice(
        invoice_no="INV-200", date="2024-05-05", amount=10.0, total=11.0,
        items=[{"product": "Widget", "quantity": 99, "unit_price": 300.0}],
    )
    assert db.find_duplicate_invoice(different) is None


def test_same_items_different_vendor_is_not_duplicate(db):
    db.save_invoice_record(invoice())
    other_vendor = invoice(invoice_no="INV-300", vendor="Gamma Corp", date="2024-06-06", amount=1.0, total=2.0)
    assert db.find_duplicate_invoice(other_vendor) is None


def test_item_fingerprint_is_order_and_case_insensitive():
    a = database._item_fingerprint([{"product": "A", "quantity": 1, "unit_price": 2}, {"product": "B", "quantity": 3, "unit_price": 4}])
    b = database._item_fingerprint([{"product": "b", "quantity": 3, "unit_price": 4}, {"product": " a ", "quantity": 1, "unit_price": 2}])
    assert a == b != ""
    assert database._item_fingerprint([]) == ""
