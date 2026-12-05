from typing import Literal

from pydantic import BaseModel, Field


class InvoiceExtraction(BaseModel):
    """Structured fields extracted from an invoice image or PDF."""

    vendor: str | None = Field(description="Merchant or vendor name, or null if missing.")
    invoice_number: str | None = Field(
        description="Invoice or receipt number, or null if missing."
    )
    invoice_date: str | None = Field(
        description="Invoice date in ISO YYYY-MM-DD format, or null if missing."
    )
    category: str = Field(
        description="Expense category: Software, Travel, Meals, Office, or Other."
    )
    currency: str | None = Field(
        description="Three-letter ISO currency code (e.g. USD, PKR), or null if missing."
    )
    tax_amount: float | None = Field(
        description="Tax amount as a number, or null if not shown."
    )
    tax_id: str | None = Field(
        description="Vendor tax ID / VAT / NTN / EIN, or null if not shown."
    )
    total_amount: float | None = Field(
        description="Total invoice amount as a number, or null if missing."
    )
    confidence: float = Field(
        description="Overall extraction confidence between 0.0 and 1.0."
    )
    uncertain_fields: list[str] = Field(
        default_factory=list,
        description="Field names that are blurry, ambiguous, or uncertain.",
    )


class PolicyCheck(BaseModel):
    """Policy compliance check result against retrieved rules."""

    violated_rule_ids: list[str] = Field(default_factory=list)
    reviewer_summary: str


class AuditResult(BaseModel):
    """Final audit payload returned to the UI and forwarded to n8n."""

    filename: str
    timestamp: str
    extraction: InvoiceExtraction
    retrieved_rules: list[str]
    violated_rule_ids: list[str]
    reviewer_summary: str
    status: Literal["auto_approved", "needs_review"]
    needs_human_review: bool
    review_reasons: list[str]
