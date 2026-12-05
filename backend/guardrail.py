import os
from datetime import date
from typing import Literal

from dotenv import load_dotenv

from schemas import InvoiceExtraction, PolicyCheck

load_dotenv()

_seen_invoices: set[tuple[str, str, float]] = set()


def _get_currency_limits() -> dict[str, float]:
    """Return per-currency approval limits from environment variables."""
    return {
        "USD": float(os.getenv("AMOUNT_LIMIT_USD", "500")),
        "PKR": float(os.getenv("AMOUNT_LIMIT_PKR", "100000")),
    }


def evaluate_guardrail(
    extraction: InvoiceExtraction, policy_check: PolicyCheck
) -> tuple[bool, Literal["auto_approved", "needs_review"], list[str]]:
    """Apply deterministic policy and sanity checks to an extracted invoice."""
    reasons: list[str] = []
    limits = _get_currency_limits()
    max_age_days = int(os.getenv("MAX_INVOICE_AGE_DAYS", "90"))
    confidence_threshold = float(os.getenv("CONFIDENCE_THRESHOLD", "0.7"))

    currency = (extraction.currency or "").strip().upper()
    if currency not in limits:
        shown = extraction.currency or "missing"
        reasons.append(f"Currency '{shown}' is not USD or PKR; finance review required.")

    if extraction.total_amount is None:
        reasons.append("Total amount is missing.")
    elif currency in limits and extraction.total_amount > limits[currency]:
        limit = limits[currency]
        reasons.append(
            f"Total amount {extraction.total_amount:g} {currency} exceeds "
            f"{limit:g} {currency} limit."
        )

    if policy_check.violated_rule_ids:
        reasons.append(
            f"Violated policy rules: {', '.join(policy_check.violated_rule_ids)}."
        )

    missing_fields = [
        name
        for name, val in (
            ("vendor", extraction.vendor),
            ("invoice_number", extraction.invoice_number),
            ("invoice_date", extraction.invoice_date),
        )
        if not (val and val.strip())
    ]
    if missing_fields:
        reasons.append(f"Missing required fields: {', '.join(missing_fields)}.")

    if extraction.invoice_date and extraction.invoice_date.strip():
        try:
            inv_date = date.fromisoformat(extraction.invoice_date.strip())
            age_days = (date.today() - inv_date).days
            if age_days > max_age_days:
                reasons.append(
                    f"Invoice is {age_days} days old (max allowed: {max_age_days} days)."
                )
        except ValueError:
            reasons.append(
                f"Unparseable invoice date '{extraction.invoice_date}' (expected YYYY-MM-DD)."
            )

    if extraction.confidence < confidence_threshold:
        reasons.append(
            f"Low extraction confidence ({extraction.confidence:.2f} < {confidence_threshold:g})."
        )

    if extraction.uncertain_fields:
        reasons.append(
            f"Uncertain extracted fields: {', '.join(extraction.uncertain_fields)}."
        )

    if (
        extraction.vendor
        and extraction.vendor.strip()
        and extraction.invoice_number
        and extraction.invoice_number.strip()
        and extraction.total_amount is not None
    ):
        dup_key = (
            extraction.vendor.strip().lower(),
            extraction.invoice_number.strip().lower(),
            round(float(extraction.total_amount), 2),
        )
        if dup_key in _seen_invoices:
            reasons.append("Duplicate invoice detected (vendor, invoice_number, total_amount).")
        else:
            _seen_invoices.add(dup_key)

    needs_human_review = bool(reasons)
    status: Literal["auto_approved", "needs_review"] = (
        "needs_review" if needs_human_review else "auto_approved"
    )
    return needs_human_review, status, reasons
