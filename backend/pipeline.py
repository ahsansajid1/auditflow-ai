from datetime import datetime, timezone

from agent import check_policy, extract_invoice
from guardrail import evaluate_guardrail
from rag import retrieve
from schemas import AuditResult


def run_audit(file_bytes: bytes, mime: str, filename: str) -> AuditResult:
    """Run extract -> retrieve -> check_policy -> guardrail on an invoice."""
    extraction = extract_invoice(file_bytes, mime)

    query_parts = [
        extraction.category,
        extraction.vendor,
        f"{extraction.total_amount} {extraction.currency or ''}".strip()
        if extraction.total_amount is not None
        else None,
    ]
    query = " ".join(part for part in query_parts if part) or "expense policy"

    retrieved_rules = retrieve(query, k=4)
    policy_check = check_policy(extraction, retrieved_rules)
    needs_human_review, status, review_reasons = evaluate_guardrail(
        extraction, policy_check
    )

    return AuditResult(
        filename=filename,
        timestamp=datetime.now(timezone.utc).isoformat(),
        extraction=extraction,
        retrieved_rules=retrieved_rules,
        violated_rule_ids=policy_check.violated_rule_ids,
        reviewer_summary=policy_check.reviewer_summary,
        status=status,
        needs_human_review=needs_human_review,
        review_reasons=review_reasons,
    )
