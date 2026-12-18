import pytest

from audit_agent.rules.audit import audit_invoice
from audit_agent.rules.gstin import check_character, validate_gstin
from tests.factories import clean_invoice

VALID = ["27AAPFU0939F1ZV", "29AAGCB7383J1Z4", "07AAGFF2194N1Z1"]


@pytest.mark.parametrize("gstin", VALID)
def test_valid_gstins_pass(gstin):
    assert validate_gstin(gstin) == "ok"
    assert check_character(gstin[:14]) == gstin[14]


def test_lowercase_and_padding_are_normalised():
    assert validate_gstin("  27aapfu0939f1zv ") == "ok"


@pytest.mark.parametrize("gstin", VALID)
def test_any_single_character_typo_in_the_first_14_is_caught(gstin):
    """The whole point of the checksum: a one-character slip must never validate."""
    charset = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    for pos in range(14):
        for repl in charset:
            if repl == gstin[pos]:
                continue
            mutated = gstin[:pos] + repl + gstin[pos + 1:]
            assert validate_gstin(mutated) != "ok", (mutated, pos)


@pytest.mark.parametrize("gstin", ["27AAPFU0939F1ZW", "29ABCDE1234F1Z5", "33AAACH7409R1ZX"])
def test_well_formed_but_wrong_check_digit_is_reported_as_checksum(gstin):
    assert validate_gstin(gstin) == "checksum"


@pytest.mark.parametrize("gstin", ["", "27AAPFU0939F1Z", "27AAPFU0939F1XV", "hello"])
def test_malformed_is_reported_as_format(gstin):
    assert validate_gstin(gstin) == "format"


def test_audit_flags_bad_checksum_with_its_own_rule():
    result = audit_invoice(clean_invoice(gstin="27AAPFU0939F1ZW"))
    issue = next(i for i in result["issues"] if i["rule"] == "GSTIN_CHECKSUM_INVALID")
    assert issue["severity"] == "high" and issue["field"] == "gstin"
    assert "expected 'V'" in issue["message"]
    assert result["status"] == "warning"


def test_format_failure_reports_format_rule_not_checksum():
    rules = {i["rule"] for i in audit_invoice(clean_invoice(gstin="27AAPFU0939F1Z"))["issues"]}
    assert "GSTIN_FORMAT_INVALID" in rules and "GSTIN_CHECKSUM_INVALID" not in rules


def test_valid_checksum_raises_no_gstin_issue():
    assert not [i for i in audit_invoice(clean_invoice())["issues"] if i["field"] == "gstin"]
