import logging
import os
from pathlib import Path

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware

from pipeline import run_audit
from rag import load_policies
from schemas import AuditResult

load_dotenv()

logger = logging.getLogger(__name__)

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB
ALLOWED_EXT_TO_MIME = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".pdf": "application/pdf",
}
ALLOWED_MIME_TYPES = {
    "image/png": "image/png",
    "image/jpeg": "image/jpeg",
    "image/jpg": "image/jpeg",
    "application/pdf": "application/pdf",
}

app = FastAPI(title="AuditFlow AI")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def _resolve_mime(file: UploadFile) -> str:
    """Validate uploaded file extension/MIME type and return canonical MIME type."""
    ext = Path(file.filename or "").suffix.lower()
    content_type = (file.content_type or "").split(";")[0].strip().lower()

    if ext and ext not in ALLOWED_EXT_TO_MIME:
        raise HTTPException(
            status_code=400,
            detail="Unsupported file type. Only PNG, JPG, JPEG, and PDF are allowed.",
        )

    if (
        content_type
        and content_type != "application/octet-stream"
        and content_type not in ALLOWED_MIME_TYPES
    ):
        raise HTTPException(
            status_code=400,
            detail="Unsupported file type. Only PNG, JPG, JPEG, and PDF are allowed.",
        )

    mime = ALLOWED_MIME_TYPES.get(content_type) or ALLOWED_EXT_TO_MIME.get(ext)
    if not mime:
        raise HTTPException(
            status_code=400,
            detail="Unsupported file type. Only PNG, JPG, JPEG, and PDF are allowed.",
        )
    return mime


@app.get("/health")
def health() -> dict[str, str]:
    """Return service health status."""
    return {"status": "ok"}


@app.get("/policies")
def get_policies() -> list[str]:
    """Return loaded policy rules from policies.txt."""
    return load_policies()


@app.post("/audit-invoice", response_model=AuditResult)
async def audit_invoice(file: UploadFile = File(...)) -> AuditResult:
    """Audit an uploaded invoice image or PDF and optionally forward to n8n."""
    mime = _resolve_mime(file)
    file_bytes = await file.read()

    if not file_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(file_bytes) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=400,
            detail="File too large. Maximum allowed size is 10 MB.",
        )

    filename = Path(file.filename or "invoice").name
    try:
        result = await run_in_threadpool(run_audit, file_bytes, mime, filename)
    except Exception as exc:
        logger.exception("Gemini audit failed for %s", filename)
        raise HTTPException(
            status_code=502,
            detail=f"Upstream AI service failed: {type(exc).__name__}: {exc}",
        ) from exc

    webhook_url = os.getenv("N8N_WEBHOOK_URL", "").strip()
    if webhook_url:
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                await client.post(webhook_url, json=result.model_dump())
        except Exception as exc:
            logger.warning("n8n webhook POST failed: %s", exc)

    return result
