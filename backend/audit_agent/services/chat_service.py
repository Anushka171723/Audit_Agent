"""Question answering over invoices. Wraps the original chat module (intent routing, DB search,
analytics, current-invoice Q&A). The LLM only phrases answers; it never decides validity."""
from __future__ import annotations

from ..legacy import database as legacy_db
from ..rules.audit import create_audit_summary
from ..workflow.nodes import EXTRACTED_FIELDS


class ChatService:
    def __init__(self, repo, settings):
        self.repo = repo
        self.settings = settings

    def answer(self, question: str, invoice_id: str | None = None) -> dict:
        from ..legacy import chat as legacy_chat  # imported lazily: pulls in LangChain, slow to load

        use_llm = self.settings.llm_enabled
        invoice = self.repo.get_invoice(invoice_id) if invoice_id else None
        if invoice_id and invoice is None:
            raise LookupError("Invoice not found")
        llm_answered = False  # only true when the LLM really phrased the answer
        with legacy_db.use_database(self.repo.db):
            intent = legacy_chat._classify_intent(question)
            if invoice is not None and intent == "current":
                data = {k: invoice.get(k) for k in EXTRACTED_FIELDS} | {"audit_flags": invoice.get("audit_flags", [])}
                audit = {"status": invoice["audit_status"], "risk_score": invoice["risk_score"],
                         "issue_count": invoice["issue_count"], "issues": invoice["issues"],
                         "debugging_info": invoice.get("debugging_info", {})}
                report = create_audit_summary(data, audit)
                if use_llm:
                    try:
                        text = legacy_chat._answer_current_invoice_llm(question, data, report)
                        llm_answered = True
                    except Exception:  # fall back to the deterministic answerer
                        text = legacy_chat._answer_current_invoice_rules(question, data, audit, report)
                else:
                    text = legacy_chat._answer_current_invoice_rules(question, data, audit, report)
            elif intent == "current":
                text = ("Select an invoice first to ask about it, or ask about the database - "
                        "e.g. 'show all failed invoices' or 'how many invoices per vendor'.")
            elif intent == "analytics":
                text = legacy_chat._run_analytics(question)
            else:
                text = legacy_chat._run_db_search(question)
        return {"answer": text, "intent": intent, "llm_used": llm_answered}
