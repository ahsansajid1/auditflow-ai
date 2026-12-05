import base64
import os

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from schemas import InvoiceExtraction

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


def extract_invoice(file_bytes: bytes, mime: str) -> InvoiceExtraction:
    """Extract structured invoice data from image or PDF bytes via Gemini."""
    model_name = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    llm = ChatGoogleGenerativeAI(model=model_name, temperature=0)
    structured_llm = llm.with_structured_output(InvoiceExtraction)

    encoded = base64.b64encode(file_bytes).decode("ascii")
    message = HumanMessage(
        content=[
            {"type": "text", "text": EXTRACTION_PROMPT},
            {"type": "media", "data": encoded, "mime_type": mime},
        ]
    )
    return structured_llm.invoke([message])
