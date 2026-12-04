"""Extraction subprocess: stdin file path, stdout JSON. No network access required."""

import json
import sys

from pypdf import PdfReader


def extract(path: str, max_pages: int) -> list[dict]:
    reader = PdfReader(path, strict=True)
    if reader.is_encrypted or not 0 < len(reader.pages) <= max_pages:
        raise ValueError("encrypted_or_page_limit")
    result = []
    total = 0
    for number, page in enumerate(reader.pages, start=1):
        contents = page.get_contents()
        if contents and len(contents.get_data()) > 5 * 1024 * 1024:
            raise ValueError("page_stream_limit")
        text = (page.extract_text(extraction_mode="layout") or "").strip()
        total += len(text)
        if total > 2_000_000:
            raise ValueError("document_text_limit")
        result.append({"page": number, "text": text})
    return result


def chunk_pages(pages: list[dict]) -> list[dict]:
    chunks = []
    for page in pages:
        section = ""
        pending = ""
        # Preserve page boundaries and paragraph breaks, including table layout.
        paragraphs = page["text"].split("\n\n")
        for paragraph in paragraphs:
            paragraph = paragraph.strip()
            if not paragraph:
                continue
            if (
                len(paragraph) < 150
                and "\n" not in paragraph
                and (
                    paragraph.isupper()
                    or paragraph[0].isdigit()
                    or paragraph.endswith(":")
                )
            ):
                if pending:
                    chunks.append(
                        {"page": page["page"], "section": section, "text": pending}
                    )
                    pending = ""
                section = paragraph[:300]
            for start in range(0, len(paragraph), 1800):
                part = paragraph[start : start + 1800]
                if len(pending) + len(part) + (2 if pending else 0) > 2000 and pending:
                    chunks.append(
                        {"page": page["page"], "section": section, "text": pending}
                    )
                    pending = ""
                pending += ("\n\n" if pending else "") + part
        if pending:
            chunks.append({"page": page["page"], "section": section, "text": pending})
    if not chunks:
        raise ValueError("ocr_required")
    return chunks


if __name__ == "__main__":
    print(json.dumps(extract(sys.argv[1], int(sys.argv[2]))))
