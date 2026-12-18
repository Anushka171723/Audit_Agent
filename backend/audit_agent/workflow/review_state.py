"""The human-approval state machine (pure data + functions, no I/O).

review_status values
  auto_passed           audit passed; no human action needed
  awaiting_review       audit produced Warning/Failed; waits in the review queue for a reviewer
  correction_requested  reviewer asked for the fields to be fixed
  approved / rejected   terminal reviewer decisions
"""
from __future__ import annotations

AUTO_PASSED = "auto_passed"
AWAITING_REVIEW = "awaiting_review"
APPROVED = "approved"
REJECTED = "rejected"
CORRECTION_REQUESTED = "correction_requested"

ACTIONS = ("approve", "reject", "request_correction", "correct")

ALLOWED_ACTIONS: dict[str, set[str]] = {
    AWAITING_REVIEW: {"approve", "reject", "request_correction", "correct"},
    CORRECTION_REQUESTED: {"correct", "reject"},
    AUTO_PASSED: set(),
    APPROVED: set(),
    REJECTED: set(),
}

DECISION_TARGET = {"approve": APPROVED, "reject": REJECTED, "request_correction": CORRECTION_REQUESTED}
NOTE_REQUIRED = {"reject", "request_correction"}


class TransitionError(ValueError):
    """The requested action is not allowed (409) or its payload is invalid (422)."""

    def __init__(self, message: str, status: int = 409):
        super().__init__(message)
        self.status = status


def check_transition(current: str, action: str, *, audit_status: str, note: str) -> None:
    if action not in ACTIONS:
        raise TransitionError(f"Unknown action '{action}'. Use one of {list(ACTIONS)}.", 422)
    if action not in ALLOWED_ACTIONS.get(current, set()):
        raise TransitionError(f"Cannot {action.replace('_', ' ')} an invoice that is '{current}'.")
    if action in NOTE_REQUIRED and not note.strip():
        raise TransitionError("A note is required to reject or to request a correction.", 422)
    if action == "approve" and audit_status == "failed" and not note.strip():
        raise TransitionError("A note is required to approve an invoice whose audit status is Failed.", 422)
