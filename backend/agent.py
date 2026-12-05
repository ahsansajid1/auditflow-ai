import base64
import os
import re

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from schemas import InvoiceExtraction, PolicyCheck

load_dotenv()

EXTRACTION_PROMPT = (
    "Extract the invoice or receipt fields from the attached document.\n"
    "Rules:\n"
    "- Return null for any field not clearly present; never invent values.\n"
    "- Format invoice_date as ISO YYYY-MM-DD.\n"
    "- Set category to one of: Software, Travel, Meals, Office, Other.\n"
    "- Set currency to the 3-letter ISO code (e.g. USD, PKR) if identifiable.\n"
    "- Set confidence between 0.0 and 1.0 based on image/text clarity.\n"
    "- List any blurry, cut-off, or ambiguous field names in uncertain_fields."
)

POLICY_CHECK_PROMPT = (
    "You are an expense policy reviewer. Compare the extracted invoice JSON against "
    "the retrieved policy rules below.\n"
    "Rules:\n"
    "- Return ONLY rule IDs (e.g. R1, R2) that appear in the retrieved rules list "
    "and are violated by this invoice.\n"
    "- If no retrieved rule is violated, return an empty list for violated_rule_ids.\n"
    "- Write a concise 2-line plain-English reviewer_summary for the finance manager.\n\n"
    "Retrieved policy rules:\n{rules}\n\n"
    "Extracted invoice:\n{extraction}"
)


def _get_llm() -> ChatGoogleGenerativeAI:
    """Create the Gemini chat model configured via environment variables."""
    model_name = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    return ChatGoogleGenerativeAI(model=model_name)


def _extract_rule_ids(rules: list[str]) -> set[str]:
    """Parse leading rule IDs (e.g. 'R1') from retrieved policy rule lines."""
    rule_ids: set[str] = set()
    for rule in rules:
        match = re.match(r"^\s*([A-Za-z0-9_-]+)\s*:", rule)
        if match:
            rule_ids.add(match.group(1))
    return rule_ids


def extract_invoice(file_bytes: bytes, mime: str) -> InvoiceExtraction:
    """Extract structured invoice data from image or PDF bytes via Gemini."""
    structured_llm = _get_llm().with_structured_output(InvoiceExtraction)

    encoded = base64.b64encode(file_bytes).decode("ascii")
    message = HumanMessage(
        content=[
            {"type": "text", "text": EXTRACTION_PROMPT},
            {"type": "media", "data": encoded, "mime_type": mime},
        ]
    )
    return structured_llm.invoke([message])


def check_policy(extraction: InvoiceExtraction, rules: list[str]) -> PolicyCheck:
    """Check extracted invoice data against retrieved policy rules via Gemini."""
    structured_llm = _get_llm().with_structured_output(PolicyCheck)
    rules_text = "\n".join(rules) if rules else "(none)"
    prompt = POLICY_CHECK_PROMPT.format(
        rules=rules_text,
        extraction=extraction.model_dump_json(indent=2),
    )
    result = structured_llm.invoke(prompt)

    valid_ids = _extract_rule_ids(rules)
    filtered_ids = list(
        dict.fromkeys(rid for rid in result.violated_rule_ids if rid in valid_ids)
    )
    return PolicyCheck(
        violated_rule_ids=filtered_ids,
        reviewer_summary=result.reviewer_summary,
    )
