import argparse
import mimetypes
import sys
from pathlib import Path

from agent import extract_invoice

MIME_MAP = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".pdf": "application/pdf",
}


def main() -> None:
    """Read an invoice image or PDF and print extracted JSON."""
    parser = argparse.ArgumentParser(
        description="Test Gemini multimodal invoice extraction."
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

    result = extract_invoice(file_path.read_bytes(), mime)
    print(result.model_dump_json(indent=2))


if __name__ == "__main__":
    main()
