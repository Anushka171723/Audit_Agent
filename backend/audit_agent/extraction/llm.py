"""LLM extraction with retry-on-malformed-output.

The LLM only *extracts* fields from OCR text. It never decides validity: everything it returns is
passed through the deterministic rules afterwards.
"""
from __future__ import annotations

from typing import Callable, Optional

from .parser import (
    GROQ_EXTRACTION_PROMPT,
    _load_llm_json,
    _normalise_invoice_data,
)

# (raw_text, attempt_number, previous_error) -> normalised invoice dict. Raises MalformedLLMOutput.
Extractor = Callable[[str, int, Optional[str]], dict]

EXPECTED_KEYS = {"invoice_no", "date", "vendor", "total", "amount", "items", "gstin"}


class MalformedLLMOutput(ValueError):
    """The model replied, but not with a usable JSON invoice object."""


def parse_llm_reply(content: str, raw_text: str) -> dict:
    """Turn a raw model reply into normalised invoice data, or raise MalformedLLMOutput."""
    try:
        data = _load_llm_json(content)
    except ValueError as error:  # json.JSONDecodeError is a ValueError
        raise MalformedLLMOutput(f"reply is not valid JSON: {error}") from error
    if not isinstance(data, dict):
        raise MalformedLLMOutput("reply is JSON but not an object")
    if not EXPECTED_KEYS & set(data):
        raise MalformedLLMOutput("reply is a JSON object without any invoice fields")
    return _normalise_invoice_data(data, raw_text)


def make_groq_extractor(api_key: str, model: str) -> Extractor:
    """Build an extractor backed by Groq. The key is passed in from the environment by the caller."""
    from langchain_groq import ChatGroq

    llm = ChatGroq(model=model, temperature=0, api_key=api_key)

    def extract(raw_text: str, attempt: int, previous_error: Optional[str]) -> dict:
        prompt = GROQ_EXTRACTION_PROMPT.format(ocr_text=raw_text)
        if previous_error:
            prompt += (
                f"\n\nYour previous reply was rejected ({previous_error}). "
                "Reply again with ONLY one valid JSON object and no commentary."
            )
        reply = llm.invoke(prompt)
        return parse_llm_reply(str(reply.content), raw_text)

    return extract
