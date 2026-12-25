"""The human-approval state machine (pure data + functions, no I/O).

review_status values
  auto_passed           audit passed; no human action needed
  awaiting_review       audit produced Warning/Failed; waits in the review queue for a reviewer
  correction_requested  the vendor was asked to reissue the document; out of the queue, still in history
  superseded            replaced by the vendor's reissue (terminal)
  approved / rejected   terminal reviewer decisions

Correcting fields is only for extraction (reading) errors and needs a reason plus a confirmation that the
value was checked against the original document. A wrong document is never edited into shape: the vendor
reissues it. Approving an invoice that has audit findings needs a written reason.
"""
from __future__ import annotations

AUTO_PASSED = "auto_passed"
AWAITING_REVIEW = "awaiting_review"
APPROVED = "approved"
REJECTED = "rejected"
CORRECTION_REQUESTED = "correction_requested"
SUPERSEDED = "superseded"

# The only reason a field correction may give, and the wording shown to the reviewer and kept in the trail.
CORRECTION_REASON = "extraction_misread"
CORRECTION_REASON_LABEL = "OCR/extraction misread — matches original document"

ACTIONS = ("approve", "reject", "request_correction", "correct")

ALLOWED_ACTIONS: dict[str, set[str]] = {
    AWAITING_REVIEW: {"approve", "reject", "request_correction", "correct"},
    CORRECTION_REQUESTED: {"correct", "reject"},
    AUTO_PASSED: set(),
    APPROVED: set(),
    REJECTED: set(),
    SUPERSEDED: set(),
}

DECISION_TARGET = {"approve": APPROVED, "reject": REJECTED, "request_correction": CORRECTION_REQUESTED}
NOTE_REQUIRED = {"reject", "request_correction"}


class TransitionError(ValueError):
    """The requested action is not allowed (409) or its payload is invalid (422)."""

    def __init__(self, message: str, status: int = 409):
        super().__init__(message)
        self.status = status


def check_transition(current: str, action: str, *, audit_status: str, note: str,
                     reason: str = "", confirmed: bool = False) -> None:
    if action not in ACTIONS:
        raise TransitionError(f"Unknown action '{action}'. Use one of {list(ACTIONS)}.", 422)
    if action not in ALLOWED_ACTIONS.get(current, set()):
        raise TransitionError(f"Cannot {action.replace('_', ' ')} an invoice that is '{current}'.")
    if action in NOTE_REQUIRED and not note.strip():
        raise TransitionError("A note is required to reject or to request a correction.", 422)
    if action == "approve" and audit_status in ("warning", "failed") and not note.strip():
        raise TransitionError("A written reason is required to approve an invoice that has audit findings "
                              f"(status {audit_status.title()}).", 422)
    if action == "correct":
        if reason != CORRECTION_REASON:
            raise TransitionError(f"Choose the correction reason: '{CORRECTION_REASON_LABEL}'. Corrections are only "
                                  "for reading errors; a wrong document must be reissued by the vendor.", 422)
        if not confirmed:
            raise TransitionError("Confirm that you checked this against the original invoice document.", 422)
        if not note.strip():
            raise TransitionError("A note is required: say what was misread and what the original shows.", 422)
