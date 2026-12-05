import argparse
import mimetypes
import sys
from pathlib import Path

from pipeline import run_audit

MIME_MAP = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".pdf": "application/pdf",
}


def main() -> None:
    """Run the full AuditFlow pipeline on a local invoice and print JSON."""
    parser = argparse.ArgumentParser(
        description="Test the full AuditFlow pipeline on an invoice image or PDF."
    )
    parser.add_argument("path", help="Path to an invoice image (.png/.jpg) or .pdf")
    args = parser.parse_args()

    file_path = Path(args.path)
    if not file_path.is_file():
        print(f"File not found: {file_path}", file=sys.stderr)
        sys.exit(1)

    ext = file_path.suffix.lower()
    mime = MIME_MAP.get(ext) or mimetypes.guess_type(file_path.name)[0]
    if not mime:
        print(f"Unsupported or unknown file type: {file_path.suffix}", file=sys.stderr)
        sys.exit(1)

    result = run_audit(file_path.read_bytes(), mime, file_path.name)
    print(result.model_dump_json(indent=2))


if __name__ == "__main__":
    main()
